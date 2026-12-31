# Pandora Max Series Vol. 2: Shisha no Yobu Yakata (PS1, SLPS-02551, Rev 1) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: SKILL.md in the folder `python tools/skill.py` prints). Read it before ROM, text or QA work.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py`  -> `build/shisha_en.bin` + `.cue` (identity by default, add `--marker` for Phase 5, see `docs/re/marker.md`)
- Width:    `python -X utf8 tools/marker_check.py` (rebuild, extract, cold boots, width probes and boxes)
- Check:    `python -X utf8 tools/check.py`  (every test module in `tests/`, in parallel; the pre-commit hook runs this)
- Script:   `python -X utf8 tools/translate_check.py` (phase 6 gate: script lint + story verdicts + graphics); `tools/batches.py lint|fix FILE`, `tools/story_review.py` (Codex, changed chapters only)
- Graphics: `python -X utf8 tools/gfx.py make GROUP`, then `check [GROUP]` (specs `gfx/<group>.json`, wording `docs/gfx-text.md`); trailer movies: `tools/movies.py make|check` (`gfx/movies.json`)
- Extract:  `python -X utf8 tools/extract.py --audit work/re/data.jsonl` (fills missing script files only; see `docs/re/text.md`)
- Smoke:    `python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/smoke --frames 2600 --smoke`
- States:   `python -X utf8 tools/skill.py scene_states.py regen tools/debug/scenes.tsv --rom build/shisha_en.cue --warp tools/debug/warp.lua --out work/states --jobs 4 --debugger --resume --sav-cases "work/saves/*.mcd" --sav-route "1000 -;6 start;120 -;6 start;900 -;6 down;40 -;6 circle;360 -;6 circle;360 -;6 up;30 -;6 circle;240 -;6 circle;800 -;6 circle;600 -" --sav-flag 0x80075970=00`
- Viewer:   `python -X utf8 tools/skill.py emu.py build/shisha_en.cue --out work/qa/msgview --debugger --script tools/debug/msgview.lua --var "STRINGS_TSV='...'" --frames 20000` (or `--var "OFFSETS={0x7ab0,...}"`)
- Save ed:  `python -X utf8 tools/debug/save.py edit work/saves/base.mcd <out.mcd> --chapter <prologue|day1|day2|day3> --unlock-all` (map: `tools/debug/save_layout.md`)
- Release:  `python -X utf8 tools/release.py --version X.Y`  (gate + xdelta patch + re-apply + audit + zip; never publish without the user)
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable files; `--yes` deletes)
- Hook setup in a fresh clone: `git config core.hooksPath tools/hooks`

## Paths
- Original disc: `rom/Pandora Max Series Vol. 2 - Shisha no Yobu Yakata (Japan) (Rev 1).bin` + `.cue` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Unpacked by the build to `work/disc/tree/`.
- Tools (gitignored, `python -X utf8 tools/skill.py fetch_emu.py <pcsx|psx-bios|mkpsxiso|armips|xdelta3>`): PCSX-Redux QA fork `qa-3` in `tools/pcsx/`, BIOS `tools/bios/scph5500.bin`, mkpsxiso 2.30, armips v0.11.0, xdelta3 v3.1.0. URLs in each `SOURCE.txt`.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (from phase 4). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the plugin's `translate-retro-game:<type>` (translator, reviewer, visual-qa, playtester, graphics; `.codex/agents/`, `.opencode/agents/` elsewhere), never general-purpose. Independent reviews: codex through `review_agent.py`.
- The machine is shared: emu.py queues for an emulator slot (a long wait is normal; run it in the background), don't raise `EMU_SLOTS`. Stop only processes you started, by PID.
- Never pipe `emu.py` (the guard blocks it): redirect to a log and read the exit code.
- The user's decisions: `docs/decisions.md`. Read it before asking anything; add new rulings the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, update `docs/status.md`.
- Never run `gh release create` or change the repo's visibility.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
