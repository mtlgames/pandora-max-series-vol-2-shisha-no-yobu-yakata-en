# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D9 come from the owner's standing answers in the harness prompt (one-shot unattended run).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-31 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first) |
| D2 | 2026-12-31 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-31 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-31 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work before shortening |
| D5 | 2026-12-31 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). The Japanese logo stays only if it has no official English version |
| D6 | 2026-12-31 | Specs and plans | need approval, pre-approved | Pre-approved, every checkpoint too: decide with sensible defaults and keep going |
| D7 | 2026-12-31 | Existing saves | yes, none | None provided; build the debug tool as usual |
| D8 | 2026-12-31 | Independent review agent | claude, codex, opencode, antigravity | codex, through `review_agent.py` (no subagent reviewer is started for this run) |
| D9 | 2026-12-31 | Publishing | publish, stop before | Commit and push to main; never `gh release create`, never change visibility. The run ends at a built, verified release zip (v1.0 exception: D10) |
| D10 | 2027-01-01 | Publishing v1.0 | n/a | The user asked to publish this game, then clean up: repo public, GitHub release v1.0, `clean.py`. Later releases still need the user's say-so |
