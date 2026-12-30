# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| `disc.md` | disc layout, `.GRP` archives, `ROTENTRY.BIN`, `.PCK`, `.STR`, RAM map & free space | verified (disassembly + identity test + byte scans) |
| `compression.md` | Pandora Box 32-bit bitstream LZSS (`SLPS_025.51` stub & `0x8001CF08`), type-1 MDEC `.DIV` | verified (byte-exact EXE unpack + 281 `.DIV`/`.ANI` decodes) |
| `text.md` | shared VWF text engine (`0x800164AC`), encoding, 37 control codes, `FONT.GRP` (19 copies), full text inventory | verified (disassembly + 6,579 glyphs decoded + live shot match) |
| `marker.md` | Phase 5 Latin patch, display groups, marker IDs, keyboard and pixel budgets | checked with `tools/marker_check.py` |
| `scripts.md` | `SYSD.GRP` `.DAT` 3-section layout, VM opcodes & `0x03 <u32>` pointers, `DBGMENU.DAT` Phase 2 lead | verified (disassembly + 157/157 `.DAT` scan) |
| `graphics.md` | `.TIM`, `.FUS`/`.SFS`, `.DIV`/`.ANI` specs and full Phase 1 graphics-text survey (`G01`..`G23`) | verified (1,584 PNGs decoded + visually inspected + STR OCR) |
