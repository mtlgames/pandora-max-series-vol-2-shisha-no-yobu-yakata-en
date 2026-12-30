# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (not started; Phase 1 recon complete). Last build: unpatched, byte-identical to the original (2026-12-31).
- **Done:**
  - **Phase 0:** Tools fetched, hooks wired, `build.py` + `check.py` + identity test, doctor passes, `emu.py --selfcheck` passes, owner's standing answers in `docs/decisions.md`.
  - **Phase 1 (Research and recon):** Complete and documented in `docs/re/` (`disc.md`, `compression.md`, `text.md`, `scripts.md`, `graphics.md`). Verified:
    - `SLPS_025.51` is LZSS-compressed (`0x8012F464` stub -> unpacks 417,800 B to `0x8000FFF8..0x80076000`, entry `0x800133D4`, `$gp = 0x80075888`, heap `0x8008D8E0..0x801CD8E0`, overlays at `0x801CD8E0`). Identical LZSS (`0x8001CF08`) is used by 281 `.DIV`/`.ANI` files.
    - All 12 `*.GRP` + 7 `*.BIN` archives (`DCHT`, `DCHD`, `DCHO`, `DIKE`, `KINGM`, `LONE`, `DKGD`) share the `.GRP` format and are active game/minigame/Omake content. All 14 921,600 B `.BIN` files + `DUMMY.BIN` are 100% zero padding.
    - Single shared VWF text engine (`0x800164AC`, 37 self-framing control codes at `0x80015ECC`, no `Krom2RawAdd` anywhere). Native proportional widths in all 19 font `.BIN` copies across 7 archives (row-major 2bpp bitstream, 15 px height).
    - All 157 `SYSD.GRP/*.DAT` scripts follow a clean 3-section layout (bytecode + string pool + 32-byte label table) with `03 <u32>` offsets; control-code arguments can contain `0x00` (e.g. `02 0e 00`, `02 1b 00`).
    - Full graphics-text survey (`G01`..`G23` in `docs/re/graphics.md`) covering title, opening (`DCHD.BIN/OPTIM.FUS` — confirmed TIMs, not FMV), day cards, ending card, options, Omake, minigames, *Gochachiru*, and trailers; main-story `ZMV00..11.STR` have no text.
- **Next:** Phase 2 — build the debug tool (`tools/debug/scenes.tsv` + Lua warp script + string viewer) using `SYSD.GRP/DBGMENU.DAT` / `MAIN.DAT` label jump (`0x031A`) / VM state (`*(u32*)0x8007598C`) to reach every scene, ending, minigame, and Omake screen from a cold boot via `scene_states.py regen`.
- **Phase 3** is as good as done: `tests/test_identity.py` passes. Set its check and flip it when its turn comes.
- **Not verified:** keyboard input in the PCSX-Redux window (unattended run; `--selfcheck` proves pad input only).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. When convenient, open `tools/pcsx/pcsx-redux.exe` and check it takes keyboard input.
