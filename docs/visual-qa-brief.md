# Visual-QA reviewer brief - Shisha no Yobu Yakata (PS1)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text.
- When something looks wrong, compare against the original ROM's twin on the right (when paired EN | JP). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Look closely at every Yes/No prompt, choice box, menu row, name field, save-list row, and graphics-text element
  (title buttons, options labels, Omake tiles, minigame HUDs, day cards, signs, trailer slides, movie captions).

## Judge
An `issue` is any of:
- Japanese still visible (except the standing non-bugs below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a banner;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout defects: a cursor or icon covering a letter; two choices joined on one line or under one cursor; a page
  whose first row is blank; text left over from the previous entry or screen (a name plate or line end not erased);
  a credits or list line cut at a page edge; Japanese pixels left beside English;
- a list whose entries open a detail view (Q&A questions, fan corners, item/save screens) with no opened entry on the
  sheet when the sheet is meant to show that detail view;
- a name or term that differs from `glossary.md` (note: stress-save sheets intentionally use test names `AAAAAA AAAAAA`,
  `WWWWW MMMMM`, or `A B` to test maximum/minimum width).

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a scene still loading or fading in/out (black or transition tile alongside visible frames on the same sheet);
- anything identical in the original Japanese sheet;
- the main Japanese title logo `死者の呼ぶ館` (and `死者の呼ぶ館` on the 15-Puzzle game-logo pictures `15GRA04`/`15GRA05`,
  and on `SISHALG.DIV`): kept Japanese per owner decision D5 (no official English logo exists);
- Japanese text in the *background* of the *Dragon Knights Glorious* (`DKG.STR`) and *Risutora no Asa* (`RISUTORA.STR`)
  FMV trailers that is accompanied by an English runtime caption overlay (per D5/G23, the original `.STR` video stays
  unmodified and English captions are drawn at runtime);
- stress-save test names (`AAAAAA AAAAAA`, `WWWWW MMMMM`, `A B`), max playtime (`999:59:59`), and `000:00:00` used
  deliberately on `stress_*` sheets to test column/box boundaries;
- the developer debug menu (`dbg_menu`) internal label layout, as long as its English text is readable and unclipped;
- the tiny original English subtitle `"FantasyComedyRPG"` above `"Rubbish Blazon"` on the `YOKOKUP.FUS` wall poster
  in `trailer_menu` (already English in the original 60x88 poster);
- the small vertical English sound-effect bubbles `"RUS"` / `"TLE"` ("RUSTLE") beside the yellow character in
  `gochachiru_p4`;
- the storefront awning `"Glorious"` (`B029.DIV` / `B066.DIV`) omitting the original tiny Japanese subtitle/phone line
  beside `グロリアス` (per `docs/gfx-text.md`);
- the vertical slice/shatter transition animation on the `"Chrysalis of Darkness"` title card (`TIT.TIM`) and the
  large scrolling grey `"Terror"` backdrop behind `"Overwhelming terror / for all five senses"` (`Y0008.TIM`) in
  `trailer_yami` (both are the game's own animation effects, identical in JP though frame sampling may catch different beats);
- background auditorium wall molding/curtain lines visible behind the white overlay captions in `trailer_catch`;
- character portrait clothing/stripes (such as Shogo's pinstripe shirt behind speaker names in `ch1_night_dlg_2`)
  showing faintly through the game's semi-transparent dialogue box, and the blue `{color:01}` `×` button icon sitting
  over darker patches of the stone texture in `data_convert` (same blue color code as the original Japanese).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
