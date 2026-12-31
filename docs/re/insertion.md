# What the insertion build (phase 7) owes the text

`tools/batches.py check` measures the English against `tools/textform.py`. Phase 7 (`tools/insert.py`,
`tools/asm/english.asm`, `tools/asm/name.asm`, `tools/asm/overlays.asm`) implements every item below.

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
| Default and story names | up to 100 px (`{given}`/`{family}` = 72 px) | Name-entry fields widened to 180 px (`MAX_LEN = 10`, capped at `MAX_PX = 72` px per field in `name.asm` to match `textform.py`); verify `SLPS_025_5A33F` save-list line with two 72 px names in Phase 8 |
| Symbols `＠` (heart) `○×△□☆★♪◎●※` | original 0x81xx glyphs | Encode as in `tbl/symbols.tbl`; every English font copy keeps them |
| `{nl}`-hidden kinsoku and pause codes | regenerated from English punctuation | `textform.compact()` hides them; the encoder adds pauses after `. , ! ? ...` like the Japanese |
| Leading and trailing spaces | kept exactly | Several ids join on one line (`HY04TAKA_02904`, `SI02_00_124F1`, `SI04_09_0942D`, `SI01_03_1A73D`): never strip |
| `{narrow}` at the start of a line (`QDAT_00384`) | the whole line in a narrow face, its letters packed into 15 px glyph cells | Draw each cell of `textform.narrow_cells()` into a spare glyph and write the line as those two-byte characters |
| Control-only record `HKBASE_05D5E` | English equals the Japanese codes | Write `{clear}{speed:00}{decimal:03}` through unchanged; it draws the story number |
| Trailer movies | `gfx/out/movies/<movie>_<first frame>.png`, frame ranges in `gfx/movies.json` | Hook the player (`0x80017BC8`): after each decoded frame, draw the overlay for that frame number. Ranges count decoded frames from 0; the video sector headers count from 1 (1-3656 and 1-2887), so a hook that reads the header must subtract 1. Test the first and last frame of both movies and one change between touching captions (`DKG.STR` 2974/2975: the caption moves up and the battle names appear). The `.STR` files stay as they are |
| Pictures | `gfx/out/<group>/*.png` | `gfx.redraws()` gives every changed member; replace all copies of a member name in an archive (`SISHALG.DIV` occurs twice) |

## Pictures to look at in the game

The redraws pass `tools/gfx.py check`, but nobody has seen them on screen. Each of these could be cut or look wrong:

- Wider than the Japanese, so the game may cut them if it copies by x range: `MINIG0` Concentration and King's Marriage
  (x 45-210, was 56-200), `EFECT` Miss and Left (to x 40, was 35), `Y0008` "Terror" (x 4-104, was 4-52).
- Split pictures: `LC_15` "Rubbish" and "Blazon" sit on two halves; `LO031` (the Gochachiru logo) on six tiles.
- Very small letters: `AP_1` MONO/STEREO and the `STB` skip line (5 px), `KMICON` 1 CARD/2 CARDS (7 px), the `YOKOKUP`
  thumbnails, the smallest DARK in `Y0000`.
- Rebuilt backgrounds: `DR04_0` rays by the giraffe, `N027_0`/`N007_0`/`N008_0` behind WHAM, `CATCH` pink specks,
  `S100` cloak, `S101` sash, `YAM.FUS#5` low "y".
