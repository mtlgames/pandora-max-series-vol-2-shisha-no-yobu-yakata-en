# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state.

## 2026-12-31 playtest - shisha_en.cue sha1 35d82da87921
Evidence: `work/playtest/p1_prologue-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in efe073d0f68d: paginate_flow in tools/insert.py splits >8-line novel pages at sentence boundaries with {page}; verified in work/qa/verify_heian_p1) step 0015 - text - Heian prologue (novel screen) - Page exceeds the 8-line novel box and scrolls leading lines off-screen unread before the page wait (at f000012 `elegant reign of the nobles,` is visible at line 1 and then scrolls off by f000036, leaving line 1 starting mid-sentence) - "filled with dazzling splendor / and with empty show. In those / days there lay a forest, deep / and forbidding, that was / called the Forest of the Lost. / A forest where evil spirits / dwell, said the people, and / they would not go near."
- [x] (fixed in efe073d0f68d: paginate_flow splits >4-line speech segments at sentence boundaries with {page}; verified in work/qa/verify_heian_p1/sheet_5.png) step 0019 - text - Heian prologue (forest dialogue) - Line-wait continuation after `Man / "Take heart...!` exceeds the 4-line dialogue box and scrolls top lines (including speaker label, `"Take heart...!`, and the start of the new sentence before `longer.`) off-screen unread - "longer. Once we are deep / within this forest, not even / the Emperor can pursue us... / Come, let us go on."
- [x] (fixed in efe073d0f68d: paginate_flow splits SI01_00_080C7 into 3-line + 8-line pages with {page}; verified in work/qa/verify_heian_p1/sheet_6.png) step 0022 - text - Heian prologue (novel screen) - Page fills all 8 lines and starts mid-clause (`Forest of No Return, which...`), indicating at least 1 leading line scrolled off the top unread before the page wait - "Forest of No Return, which / lies between the eternal / world and the world of the / living... Once you have set / foot in this forest, think not / that you shall return alive to / the world of men, O foolish / humans..."
- [x] (fixed in efe073d0f68d: paginate_flow splits SI01_00_086A8 at "child..." with {page} into 3-line + 2-line pages; enforced across all 7,504 strings by test_flow_pagination_no_unread_scroll) step 0031 - text - Prologue (Glorious Real Estate flashback) - Dialogue page exceeds the 4-line box and scrolls line 1 (opening quote and the first two client names, Ichijo-sama and Ueda-sama) off-screen unread - "Endo-sama, Kanda-sama, / Ogata-sama and child... / Including me, that makes / seven in all.""
- [x] (fixed in efe073d0f68d: paginate_flow splits SI01_00_08A63 at "villa." with {page} into two 5-line pages; enforced across all 7,504 strings by test_flow_pagination_no_unread_scroll) step 0036 - text - Prologue (Park Bench novel screen) - Page exceeds 8 lines and scrolls leading line(s) off-screen unread before the page wait, leaving line 1 starting mid-sentence (`was take some prospective`) - "was take some prospective / buyers out to see the villa. / The one drawback was that / the place was way off in the / mountains, but if I thought / of it as a three-day, / two-night trip, it was / actually pretty easy work."

## 2026-12-31 playtest - shisha_en.cue sha1 35d82da87921
Evidence: `work/playtest/p4_day3_finale-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: faithful to original JP SI03_04_09708 "森の中の…森の中の館が燃えていた。" dramatic repetition in shock) step 0032 - wording - Ending epilogue (burning mansion) - Awkward repetition of "in the forest" twice in one short sentence - "In the forest... the mansion in the forest was burning."

## 2026-12-31 playtest - shisha_en.cue sha1 35d82da87921
Evidence: `work/playtest/p5_omake-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in efe073d0f68d: paginate_flow splits TI04_00_0D37C at "Gocha Village," with {waitline} into 1-line + 3-line segments; verified in work/qa/verify_pag_gocha/sheet_4.png) step 0040 - text - Gochachiru opening narration - Opening sentence wraps to 4 lines in a 3-line scrolling dialogue box, so line 1 (`This is Goc...`) scrolls off the top of the box before the first button-wait pause (`f000120` -> `f000180` in `0040.sheet1.png`) - "place somewhere in the / world that isn't on any / map."
