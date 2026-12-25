#define LEONIDA_SDK_FIXTURE
#include "../../game/native/main.cpp"
#include <iostream>
#include <functional>
#include <map>
namespace test {
int checks=0,frame=0,writes=0,unregisters=0,effects=0,effects_at_revocation=-1,script_denial_effects=0;
std::uint32_t build=1794606036u;bool paused=false;
bool features_available=true,natives_available=true,revoke_after_write=false;
leonida::SessionAuthorization authority{leonida::SessionMode::OfflineStory,true,1};
std::map<std::uint32_t,float> fields;
std::map<int,std::string> pages;
struct Row{std::string label,options;VhMenuItem item;};
std::map<int,std::vector<Row>> rows;
std::map<std::string,std::pair<void(*)(const char*,const char*,void*),void*>> events;
std::string owner;std::filesystem::path folder;
void(*script)()=nullptr;void(*cleanup)()=nullptr;
Entity ped{1,101},car{2,202};constexpr std::uint64_t model=0x1234567800abcdefULL;
std::map<std::uint32_t,float> baseline;
void check(bool b,const char* text){if(!b){std::cerr<<"Fixture assertion: "<<text<<"\n";throw std::runtime_error(text);}++checks;}
void effect(){check(authority.authorizes()&&features_available&&build==1794606036u,"No gameplay call without current trusted offline authority/capability/build");++effects;}
void use(const std::string& page,const std::string& label,int value=0){for(auto& [id,title]:pages)if(title==page){for(std::size_t i=0;i<rows[id].size();++i){auto& row=rows[id][i];if(row.label==label){check(row.item.callback!=nullptr,"Actual menu callback exists");row.item.callback(id,static_cast<int>(i),value,row.item.ctx);return;}}}throw std::runtime_error("Menu item not found");}
void event(const std::string& name){auto [fn,ctx]=events.at(name);fn(name.c_str(),"{}",ctx);}
}
using test::check;
std::filesystem::path fixture_settings_path(){return test::folder/"LeonidaQoL.ini";}
std::filesystem::path fixture_hook_path(){return test::folder/"ViceHook.dll";}
leonida::SessionAuthorization fixture_session_authorization(){return test::authority;}
std::uint32_t getHookVersion(){return 0x001f00u;}std::uint32_t getGameVersion(){return test::build;}bool gameStoryKnown(){return true;}
int getHookFeature(const char*){return test::features_available?1:0;}BOOL nativeExists(std::uint64_t id){if(!test::natives_available)return FALSE;for(auto b:leonida::native_bindings)if(b.id==id)return TRUE;throw std::runtime_error("Unknown native ID");}
BOOL getFlowState(VhFlow* flow){test::effect();*flow={TRUE,TRUE,FALSE,3};return TRUE;}int autosaveRunning(){test::effect();return 0;}
BOOL vehicleHandlingGet(Vehicle e,std::uint32_t key,float* out){test::effect();check(e==test::car,"Reads exact vehicle");auto p=test::fields.find(key);if(p==test::fields.end())return FALSE;*out=p->second;return TRUE;}
BOOL vehicleHandlingSet(Vehicle e,std::uint32_t key,float value){test::effect();check(e==test::car,"Writes exact vehicle");check(test::fields.count(key)!=0,"Only verified scalar/forward-gear fields written");test::fields[key]=value;++test::writes;if(test::revoke_after_write){test::authority.mode=leonida::SessionMode::Transition;test::effects_at_revocation=test::effects;test::revoke_after_write=false;}return TRUE;}
BOOL gameFieldGet(Entity e,const char* key,double* out){test::effect();check(e==test::car,"Reads exact gearbox");std::string k=key;if(k=="vehicle.gearbox.gear_count")*out=7;else if(k=="vehicle.gearbox.first_forward_gear")*out=1;else if(k=="vehicle.gearbox.reverse_gear")*out=0;else if(k=="vehicle.gearbox.cvt")*out=0;else throw std::runtime_error("Unreviewed game field");return TRUE;}
int entityOwnerGet(Entity e,char* out,int cap){test::effect();check(e==test::car,"Ownership exact car");check(cap>static_cast<int>(test::owner.size()),"Owner buffer");std::memcpy(out,test::owner.c_str(),test::owner.size()+1);return static_cast<int>(test::owner.size());}
BOOL entityOwnerSet(Entity e,const char* owner){test::effect();check(e==test::car,"Tag exact car");test::owner=owner;return TRUE;}
void logLine(const char*){}int hudNotice(int,const char*,float){test::effect();return 1;}std::uint64_t GetTickCount64(){return static_cast<std::uint64_t>(test::frame)*20;}
void scriptRegister(HMODULE,void(*fn)()){test::script=fn;}void scriptUnregister(HMODULE){++test::unregisters;}void unloadHandlerRegister(HMODULE,void(*fn)()){test::cleanup=fn;}
int menuPageAdd(HMODULE,const char* title){int id=static_cast<int>(test::pages.size())+1;test::pages[id]=title;return id;}
int menuItemAdd(int page,const VhMenuItem* item){check(item->size==sizeof(VhMenuItem),"SDK menu ABI size");test::Row row{item->label,item->options?item->options:"",*item};row.item.label=nullptr;row.item.options=nullptr;test::rows[page].push_back(row);return static_cast<int>(test::rows[page].size())-1;}
BOOL menuItemSet(int page,int item,int value){test::rows.at(page).at(item).item.value=value;return TRUE;}
int eventSubscribe(HMODULE,const char* name,void(*fn)(const char*,const char*,void*),void* ctx){test::events[name]={fn,ctx};return static_cast<int>(test::events.size());}
namespace PLAYER{Entity PLAYER_PED_ID(){test::effect();return test::ped;}int GET_PLAYER_WANTED_LEVEL(Entity e){test::effect();check(e==test::ped,"Wanted native takes ped");return 0;}}
namespace PED{Entity GET_VEHICLE_PED_IS_USING(Entity e,BOOL b){test::effect();check(e==test::ped&&b==FALSE,"Vehicle native signature");return test::car;}BOOL IS_PED_IN_COMBAT(Entity e,Entity other){test::effect();check(e==test::ped&&!other.valid(),"Combat native signature");return FALSE;}}
namespace ENTITY{BOOL DOES_ENTITY_EXIST(Entity e){test::effect();return e.valid();}BOOL IS_ENTITY_DEAD(Entity){test::effect();return FALSE;}BOOL IS_ENTITY_A_MISSION_ENTITY(Entity){test::effect();return FALSE;}float GET_ENTITY_SPEED(Entity){test::effect();return 0;}}
namespace VEHICLE{Entity GET_DRIVER_OF_VEHICLE(Entity){test::effect();return test::ped;}BOOL IS_VEHICLE_STOPPED(Entity){test::effect();return TRUE;}BOOL IS_THIS_MODEL_A_CAR(std::uint64_t model){test::effect();check(model==test::model,"Full 64-bit model identity preserved");return TRUE;}}
namespace MISC{int GET_GAME_TIMER(){test::effect();return test::paused?0:test::frame*20;}}
std::uint64_t fixture_model(std::uint64_t id,Entity e){test::effect();check(id==0x6DEF2C9A2589560CULL&&e==test::car,"Documented model native and entity");return test::model;}
void scriptWait(DWORD ms){check(ms==0,"Yields each frame");++test::frame;using test::use;
 switch(test::frame){
 case 1:check(test::writes==0,"Load defaults write nothing");test::build=0;use("Leonida QoL","Vehicle handling",1);use("Leonida QoL","Preview handling");break;
 case 3:check(test::writes==0,"Unknown world never writes");test::build=1794606036u;use("Leonida QoL","Starting point",2);break;
 case 4:use("Leonida QoL","Preview handling");break;
 case 5:use("Leonida QoL","Apply preview");break;
 case 7:check(test::writes>0&&!test::owner.empty(),"Actual registered entry point applies handling");check(leonida::near(test::fields[1],1565*.95f),"Arcade mass");use("Mass","Captured baseline (%)",111);use("Leonida QoL","Preview handling");break;
 case 9:use("Leonida QoL","Apply preview");break;
 case 11:check(leonida::near(test::fields[1],1565*1.11f),"Fine tuning never stacks");use("Brake force","Use this component",0);break;
 case 15:check(leonida::near(test::fields[3],.45f)&&leonida::near(test::fields[1],1565*1.11f),"Per-component restoration independent");
    {std::ofstream edited(fixture_settings_path(),std::ios::app);edited<<"# external edit\n";}
    test::event("mission_started");use("Leonida QoL","Vehicle handling",0);break;
 case 20:check(!test::owner.empty(),"Mission cleanup deferred");test::event("save_started");test::event("mission_ended");break;
 case 26:check(!test::owner.empty(),"Save block not cleared by mission end");test::event("save_done");break;
 case 40:check(test::fields==test::baseline&&test::owner.empty(),"Master off restores despite external settings conflict");
    {std::ifstream edited(fixture_settings_path());std::string text((std::istreambuf_iterator<char>(edited)),{});check(text.find("# external edit")!=std::string::npos,"External settings not overwritten");}
    use("Leonida QoL","Reload settings");break;
 case 41:use("Leonida QoL","Vehicle handling",0);break;
 case 42:use("Leonida QoL","Export settings");break;
 case 44:check(std::filesystem::exists(test::folder/"LeonidaQoL.export.ini"),"Export through real entry point");use("Leonida QoL","Export settings");break;
 case 46:{std::ofstream invalid(test::folder/"LeonidaQoL.import.ini");invalid<<"schema=99\n";}use("Leonida QoL","Import settings");break;
 case 49:check(test::fields==test::baseline&&test::owner.empty(),"Invalid import never mutates gameplay");use("Leonida QoL","Vehicle handling",1);use("Leonida QoL","Preview handling");break;
 case 51:use("Leonida QoL","Apply preview");break;
 case 53:check(test::fields!=test::baseline&&!test::owner.empty(),"Registered script owns tuning before session transition");test::script_denial_effects=test::effects;test::authority.mode=leonida::SessionMode::Online;break;
 case 55:check(test::effects==test::script_denial_effects,"Actual script makes no further gameplay calls online");use("Mass","Captured baseline (%)",112);test::authority.mode=leonida::SessionMode::Transition;break;
 case 57:check(test::effects==test::script_denial_effects,"Actual script makes no further gameplay calls during transition");test::authority.mode=leonida::SessionMode::Unknown;break;
 case 59:check(test::effects==test::script_denial_effects,"Actual script makes no further gameplay calls with unknown mode");test::authority.mode=leonida::SessionMode::OfflineStory;test::authority.host_reported=false;break;
 case 61:check(test::effects==test::script_denial_effects,"An offline claim without host authority never enables native calls");test::authority.host_reported=true;break;
 case 75:check(test::fields==test::baseline&&test::owner.empty(),"Actual script restores after same-session authority returns, without automatic reapply");use("Leonida QoL","Vehicle handling",0);break;
 case 77:throw FixtureStop{};
 default:break;
 }
}
void authorization_checks(){
 using namespace leonida;
 auto prime=[](SdkHost& host){host.sample_frame();++test::frame;host.sample_frame();};
 const std::array<SessionAuthorization,6> denied={{{SessionMode::Unknown,true,1},{SessionMode::Online,true,1},
    {SessionMode::Transition,true,1},{SessionMode::CapabilityLost,true,1},{SessionMode::OfflineStory,false,1},{SessionMode::OfflineStory,true,0}}};
 for(auto authority:denied){
    test::authority=authority;SdkHost host;int before=test::effects;host.sample_frame();
    check(!host.supported()&&!host.context().usable(),"Untrusted/online/unknown/transition session refuses context");
    check(!host.read({2,202},{Group::Mass,-1})&&!host.write({2,202},{Group::Mass,-1},1500),"Denied session has no handling IO");
    check(!host.forward_gears({2,202})&&!host.claim({2,202})&&!host.owner({2,202}).empty(),"Denied session has no entity/gear IO");
    host.release({2,202});host.notice("Fixture rejection");
    check(test::effects==before,"No gameplay natives, exports, HUD or cleanup effects after denial");
 }
 test::authority={SessionMode::OfflineStory,true,1};
 {SdkHost host;prime(host);test::features_available=false;int before=test::effects;
  check(host.sample_frame(),"Lost capability invalidates previews");host.context();host.read({2,202},{Group::Mass,-1});host.write({2,202},{Group::Mass,-1},1500);host.release({2,202});
  check(test::effects==before,"Lost capability blocks all further gameplay calls");test::features_available=true;}
 {SdkHost host;prime(host);test::natives_available=false;int before=test::effects;host.sample_frame();host.context();host.write({2,202},{Group::Mass,-1},1500);
  check(test::effects==before,"Lost native capability blocks timer/context and handling IO");test::natives_available=true;}
 Config config;config.enabled=true;config.profile=DriveProfile::Arcade;
 {SdkHost host;prime(host);Handling h(host);check(h.preview(config)==Result::Previewed&&h.apply(config)==Result::Applied,"Authorized fixture applies original handling implementation");
  test::authority.mode=SessionMode::Transition;int before=test::effects;
  if(host.sample_frame()){h.request_restore();}
  h.tick(config);h.restore();h.apply(config);
  check(h.active()&&test::effects==before,"Transition retains owned undo and defers all host effects");
  test::authority.mode=SessionMode::OfflineStory;prime(host);h.tick(config);
  check(!h.active()&&test::fields==test::baseline&&test::owner.empty(),"Same authorized session restores owned values after return");}
 {SdkHost host;prime(host);Handling h(host);h.preview(config);test::revoke_after_write=true;
  check(h.apply(config)==Result::Unknown&&h.quarantined(),"Mid-call authority loss quarantines uncertain result");
  check(test::effects==test::effects_at_revocation,"No readback, replay, next write or HUD after authority revocation");
  test::authority.mode=SessionMode::OfflineStory;prime(host);
  check(h.restore()==Result::Restored&&test::fields==test::baseline&&test::owner.empty(),"Explicit same-session reconciliation restores partial owned contribution");}
 {SdkHost host;prime(host);Handling h(host);h.preview(config);h.apply(config);auto changed=test::fields;int writes=test::writes;
  test::authority.epoch=2;host.sample_frame();h.request_restore();h.tick(config);h.unload();
  check(test::writes==writes&&test::fields==changed&&!test::owner.empty(),"New session never restores or releases the old entity lease");}
 test::authority={SessionMode::OfflineStory,true,1};test::fields=test::baseline;test::owner.clear();test::writes=0;test::frame=0;
}
int main(int argc,char** argv){
 check(argc==2,"Temporary directory supplied");test::folder=argv[1];
 check(config_path()==fixture_settings_path(),"Settings use stable hook folder, including Unicode paths");
 for(const auto& invalid:std::array<std::filesystem::path,3>{std::filesystem::path{},"ViceHook.dll",std::filesystem::path{"/"}}){
    bool refused=false;try{settings_beside_hook(invalid);}catch(const std::runtime_error&){refused=true;}
    check(refused,"Unknown or relative hook location refuses settings initialization");
 }
 std::array<float,10> values={1565,.735f,.45f,.5f,.5f,.58f,.7f,.9f,6.28f,150};
 for(std::size_t i=0;i<values.size();++i)test::fields[static_cast<std::uint32_t>(i)+1]=values[i];
 for(int i=1;i<7;++i)test::fields[VH_HANDLING_GEAR_RATIO(i)]=4.0f/i;
 test::baseline=test::fields;
 authorization_checks();
 check(DllMain(reinterpret_cast<void*>(1),DLL_PROCESS_ATTACH,nullptr)==TRUE,"DLL attach registers");check(test::script&&test::cleanup,"Actual script and unload callbacks registered");
 try{test::script();throw std::runtime_error("Entry point ended unexpectedly");}catch(const FixtureStop&){}
 test::cleanup();DllMain(reinterpret_cast<void*>(1),DLL_PROCESS_DETACH,nullptr);
 check(test::unregisters==1,"DLL detach unregisters");check(test::fields==test::baseline,"Unrelated/stock state preserved");
 std::ifstream input(fixture_settings_path());std::string saved((std::istreambuf_iterator<char>(input)),{});
 auto config=leonida::import_config(saved);check(!config.enabled&&config.value(0)==112&&!config.on(2),"All explicit user choices persisted, including settings edited while gameplay was denied");
 std::cout<<"Native SDK entry point: "<<test::checks<<" checks passed; actual DllMain/script/menu callbacks, fixture only\n";
}
