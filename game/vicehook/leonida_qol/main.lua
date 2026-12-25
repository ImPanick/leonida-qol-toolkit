-- Leonida QoL: original ViceHook 0.16.0 game-facing entry point.
local function available(name) return type(vh[name]) == "function" end
local version_ok,version = pcall(vh.version)
if not version_ok or version ~= "0.16.0" or vh.api ~= 2 then
  return { supported=false }
end
for _,name in ipairs({"page","native","native_id","on_frame","on_unload","game_time"}) do
  if not available(name) then return {supported=false} end
end
if type(vh.store) ~= "table" or type(vh.store.get) ~= "function" or type(vh.store.set) ~= "function" then return {supported=false} end
local Config,Bindings,Parking,Session = require("config"),require("bindings"),require("parking"),require("session")
local session=Session.new()
local config_ok,config = pcall(Config.load,vh)
local page = vh.page("Leonida QoL")
if not config_ok or config == nil then page:info("Settings unavailable; data preserved"); return {supported=false} end
local bindings = Bindings.new(vh,session)
local capabilities = {
  clock = type(vh.draw)=="table" and type(vh.draw.text)=="function",
  speed = type(vh.draw)=="table" and type(vh.draw.text)=="function",
  parking = available("marker_add") and available("marker_remove") and available("flow_state") and available("autosave_running") and available("on"),
  atm=false, rest=false, outfits=false, handling=false, decay=false,
}
-- No unsupported native writes are substituted for missing atomic/safety contracts.
local parking = capabilities.parking and Parking.new(vh,bindings,config,session) or nil
local app = {supported=true, config=config, capabilities=capabilities, parking=parking, dirty=true,
             menu_open=false, last_poll=nil, clock_text=nil, speed_text=nil, closed=false,session=session}
local function notify(text) app.last_status=text;if available("notify") and session:allowed() then vh.notify(text) end end
local function change(fn)
  local ok,result,message = pcall(fn)
  if not ok then notify("Settings were not saved; existing values preserved")
  elseif result == false then notify(message or "Setting refused") end
  if parking and not config:effective().parking then parking:invalidate() end
  app.dirty=true
end
local function action(fn)
  return function()
    local ok,success,message = pcall(fn)
    notify(ok and (message or (success and "Done" or "Unavailable")) or "Operation failed; reload before trying again")
  end
end
local profiles={"Original","Balanced","Free Roam","Custom"}
local function index(values,value) for i,v in ipairs(values) do if v==value then return i end end return 1 end
local function rebuild()
  page:clear()
  local s=config:effective()
  page:choice("Starting point",profiles,index(profiles,config.profile),function(i) change(function() return config:select(profiles[i]) end) end)
  if capabilities.clock then
    page:toggle("Show game clock",s.clock,function(on) change(function() return config:set("clock",on) end) end)
    page:toggle("12-hour clock",s.twelve_hour,function(on) change(function() return config:set("twelve_hour",on) end) end)
  end
  if capabilities.speed then
    page:toggle("Show vehicle speed",s.speed,function(on) change(function() return config:set("speed",on) end) end)
    page:choice("Speed unit",{"km/h","mph"},s.unit=="km/h" and 1 or 2,function(i) change(function() return config:set("unit",i==1 and "km/h" or "mph") end) end)
  end
  if capabilities.parking then
    page:toggle("Parking places",s.parking,function(on) change(function() return config:set("parking",on) end) end)
    local limits={}; for i=1,8 do limits[i]=tostring(i) end
    page:choice("Parking-place limit",limits,s.marker_limit,function(i) change(function() return config:set("marker_limit",i) end) end)
    local wait={}; for i=5,60 do wait[#wait+1]=tostring(i).." seconds" end
    page:choice("Remain stopped",wait,math.floor(s.stationary_ms/1000)-4,function(i) change(function() return config:set("stationary_ms",(i+4)*1000) end) end)
    page:action("Remember this parking place",action(function() return parking:remember() end))
    page:action("Forget parking places",action(function() return parking:forget() end))
  end
  local sizes={}; for i=12,30 do sizes[#sizes+1]=string.format("%.3f",i/1000) end
  page:choice("Display size",sizes,math.floor(s.scale*1000+0.5)-11,function(i) change(function() return config:set("scale",(i+11)/1000) end) end)
  page:choice("Display corner",{"Right","Left"},s.corner=="Right" and 1 or 2,function(i) change(function() return config:set("corner",i==1 and "Right" or "Left") end) end)
  for _,scope in ipairs({"clock","speed","parking","display","all"}) do
    local group=scope
    page:action("Reset "..group, function() change(function() return config:reset(group) end) end)
  end
  local changed=config:divergence()
  page:info(#changed==0 and "Selected starting point" or ("Custom settings: "..table.concat(changed,", ")))
  page:info(session:allowed() and "Host-authorized offline story session" or "Host offline authorization unavailable: settings only")
  app.dirty=false
end
local function poll(now)
  if app.last_poll and now < app.last_poll then if parking then parking:invalidate() end end
  local s=config:effective()
  app.clock_text,app.speed_text=nil,nil
  if s.clock and capabilities.clock then
    local h,m=bindings:clock()
    if h then
      app.clock_text = s.twelve_hour and string.format("%d:%02d %s",(h+11)%12+1,m,h<12 and "AM" or "PM") or string.format("%02d:%02d",h,m)
    end
  end
  if s.speed and capabilities.speed then
    local speed=bindings:speed()
    if speed then app.speed_text=string.format("%.0f %s",speed*(s.unit=="mph" and 2.2369362920544 or 3.6),s.unit) end
  end
  if parking then parking:poll() end
  app.last_poll=now
end
vh.on_frame(function()
  if app.closed then return end
  if session:refresh() then
    app.clock_text,app.speed_text,app.last_poll=nil,nil,nil;app.dirty=true
    if parking then parking:invalidate() end
  end
  if app.dirty then rebuild() end
  if not session:allowed() then return end
  local ok,now=pcall(vh.game_time)
  if not ok or math.type(now)~="integer" or now<0 then return end
  if not app.last_poll or now<app.last_poll or now-app.last_poll>=250 then poll(now) end
  local s=config:effective()
  if app.menu_open then return end
  local x,align=s.corner=="Right" and 0.98 or 0.02,s.corner=="Right" and 2 or 0
  if s.clock and app.clock_text and session:allowed() then vh.draw.text(app.clock_text,x,0.04,s.scale,0xFFFFFFFF,align,0) end
  if s.speed and app.speed_text and session:allowed() then vh.draw.text(app.speed_text,x,0.04+s.scale*1.4,s.scale,0xFFFFFFFF,align,0) end
end)
if available("on") then
  vh.on("menu_opened",function() app.menu_open=true end)
  vh.on("menu_closed",function() app.menu_open=false end)
  for _,event in ipairs({"entered_vehicle","left_vehicle"}) do
    vh.on(event,function() if parking then parking:invalidate() end end)
  end
  for _,pair in ipairs({{"mission_started","mission_ended","mission"},{"save_started","save_done","save"},{"player_died","player_spawned","player"}}) do
    local reason=pair[3]
    vh.on(pair[1],function() if parking then parking:block(reason) end end)
    vh.on(pair[2],function() if parking then parking:allow(reason) end end)
  end
end
vh.on_unload(function()
  app.closed=true
  if parking then parking:invalidate() end
end)
rebuild()
return app
