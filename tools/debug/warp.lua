-- Debug warp for Pandora Max Series Vol. 2: Shisha no Yobu Yakata (PS1, SLPS-02551 Rev 1).
-- From a cold boot, intercepts the first master-mode transition (0x80013038) right after MAIN.DAT
-- initializes fonts/audio/VM, writes unlocks/flags, and jumps directly to any scene, menu, minigame,
-- bonus scenario, trailer, or ending.
--
-- Usage:
--   python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/warp --debugger \
--     --script tools/debug/warp.lua --var "SCENE='prologue'" --frames 1500 --sheet
--
-- Options (--var NAME=1):
--   FAST=1  instant text speed (0x800765D0 = 0)
--   GOD=1   max character affection (group 0x1F = 99)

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

-- Save/variable buffer base pointer in RAM: *(u32*)0x80076840 (size 0x4C7)
-- Schema byte offsets (verified from 0x8006059C):
--   group 0x04 (1024 story/unlock bits): +0x08A
--   group 0x1F (12 affection i8s):       +0x10A
--   group 0xE6 (master mode 0..10):      +0x41C
--   group 0xE7 (1024 completion bits):   +0x41D
--   group 0xE9 (16 system bits):         +0x49D
--   group 0xEA (16 system bits):         +0x49F
-- Group 0xE1 (u32 array in RAM):        0x80068D28 + idx*4
-- Next script path / label buffers:     0x80068C68 / 0x80068C88
local function var_buf() return peek32(0x80076840) end
local function set_bit(base_off, idx)
  local b = var_buf()
  if b < 0x80000000 then return end
  local a = b + base_off + math.floor(idx / 8)
  local bit = 2 ^ (idx % 8)
  local cur = peek(a)
  if math.floor(cur / bit) % 2 == 0 then poke(a, cur + bit) end
end
local function clr_bit_addr(addr, bit)
  local cur = peek(addr)
  if math.floor(cur / bit) % 2 == 1 then poke(addr, cur - bit) end
end
local function set_e1(idx, val) poke32(0x80068D28 + idx * 4, val) end
local function set_mode(m)
  local b = var_buf()
  if b >= 0x80000000 then poke(b + 0x41C, m) end
end

local function unlock_all()
  local b = var_buf()
  if b < 0x80000000 then return end
  -- Minigames & Omake unlocks (0x800124C4..0x8001257C, 0x80012800..0x800128BC)
  for _, idx in ipairs({0x2bc, 0x2bd, 0x2be, 0x2bf, 0x2ca, 0x2cb, 0x384}) do
    set_bit(0x08A, idx)
  end
  -- Item flags (group 0x04 300..308 + group 0xE9 0..10 = all 11 ADVMAIN inventory items)
  for idx = 300, 308 do set_bit(0x08A, idx) end
  for idx = 0, 10 do set_bit(0x49D, idx) end
  -- Completion bits so Completion Rate screen shows nonzero progress (override with COMP_BITS=N)
  local cbits = COMP_BITS ~= nil and COMP_BITS or 121
  for i = 0, 1023 do
    if i < cbits then
      set_bit(0x41D, i)
    else
      clr_bit_addr(b + 0x41D + math.floor(i / 8), 2 ^ (i % 8))
    end
  end
  -- System flags: Omake + Continue unlocked
  set_bit(0x49F, 1)
  set_bit(0x49F, 2)
end

-- Shift-JIS label byte strings (hex escapes so UTF-8 Lua stays exact)
local SJIS = {
  MAIN_LOAD   = "\x83\x8d\x81\x5b\x83\x68\x8f\x88\x97\x9d",             -- ロード処理
  MAIN_CHILL  = "\x82\xb2\x82\xbf\x82\xe1\x82\xbf\x82\xe9",             -- ごちゃちる
  MAIN_MG0    = "\x90\x5f\x8c\x6f\x90\x8a\x8e\xe3",                     -- 神経衰弱
  MAIN_MG1    = "\x83\x89\x83\x58\x83\x67\x83\x8f\x83\x93",             -- ラストワン
  MAIN_MG2    = "\x82\x50\x82\x54\x83\x70\x83\x59\x83\x8b",             -- １５パズル
  MAIN_MG3    = "\x89\xa4\x97\x6c\x82\xcc\x8c\x8b\x8d\xa5",             -- 王様の結婚
  MAIN_MG4    = "\x83\x89\x83\x58\x83\x67\x83\x8f\x83\x93DKG",          -- ラストワンDKG
  MAIN_GAID1  = "GAIDEN1",
  MAIN_GAID2  = "GAIDEN2",
  MAIN_HYAKU  = "HYAKU",
  DBGMENU     = "\x83\x66\x83\x6f\x83\x62\x83\x4f\x83\x81\x83\x6a\x83\x85\x81\x5b", -- デバッグメニュー
  HY_STORY    = "\x95\x53\x90\xe6\x93\xaa",                             -- 百先頭
  YOKOKU_TOP  = "\x97\x5c\x8d\x90\x90\xe6\x93\xaa",                     -- 予告先頭
}

-- PROJECT 2: Scene table
local SCENES = {
  -- Mode 5 hubs (Title / Opening / Options / Omake / Minigame Select)
  title            = { kind = "mode5", s4 = 1, unlock = true },
  opening          = { kind = "mode5", s4 = 5 },
  omake            = { kind = "mode5", s4 = 2, unlock = true },
  omake_info       = { kind = "mode5", s4 = 2, omake_s1 = 2, unlock = true },
  omake_info_corners = { kind = "mode5", s4 = 2, omake_s1 = 2, unlock = true,
                         press = { {240, "-"}, {6, "circle"}, {60, "-"} } },
  omake_info_qa    = { kind = "mode5", s4 = 2, omake_s1 = 2, unlock = true,
                       press = { {420, "-"}, {6, "down"}, {45, "-"}, {6, "circle"}, {120, "-"}, {6, "circle"}, {60, "-"} } },
  sound_test       = { kind = "mode5", s4 = 2, omake_s1 = 3, unlock = true },
  completion       = { kind = "mode5", s4 = 2, omake_s1 = 6, unlock = true },
  options          = { kind = "mode5", s4 = 3, unlock = true },
  minigame_menu    = { kind = "mode5", s4 = 4, unlock = true },
  -- Mode 4 Trailers
  trailer_menu     = { kind = "mode4", unlock = true },
  trailer_dkg      = { kind = "mode4", trailer_s0 = 0, unlock = true },
  trailer_rubbish  = { kind = "mode4", trailer_s0 = 1, unlock = true },
  trailer_risutora = { kind = "mode4", trailer_s0 = 2, unlock = true },
  trailer_catch    = { kind = "mode4", trailer_s0 = 3, unlock = true },
  trailer_yami     = { kind = "mode4", trailer_s0 = 4, unlock = true },
  trailer_risutora_slides = { kind = "mode4", trailer_s0 = 3, dkgd_fn = 0x801D29C0, unlock = true },
  trailer_dkg_slides      = { kind = "mode4", trailer_s0 = 3, dkgd_fn = 0x801D63D4, unlock = true },
  -- Mode 2 Name entry
  name_entry       = { kind = "mode2" },
  -- Minigames (via MAIN.DAT dispatch so opponent/return vars initialize cleanly)
  mg_concentration = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_MG0, unlock = true },
  mg_lastone       = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_MG1, unlock = true },
  mg_15puzzle      = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_MG2, unlock = true },
  mg_kingsmarriage = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_MG3, unlock = true },
  mg_lastone_dkg   = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_MG4, unlock = true },
  -- System / Debug / Save-Load / Data Convert
  data_convert     = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "LA0001" },
  dbg_menu         = { kind = "dat", path = "\\SYSD.GRP\\DBGMENU.DAT", label = SJIS.DBGMENU },
  load_menu        = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_LOAD },
  save_menu        = { kind = "dat", path = "\\SYSD.GRP\\ENDING.DAT", label = "SAVEMENU" },
  -- Main story chapters
  prologue         = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "LA0002", unlock = true },
  stress_inventory = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "LA0002", unlock = true, inv = true },
  ingame_save      = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "LA0002", unlock = true,
                       press = { {240, "-"}, {6, "triangle"}, {45, "-"} } },
  ch1_station      = { kind = "dat", path = "\\SYSD.GRP\\SI01_01.DAT", label = "LA1001" },
  day1_card        = { kind = "dat", path = "\\SYSD.GRP\\SI01_01.DAT", label = "LA1001" },
  ch1_mansion      = { kind = "dat", path = "\\SYSD.GRP\\SI01_02.DAT", label = "LA1X02" },
  ch1_explore      = { kind = "dat", path = "\\SYSD.GRP\\SI01_03.DAT", label = "LA1013" },
  ch1_dinner       = { kind = "dat", path = "\\SYSD.GRP\\SI01_04.DAT", label = "LA1016" },
  ch1_night        = { kind = "dat", path = "\\SYSD.GRP\\SI01_05.DAT", label = "LA1026" },
  day2_card        = { kind = "dat", path = "\\SYSD.GRP\\SI02_00.DAT", label = "LA2001" },
  ch2_start        = { kind = "dat", path = "\\SYSD.GRP\\SI02_00.DAT", label = "LA2001" },
  ch2_search       = { kind = "dat", path = "\\SYSD.GRP\\SI02_02.DAT", label = "LA2017" },
  day3_card        = { kind = "dat", path = "\\SYSD.GRP\\SI03_00.DAT", label = "LA3001" },
  ch3_start        = { kind = "dat", path = "\\SYSD.GRP\\SI03_00.DAT", label = "LA3001" },
  ch3_climax       = { kind = "dat", path = "\\SYSD.GRP\\SI03_04.DAT", label = "LA3047" },
  ch4_ending_a     = { kind = "dat", path = "\\SYSD.GRP\\SI04_00.DAT", label = "LA3059EE" },
  ch4_ending_b     = { kind = "dat", path = "\\SYSD.GRP\\SI04_04.DAT", label = "LA3068B" },
  ch4_ending_c     = { kind = "dat", path = "\\SYSD.GRP\\SI04_09.DAT", label = "LA9119" },
  -- Bonus scenarios & Hyakumonogatari
  gaiden1          = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_GAID1, unlock = true },
  gaiden2          = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_GAID2, unlock = true },
  gochachiru       = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_CHILL, unlock = true },
  gochachiru_p2    = { kind = "dat", path = "\\SYSD.GRP\\TI04_00.DAT", label = "LABEL0002", unlock = true },
  gochachiru_p3    = { kind = "dat", path = "\\SYSD.GRP\\TI04_00.DAT", label = "LABEL0003", unlock = true },
  gochachiru_p4    = { kind = "dat", path = "\\SYSD.GRP\\TI04_00.DAT", label = "LABEL0004", unlock = true },
  sign_station     = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "0010_B", unlock = true },
  sign_glorious_sepia = { kind = "dat", path = "\\SYSD.GRP\\SI01_00.DAT", label = "LA0002A", unlock = true },
  sign_glorious_color = { kind = "dat", path = "\\SYSD.GRP\\SI04_07.DAT", label = "LA8016", unlock = true },
  hyakumonogatari  = { kind = "dat", path = "\\SYSD.GRP\\MAIN.DAT", label = SJIS.MAIN_HYAKU, unlock = true },
  hyaku_story1     = { kind = "dat", path = "\\SYSD.GRP\\HY01AITA.DAT", label = SJIS.HY_STORY, unlock = true },
  -- Endings, The End card, Credits, Shisha Trailer
  ending_good      = { kind = "dat", path = "\\SYSD.GRP\\ENDING.DAT", label = "ENDING" },
  ending_bad       = { kind = "dat", path = "\\SYSD.GRP\\ENDING.DAT", label = "BADEND" },
  ending_kann      = { kind = "dat", path = "\\SYSD.GRP\\ENDING.DAT", label = "KANN" },
  credits          = { kind = "dat", path = "\\SYSD.GRP\\ENDING.DAT", label = "STAFF" },
  trailer_shisha   = { kind = "dat", path = "\\SYSD.GRP\\SISYA_Y.DAT", label = SJIS.YOKOKU_TOP },
}

-- PROJECT 4: opt-in cheats
local function cheats()
  if FAST then poke(0x800765D0, 0) end
  if GOD then
    local b = var_buf()
    if b >= 0x80000000 then
      for i = 0, 11 do poke(b + 0x10A + i, 99) end
    end
  end
end

local warped = SCENE == nil or SCENE == ""
local cfg = not warped and SCENES[SCENE] or nil
if not warped and not cfg then error("warp.lua: no scene " .. tostring(SCENE)) end
local sub_done = false
local press_queued = false

-- Register exec hooks at script load (only when SCENE is given, so --sav-cases runs without --debugger)
if not warped then
  -- Hook A: Master mode loop 0x80013038 (fires once MAIN.DAT finishes boot init and requests mode 5)
  L.on_exec(0x80013038, function()
    if warped then return end
    local b = var_buf()
    if b < 0x80000000 then return end
    if peek(b + 0x41C) ~= 5 then return end
    if cfg.unlock then unlock_all() end
    -- Enable script-index tracking (0x80075894) by clearing bit 1 of 0x80075970
    clr_bit_addr(0x80075970, 2)
    if cfg.kind == "mode5" then
      set_mode(5)
      set_e1(0x34, cfg.s4)
      set_e1(0x35, 0x3c)
      if cfg.omake_s1 ~= nil then
        -- Patch jal 0x801CFDE8 at 0x800125AC -> addiu $v0, $zero, omake_s1
        poke32(0x800125AC, 0x24020000 + cfg.omake_s1)
        PCSX.invalidateCache()
      end
    elseif cfg.kind == "mode4" then
      set_mode(4)
      if cfg.trailer_s0 ~= nil then
        -- Patch jal 0x801D3FA0 at 0x80012BB0 -> addiu $v0, $zero, trailer_s0
        poke32(0x80012BB0, 0x24020000 + cfg.trailer_s0)
        if cfg.dkgd_fn ~= nil then
          -- Patch jal 0x801CFA14 at 0x80012D88 -> jal dkgd_fn
          poke32(0x80012D88, 0x0C000000 + math.floor((cfg.dkgd_fn % 0x10000000) / 4))
        end
        PCSX.invalidateCache()
      end
    elseif cfg.kind == "mode2" then
      set_e1(0x32, 0)
      set_e1(0x33, 0)
      set_mode(2)
    elseif cfg.kind == "dat" then
      poke_str(0x80068C68, cfg.path)
      poke_str(0x80068C88, cfg.label)
      set_mode(0)
    end
    warped = true
    L.log("WARP " .. SCENE .. " frame " .. L.frame)
  end)

  -- Keep script-index tracking (0x80075894) enabled even when scripts like Gochachiru run 01 83
  L.on_exec(0x8002A028, function()
    if warped then clr_bit_addr(0x80075970, 2) end
  end)

  -- Restore original jal after our one-shot Omake / Trailer submenu override executes
  if cfg.omake_s1 ~= nil then
    L.on_exec(0x800125B4, function()
      if sub_done or not warped then return end
      poke32(0x800125AC, 0x0C073F7A)
      PCSX.invalidateCache()
      sub_done = true
      L.log("WARP_SUB omake_s1=" .. cfg.omake_s1 .. " frame " .. L.frame)
    end)
  end

  if cfg.trailer_s0 ~= nil then
    L.on_exec(0x80012BB8, function()
      if sub_done or not warped then return end
      poke32(0x80012BB0, 0x0C074FE8)
      PCSX.invalidateCache()
      sub_done = true
      L.log("WARP_SUB trailer_s0=" .. cfg.trailer_s0 .. " frame " .. L.frame)
    end)
  end

  if cfg.dkgd_fn ~= nil then
    L.on_exec(0x80012D90, function()
      if not warped then return end
      poke32(0x80012D88, 0x0C073E85)
      PCSX.invalidateCache()
    end)
  end
end

local last
L.on_frame(function(n)
  cheats()
  if warped and cfg and cfg.inv then
    local v = peek(0x8007596C)
    if math.floor(v / 64) % 2 == 0 then poke(0x8007596C, v + 64) end
  end
  if warped and cfg and cfg.press and not press_queued then
    press_queued = true
    for _, step in ipairs(cfg.press) do
      L.press(step[2], step[1])
    end
  end
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
