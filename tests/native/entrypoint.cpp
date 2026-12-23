#define LEONIDA_SDK_FIXTURE
#include "../../game/native/main.cpp"
#include <iostream>
#include <functional>
#include <map>
namespace test {
int checks=0,frame=0,writes=0,unregisters=0;
std::uint32_t build=1794606036u;bool paused=false;
std::map<std::uint32_t,float> fields;
std::map<int,std::string> pages;
struct Row{std::string label,options;VhMenuItem item;};
std::map<int,std::vector<Row>> rows;
std::map<std::string,std::pair<void(*)(const char*,const char*,void*),void*>> events;
std::string owner;std::filesystem::path folder;
void(*script)()=nullptr;void(*cleanup)()=nullptr;
Entity ped{1,101},car{2,202};constexpr std::uint64_t model=0x1234567800abcdefULL;
std::map<std::uint32_t,float> baseline;
void check(bool b,const char* text){if(!b)throw std::runtime_error(text);++checks;}
void use(const std::string& page,const std::string& label,int value=0){for(auto& [id,title]:pages)if(title==page){for(std::size_t i=0;i<rows[id].size();++i){auto& row=rows[id][i];if(row.label==label){check(row.item.callback!=nullptr,"Actual menu callback exists");row.item.callback(id,static_cast<int>(i),value,row.item.ctx);return;}}}throw std::runtime_error("Menu item not found");}
void event(const std::string& name){auto [fn,ctx]=events.at(name);fn(name.c_str(),"{}",ctx);}
}
using test::check;
std::filesystem::path fixture_settings_path(){return test::folder/"LeonidaQoL.ini";}
std::filesystem::path fixture_hook_path(){return test::folder/"ViceHook.dll";}
std::uint32_t getHookVersion(){return 0x001f00u;}std::uint32_t getGameVersion(){return test::build;}bool gameStoryKnown(){return true;}
int getHookFeature(const char*){return 1;}BOOL nativeExists(std::uint64_t id){for(auto b:leonida::native_bindings)if(b.id==id)return TRUE;throw std::runtime_error("Unknown native ID");}
BOOL getFlowState(VhFlow* flow){*flow={TRUE,TRUE,FALSE,3};return TRUE;}int autosaveRunning(){return 0;}
BOOL vehicleHandlingGet(Vehicle e,std::uint32_t key,float* out){check(e==test::car,"Reads exact vehicle");auto p=test::fields.find(key);if(p==test::fields.end())return FALSE;*out=p->second;return TRUE;}
BOOL vehicleHandlingSet(Vehicle e,std::uint32_t key,float value){check(e==test::car,"Writes exact vehicle");check(test::fields.count(key)!=0,"Only verified scalar/forward-gear fields written");test::fields[key]=value;++test::writes;return TRUE;}
BOOL gameFieldGet(Entity e,const char* key,double* out){check(e==test::car,"Reads exact gearbox");std::string k=key;if(k=="vehicle.gearbox.gear_count")*out=7;else if(k=="vehicle.gearbox.first_forward_gear")*out=1;else if(k=="vehicle.gearbox.reverse_gear")*out=0;else if(k=="vehicle.gearbox.cvt")*out=0;else throw std::runtime_error("Unreviewed game field");return TRUE;}
int entityOwnerGet(Entity e,char* out,int cap){check(e==test::car,"Ownership exact car");check(cap>static_cast<int>(test::owner.size()),"Owner buffer");std::memcpy(out,test::owner.c_str(),test::owner.size()+1);return static_cast<int>(test::owner.size());}
BOOL entityOwnerSet(Entity e,const char* owner){check(e==test::car,"Tag exact car");test::owner=owner;return TRUE;}
void logLine(const char*){}int hudNotice(int,const char*,float){return 1;}std::uint64_t GetTickCount64(){return static_cast<std::uint64_t>(test::frame)*20;}
void scriptRegister(HMODULE,void(*fn)()){test::script=fn;}void scriptUnregister(HMODULE){++test::unregisters;}void unloadHandlerRegister(HMODULE,void(*fn)()){test::cleanup=fn;}
int menuPageAdd(HMODULE,const char* title){int id=static_cast<int>(test::pages.size())+1;test::pages[id]=title;return id;}
int menuItemAdd(int page,const VhMenuItem* item){check(item->size==sizeof(VhMenuItem),"SDK menu ABI size");test::Row row{item->label,item->options?item->options:"",*item};row.item.label=nullptr;row.item.options=nullptr;test::rows[page].push_back(row);return static_cast<int>(test::rows[page].size())-1;}
BOOL menuItemSet(int page,int item,int value){test::rows.at(page).at(item).item.value=value;return TRUE;}
int eventSubscribe(HMODULE,const char* name,void(*fn)(const char*,const char*,void*),void* ctx){test::events[name]={fn,ctx};return static_cast<int>(test::events.size());}
namespace PLAYER{Entity PLAYER_PED_ID(){return test::ped;}int GET_PLAYER_WANTED_LEVEL(Entity e){check(e==test::ped,"Wanted native takes ped");return 0;}}
namespace PED{Entity GET_VEHICLE_PED_IS_USING(Entity e,BOOL b){check(e==test::ped&&b==FALSE,"Vehicle native signature");return test::car;}BOOL IS_PED_IN_COMBAT(Entity e,Entity other){check(e==test::ped&&!other.valid(),"Combat native signature");return FALSE;}}
namespace ENTITY{BOOL DOES_ENTITY_EXIST(Entity e){return e.valid();}BOOL IS_ENTITY_DEAD(Entity){return FALSE;}BOOL IS_ENTITY_A_MISSION_ENTITY(Entity){return FALSE;}float GET_ENTITY_SPEED(Entity){return 0;}}
namespace VEHICLE{Entity GET_DRIVER_OF_VEHICLE(Entity){return test::ped;}BOOL IS_VEHICLE_STOPPED(Entity){return TRUE;}BOOL IS_THIS_MODEL_A_CAR(std::uint64_t model){check(model==test::model,"Full 64-bit model identity preserved");return TRUE;}}
namespace MISC{int GET_GAME_TIMER(){return test::paused?0:test::frame*20;}}
std::uint64_t fixture_model(std::uint64_t id,Entity e){check(id==0x6DEF2C9A2589560CULL&&e==test::car,"Documented model native and entity");return test::model;}
void scriptWait(DWORD ms){check(ms==0,"Yields each frame");++test::frame;using test::use;
 switch(test::frame){
 case 1:check(test::writes==0,"Load defaults write nothing");test::build=0;use("Leonida QoL","Vehicle handling",1);use("Leonida QoL","Preview handling");break;
 case 3:check(test::writes==0,"Unknown world never writes");test::build=1794606036u;use("Leonida QoL","Starting point",2);use("Leonida QoL","Preview handling");break;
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
 case 49:check(test::fields==test::baseline&&test::owner.empty(),"Invalid import never mutates gameplay");throw FixtureStop{};
 default:break;
 }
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
 check(DllMain(reinterpret_cast<void*>(1),DLL_PROCESS_ATTACH,nullptr)==TRUE,"DLL attach registers");check(test::script&&test::cleanup,"Actual script and unload callbacks registered");
 try{test::script();throw std::runtime_error("Entry point ended unexpectedly");}catch(const FixtureStop&){}
 test::cleanup();DllMain(reinterpret_cast<void*>(1),DLL_PROCESS_DETACH,nullptr);
 check(test::unregisters==1,"DLL detach unregisters");check(test::fields==test::baseline,"Unrelated/stock state preserved");
 std::ifstream input(fixture_settings_path());std::string saved((std::istreambuf_iterator<char>(input)),{});
 auto config=leonida::import_config(saved);check(!config.enabled&&config.value(0)==111&&!config.on(2),"All explicit user choices persisted");
 std::cout<<"Native SDK entry point: "<<test::checks<<" checks passed; actual DllMain/script/menu callbacks, fixture only\n";
}
