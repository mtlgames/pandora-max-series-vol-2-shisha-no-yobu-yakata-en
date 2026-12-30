# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract (not started). Last build on 2026-12-31 at 02:15 AEDT was unpatched and byte-identical to the original.
- **Done:**
  - **Phase 0:** Tools fetched, hooks wired, `build.py` + `check.py` + identity test, doctor passes, `emu.py --selfcheck` passes, owner's standing answers in `docs/decisions.md`.
  - **Phase 1 (Research and recon):** Complete and documented in `docs/re/` (`disc.md`, `compression.md`, `text.md`, `scripts.md`, `graphics.md`). Verified:
    - `SLPS_025.51` is LZSS-compressed (`0x8012F464` stub -> unpacks 417,800 B to `0x8000FFF8..0x80076000`, entry `0x800133D4`, `$gp = 0x80075888`, heap `0x8008D8E0..0x801CD8E0`, overlays at `0x801CD8E0`). Identical LZSS (`0x8001CF08`) is used by 281 `.DIV`/`.ANI` files.
    - All 12 `*.GRP` + 7 `*.BIN` archives (`DCHT`, `DCHD`, `DCHO`, `DIKE`, `KINGM`, `LONE`, `DKGD`) share the `.GRP` format and are active game/minigame/Omake content. All 14 921,600 B `.BIN` files + `DUMMY.BIN` are 100% zero padding.
    - Single shared VWF text engine (`0x800164AC`, 37 self-framing control codes at `0x80015ECC`, no `Krom2RawAdd` anywhere). Native proportional widths in all 19 font `.BIN` copies across 7 archives (row-major 2bpp bitstream, 15 px height).
    - All 157 `SYSD.GRP/*.DAT` scripts follow a clean 3-section layout (bytecode + string pool + 32-byte label table) with `03 <u32>` offsets; control-code arguments can contain `0x00` (e.g. `02 0e 00`, `02 1b 00`).
    - Full graphics-text survey (`G01`..`G23` in `docs/re/graphics.md`) covering title, opening (`DCHD.BIN/OPTIM.FUS` — confirmed TIMs, not FMV), day cards, ending card, options, Omake, minigames, *Gochachiru*, and trailers; main-story `ZMV00..11.STR` have no text.
  - **Phase 2 (Debug tool):** Complete and verified (`54/54 ok`, 0 misses, 0 `SAME PICTURE`):
    - `tools/debug/warp.lua` + `tools/debug/scenes.tsv`: 51 cold-boot warps covering title, opening, options, name entry, Data Convert, load/save/in-game save, `DBGMENU.DAT`, Omake hub + Info + Fan Corners + Q&A entry + Sound Test + Completion Rate + Minigame Select + Trailer Select, all 5 minigames, Day 1/2/3 cards + all main story chapters/routes, Gaiden 1/2, *Gochachiru*, *Hyakumonogatari* menu + story 1, Good/Bad endings, `完` end card, credits roll (`ROLLFONT.BIN`), and all scripted trailers; opt-in `FAST=1` and `GOD=1`.
    - `tools/debug/save.py` + `tools/debug/save_layout.md` + `tests/test_save_editor.py`: mapped the full `PandoraBox950Sys` / `YKT0` variable schema (`0x8006059C`, 1,223 B buffer) + PS1 MC directory XOR; built game-written base (`work/saves/base.mcd`) and edited chapter/unlock saves (`day1_full.mcd`, `day2_unlocks.mcd`), all 3 proven to cold-boot load into gameplay (`--sav-flag 0x80075970=00`).
    - `tools/debug/msgview.lua`: cold-boot string viewer hooking VM opcode `12 0B` (`0x8002A6C4`/`0x8002A760`/`0x8002A7B0`), supporting both `OFFSETS={...}` and arbitrary `STRINGS_TSV='...'`, logging `TEXT <id>` and shooting every page inside the real dialogue box.
  - **Phase 3 (Identity build)** passed. `python -X utf8 tests/test_identity.py -v` verifies the BIN and CUE against `rom.sha1`, extracts into a fresh temporary directory, repacks and compares all 358,463,616 BIN bytes. The normal build matched SHA-1 `ffda78325fbda31857804212095c07020174719a`. Both test modules and the 2,600-frame cold-boot smoke test passed.
- **Next:** Extract text from the original disc. Use `docs/re/text.md` and `docs/re/scripts.md` to test byte-exact string roundtrips and full coverage of text ranges, including executable and overlay strings.
- **Not verified:** keyboard input in the PCSX-Redux window (unattended run; `--selfcheck` proves pad input only).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. When convenient, open `tools/pcsx/pcsx-redux.exe` and check it takes keyboard input.
