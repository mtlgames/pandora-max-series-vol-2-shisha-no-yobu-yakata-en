# Rev 1 English engine and marker disc

Run `python -X utf8 tools/marker_check.py` from the root. This rebuilds the test image, unpacks it independently to check the edited files, runs PCSX-Redux, generates the width evidence and invokes the skill's `boxes.py`. For just the image, use `python -X utf8 tools/build.py --marker`. The plain build stays byte-identical. Both write the same output path. Regenerate states after a rebuild.

## What goes on the disc

- The marker pass reads the original banks with `extract.catalog`. The translation JSON remains untouched. Of 7,503 extracted entries, `SLPS_025_00028` is a label argument to the script loader at 0x80025470 (call at 0x8001201C). Keep its bytes and exclude it from translation. The other 7,502 entries are listed in `work/marker/text.tsv` by original ID, measured group, Japanese and visible test text. Use this file for the phase 6 group join. Markers use short base-36 IDs in brackets, bare IDs in narrow fields and functional letters on the 18 keyboard rows. The filler is disposable. Do not translate the filler or carry the marker control sequence into the translation.
- The code at 0x80016C00 now advances the pointer once for 0x20–7E, twice for a high lead. Both draw and lookahead call it. ASCII indexes the 0x80 glyph bank. The game does not use length-32 controls in the extracted messages. Keep 0x01–1F for framed controls including embedded zeroes. Original low-lead shortcuts like LL, !! and __ need remapping when used as icons. The marker converts the name-field underlines to 86 5F. The renderer still handles native high-lead symbols and generated digits.
- `tools/latin.py` derives the alphabet from the game's proportional 15px Latin font and adds outlined punctuation. The marker replaces unused Japanese glyphs in 19 font copies without growing any member. The patched executable boots as a standard uncompressed PS-X EXE at 0x80010000 with the original entry and stack. Armips checks the patch with warnings fatal. Every archive is rebuilt in physical directory order. Script code and symbols stay put relative to their sections. Both string pools, references, alignment, table offsets and duplicate JIKKEN members are rebuilt. Root header sizes stay the same.
- The fixed-record preprocessors and ADVMAIN inventory assembly still walk pairs. Use 80 + ASCII in those fields. ADVMAIN calls 0x80037128 at offsets 0xB20 and 0xBB4 to count two-byte units. For TX, retain the three fixed fields and final CR LF SUB. Preserve EV flags and paths. The memory-card title is a separate 23-cell CP932 field before the clock. Its width shot previews text in game, not the BIOS browser. The SDK diagnostic at 0x8003D228 has its own 16-cell font row, exercised by `diagnostic.lua`.
- NAME uses 85 + ASCII for centred 15px glyphs with 2px spacing. All three grids keep their clear/newline framing, 17-cell pitch, 18 row pointers and 81 40 blank cells. R2 cycles the page order. The controller route enters ABb1, commits the composition with Square and opens confirmation with Start. See `work/qa/marker/name_entry/f001600.png` and the NAME log. The original four-cell fields are intact. Full canonical names, old saves, final button labels and name-length expansion still need insertion work.

## Applying the width data

`docs/boxes.tsv` uses pixels for line_max. With `px`, boxes.py checks the group and shot, while the project tests the actual width. `work/marker/widths.tsv` holds ink widths before spacing. Use the sum of widths plus spacing between neighbours (default 1px), taking account of spacing changes, indentation and inserted strings. Store word breaks before insertion because automatic overflow splits words. Do not add rows to a single-line string.

| VM layout | Canvas | Safe text per row | Rows |
|---|---|---|---|
| DSP_MSG and restored narration | 289 × 184 | 272 px | 8 |
| DSP_WIN dialogue | 289 × 70 | 272 px | 4 |
| DSP_TWIN captions | 260 × 53 | 244 px | 3 |
| DSP_TSW3/5 choices | 80–288 px wide | frame width minus 32 px | preserve original per choice |
| DSP_TTS | 260 × 53 | 228 px | preserve original |

The renderer accepts a glyph if the right edge is at most the canvas width. The wait icon needs its own clearance. `marker.classify` resolves relative helper calls against the symbol table and the E1[1] width expression for 39 different story choice widths. The 245 × 41 prologue example overflowed when filled to the full window width. It now uses 213 px after the indent and the gate checks both baselines. The group assignment uses preceding display calls, so recheck branch destinations when real dialogue lands in a different box.

`width_test.py` generates exact-width lines from marker IDs and visible suffixes. Under WIDTH_TEST, `msgview.lua` loops the game's window close/open opcodes in RAM, then sends each string through 12 0B. The hook after the blit records canvas dimensions, right edge, bottom and glyph count. It rejects missing glyphs and checks two full pages at each dialogue size. `work/qa/width/ascii.png` shows printable ASCII and double spaces. For viewer offsets into a Latin build use `--var LATIN=1`.

The evidence combines cold-boot scene traces in `work/qa/marker/` with controlled in-game recreations of the field widths in `work/qa/width/`. The latter isolate the shared renderer, including for rare prompts and overlay fields. This is group coverage. It does not verify every branch, overlay composition, translated word wrap, final script size, save compatibility or graphics. Run the complete translated tours and coverage checks in phases 7–9.
