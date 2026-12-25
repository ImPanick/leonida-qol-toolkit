// Independently authored ViceHook plugin entry point. No game files or offsets.
#include "sdk_bridge.hpp"
#include <filesystem>
#include <fstream>
#include <memory>
#include <iterator>
#ifdef LEONIDA_SDK_FIXTURE
#include <fcntl.h>
#include <unistd.h>
#endif

namespace fs=std::filesystem;
using namespace leonida;
namespace {
HMODULE module_handle{};
enum class Command { Preview,Apply,Restore,Reload,Import,Export };
enum class Edit { Starting,Profile,Master,Strength,ClassScale,Component,Value,ResetGroup,ResetAll };
struct Control {Edit edit;std::size_t group;int page,item;};
class App {
    fs::path settings_path;
    std::optional<std::string> expected;
    bool config_error=false;
    int status_page=0,status_item=-1,divergence_item=-1,authorization_item=-1;
    std::vector<std::unique_ptr<Control>> controls;
    std::vector<Command> queue;
    std::uint64_t last_poll=0;
    std::optional<std::string> read_file(const fs::path& path) {
        if(fs::is_symlink(path))throw std::runtime_error("Settings symlink refused");
        if(!fs::exists(path))return {};
        if(!fs::is_regular_file(path)||fs::file_size(path)>32768)throw std::runtime_error("Settings file invalid");
        std::ifstream stream(path,std::ios::binary);if(!stream)throw std::runtime_error("Settings read failed");
        std::string data((std::istreambuf_iterator<char>(stream)),{});
        if(stream.bad())throw std::runtime_error("Settings read failed");
        return data;
    }
    bool save(const Config& next) {
        try {
            if(config_error||read_file(settings_path)!=expected)throw std::runtime_error("Settings changed outside the menu; reload first");
            write_file(settings_path,export_config(next),true);expected=export_config(next);return true;
        } catch(const std::exception&) {host.notice("Settings not saved; existing file preserved. Reload settings to reconcile.");return false;}
    }
    void write_file(const fs::path& path,const std::string& data,bool replace) {
        if(fs::is_symlink(path)||(!replace&&fs::exists(path)))throw std::runtime_error("Existing output preserved");
        fs::path temporary=path;temporary+=".tmp";
        if(fs::exists(temporary)||fs::is_symlink(temporary))throw std::runtime_error("Existing temporary file preserved");
#ifdef LEONIDA_SDK_FIXTURE
        int file=::open(temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        if(file<0)throw std::runtime_error("Exclusive settings creation failed");
        auto written=::write(file,data.data(),data.size());bool flushed=written==static_cast<ssize_t>(data.size())&&::fsync(file)==0;::close(file);
        if(!flushed){fs::remove(temporary);throw std::runtime_error("Settings write failed");}
        std::error_code ec;
        if(replace)fs::rename(temporary,path,ec);
        else {fs::create_hard_link(temporary,path,ec);if(!ec)fs::remove(temporary);}
        if(ec){fs::remove(temporary);throw std::runtime_error("Atomic settings replace failed");}
#else
        HANDLE file=CreateFileW(temporary.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(file==INVALID_HANDLE_VALUE)throw std::runtime_error("Exclusive settings creation failed");
        DWORD written=0;bool flushed=WriteFile(file,data.data(),static_cast<DWORD>(data.size()),&written,nullptr)&&written==data.size()&&FlushFileBuffers(file);CloseHandle(file);
        if(!flushed){fs::remove(temporary);throw std::runtime_error("Settings write failed");}
        DWORD flags=MOVEFILE_WRITE_THROUGH|(replace?MOVEFILE_REPLACE_EXISTING:0);
        if(!MoveFileExW(temporary.c_str(),path.c_str(),flags)) {fs::remove(temporary);throw std::runtime_error("Atomic settings replace failed");}
#endif
    }
    static void edited(int,int,int value,void* context) {
        auto control=static_cast<Control*>(context);if(instance)instance->edit(*control,value);
    }
    static void action(int,int,int,void* context) {
        if(instance&&instance->queue.size()<8)instance->queue.push_back(static_cast<Command>(reinterpret_cast<std::uintptr_t>(context)));
    }
    int item(int page,int kind,const char* label,int value=0,int low=0,int high=0,int step=1,const char* options=nullptr,int link=0,void* ctx=nullptr,VhMenuCallback callback=nullptr) {
        VhMenuItem row{};row.size=sizeof(row);row.kind=kind;row.label=label;row.options=options;row.value=value;row.min=low;row.max=high;row.step=step;row.link=link;row.ctx=ctx;row.callback=callback;
        int id=menuItemAdd(page,&row);if(id<0)throw std::runtime_error("Menu item unavailable");return id;
    }
    void control(int page,int kind,const char* label,Edit edit,std::size_t group,int value,int low=0,int high=0,int step=1,const char* options=nullptr) {
        auto entry=std::make_unique<Control>(Control{edit,group,page,-1});entry->item=item(page,kind,label,value,low,high,step,options,0,entry.get(),edited);controls.push_back(std::move(entry));
    }
    void button(int page,const char* label,Command command) {item(page,VH_ITEM_ACTION,label,0,0,0,1,nullptr,0,reinterpret_cast<void*>(static_cast<std::uintptr_t>(command)),action);}
    void synchronize() {
        for(auto& c:controls) {
            int value=0;
            switch(c->edit) {
            case Edit::Starting:value=static_cast<int>(config.starting);break;
            case Edit::Profile:value=static_cast<int>(config.selected_profile());break;
            case Edit::Master:value=config.enabled;break;
            case Edit::Strength:value=config.strength;break;
            case Edit::ClassScale:value=config.class_scale[c->group];break;
            case Edit::Component:value=config.on(c->group);break;
            case Edit::Value:value=config.value(c->group);break;
            default:continue;
            }
            menuItemSet(c->page,c->item,value);
        }
        if(status_item>=0)menuItemSet(status_page,status_item,static_cast<int>(handling.status()));
        if(divergence_item>=0)menuItemSet(status_page,divergence_item,config.divergence().empty()?0:1);
        if(authorization_item>=0)menuItemSet(status_page,authorization_item,host.supported()?1:0);
    }
    void edit(const Control& c,int value) {
        Config next=config;bool safety_off=false;
        switch(c.edit) {
        case Edit::Starting:if(value<0||value>3)return;next.starting=static_cast<StartingPoint>(value);break;
        case Edit::Profile:if(value<0||value>4)return;next.profile=static_cast<DriveProfile>(value);break;
        case Edit::Master:if(value!=0&&value!=1)return;next.enabled=value!=0;safety_off=!next.enabled;break;
        case Edit::Strength:next.strength=value;break;
        case Edit::ClassScale:next.class_scale[c.group]=value;break;
        case Edit::Component:if(value!=0&&value!=1)return;next.switches[c.group]=value!=0;safety_off=value==0;break;
        case Edit::Value:next.values[c.group]=value;break;
        case Edit::ResetGroup:next.reset_group(c.group);break;
        case Edit::ResetAll:next.reset();safety_off=true;break;
        }
        if(next.valid()&&(save(next)||safety_off)) {config=next;handling.invalidate();}
        synchronize();
    }
    void execute(Command command) {
        if(command==Command::Restore){handling.restore();return;}
        if(command==Command::Export){auto path=settings_path;path.replace_extension(".export.ini");write_file(path,export_config(config),false);host.notice("Settings exported to this mod's .export.ini");return;}
        if(command==Command::Reload) {auto data=read_file(settings_path);auto next=data?import_config(*data):Config{};expected=data;config_error=false;config=next;handling.invalidate();host.notice("Settings reloaded; active tuning still uses its captured baseline");return;}
        if(command==Command::Import) {auto path=settings_path;path.replace_extension(".import.ini");auto data=read_file(path);if(!data)throw std::runtime_error("Import file missing");auto next=import_config(*data);if(save(next)){config=next;handling.invalidate();host.notice("Settings imported; preview before applying");}return;}
        if(config_error){host.notice("Invalid or newer settings preserved; reload a supported configuration first");return;}
        if(command==Command::Preview)handling.preview(config);
        if(command==Command::Apply)handling.apply(config);
    }
public:
    static App* instance;
    SdkHost host;
    Handling handling;
    Config config;
    explicit App(fs::path path):settings_path(std::move(path)),handling(host) {
        instance=this;
        try {expected=read_file(settings_path);if(expected)config=import_config(*expected);}catch(...){config_error=true;host.notice("Unsupported settings preserved; handling stays off");}
    }
    ~App(){instance=nullptr;}
    void menus() {
        status_page=menuPageAdd(module_handle,"Leonida QoL");if(status_page<=0)throw std::runtime_error("Menu unavailable");
        authorization_item=item(status_page,VH_ITEM_CHOICE,"Host offline authorization",0,0,1,1,"Unavailable: settings only\nVerified host session");
        control(status_page,VH_ITEM_CHOICE,"Starting point",Edit::Starting,0,static_cast<int>(config.starting),0,3,1,"Original\nBalanced\nFree Roam\nCustom");
        control(status_page,VH_ITEM_TOGGLE,"Vehicle handling",Edit::Master,0,config.enabled);
        control(status_page,VH_ITEM_CHOICE,"Handling profile",Edit::Profile,0,static_cast<int>(config.selected_profile()),0,4,1,"Stock\nClassic / Arcade\nBalanced\nRealistic\nCustom");
        button(status_page,"Preview handling",Command::Preview);button(status_page,"Apply preview",Command::Apply);button(status_page,"Restore owned handling",Command::Restore);
        status_item=item(status_page,VH_ITEM_CHOICE,"Handling state",0,0,7,1,"Ready\nPreview ready\nApplied\nRestored\nRestore pending\nConflict preserved\nUnavailable\nNeeds reconciliation");
        divergence_item=item(status_page,VH_ITEM_CHOICE,"Preset changes",config.divergence().empty()?0:1,0,1,1,"Starting point\nCustom adjustments");
        int scale=menuPageAdd(module_handle,"Handling strength");item(status_page,VH_ITEM_LINK,"Strength and mass bands",0,0,0,1,nullptr,scale);
        control(scale,VH_ITEM_SLIDER,"Overall change (%)",Edit::Strength,0,config.strength,0,100);
        const char* bands[]={"Light cars below 1200 kg (%)","Medium cars 1200-2200 kg (%)","Heavy cars above 2200 kg (%)"};
        for(std::size_t i=0;i<3;++i)control(scale,VH_ITEM_SLIDER,bands[i],Edit::ClassScale,i,config.class_scale[i],0,150);
        for(std::size_t i=0;i<group_count;++i) {
            int page=menuPageAdd(module_handle,specs[i].label);item(status_page,VH_ITEM_LINK,specs[i].label,0,0,0,1,nullptr,page);
            control(page,VH_ITEM_TOGGLE,"Use this component",Edit::Component,i,config.on(i));
            control(page,VH_ITEM_SLIDER,specs[i].bias?"Bias offset (basis points)":"Captured baseline (%)",Edit::Value,i,config.value(i),specs[i].min,specs[i].max,specs[i].step);
            control(page,VH_ITEM_ACTION,"Reset component to profile",Edit::ResetGroup,i,0);
        }
        control(status_page,VH_ITEM_ACTION,"Reset all to starting point",Edit::ResetAll,0,0);
        button(status_page,"Export settings",Command::Export);button(status_page,"Import settings",Command::Import);button(status_page,"Reload settings",Command::Reload);
        synchronize();
    }
    void tick() {
        if(host.sample_frame()) {handling.invalidate();if(handling.active())handling.request_restore();}
        if(!queue.empty()) {auto command=queue.front();queue.erase(queue.begin());try{execute(command);}catch(...){host.notice("Operation refused; existing settings and unrelated state preserved");}synchronize();}
        auto now=GetTickCount64();if(now-last_poll>=250){handling.tick(config);last_poll=now;synchronize();}
    }
    void event(const char* name) {
        const std::pair<const char*,unsigned> starts[]={{"mission_started",1},{"save_started",2},{"player_died",4}};
        const std::pair<const char*,unsigned> ends[]={{"mission_ended",1},{"save_done",2},{"player_spawned",4}};
        for(auto [n,bit]:starts)if(std::strcmp(n,name)==0){host.event_blocks|=bit;handling.request_restore();}
        for(auto [n,bit]:ends)if(std::strcmp(n,name)==0)host.event_blocks&=~bit;
        if(std::strcmp(name,"left_vehicle")==0)handling.request_restore();
        handling.invalidate();
    }
};
App* App::instance=nullptr;
std::unique_ptr<App> app;
void on_event(const char* name,const char*,void*) {if(app)app->event(name);}
void unload() {if(app){app->handling.unload();app.reset();}}
fs::path settings_beside_hook(const fs::path& hook_path) {
    if(!hook_path.is_absolute()||hook_path.filename().empty())throw std::runtime_error("Stable hook path unavailable");
    return hook_path.parent_path()/"LeonidaQoL.ini";
}
fs::path config_path() {
#ifdef LEONIDA_SDK_FIXTURE
    return settings_beside_hook(fixture_hook_path());
#else
    // ViceHook shadow-copies plugins for reload; their loaded path is temporary.
    auto hook=GetModuleHandleW(L"ViceHook.dll");
    if(!hook)throw std::runtime_error("Loaded hook unavailable");
    std::array<wchar_t,32768> path{};auto count=GetModuleFileNameW(hook,path.data(),static_cast<DWORD>(path.size()));
    if(count==0||count>=path.size())throw std::runtime_error("Stable hook path unavailable");
    return settings_beside_hook(fs::path(path.data()));
#endif
}
void script_main() {
    try {
        app=std::make_unique<App>(config_path());app->menus();
        for(const char* name:{"mission_started","mission_ended","save_started","save_done","player_died","player_spawned","entered_vehicle","left_vehicle"})eventSubscribe(module_handle,name,on_event,nullptr);
        for(;;){app->tick();scriptWait(0);}
#ifdef LEONIDA_SDK_FIXTURE
    } catch(const FixtureStop&) {throw;
#endif
    } catch(...) {logLine("Leonida QoL: initialization failed safely");if(app)app->handling.unload();}
}
} // namespace

extern "C" BOOL APIENTRY DllMain(HMODULE module,DWORD reason,LPVOID) {
    if(reason==DLL_PROCESS_ATTACH) {module_handle=module;scriptRegister(module,script_main);unloadHandlerRegister(module,unload);}
    if(reason==DLL_PROCESS_DETACH) {scriptUnregister(module);}
    return TRUE;
}
