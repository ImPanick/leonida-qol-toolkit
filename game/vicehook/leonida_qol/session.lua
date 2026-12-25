-- Original host-authorization contract, not a ViceHook API or a player opt-in.
-- Documented ViceHook 0.16.0 has no offline-session authority. Production stays
-- unknown; only an authored harness supplies a provider until a real API exists.
local M = {}
function M.new(provider)
  provider = provider or function() return nil end
  local self = {epoch=nil,revoked=false}
  local function read()
    local ok,value=pcall(provider)
    if not ok or type(value)~="table" or value.host_reported~=true or
       value.mode~="offline_story" or math.type(value.epoch)~="integer" or value.epoch<1 then return nil end
    return value.epoch
  end
  function self:refresh()
    local epoch=read()
    local changed=self.revoked or epoch~=self.epoch
    self.epoch,self.revoked=epoch,false
    return changed
  end
  function self:allowed()
    if self.revoked then return false end
    if self.epoch==nil or read()~=self.epoch then
      if self.epoch~=nil then self.revoked=true end
      return false
    end
    return true
  end
  return self
end
return M
