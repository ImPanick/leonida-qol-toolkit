-- Original configuration policy. Settings live only in this mod's vh.store.
local M = {}
local defaults = {
  clock = false, speed = false, parking = false, twelve_hour = false,
  unit = "km/h", corner = "Right", scale = 0.018, stationary_ms = 5000, marker_limit = 3,
}
local profiles = { Original = {}, Balanced = { scale = 0.020 },
  ["Free Roam"] = { marker_limit = 8 }, Custom = {} }
local groups = { clock = { "clock", "twelve_hour" }, speed = { "speed", "unit" },
  parking = { "parking", "stationary_ms", "marker_limit" }, display = { "scale", "corner" } }
local function copy(t) local out = {} for k,v in pairs(t) do out[k] = v end return out end
local function valid(k,v)
  if type(defaults[k]) == "boolean" then return type(v) == "boolean" end
  if k == "unit" then return v == "km/h" or v == "mph" end
  if k == "corner" then return v == "Right" or v == "Left" end
  if k == "scale" then return type(v) == "number" and v == v and v >= 0.012 and v <= 0.030 end
  if k == "stationary_ms" then return math.type(v) == "integer" and v >= 5000 and v <= 60000 end
  if k == "marker_limit" then return math.type(v) == "integer" and v >= 1 and v <= 8 end
  return false
end
function M.load(vh)
  local saved = vh.store.get("config_v1")
  if saved == nil then saved = { schema = 1, profile = "Original", overrides = {} } end
  if type(saved) ~= "table" or saved.schema ~= 1 or not profiles[saved.profile] or type(saved.overrides) ~= "table" then
    return nil, "Unsupported settings; existing data preserved"
  end
  for k in pairs(saved) do if k ~= "schema" and k ~= "profile" and k ~= "overrides" then return nil, "Unknown settings field" end end
  for k,v in pairs(saved.overrides) do if not valid(k,v) then return nil, "Invalid saved setting; data preserved" end end
  local self = { profile = saved.profile, overrides = copy(saved.overrides) }
  function self:effective()
    local out = copy(defaults)
    for k,v in pairs(profiles[self.profile]) do out[k] = v end
    for k,v in pairs(self.overrides) do out[k] = v end
    return out
  end
  function self:commit(profile, overrides)
    -- Persist before exposing a changed policy. A storage error preserves the live policy.
    vh.store.set("config_v1", { schema = 1, profile = profile, overrides = overrides })
    self.profile, self.overrides = profile, copy(overrides)
  end
  function self:set(k,v)
    if not valid(k,v) then return false, "Invalid setting" end
    local next = copy(self.overrides); next[k] = v
    self:commit(self.profile, next); return true
  end
  function self:select(profile)
    if not profiles[profile] then return false, "Unknown starting point" end
    self:commit(profile, copy(self.overrides)); return true
  end
  function self:reset(group)
    local next = copy(self.overrides)
    if group == "all" then next = {}
    elseif groups[group] then for _,k in ipairs(groups[group]) do next[k] = nil end
    else return false, "Unknown reset scope" end
    self:commit(self.profile, next); return true
  end
  function self:divergence()
    local base = copy(defaults); for k,v in pairs(profiles[self.profile]) do base[k] = v end
    local out = {}; for k,v in pairs(self.overrides) do if v ~= base[k] then out[#out+1] = k end end
    table.sort(out); return out
  end
  return self
end
return M
