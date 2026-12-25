-- Owned parking-position markers only; never spawn, move, repair or edit a vehicle.
local M = {}
local function clean_records(data)
  if data == nil then return {} end
  if type(data) ~= "table" or data.schema ~= 1 or type(data.places) ~= "table" or #data.places > 8 then return nil end
  for k in pairs(data) do if k ~= "schema" and k ~= "places" then return nil end end
  local out = {}
  for i,p in ipairs(data.places) do
    if type(p) ~= "table" then return nil end
    for k in pairs(p) do if k ~= "x" and k ~= "y" and k ~= "z" then return nil end end
    for _,k in ipairs({"x","y","z"}) do if type(p[k]) ~= "number" or p[k] ~= p[k] or math.abs(p[k]) > 10000000 then return nil end end
    out[i] = {x=p.x,y=p.y,z=p.z}
  end
  -- Reject sparse/object-shaped arrays rather than silently dropping user records.
  for k in pairs(data.places) do if math.type(k) ~= "integer" or k < 1 or k > #out then return nil end end
  return out
end
local function same(a,b) return a.ped == b.ped and a.car == b.car end
function M.new(vh,bindings,config,session)
  local self = { markers={}, stationary=nil, blocks={}, uncertain=false,marker_epoch=nil }
  local loaded,data = pcall(vh.store.get,"parking_v1")
  self.places = loaded and clean_records(data) or nil
  if self.places == nil then self.error = "Unsupported parking data; preserved"; self.places = {} end
  function self:hide()
    if not session:allowed() or (self.marker_epoch and self.marker_epoch~=session.epoch) then return end
    for i,id in pairs(self.markers) do
      if not session:allowed() then return end
      local removed=pcall(vh.marker_remove,id)
      if removed then self.markers[i]=nil else self.uncertain=true end
    end
    if next(self.markers)==nil then self.marker_epoch=nil end
  end
  function self:poll()
    if not session:allowed() then self.stationary=nil;return end
    if self.marker_epoch and self.marker_epoch~=session.epoch then self.stationary=nil;return end
    local settings = config:effective()
    if not settings.parking or self.error or self.uncertain or next(self.blocks) then self.stationary=nil; self:hide(); return end
    if not bindings:map_context() then self.stationary=nil; self:hide(); return end
    local context = bindings:parking_context()
    if not context then self.stationary=nil
    elseif not self.stationary or not same(self.stationary,context) or context.now < self.stationary.since then
      self.stationary = { ped=context.ped, car=context.car, since=context.now }
    end
    for i,place in ipairs(self.places) do
      if not self.markers[i] then
        if not session:allowed() then self.stationary=nil;return end
        self.marker_epoch=session.epoch
        local ok,id = pcall(vh.marker_add,place,"friendly")
        if not ok then self.uncertain=true; self:hide(); return end
        if id ~= nil then self.markers[i]=id
        else self.error="Marker binding unavailable";self:hide();return end
      end
    end
  end
  function self:remember()
    if not session:allowed() then return false,"Host offline authorization unavailable" end
    if self.marker_epoch and self.marker_epoch~=session.epoch then return false,"Old-session cleanup pending; reload before capturing new places" end
    local settings = config:effective()
    if not settings.parking then return false,"Enable parking places first" end
    if self.error or self.uncertain then return false,self.error or "Parking operation requires reload/reconciliation" end
    if next(self.blocks) then return false,"Wait for the active mission, save or player transition to finish" end
    local context,why = bindings:parking_context(); if not context then return false,why end
    if not self.stationary or not same(self.stationary,context) or context.now-self.stationary.since < settings.stationary_ms then return false,"Remain parked for the configured interval" end
    local at = bindings:position(context.car); if not at then return false,"Position unavailable" end
    -- Revalidate immediately before the only game-side creation; no yield occurs.
    local fresh = bindings:parking_context()
    if not fresh or not same(context,fresh) or fresh.now < context.now then self:invalidate();return false,"Context changed" end
    for _,p in ipairs(self.places) do
      local d=(p.x-at.x)^2+(p.y-at.y)^2+(p.z-at.z)^2
      if d <= 1 then return true,"Parking place already remembered" end
    end
    if #self.places >= settings.marker_limit then return false,"Parking-place limit reached; forget places explicitly" end
    if not session:allowed() then return false,"Host offline authorization lost" end
    self.marker_epoch=session.epoch
    local ok,id = pcall(vh.marker_add,at,"friendly")
    if not ok then self.uncertain=true; return false,"Marker outcome unknown; reload before trying again" end
    if id == nil then return false,"Marker unavailable" end
    local next = {}; for i,p in ipairs(self.places) do next[i]=p end; next[#next+1]=at
    self.markers[#next]=id
    if not session:allowed() then return false,"Session changed; owned marker cleanup deferred" end
    local saved = pcall(vh.store.set,"parking_v1",{schema=1,places=next})
    if not saved then
      -- Retain the ID even if cleanup throws, so unload can retry this owned resource.
      self.markers[#next]=id;self.uncertain=true;self:hide()
      return false,"Storage outcome unknown; preserved existing places"
    end
    self.places=next; self.markers[#next]=id
    return true,"Parking place remembered"
  end
  function self:forget()
    if self.error or self.uncertain then return false,"Parking data requires explicit recovery; no overwrite performed" end
    vh.store.set("parking_v1",{schema=1,places={}})
    self:hide(); self.places={}; return true,"Parking places cleared"
  end
  function self:invalidate() self.stationary=nil; self:hide() end
  function self:block(reason) self.blocks[reason]=true;self:invalidate() end
  function self:allow(reason) self.blocks[reason]=nil;self:invalidate() end
  return self
end
return M
