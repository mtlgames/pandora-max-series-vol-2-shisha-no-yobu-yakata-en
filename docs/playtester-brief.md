# Playtester brief - Shisha no Yobu Yakata (PS1)

You play a translated build turn by turn and report what a player would trip over. Play only: no edits to the
repo, no git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, so it survives if your run stops early; then return the whole report
as your final message. If the write is refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM (`build/shisha_en.cue`), a session dir of your own (`work/playtest/<name>`, already initialized at step `0000`),
  and a goal ("play through Day 1...").
- Turn budget (default 45 calls). Stop at the goal or the budget, whichever comes first.
- Genre notes from this file's last section, and `glossary.md` for names.
- `docs/bugs.md` if it exists: known bugs. Don't report an open one again; do report a ticked one that is back.

## The loop
```
python -X utf8 tools/skill.py play.py SESSION circle                             # confirm / advance text, wait 60 frames
python -X utf8 tools/skill.py play.py SESSION circle circle circle --gap 120 --every 45   # cutscene: several pages, sheets
python -X utf8 tools/skill.py play.py SESSION down circle --gap 35 --wait 90     # menu navigation
python -X utf8 tools/skill.py play.py SESSION --wait 180                         # just wait for fade / card / typing
python -X utf8 tools/skill.py play.py SESSION --back 2                           # undo 2 steps (wrong choice, stuck)
```
Each call prints one PNG path (and contact sheet paths first when `--every` is used). Read the PNG(s), then decide
the next press. Never read a PNG in the same batch of tool calls as the command that makes it.

- PS1 button names: `circle`, `cross`, `square`, `triangle`, `up`, `down`, `left`, `right`, `start`, `select`,
  `l1`, `r1`, `l2`, `r2`.
- One to four presses per call. Batch presses only on a screen you understand (advancing linear dialogue or moving
  to a known menu item); on a new screen or choice, press once and look.
- Typed text: if a box is still filling, call again with `--wait 90` or press `circle` once to finish/advance.
- Long dialogue: batch `circle` presses with `--gap 120` (or `150` for long pages) and `--every 45` so no page goes
  unread. Read every contact sheet printed. Size the batch conservatively so extra presses do not blindly pick a
  choice or menu default; if they do, `--back 1` and step carefully.
- `--back` reuses step numbers and overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row after different inputs): try `circle`, `cross`, `start`, then `--back` and
  take another path. Note it in the report if a real player would get stuck too.

## Watch for (each shot)
- Japanese left on screen (exception: the main Japanese logo `死者の呼ぶ館` is intentionally kept Japanese per D5,
  and `.STR` promo movies display English runtime captions over original video);
- garbage or missing glyphs; text clipped by or spilling out of its box; a line cut mid-word, a page ending
  mid-sentence, an empty box where text belongs;
- English that reads wrong: typos, a name that differs from `glossary.md` (note: if you entered a custom player name
  in Name Entry, check that the custom name renders cleanly wherever `{given:00}` / `{family:00}` appears!), a menu
  label that doesn't say what the option does, a choice whose answer doesn't match the question;
- freezes, black screens, a cursor that doesn't move, input that does nothing.

## Genre notes (Shisha no Yobu Yakata, PS1 horror visual novel)
- **Confirm / advance text:** `circle`.
- **Cancel / back out of menu:** `cross`.
- **Title / Opening:** `start` skips the opening logo/intro straight to the Title screen. Title options (top to
  bottom): New Game, Load Game, Omake (if unlocked), Options (and Continue if unlocked).
- **Name Entry:** D-pad moves cursor on the character grid; `circle` enters a letter; `cross` deletes; `r2` / `l2`
  switch between uppercase/lowercase/symbols; `square` switches between Given Name and Family Name; `start` finishes
  and opens the confirmation prompt (`circle` to confirm).
- **In-game ADV controls:**
  - `circle`: advance text / confirm choice.
  - `triangle`: open the in-game pause/save menu (Save, Load, Options, Return to Title, etc.).
  - `r1` (hold, e.g. `"r1*90"`): display the Inventory overlay ("Items Held:").
  - `l1` or `up` (at a page wait): open text backlog (`cross` to close).
  - `cross`: hide/show text window during dialogue.
- **Choices:** D-pad `up`/`down` highlights choices, `circle` selects.
- **Menus & Omake:** Once per new menu, test navigating entries, open a few sub-screens (Options toggles, Save/Load
  menu, Inventory, Backlog, Omake submenus/minigames), and back out with `cross`.

## Report
### Route
What you reached, steps used, last step number (so the controller can resume from `SESSION/NNNN.sstate`).
### Issues
Most severe first, one checklist line each (the controller files them with `play.py --export`):
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`. Cite the step whose shot shows it
(`step 0038-0050` for a range). Severity: `blocker` (freeze, can't progress), `text` (Japanese, overflow, garbage,
wrong name), `wording` (reads badly, misleading).
If you found no real issues, write `None.` under `### Issues`.
### Notes
Controls and screens learned, and what you verified cleanly.
