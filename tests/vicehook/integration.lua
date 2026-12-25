-- Original strict SDK fixture: loads the actual packaged main.lua, no game runtime.
local root = assert(arg[1], "mod root required")
package.path = root .. "/?.lua;" .. package.path
local Session=require("session")
local count = 0
local function check(value, message) assert(value, message or ("check failed at fixture line "..debug.getinfo(2,"l").currentline)); count=count+1 end
local function copy(value)
  if type(value) ~= "table" then return value end
  local out={};for k,v in pairs(value) do out[k]=copy(v) end;return out
end
local function fake(options)
  options=options or {}
  local f={ now=0, player=101, car=202, speed=0, dead=false, wanted=0, protected=false, combat=false,
    driver=101, stopped=true, hour=14, minute=7, flow={running=true,ticking=true,busy=false},
    saving=false, saved=copy(options.saved or {}), writes=0, calls={}, draws={}, markers={}, removed={},
    frames={}, unloads={}, handlers={}, notifications={}, next_marker=1, missing={}, lookups=0,effects=0,
    authority=options.authority or {host_reported=true,mode="offline_story",epoch=1} }
  local function effect()
    assert(type(f.authority)=="table" and f.authority.host_reported==true and f.authority.mode=="offline_story" and f.authority.epoch>0,"No world call without trusted fixture authority")
    f.effects=f.effects+1
  end
  local arity={ ["PLAYER::PLAYER_PED_ID"]=0,["PED::GET_VEHICLE_PED_IS_USING"]=2,
    ["ENTITY::GET_ENTITY_SPEED"]=1,["ENTITY::GET_ENTITY_COORDS"]=2,["VEHICLE::GET_DRIVER_OF_VEHICLE"]=1,
    ["VEHICLE::IS_VEHICLE_STOPPED"]=1,["ENTITY::IS_ENTITY_DEAD"]=1,["ENTITY::IS_ENTITY_A_MISSION_ENTITY"]=1,
    ["PLAYER::GET_PLAYER_WANTED_LEVEL"]=1,["PED::IS_PED_IN_COMBAT"]=2,
    ["CLOCK::GET_CLOCK_HOURS"]=0,["CLOCK::GET_CLOCK_MINUTES"]=0 }
  local vh={api=2,version=function() return options.version or "0.16.0" end, store={}, draw={} }
  vh.native_id=function(name) f.lookups=f.lookups+1;return arity[name]~=nil and not f.missing[name] and 1 or nil end
  vh.native=function(name,...)
    effect()
    assert(arity[name]~=nil,"Undocumented native: "..name)
    assert(select('#',...)==arity[name],"Wrong native arity: "..name)
    local p={...}; f.calls[#f.calls+1]=name
    if f.revoke_native==name then f.authority.mode="transition" end
    if f.native_error==name then error("missing handler") end
    if name=="PLAYER::PLAYER_PED_ID" then return f.player end
    if name=="PED::GET_VEHICLE_PED_IS_USING" then assert(p[1]==f.player and p[2]==false);return f.car end
    if name=="ENTITY::GET_ENTITY_SPEED" then assert(p[1]==f.car);return f.speed end
    if name=="ENTITY::GET_ENTITY_COORDS" then assert(p[1]==f.car and p[2]==true); if f.change_on_coords then f.car=303 end;return f.position or {x=12,y=34,z=5} end
    if name=="VEHICLE::GET_DRIVER_OF_VEHICLE" then assert(p[1]==f.car);return f.driver end
    if name=="VEHICLE::IS_VEHICLE_STOPPED" then return f.stopped end
    if name=="ENTITY::IS_ENTITY_DEAD" then return f.dead end
    if name=="ENTITY::IS_ENTITY_A_MISSION_ENTITY" then return f.protected end
    if name=="PLAYER::GET_PLAYER_WANTED_LEVEL" then assert(p[1]==f.player);return f.wanted end
    if name=="PED::IS_PED_IN_COMBAT" then assert(p[1]==f.player and p[2]==nil);return f.combat end
    if name=="CLOCK::GET_CLOCK_HOURS" then return f.hour end
    if name=="CLOCK::GET_CLOCK_MINUTES" then return f.minute end
  end
  vh.game_time=function() effect();return f.now end
  vh.flow_state=function() effect();return f.flow end
  vh.autosave_running=function() effect();return f.saving end
  vh.store.get=function(key) if options.read_error==key then error("unavailable storage") end;return copy(f.saved[key]) end
  vh.store.set=function(key,value) if f.store_error then error("storage unavailable") end; f.saved[key]=copy(value);f.writes=f.writes+1 end
  vh.marker_add=function(at,style)
    effect()
    assert(style=="friendly");if f.marker_nil then return nil end
    local id=f.next_marker;f.next_marker=id+1;f.markers[id]=copy(at)
    if f.revoke_marker then f.authority.mode="transition" end
    if f.marker_error then error("response lost") end
    return id
  end
  vh.marker_remove=function(id) effect();if f.remove_error then error("cleanup unavailable") end;f.markers[id]=nil;f.removed[#f.removed+1]=id end
  vh.draw.text=function(text,x,y,size,color,align,font) effect();assert(type(text)=="string" and font==0);f.draws[#f.draws+1]=text end
  vh.page=function(title)
    assert(title=="Leonida QoL")
    local page={items={}}
    function page:clear() self.items={} end
    function page:action(label,fn) self.items[label]=fn end
    function page:toggle(label,on,fn) self.items[label]=fn end
    function page:choice(label,values,i,fn) assert(i>=1 and i<=#values);self.items[label]=fn end
    function page:info(text) self.info_text=text end
    f.page=page;return page
  end
  vh.on_frame=function(fn) f.frames[#f.frames+1]=fn end
  vh.on_unload=function(fn) f.unloads[#f.unloads+1]=fn end
  vh.on=function(event,fn) f.handlers[event]=fn end
  vh.notify=function(text) effect();f.notifications[#f.notifications+1]=text end
  function f:frame(ms) self.now=ms or self.now;for _,fn in ipairs(self.frames) do fn() end end
  function f:event(name) if self.handlers[name] then self.handlers[name]() end end
  function f:unload() for _,fn in ipairs(self.unloads) do fn("reload") end;self.markers={} end -- SDK automatic owner cleanup
  _G.vh=vh
  for _,name in ipairs(options.absent or {}) do vh[name]=nil end
  -- Dependency injection belongs to this authored harness, never to the SDK/config.
  if not options.production_authority then
    package.loaded.session={new=function()return Session.new(function()return f.authority end)end}
  end
  f.api=vh; f.app=assert(loadfile(root.."/main.lua"))()
  package.loaded.session=Session
  return f
end
local function enabled()
  local f=fake(); f.app.config:set("parking",true);f:frame(0);f:frame(5000);return f
end

do -- The actual production authority is unknown; config remains useful without world IO.
  local f=fake({production_authority=true})
  f.app.config:set("clock",true);f.app.config:set("parking",true);f:frame(0);f:frame(5000)
  f.page.items["Remember this parking place"]();f:unload()
  check(f.app.supported and f.writes==2 and f.effects==0 and #f.calls==0,"Production has no fabricated SDK/session authority or native reads")
end
do -- Explicit online/unknown/transition/revocation states stop every further host effect.
  for _,change in ipairs({function(a)a.mode="online"end,function(a)a.mode="unknown"end,
    function(a)a.mode="transition"end,function(a)a.mode="capability_lost"end,
    function(a)a.host_reported=false end,function(a)a.epoch=0 end}) do
    local f=enabled();check(f.app.parking:remember());f.app.config:set("clock",true);f:frame(5300)
    change(f.authority);local before=f.effects;f:frame(5600)
    f.page.items["Remember this parking place"]();f.page.items["Show vehicle speed"](true);f:unload()
    check(f.effects==before and #f.removed==0,"No gameplay calls/draw/marker cleanup/HUD after authority loss")
  end
  local f=enabled();check(f.app.parking:remember());f.markers[999]={x=1,y=2,z=3}
  f.authority.mode="transition";f:frame(5300);f.authority.mode="offline_story";f:frame(5600)
  check(f.removed[1]==1 and f.markers[999]~=nil,"Owned cleanup resumes only in the same authorized session")
  f=enabled();check(f.app.parking:remember());local next_marker=f.next_marker
  f.authority.epoch=2;f:frame(5300)
  check(#f.removed==0 and f.next_marker==next_marker and f.app.parking:remember()==false,"No stale-session marker cleanup or handle reuse")
end
do -- Authorization loss inside an already-started call never permits the next effect.
  local f=fake();f.app.config:set("clock",true);f.revoke_native="CLOCK::GET_CLOCK_HOURS";f:frame(1)
  check(#f.calls==1 and #f.draws==0 and not f.app.session:allowed(),"No next native or draw after mid-read loss")
  f=enabled();f.revoke_marker=true;check(f.app.parking:remember()==false)
  local before=f.effects;f:frame(5300)
  check(f.effects==before and f.saved.parking_v1==nil and f.app.parking.markers[1]==1,"Mid-marker loss preserves undo without a second world effect")
  f.authority.mode="offline_story";f.revoke_marker=false;f:frame(5600)
  check(f.removed[1]==1 and f.markers[1]==nil,"Deferred owned marker cleanup after valid same-session return")
  local session=Session.new(function()error("Host authority unavailable")end);session:refresh();check(not session:allowed())
end

do -- Default load makes no native calls and no user data writes.
  local f=fake();f:frame(0);f:frame(1000)
  check(#f.calls==0 and f.writes==0 and next(f.markers)==nil)
  check(f.app.supported and f.page.items["Remember this parking place"]~=nil)
  for _,name in ipairs({"rest","atm","handling","outfits","decay"}) do check(f.app.capabilities[name]==false) end
end
do -- Real entry-point menu callbacks drive actual documented read/draw bindings.
  local f=fake();f.page.items["Show game clock"](true);f.page.items["Show vehicle speed"](true)
  f.speed=10;f:frame(1);check(f.draws[1]=="14:07" and f.draws[2]=="36 km/h")
  f.page.items["12-hour clock"](true);f.page.items["Speed unit"](2);f:frame(300)
  check(f.draws[#f.draws-1]=="2:07 PM" and f.draws[#f.draws]=="22 mph")
  f:event("menu_opened");local before=#f.draws;f:frame(600);check(#f.draws==before)
  f:event("menu_closed");f:frame(900);check(#f.draws>before)
  local calls,lookups=#f.calls,f.lookups;f:frame(999)
  check(#f.calls==calls and f.lookups==lookups,"No redundant read between polling intervals")
  f:frame(1200);check(#f.calls>calls and f.lookups==lookups,"Successful name lookup cached")
end
do -- Own map markers, duplicate suppression, persistence, unload and restore.
  local f=enabled();local ok=f.app.parking:remember();check(ok and f.markers[1]~=nil)
  local again=f.app.parking:remember();check(again and f.next_marker==2)
  check(#f.saved.parking_v1.places==1)
  local saved=copy(f.saved);f:unload();check(next(f.markers)==nil and #f.removed==1)
  local reopened=fake({saved=saved});reopened:frame(1);check(reopened.markers[1]~=nil)
  reopened.car=nil;reopened:event("left_vehicle");reopened:frame(300)
  check(reopened.markers[2]~=nil and reopened.app.parking:remember()==false,"Remembered place stays useful on foot")
  reopened.car=202;reopened.speed=10;reopened.stopped=false;reopened:frame(600)
  check(reopened.markers[2]~=nil and reopened.app.parking.stationary==nil,"Driving retains bookmarks without granting capture")
  reopened.page.items["Parking places"](false)
  check(next(reopened.markers)==nil and #reopened.saved.parking_v1.places==1,"Disable cleans up even while time is paused")
end
do -- Every context/unknown condition refuses capture, without deleting another marker.
  local cases={ {"dead",true},{"wanted",1},{"combat",true},{"protected",true},{"driver",999},
    {"speed",1},{"stopped",false},{"flow",false},{"saving",true},{"saving","unknown"} }
  for _,case in ipairs(cases) do
    local f=enabled();f[case[1]]=case[2];local ok=f.app.parking:remember()
    check(ok==false and next(f.markers)==nil and f.saved.parking_v1==nil,case[1])
  end
  local f=enabled();f.flow=nil;check(f.app.parking:remember()==false)
  f=enabled();f.car=nil;check(f.app.parking:remember()==false)
  f=enabled();f.change_on_coords=true;check(f.app.parking:remember()==false and next(f.markers)==nil)
end
do -- Stationarity resets on identity, event and time rollback.
  local f=fake();f.app.config:set("parking",true);f:frame(0)
  f:frame(4999);check(f.app.parking:remember()==false)
  f:frame(5000);check(f.app.parking:remember()==true)
  f:event("mission_started");check(f.app.parking.stationary==nil and next(f.markers)==nil)
  f:frame(11000);check(f.app.parking:remember()==false,"Mission event remains authoritative")
  f:event("save_started");f:event("mission_ended");f:frame(17000)
  check(f.app.parking:remember()==false,"Finishing a mission does not clear an active save")
  f:event("save_done");f:frame(18000);f:frame(23000);check(f.app.parking:remember()==true)
  f:event("player_died");f:frame(29000);check(f.app.parking:remember()==false)
  f:event("player_spawned");f:frame(30000);f:frame(35000);check(f.app.parking:remember()==true)
  f:frame(100);check(f.app.parking:remember()==false)
end
do -- No fallback to guessed IDs, writes, synthetic zero, raw memory or story operations.
  local f=fake();f.missing["CLOCK::GET_CLOCK_HOURS"]=true;f.app.config:set("clock",true);f:frame(0)
  check(#f.draws==0)
  f=fake();f.missing["PLAYER::GET_PLAYER_WANTED_LEVEL"]=true;f.app.config:set("parking",true);f:frame(0);f:frame(5000)
  check(f.app.parking:remember()==false)
  f=fake();f.native_error="CLOCK::GET_CLOCK_HOURS";f.app.config:set("clock",true);f:frame(0);local n=#f.calls;f:frame(300)
  check(#f.draws==0 and #f.calls<=n+1)
  local wrong=fake({version="0.17.0"});check(wrong.app.supported==false and #wrong.calls==0)
  local no_events=fake({absent={"on"}});check(no_events.app.supported and no_events.app.capabilities.parking==false)
end
do -- Config presets are editable starting points, isolated and reversible.
  local f=fake();local c=f.app.config
  for _,profile in ipairs({"Original","Balanced","Free Roam","Custom"}) do c:select(profile);local s=c:effective();check(not s.clock and not s.speed and not s.parking) end
  c:set("clock",true);c:set("scale",0.025);c:select("Balanced")
  check(c:effective().clock and c:effective().scale==0.025 and not c:effective().parking)
  c:reset("clock");check(not c:effective().clock and c:effective().scale==0.025)
  c:reset("all");check(c:effective().scale==0.020 and #c:divergence()==0)
  for _,v in ipairs({0,4,60001}) do check(c:set("stationary_ms",v)==false) end
  check(c:set("clock",1)==false and c:set("unknown",true)==false)
  local previous=c:effective();f.store_error=true;check(pcall(function()c:set("speed",true)end)==false)
  check(c:effective().speed==previous.speed)
end
do -- Unknown versions/corrupt records are preserved instead of silently reset.
  local f=fake({saved={config_v1={schema=99,profile="Original",overrides={}}}})
  check(f.app.supported==false and f.writes==0 and f.saved.config_v1.schema==99)
  f=fake({saved={parking_v1={schema=99,places={}}}});f.app.config:set("parking",true);f:frame(0)
  check(f.app.parking:remember()==false and f.app.parking:forget()==false and f.saved.parking_v1.schema==99)
  f=fake({saved={parking_v1={schema=1,places={[2]={x=1,y=2,z=3}}}}});check(f.app.parking.error~=nil)
  f=fake({read_error="parking_v1"});f.page.items["Show game clock"](true);f:frame(0)
  check(f.app.parking.error~=nil and f.draws[1]=="14:07","Parking storage failure leaves clock independent")
end
do -- Bounded resources and uncertain outcomes never cause a replay loop.
  local f=enabled();f.marker_error=true;check(f.app.parking:remember()==false)
  local n=f.next_marker;check(f.app.parking:remember()==false and f.next_marker==n);f:unload();check(next(f.markers)==nil)
  f=enabled();f.store_error=true;check(f.app.parking:remember()==false and next(f.markers)==nil and f.app.parking.uncertain)
  f=enabled();check(f.app.parking:remember()==true);f.markers[999]={x=0,y=0,z=0}
  f.remove_error=true;f.app.parking:invalidate();check(f.app.parking.uncertain and f.app.parking.markers[1]==1)
  f.remove_error=false;f:unload();check(#f.removed==1 and f.removed[1]==1,"Only owned marker removed on cleanup retry")
  f=enabled();f.marker_nil=true;check(f.app.parking:remember()==false and f.saved.parking_v1==nil)
  f=fake({saved={config_v1={schema=1,profile="Original",overrides={parking=true}},parking_v1={schema=1,places={{x=1,y=2,z=3}}}}})
  f.marker_nil=true;f:frame(0);f:frame(10000);check(f.app.parking.error~=nil and f.next_marker==1)
  f=enabled();f.app.config:set("marker_limit",1);check(f.app.parking:remember()==true)
  f.position={x=100,y=100,z=5};check(f.app.parking:remember()==false and #f.app.parking.places==1)
  f.app.parking:forget();check(#f.app.parking.places==0 and next(f.markers)==nil)
end
print("ViceHook 0.16 fixture integration: "..count.." assertions passed; actual main.lua loaded; no live game claimed")
