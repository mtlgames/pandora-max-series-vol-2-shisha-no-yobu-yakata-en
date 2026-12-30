# Graphics brief - Shisha no Yobu Yakata (PS1)

You redraw Japanese text drawn as pictures in English for a fan patch. Work only on the groups named in your dispatch,
one at a time in the order given, each finished before the next. Do all the drawing yourself; no subagents.

## Read first
1. `docs/gfx-text.md`, only the section(s) of your groups: picture ids, Japanese, the English to draw, hints. The English
   is decided: use it exactly. If it can't be made to fit legibly, say so in the report with the shortest wording you'd take.
2. The head of `tools/gfx.py` (first 30 lines): the format of `gfx/<group>.json`. `gfx/cards.json` is the pilot.
3. The Japanese pictures: `python -X utf8 tools/gfx.py dump <group>` writes `work/gfx/<group>_jp.png` (a sheet: small
   pictures at 2x, see-through shown as teal) and one PNG per picture in `work/gfx/jp/`. Look at the sheet, and at single
   pictures when you need exact boxes (measure ink boxes and palette colours with a few lines of Pillow, don't guess).

## You may write only
- `gfx/<group>.json` with the Write or Edit tool (no shell heredocs, no sed: a guard blocks them), and scratch files under
  `work/gfx/<group>/`. Not `tools/`, `gfx/survey.json`, the glossary, docs or another group's files. Don't run the build,
  an emulator or git. `gfx.py make` writes `gfx/out/<group>/`.
- If the generator can't do something you need, work round it with the ops there are, or report it.

## How
- `gfx/<group>.json` lists every id `gfx.py check` wants. A picture identical to another one: `{"jp": .., "like": ID}`
  (may point only to an id of the same file). Nothing Japanese in it: `{"jp": "", "keep": "reason"}`.
- First remove the Japanese (`clear`; on artwork `inpaint` with ink colours, or `copy` from a clean frame with `from`),
  then letter the English over the same place.
- `python -X utf8 tools/gfx.py make <group>` then read `work/gfx/<group>.png` (Japanese | English pairs). Crop and enlarge
  what you can't judge.

## Style
- Match the original class: weight, colour, outline, shadow, gradient, slant, position and size on screen. Take colours
  from the picture's palette: every pixel is snapped to it.
- Fonts: only files in `fonts/`. Serif captions `LiberationSerif-Bold(Italic)`, gothic captions `LiberationSans-Bold`,
  condensed `LiberationSansNarrow-Bold` / `BarlowCondensed-Bold`, brush horror `Shojumaru-Regular` /
  `PermanentMarker-Regular`, comic `LilitaOne-Regular` / `Bangers-Regular` / `MPLUSRounded1c-ExtraBold`, script
  `KaushanScript-Regular`, very small `Tiny5-Regular` (size 8) or `Jersey10-Regular` (size 10, 20), sporty
  `RacingSansOne-Regular`.
- Letters at least 8 px high (caps). Small text and 4-colour pictures: `"aa": false` reads crisper; pick what looks better.
- A menu sheet has fixed cells that the game cuts out: keep each label inside its original cell and row, aligned like
  the Japanese.
- The screen is 320x240 shown at 4:3: use the whole width a caption had, keep 8 px off the edge on full-screen ones.

## Check
- `python -X utf8 tools/gfx.py check <group>` ends with `0 problems`.
- Look at the final sheet yourself: every letter readable and whole, nothing of the Japanese left (no ghost strokes),
  nothing cut at a picture's edge, text not touching its outline neighbours, sets consistent.

## Report (your final message, short)
Per group: pictures done, pictures not done and why, any wording changed, anything you doubt.
