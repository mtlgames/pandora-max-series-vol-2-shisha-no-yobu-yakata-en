-- Trigger the game's own SDK emergency message path once, in RAM only.
local ram = PCSX.getMemPtr()
local fired = false
L.on_exec(0x80013038,function()
  if fired then return end
  fired = true
  local function word(p,v)
    for j=0,3 do ram[p+j]=math.floor(v/256^j)%256 end
  end
  -- branch through a temporary call stub. Leave the game in the diagnostic loop.
  word(0x13040,0x3c048001)
  word(0x13044,0x2484008c)
  word(0x13048,0x0c00f48a)
  word(0x1304c,0)
  word(0x13050,0x1000ffff)
  word(0x13054,0)
  PCSX.invalidateCache()
  L.log("DIAGNOSTIC "..L.frame)
end)
