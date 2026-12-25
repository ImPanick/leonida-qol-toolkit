// Original adapter to the public ViceHook 0.31 SDK, not a game memory scanner.
#pragma once
#include "toolkit.hpp"
#ifdef LEONIDA_SDK_FIXTURE
#include "fixture_api.hpp"
#else
#include "natives.h"
#endif
#include <cstring>

namespace leonida {
inline Entity sdk_entity(EntityId e) {return Entity{e.a,e.b};}
inline EntityId identity(Entity e) {return {e.a,e.b};}
struct NativeBinding {const char* name;std::uint64_t id;};
// Selected from the NativeDB-derived SDK (CC BY 4.0); see root NOTICE.md.
// The build verifies each pair against the pinned SDK header.
inline constexpr std::array<NativeBinding,13> native_bindings={{
 {"PLAYER::PLAYER_PED_ID",0x6471F11FF69D8A77ULL},
 {"PED::GET_VEHICLE_PED_IS_USING",0xE5D157829F6B52FEULL},
 {"VEHICLE::GET_DRIVER_OF_VEHICLE",0x9C8175D8D69C4A3EULL},
 {"VEHICLE::IS_VEHICLE_STOPPED",0x8CECADBE873CCEE5ULL},
 {"ENTITY::GET_ENTITY_SPEED",0x5ACC207E04945AEFULL},
 {"ENTITY::IS_ENTITY_DEAD",0x18AFB44582A4E077ULL},
 {"PED::IS_PED_IN_COMBAT",0x9959D871B7A60E03ULL},
 {"PLAYER::GET_PLAYER_WANTED_LEVEL",0xF6740262543ACD06ULL},
 {"ENTITY::IS_ENTITY_A_MISSION_ENTITY",0xB24B442EEC7E6F09ULL},
 {"ENTITY::DOES_ENTITY_EXIST",0xD1F0E9882BD42914ULL},
 {"MISC::GET_GAME_TIMER",0x582C0998B0981713ULL},
 {"VEHICLE::IS_THIS_MODEL_A_CAR",0x53852E42645E00E9ULL},
 {"ENTITY::GET_ENTITY_MODEL",0x6DEF2C9A2589560CULL},
}};
inline std::uint32_t sdk_field(Property p) {
    switch(p.group) {
    case Group::Mass:return VH_HANDLING_MASS;
    case Group::Steering:return VH_HANDLING_STEERING_LOCK;
    case Group::Brakes:return VH_HANDLING_BRAKE_FORCE;
    case Group::Handbrake:return VH_HANDLING_HANDBRAKE_FORCE;
    case Group::TractionBias:return VH_HANDLING_TRACTION_BIAS;
    case Group::BrakeBias:return VH_HANDLING_BRAKE_BIAS;
    case Group::LowSpeedLoss:return VH_HANDLING_LOW_SPEED_TRACTION_LOSS;
    case Group::Upshift:return VH_HANDLING_UPSHIFT;
    case Group::TurnCap:return VH_HANDLING_TURN_CAP;
    case Group::SpeedCap:return VH_HANDLING_SPEED_CAP;
    case Group::Gears:return VH_HANDLING_GEAR_RATIO(p.gear);
    default:return 0;
    }
}

class SdkHost final : public Host {
    int prior_timer=-1;
    bool advancing=false,ready_last_frame=false;
    std::uint64_t session_epoch=0;
    struct AuthorizationUnavailable {};
    static SessionAuthorization authorization() {
#ifdef LEONIDA_SDK_FIXTURE
        return fixture_session_authorization(); // Original harness provider, not an SDK API.
#else
        // Neither documented target SDK provides host-reported offline-session authority.
        // Keep native operations gated until a legitimate binding can supply it.
        return {};
#endif
    }
    bool authorized() const {
        auto current=authorization();
        return current.authorizes()&&session_epoch!=0&&current.epoch==session_epoch;
    }
    bool gameplay_allowed() const {
        if(!authorized()||getHookVersion()<0x001f00u||getGameVersion()!=1794606036u||!gameStoryKnown())return false;
        for(const char* key:{"vehicleHandlingGet","vehicleHandlingSet","entityOwnerGet","entityOwnerSet","getFlowState"})if(getHookFeature(key)!=1)return false;
        for(auto binding:native_bindings)if(nativeExists(binding.id)!=TRUE)return false;
        return authorized();
    }
    template<class F> auto guarded(F call) -> decltype(call()) {
        if(!gameplay_allowed())throw AuthorizationUnavailable{};
        return call();
    }
public:
    unsigned event_blocks=0;
    bool supported() {
        return gameplay_allowed();
    }
    bool sample_frame() {
        auto current=authorization();auto next=current.authorizes()?current.epoch:0;
        bool changed=next!=session_epoch;
        if(changed){prior_timer=-1;advancing=false;}
        session_epoch=next;
        bool ready=supported();bool invalidated=changed||(ready_last_frame&&!ready);
        ready_last_frame=ready;
        if(!ready){prior_timer=-1;advancing=false;return invalidated;}
        int now=0;
        try {now=guarded([]{return MISC::GET_GAME_TIMER();});}
        catch(const AuthorizationUnavailable&){prior_timer=-1;advancing=false;return true;}
        advancing=prior_timer>=0&&now>prior_timer&&now-prior_timer<=1000;
        prior_timer=now;
        return invalidated;
    }
    Context context() override {
        Context c;if(!supported())return c;
        try {
        VhFlow flow{};
        if(guarded([&]{return getFlowState(&flow);})!=TRUE || flow.running!=TRUE || flow.ticking!=TRUE || flow.busy!=FALSE) return c;
        c.known_story=true;c.game_ms=prior_timer;c.session_epoch=session_epoch;
        if(event_blocks || guarded([]{return autosaveRunning();})!=0 || !advancing) return c;
        auto ped=guarded([]{return PLAYER::PLAYER_PED_ID();});if(!ped.valid() || guarded([&]{return ENTITY::DOES_ENTITY_EXIST(ped);})!=TRUE) return c;
        c.player=identity(ped);
        if(guarded([&]{return ENTITY::IS_ENTITY_DEAD(ped);})!=FALSE || guarded([&]{return PED::IS_PED_IN_COMBAT(ped,Entity{});})!=FALSE || guarded([&]{return PLAYER::GET_PLAYER_WANTED_LEVEL(ped);})!=0) return c;
        c.safe=true;
        auto car=guarded([&]{return PED::GET_VEHICLE_PED_IS_USING(ped,FALSE);});
        if(!car.valid() || guarded([&]{return ENTITY::DOES_ENTITY_EXIST(car);})!=TRUE) return c;
        c.vehicle=identity(car);
        // Lua API documents that models are 64-bit; the generated Hash-returning wrapper truncates them.
        c.model=guarded([&]{return vh::invoke<std::uint64_t>(native_bindings[12].id,car);});
        c.road_car=c.model!=0 && guarded([&]{return VEHICLE::IS_THIS_MODEL_A_CAR(c.model);})==TRUE;
        auto speed=guarded([&]{return ENTITY::GET_ENTITY_SPEED(car);});
        c.parked=guarded([&]{return VEHICLE::GET_DRIVER_OF_VEHICLE(car);})==ped && guarded([&]{return VEHICLE::IS_VEHICLE_STOPPED(car);})==TRUE &&
            std::isfinite(speed)&&speed>=0&&speed<=0.01f&&guarded([&]{return ENTITY::IS_ENTITY_A_MISSION_ENTITY(car);})==FALSE;
        if(!gameplay_allowed())return {};
        return c;
        } catch(const AuthorizationUnavailable&) {return {};}
    }
    std::optional<float> read(EntityId car,Property p) override {
        if(!gameplay_allowed())return {};
        auto field=sdk_field(p);float value=0;
        if(!field || vehicleHandlingGet(sdk_entity(car),field,&value)!=TRUE || !std::isfinite(value)) return {};
        return value;
    }
    bool write(EntityId car,Property p,float value) override {
        if(!gameplay_allowed())return false;
        auto field=sdk_field(p);return field && std::isfinite(value) && vehicleHandlingSet(sdk_entity(car),field,value)==TRUE;
    }
    std::optional<std::pair<int,int>> forward_gears(EntityId car) override {
        if(!gameplay_allowed()||getHookFeature("gameFieldGet")!=1)return {};
        double count=0,first=0,reverse=0,cvt=0;
        auto e=sdk_entity(car);
        const std::pair<const char*,double*> fields[]={{"vehicle.gearbox.gear_count",&count},{"vehicle.gearbox.first_forward_gear",&first},{"vehicle.gearbox.reverse_gear",&reverse},{"vehicle.gearbox.cvt",&cvt}};
        for(auto [key,out]:fields) {
            if(getHookFeature("gameFieldGet")!=1||!gameplay_allowed()||!gameFieldGet(e,key,out))return {};
        }
        if(!std::isfinite(count)||!std::isfinite(first)||!std::isfinite(reverse)||cvt!=0 || count!=std::floor(count)||first!=std::floor(first)||
           reverse!=std::floor(reverse)||count<2||count>12||first<0||first>=count||reverse>=first||reverse< -1) return {};
        return std::pair<int,int>{static_cast<int>(first),static_cast<int>(count)};
    }
    std::string owner(EntityId car) override {
        if(!gameplay_allowed())return "unavailable_authorization";
        char text[66]{};int count=entityOwnerGet(sdk_entity(car),text,sizeof(text));
        if(count<0||count>64) return "unreadable_owner";
        return std::string(text,static_cast<std::size_t>(count));
    }
    bool claim(EntityId car) override {
        return owner(car).empty() && gameplay_allowed() && entityOwnerSet(sdk_entity(car),owner_name)==TRUE && owner(car)==owner_name;
    }
    void release(EntityId car) override {if(owner(car)==owner_name&&gameplay_allowed())entityOwnerSet(sdk_entity(car),"");}
    void notice(const std::string& why) override {
        logLine(("Leonida QoL: "+why).c_str());
        if(getHookFeature("hudNotice")==1&&gameplay_allowed()) hudNotice(VH_NOTICE_TIP,why.c_str(),4.0f);
    }
};
} // namespace leonida
