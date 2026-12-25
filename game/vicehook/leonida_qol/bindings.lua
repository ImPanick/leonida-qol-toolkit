-- ViceHook 0.16.0 documented name/argument boundary. No numeric native IDs.
-- Selected NativeDB-derived API names (CC BY 4.0); see root NOTICE.md.
local M = {}
local names = {
  player = "PLAYER::PLAYER_PED_ID", vehicle = "PED::GET_VEHICLE_PED_IS_USING",
  speed = "ENTITY::GET_ENTITY_SPEED", coords = "ENTITY::GET_ENTITY_COORDS",
  driver = "VEHICLE::GET_DRIVER_OF_VEHICLE", stopped = "VEHICLE::IS_VEHICLE_STOPPED",
  dead = "ENTITY::IS_ENTITY_DEAD", protected = "ENTITY::IS_ENTITY_A_MISSION_ENTITY",
  wanted = "PLAYER::GET_PLAYER_WANTED_LEVEL", combat = "PED::IS_PED_IN_COMBAT",
  hour = "CLOCK::GET_CLOCK_HOURS", minute = "CLOCK::GET_CLOCK_MINUTES",
}
local function finite(v) return type(v) == "number" and v == v and v > -math.huge and v < math.huge end
function M.new(vh,session)
  local self = { failures = {}, resolved = {} }
  function self:call(key, ...)
    if not session or not session:allowed() or not names[key] or self.failures[key] then return nil end
    if not self.resolved[key] then
      local ok, id = pcall(vh.native_id, names[key])
      if not ok or id == nil then self.failures[key] = true; return nil end
      self.resolved[key] = true
    end
    if not session:allowed() then return nil end
    local success, value = pcall(vh.native, names[key], ...)
    if not success then self.failures[key] = true; return nil end
    return value
  end
  function self:clock()
    local h,m = self:call("hour"), self:call("minute")
    if math.type(h) ~= "integer" or h < 0 or h > 23 or math.type(m) ~= "integer" or m < 0 or m > 59 then return nil end
    return h,m
  end
  function self:car()
    local ped = self:call("player"); if ped == nil then return nil end
    local car = self:call("vehicle", ped, false)
    if car == nil then return nil end
    return ped,car
  end
  function self:speed()
    local _,car = self:car(); if car == nil then return nil end
    local value = self:call("speed",car)
    if not finite(value) or value < 0 or value > 400 then return nil end
    return value
  end
  function self:map_context()
    if not session or not session:allowed() then return nil,"Host offline authorization unavailable" end
    local ok,flow = pcall(vh.flow_state)
    if not ok or type(flow) ~= "table" or flow.running ~= true or flow.ticking ~= true or flow.busy ~= false then return nil,"Mission/context unavailable" end
    if not session:allowed() then return nil,"Host offline authorization lost" end
    local saving,active = pcall(vh.autosave_running)
    if not saving or active ~= false then return nil,"Save/context unavailable" end
    local ped = self:call("player"); if ped == nil then return nil,"Player unavailable" end
    if self:call("dead",ped) ~= false or self:call("combat",ped,nil) ~= false then return nil,"Unsafe player context" end
    if self:call("wanted",ped) ~= 0 then return nil,"Unavailable during pursuit or unknown wanted state" end
    if not session:allowed() then return nil,"Host offline authorization lost" end
    local timer_ok,now = pcall(vh.game_time)
    if not timer_ok or math.type(now) ~= "integer" or now < 0 then return nil,"Game clock unavailable" end
    return { ped=ped, now=now }
  end
  function self:parking_context()
    local context,why = self:map_context();if not context then return nil,why end
    local car = self:call("vehicle",context.ped,false);if car == nil then return nil,"Enter a vehicle first" end
    if self:call("protected",car) ~= false or self:call("driver",car) ~= context.ped then return nil,"Protected vehicle or unsafe seat" end
    local speed = self:call("speed",car)
    if self:call("stopped",car) ~= true or not finite(speed) or speed < 0 or speed > 0.01 then return nil,"Park and stop first" end
    context.car=car;return context
  end
  function self:position(car)
    local at = self:call("coords",car,true)
    if type(at) ~= "table" then return nil end
    for _,k in ipairs({"x","y","z"}) do if not finite(at[k]) or math.abs(at[k]) > 10000000 then return nil end end
    return {x=at.x,y=at.y,z=at.z}
  end
  return self
end
return M
