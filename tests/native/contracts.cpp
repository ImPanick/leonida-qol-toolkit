#include "../../game/native/toolkit.hpp"
#include <iostream>
#include <functional>
using namespace leonida;
static int checks=0;
static void check(bool value,const char* why) {if(!value) throw std::runtime_error(why);++checks;}
struct Fixture : Host {
    Context c{{1,11},{2,22},123,true,true,true,true,5000};
    std::map<std::pair<int,int>,float> settings;
    std::string tag,last_notice;
    int reads=0,writes=0,contexts=0,claims=0,releases=0;
    bool fail_write=false,lost_reply=false,read_error=false,claim_error=false;
    std::function<void()> on_context;
    Fixture() {
        std::array<float,10> base={1565,.735f,.45f,.5f,.5f,.58f,.7f,.9f,6.28f,150};
        for(int i=0;i<10;++i) settings[{i,-1}]=base[i];
        for(int g=1;g<7;++g) settings[{10,g}]=4.0f/g;
    }
    Context context() override {++contexts;if(on_context) on_context();return c;}
    std::optional<float> read(EntityId,Property p) override {++reads;if(read_error)return {};auto it=settings.find({static_cast<int>(p.group),p.gear});return it==settings.end()?std::nullopt:std::optional<float>(it->second);}
    bool write(EntityId who,Property p,float value) override {
        check(who==c.vehicle,"Never writes a different vehicle");++writes;
        if(fail_write) return false;
        settings[{static_cast<int>(p.group),p.gear}]=value;
        if(lost_reply){read_error=true;throw std::runtime_error("reply lost");}return true;
    }
    std::optional<std::pair<int,int>> forward_gears(EntityId) override {return std::pair<int,int>{1,7};}
    std::string owner(EntityId) override {return tag;}
    bool claim(EntityId) override {++claims;if(claim_error||!tag.empty())return false;tag=owner_name;return true;}
    void release(EntityId) override {++releases;if(tag==owner_name)tag.clear();}
    void notice(const std::string& text) override {last_notice=text;}
};
static Config arcade() {Config c;c.enabled=true;c.profile=DriveProfile::Arcade;return c;}
int main() {
    {Fixture f;Handling h(f);Config c;check(h.preview(c)==Result::Unavailable,"Default off");check(f.reads==0&&f.writes==0&&f.contexts==0,"Off has no handling IO");}
    {Fixture f;auto base=f.settings;Handling h(f);Config c;c.enabled=true;check(h.preview(c)==Result::Previewed,"Stock preview");check(h.apply(c)==Result::Ready&&f.settings==base&&f.claims==0,"Stock identity, no ownership or writes");}
    for(int profile=0;profile<5;++profile) {Config c;c.profile=static_cast<DriveProfile>(profile);check(c.valid(),"Every profile valid");check(!c.enabled,"Profile never enables master");}
    for(int start=0;start<4;++start) {Config c;c.starting=static_cast<StartingPoint>(start);check(!c.enabled,"Starting points stay off");c.values[0]=111;c.starting=StartingPoint::FreeRoam;check(c.value(0)==111,"Explicit tuning survives starting-point changes");}
    for(std::size_t group=0;group<group_count;++group) {
        Fixture f;auto base=f.settings;Handling h(f);auto c=arcade();
        for(auto& on:c.switches)on=false;
        c.switches[group]=true;
        if(specs[group].bias) c.values[group]=250;
        else c.values[group]=110;
        check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Applied,"Independent group applies");
        for(const auto& [key,value]:base) if(key.first!=static_cast<int>(group))check(near(f.settings[key],value),"Unrelated property unchanged");
        c.switches[group]=false;h.tick(c);check(!h.active()&&f.tag.empty()&&f.settings==base,"Independent disable restores exact baseline");
    }
    {Fixture f;auto base=f.settings;Handling h(f);auto c=arcade();check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Applied,"Arcade apply");
     auto first=f.settings;check(h.apply(c)==Result::Unavailable&&f.settings==first,"No duplicate apply without preview");
     check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Applied&&f.settings==first,"Reapply never stacks");
     c.values[0]=110;check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Applied,"Owned update");check(near(f.settings[{0,-1}],base[{0,-1}]*1.10f),"Update uses original baseline");
     c.profile=DriveProfile::Stock;c.values={};check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Restored&&f.settings==base,"Stock restore exact, no global reset");}
    {Fixture f;Handling h(f);auto c=arcade();c.switches.fill(false);check(h.preview(c)==Result::Unavailable&&f.reads==0,"All subfeatures off");}
    for(int unsafe=0;unsafe<8;++unsafe){Fixture f;Handling h(f);auto c=arcade();
      if(unsafe==0)f.c.known_story=false;
      if(unsafe==1)f.c.safe=false;
      if(unsafe==2)f.c.parked=false;
      if(unsafe==3)f.c.road_car=false;
      if(unsafe==4)f.c.player={};
      if(unsafe==5)f.c.vehicle={};
      if(unsafe==6)f.c.model=0;
      if(unsafe==7)f.tag="other_mod";
      check(h.preview(c)!=Result::Previewed&&f.writes==0,"Unsafe/unknown/owned context refuses");}
    {Fixture f;Handling h(f);auto c=arcade();check(h.preview(c)==Result::Previewed,"Preview before race");f.settings[{0,-1}]+=50;check(h.apply(c)==Result::Conflict&&f.writes==0,"Baseline race refused");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);f.c.vehicle={3,33};check(h.apply(c)==Result::Unavailable&&f.writes==0,"Vehicle switch before apply refused");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);c.values[0]=101;check(h.apply(c)==Result::Unavailable&&f.writes==0,"Changed config needs new preview");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);f.claim_error=true;check(h.apply(c)==Result::Conflict&&f.writes==0,"Failed owner claim precedes writes");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);f.on_context=[&](){if(f.contexts>=4)f.c.safe=false;};check(h.apply(c)==Result::Unavailable&&f.writes==0,"Final context race refuses before writes");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);h.apply(c);auto own=f.settings;f.c.parked=false;c.enabled=false;h.tick(c);check(h.active()&&f.settings==own,"Moving restore deferred");f.c.parked=true;h.tick(c);check(!h.active()&&f.tag.empty(),"Stops then restores");}
    {Fixture f;Handling h(f);auto c=arcade();auto base=f.settings;h.preview(c);h.apply(c);f.c.parked=false;h.tick(c);check(h.active(),"Ordinary driving retains tuning");f.c.safe=false;h.tick(c);check(h.active()&&h.preview(c)==Result::Deferred,"Unsafe transition queues cleanup, blocks new tuning");f.c.safe=true;f.c.parked=true;h.tick(c);check(!h.active()&&f.settings==base&&c.enabled,"Safe return restores without automatic reapply");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);h.apply(c);f.settings[{0,-1}]=2000;check(h.restore()==Result::Conflict,"External value protected");check(f.settings[{0,-1}]==2000&&!h.active(),"Only untouched owned fields restored");}
    {Fixture f;Handling h(f);auto c=arcade();h.preview(c);h.apply(c);auto tuned=f.settings;f.tag="other_mod";check(h.restore()==Result::Conflict&&f.settings==tuned&&f.tag=="other_mod","Lost owner never overwritten");}
    {Fixture f;auto base=f.settings;Handling h(f);auto c=arcade();h.preview(c);f.lost_reply=true;check(h.apply(c)==Result::Unknown&&h.quarantined(),"Lost write quarantines");int n=f.writes;check(h.apply(c)==Result::Unknown&&f.writes==n,"No uncertain replay");
     f.lost_reply=false;f.read_error=false;check(h.restore()==Result::Restored&&f.settings==base,"Explicit reconciliation restores known owned revision");}
    {Fixture f;auto base=f.settings;Handling h(f);auto c=arcade();h.preview(c);f.fail_write=true;check(h.apply(c)==Result::Unknown,"False write not assumed harmless");f.fail_write=false;check(h.restore()==Result::Restored&&f.settings==base,"No-effect write safely reconciled");}
    {Fixture f;Handling h(f);auto c=arcade();f.settings.erase({1,-1});check(h.preview(c)==Result::Unavailable&&f.writes==0,"Missing baseline refuses whole plan");}
    {Fixture f;Handling h(f);auto c=arcade();f.settings[{1,-1}]=1.39f;c.values[1]=140;check(h.preview(c)==Result::Unavailable&&f.writes==0,"Composed bounds, no silent clamp");}
    {Fixture f;Handling h(f);auto c=arcade();f.settings[{0,-1}]=2500;check(h.preview(c)==Result::Previewed&&h.apply(c)==Result::Applied,"Heavy band");check(near(f.settings[{0,-1}],2500*(1-.05f*.7f)),"Measured mass-band scaling");}
    {Config c=arcade();c.values[0]=111;c.switches[2]=false;c.starting=StartingPoint::FreeRoam;auto text=export_config(c);auto restored=import_config(text);check(export_config(restored)==text,"Config persistence exact");
     c.reset_group(0);check(c.value(0)==95&&!c.on(2),"Scoped reset preserves other switch");c.reset();check(!c.enabled&&c.starting==StartingPoint::FreeRoam&&c.divergence().empty(),"Full reset retains starting point, safe off");
     for(auto bad:std::vector<std::string>{"schema=99\n","schema=1\nenabled=2\n","schema=1\nunknown=1\n","schema=1\nmass.value=999\n","schema=1\nschema=1\n","schema=1\nstrength=20x\n"}){
       bool failed=false;try{import_config(bad);}catch(const std::invalid_argument&){failed=true;}check(failed,"Malformed/newer config refused");}}
    std::cout<<"Native handling contracts: "<<checks<<" checks passed; standalone host only\n";
}
