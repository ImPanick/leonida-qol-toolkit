// Original per-vehicle policy. This file does not contain game memory layouts.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <map>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace leonida {
struct EntityId {
    std::uint64_t a=0,b=0;
    bool valid() const { return a || b; }
    bool operator==(const EntityId& o) const { return a==o.a && b==o.b; }
    bool operator!=(const EntityId& o) const { return !(*this==o); }
};
enum class Group { Mass, Steering, Brakes, Handbrake, TractionBias, BrakeBias,
                   LowSpeedLoss, Upshift, TurnCap, SpeedCap, Gears, Count };
constexpr std::size_t group_count=static_cast<std::size_t>(Group::Count);
struct Spec { const char* key; const char* label; float low,high; int min,max,step; bool bias; };
inline constexpr std::array<Spec,group_count> specs={{
    {"mass","Mass",300,8000,75,125,1,false},
    {"steering","Steering lock",0.10f,1.40f,60,140,1,false},
    {"brakes","Brake force",0.01f,5,50,150,1,false},
    {"handbrake","Handbrake force",0.01f,5,50,150,1,false},
    {"traction_bias","Front traction bias",0.1f,0.9f,-1000,1000,25,true},
    {"brake_bias","Front brake bias",0.1f,0.9f,-1000,1000,25,true},
    {"low_speed_loss","Low-speed traction loss",0.01f,5,50,150,1,false},
    {"upshift","Upshift point",0.25f,1.35f,75,125,1,false},
    {"turn_cap","Turn-rate cap",0.2f,10,50,125,1,false},
    {"speed_cap","Speed cap",5,200,50,110,1,false},
    {"gears","Forward gear ratios",0.01f,20,75,125,1,false},
}};
enum class StartingPoint { Original, Balanced, FreeRoam, Custom };
enum class DriveProfile { Stock, Arcade, Balanced, Realistic, Custom };
inline constexpr std::array<const char*,4> starting_names={"Original","Balanced","Free Roam","Custom"};
inline constexpr std::array<const char*,5> driving_names={"Stock","Classic / Arcade","Balanced","Realistic","Custom"};

struct Config {
    StartingPoint starting=StartingPoint::Original;
    bool enabled=false;
    std::optional<DriveProfile> profile;
    int strength=100;
    std::array<int,3> class_scale={100,100,70}; // light/medium/heavy measured mass bands
    std::array<std::optional<int>,group_count> values{};
    std::array<std::optional<bool>,group_count> switches{};
    DriveProfile selected_profile() const {
        if(profile) return *profile;
        if(starting==StartingPoint::Balanced) return DriveProfile::Balanced;
        if(starting==StartingPoint::FreeRoam) return DriveProfile::Arcade;
        return DriveProfile::Stock;
    }
    static std::array<int,group_count> preset(DriveProfile p) {
        // Multipliers in percent; biases are additive basis points. No field is guessed.
        if(p==DriveProfile::Arcade) return {95,110,120,115,0,0,80,95,100,100,105};
        if(p==DriveProfile::Balanced) return {100,103,108,105,0,0,95,100,100,100,100};
        if(p==DriveProfile::Realistic) return {105,95,95,95,0,100,105,105,90,100,95};
        return {100,100,100,100,0,0,100,100,100,100,100};
    }
    int value(std::size_t i) const { return values.at(i).value_or(preset(selected_profile()).at(i)); }
    bool on(std::size_t i) const { return switches.at(i).value_or(true); }
    bool any() const { for(std::size_t i=0;i<group_count;++i) if(on(i)) return true; return false; }
    bool valid() const {
        if(static_cast<unsigned>(starting)>3 || (profile && static_cast<unsigned>(*profile)>4) || strength<0 || strength>100) return false;
        for(int v:class_scale) if(v<0 || v>150) return false;
        for(std::size_t i=0;i<group_count;++i) if(value(i)<specs[i].min || value(i)>specs[i].max) return false;
        return true;
    }
    void reset_group(std::size_t i) { values.at(i).reset();switches.at(i).reset(); }
    void reset() { auto keep=starting;*this=Config{};starting=keep; }
    std::vector<std::string> divergence() const {
        std::vector<std::string> out;
        if(profile) out.emplace_back("handling profile");
        if(enabled) out.emplace_back("handling enabled");
        if(strength!=100) out.emplace_back("strength");
        if(class_scale!=std::array<int,3>{100,100,70}) out.emplace_back("mass-band scaling");
        auto base=preset(selected_profile());
        for(std::size_t i=0;i<group_count;++i) if(value(i)!=base[i] || !on(i)) out.emplace_back(specs[i].key);
        return out;
    }
};

inline std::string export_config(const Config& c) {
    if(!c.valid()) throw std::invalid_argument("Invalid configuration");
    std::ostringstream s;s<<"schema=1\nstarting="<<static_cast<int>(c.starting)<<"\nenabled="<<c.enabled<<"\nstrength="<<c.strength<<"\n";
    if(c.profile) s<<"profile="<<static_cast<int>(*c.profile)<<"\n";
    for(std::size_t i=0;i<3;++i) s<<"class_"<<i<<"="<<c.class_scale[i]<<"\n";
    for(std::size_t i=0;i<group_count;++i) {
        if(c.values[i]) s<<specs[i].key<<".value="<<*c.values[i]<<"\n";
        if(c.switches[i]) s<<specs[i].key<<".enabled="<<*c.switches[i]<<"\n";
    }
    return s.str();
}
inline Config import_config(const std::string& text) {
    if(text.size()>32768) throw std::invalid_argument("Configuration too large");
    Config c;std::istringstream input(text);std::string line;std::map<std::string,int> items;
    while(std::getline(input,line)) {
        if(!line.empty()&&line.back()=='\r') line.pop_back();
        if(line.empty() || line[0]=='#') continue;
        auto at=line.find('=');if(at==std::string::npos || at==0) throw std::invalid_argument("Invalid setting line");
        std::string key=line.substr(0,at),value=line.substr(at+1);std::size_t used=0;int n;
        try {n=std::stoi(value,&used);} catch(...) {throw std::invalid_argument("Invalid setting value");}
        if(used!=value.size() || items.count(key)) throw std::invalid_argument("Duplicate or invalid setting");
        items.emplace(key,n);
    }
    if(!items.count("schema") || items.at("schema")!=1) throw std::invalid_argument("Unsupported configuration schema; preserved");
    auto boolean=[](int n){if(n!=0&&n!=1) throw std::invalid_argument("Invalid switch");return n==1;};
    for(const auto& [key,n]:items) {
        if(key=="schema") continue;
        if(key=="starting") {if(n<0||n>3) throw std::invalid_argument("Invalid starting point");c.starting=static_cast<StartingPoint>(n);}
        else if(key=="enabled") c.enabled=boolean(n);
        else if(key=="strength") c.strength=n;
        else if(key=="profile") {if(n<0||n>4) throw std::invalid_argument("Invalid profile");c.profile=static_cast<DriveProfile>(n);}
        else if(key=="class_0"||key=="class_1"||key=="class_2") c.class_scale[key.back()-'0']=n;
        else {
            bool found=false;
            for(std::size_t i=0;i<group_count;++i) {
                if(key==std::string(specs[i].key)+".value") {c.values[i]=n;found=true;}
                if(key==std::string(specs[i].key)+".enabled") {c.switches[i]=boolean(n);found=true;}
            }
            if(!found) throw std::invalid_argument("Unknown setting; preserved");
        }
    }
    if(!c.valid()) throw std::invalid_argument("Setting outside supported bounds");
    return c;
}

// Host integration contract, not a ViceHook export or a user setting.
enum class SessionMode { Unknown,OfflineStory,Online,Transition,CapabilityLost };
struct SessionAuthorization {
    SessionMode mode=SessionMode::Unknown;
    bool host_reported=false;
    std::uint64_t epoch=0;
    bool authorizes() const {return host_reported&&mode==SessionMode::OfflineStory&&epoch!=0;}
};
struct Context {
    EntityId player,vehicle;
    std::uint64_t model=0;
    bool known_story=false,safe=false,parked=false,road_car=false;
    int game_ms=0;
    std::uint64_t session_epoch=0;
    bool same(const Context& o) const {return player==o.player&&vehicle==o.vehicle&&model==o.model&&session_epoch==o.session_epoch;}
    bool usable() const {return known_story&&safe&&parked&&road_car&&player.valid()&&vehicle.valid()&&model!=0;}
    bool driving_compatible() const {return known_story&&safe&&road_car&&player.valid()&&vehicle.valid()&&model!=0;}
};
struct Property {
    Group group;int gear=-1;
    bool operator==(const Property& o) const {return group==o.group&&gear==o.gear;}
};
struct Host {
    virtual ~Host()=default;
    virtual Context context()=0;
    virtual std::optional<float> read(EntityId,Property)=0;
    virtual bool write(EntityId,Property,float)=0;
    virtual std::optional<std::pair<int,int>> forward_gears(EntityId)=0; // first and count, no reverse writes
    virtual std::string owner(EntityId)=0;
    virtual bool claim(EntityId)=0;
    virtual void release(EntityId)=0;
    virtual void notice(const std::string&)=0;
};
inline constexpr const char* owner_name="leonida_qol:handling";
inline bool near(float a,float b) {return std::isfinite(a)&&std::isfinite(b)&&std::abs(a-b)<=std::max(0.00001f,std::abs(b)*0.00001f);}
struct Entry {Property property;float baseline=0,applied=0;std::optional<float> alternative;};
struct Preview {Context context;std::vector<Entry> entries;std::string config;};
enum class Result { Ready,Previewed,Applied,Restored,Deferred,Conflict,Unavailable,Unknown };

class Handling {
    Host& host;
    std::optional<Context> identity;
    std::vector<Entry> lease;
    std::optional<Preview> pending;
    bool uncertain=false;
    bool restore_requested=false;
    Result state=Result::Ready;
    std::string last_message;
    Result finish(Result s,const std::string& why) {if(state!=s||last_message!=why)host.notice(why);state=s;last_message=why;return s;}
    Entry* owned(Property p) {for(auto& e:lease) if(e.property==p) return &e;return nullptr;}
    bool guard(const Context& c) {auto now=host.context();return now.usable()&&now.same(c)&&now.game_ms>=c.game_ms;}
    static bool bounded(Property p,float value) {
        auto& s=specs[static_cast<std::size_t>(p.group)];return std::isfinite(value)&&value>=s.low&&value<=s.high;
    }
public:
    explicit Handling(Host& h):host(h) {}
    Result status() const {return state;}
    bool active() const {return !lease.empty();}
    bool quarantined() const {return uncertain;}
    std::size_t owned_count() const {return lease.size();}
    void invalidate() {pending.reset();}
    void request_restore() {pending.reset();restore_requested=true;}
    Result preview(const Config& cfg) {
        pending.reset();
        if(!cfg.valid()||!cfg.enabled) return finish(Result::Unavailable,"Enable handling before previewing");
        if(restore_requested&&identity)return finish(Result::Deferred,"Restore pending handling before making a new preview");
        if(uncertain) return finish(Result::Unknown,"Handling outcome needs reconciliation; no replay");
        if(!cfg.any()) return finish(Result::Unavailable,"Every handling component is off");
        Context c=host.context();if(!c.usable()) return finish(Result::Unavailable,"Use a safely parked road car in known free-roam story context");
        if(identity && !identity->same(c)) return finish(Result::Deferred,"Return to the tuned car and restore before tuning another");
        auto owner=host.owner(c.vehicle);
        if((lease.empty()&&!owner.empty())||(!lease.empty()&&owner!=owner_name)) return finish(Result::Conflict,"Another owner controls this vehicle");
        auto mass=host.read(c.vehicle,{Group::Mass,-1});if(!mass||!bounded({Group::Mass,-1},*mass)) return finish(Result::Unavailable,"Verified vehicle mass baseline unavailable");
        auto mass_owned=owned({Group::Mass,-1});float baseline_mass=mass_owned?mass_owned->baseline:*mass;
        int band=baseline_mass<1200?0:(baseline_mass>2200?2:1);
        double strength=cfg.strength*cfg.class_scale[band]/10000.0;
        Preview p;p.context=c;p.config=export_config(cfg);
        for(std::size_t i=0;i<group_count;++i) {
            if(!cfg.on(i)) continue;
            int first=-1,count=0;
            if(i==static_cast<std::size_t>(Group::Gears)) {
                auto gears=host.forward_gears(c.vehicle);
                if(!gears || gears->first<0 || gears->first>=gears->second || gears->second>12) return finish(Result::Unavailable,"Verified non-CVT forward gearbox unavailable");
                first=gears->first;count=gears->second-first;
            } else count=1;
            for(int n=0;n<count;++n) {
                Property prop{static_cast<Group>(i),first<0?-1:first+n};
                auto current=host.read(c.vehicle,prop);auto previous=owned(prop);
                if(!current||!bounded(prop,*current)) return finish(Result::Unavailable,"A complete selected handling baseline is unavailable");
                if(previous&&!near(*current,previous->applied)) return finish(Result::Conflict,"Competing handling change preserved");
                float base=previous?previous->baseline:*current;
                double target=specs[i].bias?base+cfg.value(i)/10000.0*strength:base*(1+(cfg.value(i)/100.0-1)*strength);
                if(!bounded(prop,static_cast<float>(target))) return finish(Result::Unavailable,"Composed handling exceeds verified bounds; adjust tuning");
                p.entries.push_back({prop,base,static_cast<float>(target),std::nullopt});
            }
        }
        if(!guard(c)) return finish(Result::Unavailable,"Context changed during preview");
        pending=p;return finish(Result::Previewed,"Handling preview ready; Apply uses this exact baseline and configuration");
    }
    Result apply(const Config& cfg) {
        if(uncertain) return finish(Result::Unknown,"No replay after an uncertain handling outcome");
        if(!cfg.valid() || !pending || pending->config!=export_config(cfg) || !cfg.enabled) return finish(Result::Unavailable,"Preview the current tuning first");
        Preview p=*pending;pending.reset();
        if(!guard(p.context)) return finish(Result::Unavailable,"Context changed; preview again");
        auto current_owner=host.owner(p.context.vehicle);
        if((lease.empty()&&!current_owner.empty())||(!lease.empty()&&current_owner!=owner_name)) return finish(Result::Conflict,"Vehicle ownership changed");
        struct Change {Entry next;float before;};std::vector<Change> changes;
        for(auto e:p.entries) {
            auto previous=owned(e.property);auto current=host.read(p.context.vehicle,e.property);
            if(!current || !near(*current,previous?previous->applied:e.baseline)) return finish(Result::Conflict,"Baseline changed; no handling written");
            if(!near(*current,e.applied)) changes.push_back({e,*current});
        }
        if(changes.empty()) return finish(lease.empty()?Result::Ready:Result::Applied,"Selected tuning preserves the current values; nothing stacked");
        if(!guard(p.context)) return finish(Result::Unavailable,"Context changed before handling apply");
        if(lease.empty() && !host.claim(p.context.vehicle)) return finish(Result::Conflict,"Could not claim this vehicle's temporary handling");
        identity=p.context;
        for(auto& change:changes) {
            if(host.owner(p.context.vehicle)!=owner_name) {uncertain=true;return finish(Result::Unknown,"Owner changed during apply; no further writes");}
            // Record both possible owned revisions before a call with an uncertain reply.
            auto previous=owned(change.next.property);
            if(previous) {previous->alternative=previous->applied;previous->applied=change.next.applied;}
            else {change.next.alternative=change.before;lease.push_back(change.next);}
            bool ok=false;try {ok=host.write(p.context.vehicle,change.next.property,change.next.applied);} catch(...) {}
            auto readback=host.read(p.context.vehicle,change.next.property);
            if(readback&&near(*readback,change.next.applied)) {
                owned(change.next.property)->alternative.reset();
            }
            if(!ok || !readback || !near(*readback,change.next.applied)) {
                uncertain=true;return finish(Result::Unknown,"Handling write not confirmed; no automatic retry or overwrite");
            }
        }
        lease.erase(std::remove_if(lease.begin(),lease.end(),[](const Entry& e){return near(e.baseline,e.applied);}),lease.end());
        if(lease.empty()) {host.release(p.context.vehicle);identity.reset();return finish(Result::Restored,"Stock values restored without a global reset");}
        return finish(Result::Applied,"Handling applied to this car only; Restore returns owned fields to their captured values");
    }
    Result restore(const Config* only_disabled=nullptr) {
        pending.reset();
        if(!identity) {restore_requested=false;return finish(Result::Ready,"No handling changes to restore");}
        Context c=host.context();
        if(!c.usable()||!identity->same(c)) return finish(Result::Deferred,"Handling restore pending: stop safely in the same car");
        if(host.owner(c.vehicle)!=owner_name) {lease.clear();identity.reset();return finish(Result::Conflict,"New owner preserved; old lease released without writes");}
        bool conflict=false;
        for(auto it=lease.begin();it!=lease.end();) {
            if(only_disabled && only_disabled->enabled && only_disabled->on(static_cast<std::size_t>(it->property.group))) {++it;continue;}
            auto current=host.read(c.vehicle,it->property);
            if(!current) {++it;continue;}
            if(!near(*current,it->applied)&&!(it->alternative&&near(*current,*it->alternative))) {conflict=true;it=lease.erase(it);continue;}
            bool ok=false;try {ok=host.write(c.vehicle,it->property,it->baseline);} catch(...) {}
            auto after=host.read(c.vehicle,it->property);
            if(ok&&after&&near(*after,it->baseline)) it=lease.erase(it);
            else {uncertain=true;++it;}
        }
        if(lease.empty()) {host.release(c.vehicle);identity.reset();uncertain=false;restore_requested=false;return finish(conflict?Result::Conflict:Result::Restored,conflict?"External values preserved; other owned fields restored":"Owned handling restored");}
        if(only_disabled&&!disabled_pending(*only_disabled)&&!uncertain)return finish(Result::Applied,"Disabled components restored; other tuning remains active");
        return finish(Result::Deferred,"Some owned handling remains pending; no competing values overwritten");
    }
    bool disabled_pending(const Config& cfg) const {
        for(const auto& e:lease) if(!cfg.enabled||!cfg.on(static_cast<std::size_t>(e.property.group))) return true;
        return false;
    }
    void tick(const Config& cfg) {
        if(identity&&!restore_requested) {auto c=host.context();if(!c.driving_compatible()||!identity->same(c))restore_requested=true;}
        if(restore_requested)restore();
        else if(disabled_pending(cfg))restore(&cfg);
    }
    void unload() {
        if(identity) restore();
        // A reload cannot wait or change a different/unsafe car. SDK reset behavior is a separate limitation.
        if(identity) host.notice("Reload before owned handling was restored; no cleanup in an unauthorized or different session");
    }
};
} // namespace leonida
