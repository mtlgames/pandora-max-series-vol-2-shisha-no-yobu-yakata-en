# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (not started beyond a first look). Last build: unpatched, byte-identical to the original (2026-12-31).
- **Done:** phase 0. Tools fetched, hooks wired, `build.py` + `check.py` + identity test, doctor passes, `emu.py --selfcheck`
  passes on the original (boot, pad input, Lua), in-session guard canary blocked, owner's standing answers in `docs/decisions.md`.
- **Next:** phase 1, from `docs/re/disc.md` (`.GRP` archive format, where the text probably is). Decode `SYSD.GRP`/`DATA.GRP`
  entries and the fonts; find encoding, control codes, pointers, free space; survey every graphics text (stills, movies,
  `.ANI`/`.DIV`/`.TIM`); check whether the demo/minigame files are reachable. Web search found no earlier English patch;
  no story or character source looked up yet.
- **Phase 3** is as good as done: `tests/test_identity.py` passes. Set its check and flip it when its turn comes.
- **Not verified:** keyboard input in the PCSX-Redux window. An unattended run can't give the window focus on a shared machine;
  `--selfcheck` proves pad input only. No `tools/emu-config/` for the same reason: the GUI was never opened.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. When convenient, open `tools/pcsx/pcsx-redux.exe` and check it takes keyboard input.
