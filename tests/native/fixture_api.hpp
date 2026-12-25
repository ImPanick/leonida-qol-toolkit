// Original SDK stand-in for host tests only. Production includes the pinned public SDK.
#pragma once
#include <cstdint>
#include <filesystem>
#include <string>
using BOOL=int;using DWORD=std::uint32_t;using HMODULE=void*;using LPVOID=void*;
#define APIENTRY
#define TRUE 1
#define FALSE 0
#define DLL_PROCESS_ATTACH 1
#define DLL_PROCESS_DETACH 0
struct Entity {std::uint64_t a=0,b=0;bool valid()const{return a||b;}bool operator==(const Entity& o)const{return a==o.a&&b==o.b;}};
using Ped=Entity;using Vehicle=Entity;
struct VhFlow{BOOL running,ticking,busy;int activeNodes;};
using VhMenuCallback=void(*)(int,int,int,void*);
struct VhMenuItem{std::uint32_t size;int kind;const char* label;const char* options;int value,min,max,step,link;VhMenuCallback callback;void* ctx;};
constexpr int VH_ITEM_ACTION=0,VH_ITEM_TOGGLE=1,VH_ITEM_CHOICE=2,VH_ITEM_SLIDER=3,VH_ITEM_LINK=4,VH_ITEM_INFO=5;
// Fixture-local field codes, deliberately distinct from real SDK hashes.
constexpr std::uint32_t VH_HANDLING_MASS=1,VH_HANDLING_STEERING_LOCK=2,VH_HANDLING_BRAKE_FORCE=3,
 VH_HANDLING_HANDBRAKE_FORCE=4,VH_HANDLING_TRACTION_BIAS=5,VH_HANDLING_BRAKE_BIAS=6,
 VH_HANDLING_LOW_SPEED_TRACTION_LOSS=7,VH_HANDLING_UPSHIFT=8,VH_HANDLING_TURN_CAP=9,VH_HANDLING_SPEED_CAP=10;
constexpr std::uint32_t VH_HANDLING_GEAR_RATIO(int n){return 100+static_cast<std::uint32_t>(n);}
constexpr int VH_NOTICE_TIP=4;
struct FixtureStop {};
leonida::SessionAuthorization fixture_session_authorization();
std::filesystem::path fixture_hook_path();
std::uint32_t getHookVersion();std::uint32_t getGameVersion();bool gameStoryKnown();int getHookFeature(const char*);BOOL nativeExists(std::uint64_t);
BOOL getFlowState(VhFlow*);int autosaveRunning();BOOL vehicleHandlingGet(Vehicle,std::uint32_t,float*);BOOL vehicleHandlingSet(Vehicle,std::uint32_t,float);
BOOL gameFieldGet(Entity,const char*,double*);int entityOwnerGet(Entity,char*,int);BOOL entityOwnerSet(Entity,const char*);
void logLine(const char*);int hudNotice(int,const char*,float);std::uint64_t GetTickCount64();
void scriptRegister(HMODULE,void(*)());void scriptUnregister(HMODULE);void unloadHandlerRegister(HMODULE,void(*)());void scriptWait(DWORD);
int menuPageAdd(HMODULE,const char*);int menuItemAdd(int,const VhMenuItem*);BOOL menuItemSet(int,int,int);
int eventSubscribe(HMODULE,const char*,void(*)(const char*,const char*,void*),void*);
namespace PLAYER{Entity PLAYER_PED_ID();int GET_PLAYER_WANTED_LEVEL(Entity);}
namespace PED{Entity GET_VEHICLE_PED_IS_USING(Entity,BOOL);BOOL IS_PED_IN_COMBAT(Entity,Entity);}
namespace ENTITY{BOOL DOES_ENTITY_EXIST(Entity);BOOL IS_ENTITY_DEAD(Entity);BOOL IS_ENTITY_A_MISSION_ENTITY(Entity);float GET_ENTITY_SPEED(Entity);}
namespace VEHICLE{Entity GET_DRIVER_OF_VEHICLE(Entity);BOOL IS_VEHICLE_STOPPED(Entity);BOOL IS_THIS_MODEL_A_CAR(std::uint64_t);}
namespace MISC{int GET_GAME_TIMER();}
std::uint64_t fixture_model(std::uint64_t,Entity);
namespace vh{template<class T>T invoke(std::uint64_t id,Entity e){return static_cast<T>(fixture_model(id,e));}}
