-- Cold-boot trailer movie overlay verifier (DKG.STR / RISUTORA.STR).
-- Warps straight to trailer_s0 (0=DKG.STR, 2=RISUTORA.STR), watches MOV_STATE (0x8008DE00),
-- logs overlay load and captures PNGs at exact 0-based video frame numbers in FRAMES.
--
-- Example:
--   python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/mov_dkg --debugger \
--     --script tools/debug/movie_probe.lua --var "TRAILER=0" --var "FRAMES={0,15,250,2974,2975,2985,3655}" --frames 18000

local mem = PCSX.getMemPtr()
local function peek(a) return mem[a % 0x200000] end
local function poke(a, v) mem[a % 0x200000] = v % 256 end
local function peek32(a)
  local o = a % 0x200000
  return mem[o] + mem[o+1]*256 + mem[o+2]*65536 + mem[o+3]*16777216
end
local function poke32(a, v)
  local o = a % 0x200000
  mem[o] = v % 256
  mem[o+1] = math.floor(v / 256) % 256
  mem[o+2] = math.floor(v / 65536) % 256
  mem[o+3] = math.floor(v / 16777216) % 256
end

local trailer_s0 = TRAILER or 0
local targets = {}
for _, f in ipairs(SHOT_FRAMES or {0, 15}) do
  targets[#targets + 1] = f
end
table.sort(targets)
local next_idx = 1
local remaining = #targets

local warped = false
local sub_done = false
local pending_shot = nil
local logged_open = false
local last_fv = -1

L.on_exec(0x80013038, function()
  if warped then return end
  local b = peek32(0x80076840)
  if b < 0x80000000 or peek(b + 0x41C) ~= 5 then return end
  poke(b + 0x41C, 4) -- mode 4: trailers
  poke32(0x80012BB0, 0x24020000 + trailer_s0)
  PCSX.invalidateCache()
  warped = true
  L.log("MOV_WARP trailer_s0=" .. trailer_s0 .. " frame " .. L.frame)
end)

L.on_exec(0x80012BB8, function()
  if sub_done or not warped then return end
  poke32(0x80012BB0, 0x0C074FE8)
  PCSX.invalidateCache()
  sub_done = true
end)

-- Right after PutDispEnv(a0) at 0x80017DFC
L.on_exec(0x80017E04, function()
  if not warped then return end
  local ovl = peek32(0x8008DE00)
  local strip = peek32(0x8008DE04)
  local fv = peek32(0x8008DE10)
  if fv >= 0x80000000 then return end -- -1
  last_fv = fv
  if not logged_open then
    logged_open = true
    L.log(string.format("MOV_START ovl=0x%08x strip=0x%08x first_frame=%d emu=%d", ovl, strip, fv, L.frame))
  end
  if next_idx <= #targets and fv >= targets[next_idx] then
    next_idx = next_idx + 1
    pending_shot = fv
    L.log(string.format("MOV_HIT video_frame=%d ovl=0x%08x emu=%d", fv, ovl, L.frame))
  end
end)

-- Movie exit
L.on_exec(0x80017FD4, function()
  if not warped or not logged_open then return end
  L.log(string.format("MOV_END last_frame=%d remaining=%d emu=%d", last_fv, remaining, L.frame))
  L.shot(string.format("mov_last_%04d.png", last_fv))
  L.stop()
end)

L.on_frame(function(n)
  if pending_shot ~= nil then
    local f = pending_shot
    pending_shot = nil
    L.shot(string.format("mov_%04d.png", f))
    remaining = remaining - 1
    if remaining <= 0 then
      L.log("MOV_ALL_DONE emu=" .. n)
      L.stop()
    end
  end
end)
