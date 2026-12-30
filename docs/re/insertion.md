# What the insertion build (phase 7) owes the text

`tools/batches.py check` measures the English against `tools/textform.py`. Where that file allows more than the marker
build of phase 5 did, phase 7 has to provide it. Nothing here is built yet.

| Item | textform assumes | Phase 7 work |
|---|---|---|
| Fixed records (`QDAT`, `ADAT`, `EV*`, `TX*`) | one byte per ASCII character | Their preprocessors walk two-byte pairs (`docs/re/marker.md`): make them step one byte for 0x20-7E, or relocate the text |
| `ADVMAIN` items (`0x8 + 64*i`) | 31 characters, 232 px | Written as 80+ASCII pairs; check the inventory line on screen |
| `item`, `name`, `title`, `disc_title` strings in the EXE | any length | Relocate and repoint (`ptr` in the script file; `SLPS_025_5058A` has none: find its LUI/ADDIU) |
| Aligned EXE and overlay strings | up to 3 bytes past the Japanese length (NUL padding to 4) | The build must check that the slack really is NUL |
| Choice frames | 256 px | Widen every choice window to at most 288 px |
| Staff roll frame (`credits`/`staff`) | 220 px, 15 rows | Widen the narrow frame to the wide one's 220 px |
| Preview (`DKGD_0`) | 300 px x 8 rows | As the Japanese; check on screen |
| Scene title in the save list | 226 px | Must end before the `No.` column at x=232 |
| Default and story names | up to 100 px | Name-entry fields and confirmation hold 4 Japanese cells: widen (Masatsune, Akiyama, Keisuke, Satoshi) |
| Symbols `＠` (heart) `○×△□☆★♪◎●※` | original 0x81xx glyphs | Encode as in `tbl/symbols.tbl`; every English font copy keeps them |
| `{nl}`-hidden kinsoku and pause codes | regenerated from English punctuation | `textform.compact()` hides them; the encoder adds pauses after `. , ! ? ...` like the Japanese |
| Leading and trailing spaces | kept exactly | Several ids join on one line (`HY04TAKA_02904`, `SI02_00_124F1`, `SI04_09_0942D`, `SI01_03_1A73D`): never strip |
| Pictures | `gfx/out/<group>/*.png` | `gfx.redraws()` gives every changed member; replace all copies of a member name in an archive (`SISHALG.DIV` occurs twice) |
