-- Live text-coverage logger for PCSX-Redux tours (pairs with build/strings.tsv).
-- Hooks window open (0x800164AC, a3), string set (0x800159C8, a1), and VM 12 0B (0x8002A760, a2),
-- mapping EXE, OVERLAY.GRP, and SYSD.GRP string pointers to the exact hex_id in build/strings.tsv
-- and logging "TEXT <HEX8>" once per unique string per run.
--
-- Also optionally dumps a choice/centered screenshot when LOG_ONLY is not set.

local mem = PCSX.getMemPtr()
local function peek(a) return mem[a % 0x200000] end
local function peek32(a)
  local o = a % 0x200000
  return mem[o] + mem[o+1]*256 + mem[o+2]*65536 + mem[o+3]*16777216
end

local seen = {}
local function record(p)
  if p == nil or p < 0x80010000 or p >= 0x80200000 then return end
  local hid = nil
  if p < 0x80090000 then
    hid = p
  elseif p >= 0x801CD8E0 and p < 0x801F0000 then
    local ovl = peek(0x801CD8E0)
    local off = p - 0x801CD8E0
    if ovl > 0 and off < 0x10000 then
      hid = 0x20000000 + ovl * 0x10000 + off
    end
  else
    local vm = peek32(0x8007598C)
    if vm >= 0x80000000 and vm < 0x80200000 then
      local depth = peek32(vm + 0x148)
      if depth < 8 then
        local sbase = peek32(vm + 4 + depth * 4)
        if sbase >= 0x80000000 and p >= sbase and p - sbase < 0x40000 then
          local fidx = peek(0x80075894)
          hid = 0x10000000 + fidx * 0x40000 + (p - sbase)
        end
      end
    end
  end
  if hid and not seen[hid] then
    seen[hid] = true
    L.log(string.format("TEXT %08X", hid))
  end
end

-- Window init: a3 = initial string pointer
L.on_exec(0x800164AC, function()
  record(tonumber(PCSX.getRegisters().GPR.n.a3))
end)

-- Set window text: a1 = string pointer
L.on_exec(0x800159C8, function()
  record(tonumber(PCSX.getRegisters().GPR.n.a1))
end)

-- VM opcode 12 0B: a2 = script dialogue/choice string pointer
L.on_exec(0x8002A760, function()
  record(tonumber(PCSX.getRegisters().GPR.n.a2))
end)

-- NAME.BIN keyboard rows (18 rows at 0x801CF046..0x801CF2B2) are copied into a scratch buffer
-- before calling 0x800164AC, so watch direct reads of their first bytes during name_entry.
if SCENE == "name_entry" then
  local kb_offs = {
    0x1766, 0x178A, 0x17AE, 0x17D2, 0x17F6, 0x181A,
    0x1842, 0x1866, 0x188A, 0x18AE, 0x18D2, 0x18F6,
    0x191E, 0x1942, 0x1966, 0x198A, 0x19AE, 0x19D2,
  }
  for _, off in ipairs(kb_offs) do
    local a = 0x801CD8E0 + off
    L.on_read(a, a, function()
      if peek(0x801CD8E0) == 8 then record(a) end
    end)
  end
end
