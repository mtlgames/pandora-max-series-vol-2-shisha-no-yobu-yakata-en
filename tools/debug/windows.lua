-- Trace actual window setup and string draws, including reused objects.
local ram = PCSX.getMemPtr()
local function byte(p) return ram[p % 0x200000] end
local function half(p) return byte(p) + byte(p+1)*256 end
local function word(p) return half(p) + half(p+2)*65536 end
local seen = {}
if SCENE=="prologue" then
  -- Prove that both choices stay on their respective rows.
  local rows = {}
  L.on_exec(0x80016a74,function()
    local r = PCSX.getRegisters().GPR.n
    if half(r.s0+0x74)==245 and half(r.s0+0x76)==41 then
      local y=tonumber(r.s4)
      if not rows[y] then
        L.log("OPTION_ROW "..y)
        rows[y]=true
      end
    end
  end)
end
if SCENE=="name_entry" then
  local previous
  L.on_frame(function(n)
    if byte(0x801cd8e0)~=8 then return end
    local state=""
    for p=0x801cf4b8,0x801cf4cb do state=state..string.format("%02x",byte(p)) end
    if state~=previous then
      L.log("NAME "..n.." "..state)
      previous=state
    end
  end)
end
L.on_exec(0x800164ac, function()
  local r = PCSX.getRegisters().GPR.n
  L.log(string.format("WINDOW %d %08x %08x %dx%d %08x", L.frame, r.ra,r.a0,r.a1,r.a2,r.a3))
end)
L.on_exec(0x80016800, function()
  local r = PCSX.getRegisters().GPR.n
  local w,p = tonumber(r.s0),tonumber(r.s1)
  if byte(p)==0 or (half(w+0x50)~=0 and byte(p)>32) then return end
  local s = ""
  for i=0,19 do s=s..string.format("%02x",byte(p+i)) end
  local key=string.format("%08x %dx%d %08x %s",w,half(w+0x74),half(w+0x76),p,s)
  if not seen[key] then
    seen[key]=true
    L.log("DRAW "..L.frame.." "..key)
  end
end)
