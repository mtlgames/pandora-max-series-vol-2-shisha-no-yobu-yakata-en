-- String viewer for Pandora Max Series Vol. 2: Shisha no Yobu Yakata (PS1, SLPS-02551 Rev 1).
-- From a cold boot, warps to SI01_00.DAT (LA0002, standard dialogue box), hooks VM opcode 12 0B
-- (0x8002A6C4 / 0x8002A760), rewinds the VM PC after each string so one cold boot pages through
-- any list of strings in the game's own text box, logging "TEXT <id>" for textcover.py and
-- shooting every page.
--
-- Usage (either OFFSETS inside SI01_00.DAT, or STRINGS_TSV with arbitrary hex strings):
--   python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/msgview --debugger \
--     --script tools/debug/msgview.lua --var "OFFSETS={0x6d37,0x6d8e}" --frames 4000 --sheet
--
--   python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/msgview --debugger \
--     --script tools/debug/msgview.lua --var "STRINGS_TSV='work/qa/block0.tsv'" --var "START=1" --var "COUNT=50" --frames 20000
--
-- STRINGS_TSV format (one string per line):  id<TAB>hex_bytes   (no 0x prefix, raw Shift-JIS/engine bytes without NUL)
-- Options:
--   SHOT=1 (default)  shoot every page as f<frame>.png (or m_<idx>_p<page>.png)
--   START=1           1-based start index into list
--   COUNT=nil         number of entries to show (nil = all remaining)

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
local function poke_str(a, s)
  local o = a % 0x200000
  for i = 1, #s do mem[o + i - 1] = s:byte(i) end
  mem[o + #s] = 0
end

-- Safe scratch RAM buffer between ADVMain.bin end (~0x801CF500) and stack (~0x801FFF00)
local STAGE_ADDR = 0x801E0000

-- Build item queue: each entry is { id = "...", hex = "..." } or { id = "...", off = 0x... }
local items = {}
if STRINGS_TSV then
  local f = io.open(STRINGS_TSV, "r")
  if not f then error("msgview.lua: cannot open " .. tostring(STRINGS_TSV)) end
  for line in f:lines() do
    line = line:gsub("\r$", "")
    if line ~= "" and line:sub(1, 1) ~= "#" then
      local id, hx = line:match("^([^\t]+)\t([0-9A-Fa-f]+)")
      if id and hx then
        local w,h = line:match("\t(%d+)x(%d+)$")
        items[#items + 1] = { id = id, hex = hx, width=tonumber(w), height=tonumber(h) }
      end
    end
  end
  f:close()
elseif OFFSETS then
  for _, off in ipairs(OFFSETS) do
    items[#items + 1] = { id = string.format("%X", off), off = off }
  end
elseif ID then
  items[#items + 1] = { id = string.format("%X", ID), off = ID }
else
  error("msgview.lua: pass OFFSETS={...}, ID=0x..., or STRINGS_TSV='...'")
end

local start_i = START or 1
local end_i = COUNT and math.min(#items, start_i + COUNT - 1) or #items
local cur_i = start_i
local do_shot = (SHOT == nil) or (SHOT ~= 0 and SHOT ~= false)

local function hex_to_bytes(hx)
  local out = {}
  for b in hx:gmatch("(%x%x)") do
    out[#out + 1] = tonumber(b, 16)
  end
  return out
end

-- Read a control-code-aware NUL-terminated string from RAM (0x01..0x20 skip len+1 bytes)
local function read_engine_str(addr)
  local out = {}
  local p = addr
  while #out < 4096 do
    local b = peek(p)
    if b == 0 then break end
    if b >= 1 and b <= (LATIN and 0x1f or 0x20) then
      for k = 0, b do out[#out + 1] = peek(p + k) end
      p = p + b + 1
    else
      out[#out + 1] = b
      p = p + 1
      if not LATIN or b >= 128 then
        out[#out + 1] = peek(p)
        p = p + 1
      end
    end
  end
  return out
end

-- Stage a string into STAGE_ADDR: prepend clear-window (01 08) + instant speed (02 0E 00)
-- and append wait-clear (01 06) if not already ending in a wait op, so every string pauses to be shot.
local function stage_bytes(raw)
  local buf = { 0x01, 0x08, 0x02, 0x0E, 0x00 }
  for i = 1, #raw do buf[#buf + 1] = raw[i] end
  -- Check if raw already ends with 01 05, 01 06, or 01 09
  local n = #raw
  local ends_wait = (n >= 2 and raw[n - 1] == 0x01 and (raw[n] == 0x05 or raw[n] == 0x06 or raw[n] == 0x09))
  if not ends_wait then
    buf[#buf + 1] = 0x01
    buf[#buf + 1] = 0x06
  end
  buf[#buf + 1] = 0x00
  local o = STAGE_ADDR % 0x200000
  for i = 1, #buf do mem[o + i - 1] = buf[i] end
  return STAGE_ADDR
end

local warped = false
local vm_pc_120b = nil
local vm_pc_slot = nil
local win_obj = nil
local active_id = nil
local page_num = 0
local wait_frames = 0
local pressing = false
local finished_all = false
local right, bottom, drawn = 0,0,0
if WIDTH_TEST then
  L.on_exec(0x80016a74, function()
    local r = PCSX.getRegisters().GPR.n
    if win_obj and r.s0 == win_obj+0x84 then
      local x = tonumber(r.s5)+peek(r.s2+2)
      right = math.max(right,x)
      bottom = math.max(bottom,tonumber(r.s4)+16)
      drawn = drawn+1
      if r.s2 == 0x8005e9a8 then L.log("MISSING "..active_id) end
    end
  end)
end

-- 1) Cold-boot warp to SI01_00.DAT LA0002 (standard dialogue box)
L.on_exec(0x80013038, function()
  if warped then return end
  local b = peek32(0x80076840)
  if b < 0x80000000 or peek(b + 0x41C) ~= 5 then return end
  poke_str(0x80068C68, "\\SYSD.GRP\\SI01_00.DAT")
  poke_str(0x80068C88, "LA0002")
  poke(b + 0x41C, 0)
  warped = true
  L.log("MSGVIEW_WARP frame " .. L.frame)
end)

-- 2) Capture VM PC at entry of 12 0B (0x8002A6C4)
L.on_exec(0x8002A6C4, function()
  if not warped or finished_all then return end
  local vm = peek32(0x8007598C)
  if vm < 0x80000000 then return end
  local depth = peek32(vm + 0x148)
  local slot = vm + 0x24 + depth * 4
  if not vm_pc_120b then
    vm_pc_slot = slot
    vm_pc_120b = peek32(slot) - 2  -- rewind over the 2-byte 12 0B opcode
  end
end)

-- 3) Swap string pointer at jal 0x8002B338 inside 12 0B (0x8002A760)
L.on_exec(0x8002A760, function()
  if not warped or finished_all then return end
  if cur_i > end_i then
    finished_all = true
    L.log("MSGVIEW_DONE count=" .. (end_i - start_i + 1) .. " frame " .. L.frame)
    L.stop()
    return
  end
  local r = PCSX.getRegisters()
  win_obj = r.GPR.n.s0
  local item = items[cur_i]
  local raw
  if item.hex then
    raw = hex_to_bytes(item.hex)
  else
    local vm = peek32(0x8007598C)
    local depth = peek32(vm + 0x148)
    local sbase = peek32(vm + 0x04 + depth * 4)
    raw = read_engine_str(sbase + item.off)
  end
  local ptr = stage_bytes(raw)
  r.GPR.n.a2 = ptr
  r.GPR.n.s1 = ptr
  active_id = item.id
  right,bottom,drawn=0,0,0
  page_num = 0
  wait_frames = 0
  pressing = false
  L.log("TEXT " .. active_id)
  cur_i = cur_i + 1
end)

-- 4) Rewind VM PC right before 12 0B returns (0x8002A7B0) so once this string finishes, 12 0B runs again!
L.on_exec(0x8002A7B0, function()
  if not warped or finished_all or not vm_pc_120b then return end
  local item = items[cur_i]
  if WIDTH_TEST and item and item.width then
    -- Prepend 12 01 (close) and 12 00 (open) to the looping VM command.
    -- The original 12 0B stays intact. No change to code on the disc.
    local function imm(n) return string.char(8,1,n%256,math.floor(n/256),9) end
    local seq = "\x12\x01\x08\x00\x00\x09\x12\x00"..imm(0)..imm(1)..imm(16)..imm(16)..imm(item.width)..imm(item.height)
    local vm = peek32(0x8007598C)
    local base = peek32(vm+4+peek32(vm+0x148)*4)
    local pc = vm_pc_120b - #seq
    local target = pc < 0x80000000 and base+pc or pc
    for i=1,#seq do poke(target+i-1,seq:byte(i)) end
    poke32(vm_pc_slot,pc)
  else
    poke32(vm_pc_slot, vm_pc_120b)
  end
end)

-- 5) Per-frame: keep text instant, shoot each paused page, press circle to advance
L.on_frame(function(n)
  poke(0x800765D0, 0)  -- instant text speed
  if not win_obj or finished_all or not active_id then return end
  local st = peek(win_obj + 0x84 + 0x54)
  if st == 0x82 or st == 0x83 or st == 0x84 then
    if not pressing then
      wait_frames = wait_frames + 1
      if wait_frames == 4 then
        page_num = page_num + 1
        if WIDTH_TEST then
          local w = win_obj+0x84
          local function half(p) return peek(p)+peek(p+1)*256 end
          L.log(string.format("MEASURE %s %dx%d %d %d %d",active_id,half(w+0x74),half(w+0x76),right,bottom,drawn))
          right,bottom,drawn=0,0,0
        end
        if do_shot then
          local safe_id = active_id:gsub("[^%w_%-]", "_")
          L.shot(string.format("m_%04d_%s_p%02d.png", cur_i - 1, safe_id, page_num))
        end
        L.press("circle", 5)
        L.press("-", 6)
        pressing = true
        wait_frames = 0
      end
    end
  else
    pressing = false
    wait_frames = 0
  end
end)
