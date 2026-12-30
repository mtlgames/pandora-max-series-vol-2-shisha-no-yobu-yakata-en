# Text engine, encoding, fonts, and text inventory

All findings below are **verified** by disassembly of the unpacked main EXE (`0x80010000..0x80075A50`) and parsing every archive on disc.

## Shared text engine
- **Every single screen in the game** — main scenario (`SYSD.GRP`), Data Convert (`0x80039ACC`), Memory Card UI (`0x80029C14`), and **all 10 active overlays** (`ADVMAIN`, `NAME`, `SNDTEST`, `DCHT_0`, `YCRD`, `LONE_0`, `KNGM_0`, `DCHD_0`, `DCHO_0`, `DKGD_0`) — renders through the main EXE's single text window engine:
  - Setup: `0x800164AC(win_obj, width_px, height_px, str_ptr, x, y, ...)`
  - VRAM canvas alloc (4bpp, width rounded up to multiple of 8): `0x80015AD4`
  - Per-frame tick / text parser: `0x800166CC`
  - Control code dispatcher: `0x80015E94` (jump table `0x80015ECC`, 37 opcodes `0x00..0x24`)
  - Font lookup: `0x80016C00` -> `0x80015A50` (font pointer stack at `0x800600F0`, falls back down from active slot to slot 0, then blank fallback at `0x8005E9A8`)
  - Glyph blitter (2bpp bitstream -> 4bpp RAM canvas -> `LoadImage` to VRAM): `0x80015C24` + bitstream helper `0x80015E20`
  - **No `Krom2RawAdd` (BIOS B0:51/53) calls exist** in the EXE or any overlay.
- **Native proportional VWF is ALREADY built into the engine!**
  - At `0x80016A74`, cursor X advances by `glyph.width (2($s2)) + char_spacing (0x63($s0), default 1 px)`.
  - At `0x80016A24`, auto-wrap checks `cursor_x + glyph.width > box_width (0x74($s0))`.
  - Text is horizontal left-to-right.

## Character encoding
- **Main text engine (`0x80016800`)**:
  - `0x00`: end of string.
  - `0x01 .. 0x20`: **self-framing control code** — byte 0 is `len`, byte 1 is `opcode`, followed by `len - 1` argument bytes (total `len + 1` bytes).
    - **CRITICAL**: control-code arguments CAN be `0x00` (e.g., `02 0e 00` = instant speed, `02 1b 00` = protagonist given name, `02 1d 00` = protagonist family name). String scanners MUST skip `b + 1` bytes for `b <= 0x20` and never split on raw `0x00`.
  - `> 0x20`: **2-byte character code** (`addiu $s1, $s1, 2` at `0x800169E0`) — standard Shift-JIS plus custom 2-byte glyph codes present in `YKTFONT0/1/2`:
    - `21 21` = `!!` (10×15)
    - `21 3f` = `!?` (13×15)
    - `4c 4c` = `L1` (13×15)
    - `4c 6c` = `L2` (15×15)
    - `52 52` = `R1` (15×15)
    - `52 72` = `R2` (15×15)
    - `5f 5f` = `_` underline/cursor (15×15)
  - Note for Phase 5 (English VWF): we can either (a) patch `0x80016810` / `0x8001695C` / `0x80016C00` (~15 instructions) to support 1-byte ASCII `0x20..0x7E` (halving English string byte size AND making fixed-length buffers in overlays/minigames spacious), or (b) keep 2-byte fullwidth/custom codes with proportional widths in the font files. Option (a) is strongly preferred because fixed buffers exist (`NAME` 8-byte slots, `QDAT` 50 B, `ADAT` 230 B, `TX*.TXT` 143 B, `EV*.DAT` 532 B).
- **Minigame/Omake text (`LONE.BIN/EV*.DAT`, `DCHO.BIN/ADAT.DAT`)**:
  - Uses plain Shift-JIS with `^m` (newline) and `^L` (page break/clear) escape codes (converted by `LONE_0.BIN` / `DCHO_0.BIN` before passing to `0x800164AC`).

## Control codes (`0x80015ECC`, 37 opcodes — **verified** from disassembly)
Format: `<len> <op> [args...]` where total byte size = `len + 1`.

| Op | Typical form | Effect | Count in `SYSD.GRP` |
|---|---|---|---|
| `0x00` | `01 00` | Suppress next kinsoku check (`0x43($s0)=1`) | 0 |
| `0x01` | `02 01 <N>` | Kinsoku lookahead `N+1` chars, wrapping if needed | 39,031 |
| `0x02` | `01 02` | Kinsoku lookahead 2 chars | 3,652 |
| `0x03` | `01 03` | Push current X as left indent margin (`0x40($s0)`) | 3,572 |
| `0x04` | `01 04` | Pop left indent margin | 3,572 |
| `0x05` | `01 05` | Wait for button press, then newline (state `0x83`) | 1,875 |
| `0x06` | `01 06` | Wait for button press, then clear page (state `0x84`) | 6,434 |
| `0x07` | `01 07` | Newline (if `cursor_x != indent_x`, advance Y by `line_h + y_spacing`) | 17,166 |
| `0x08` | `01 08` | Clear window and reset cursor to `(indent_x, 0)` | 432 |
| `0x09` | `01 09` | Wait for button press, stay on current line (state `0x82`) | 456 |
| `0x0a` | `01 0a` | Toggle fast/pause flag (bit `0x40` of `0x54($s0)`) | 0 |
| `0x0b` | `01 0b` | Delay by current text speed table value (`0x8005E99C`) | 16,748 |
| `0x0c` | `02 0c <c>` | Set text color `0..7` (`0x7f` = restore default) | 385 |
| `0x0d` | `02 0d <f>` | Set font slot `0..7` (`0x7f` = restore default) | 134 |
| `0x0e` | `02 0e <s>` | Set text speed (`0` = instant, `0x7f` = restore default) | 33,703 |
| `0x0f` | `02 0f <px>` | Set horizontal char spacing (`0x7f` = restore default `1`) | 1,331 |
| `0x10` | `02 10 <px>` | Set vertical line spacing (`0x7f` = restore default `8`) | 1,383 |
| `0x11`/`0x12` | `01 11`/`01 12` | Set/clear effect flag bit 0 (`0x4c($s0)`) | 0 |
| `0x13`/`0x14` | `01 13`/`01 14` | Set/clear effect flag bit 2 (`0x4c($s0)`) | 13 / 13 |
| `0x15`/`0x16` | `01 15`/`01 16` | Set/clear effect flag bit 3 (`0x4c($s0)`) | 1 / 1 |
| `0x17` | `02 17 <d>` | Print signed decimal integer from arg list, space-padded to `d` digits | 1 |
| `0x18` | `02 18 <d>` | Print signed decimal integer from arg list, zero-padded to `d` digits | 0 |
| `0x19` | `03 19 <x> <y>` | Set cursor `(x, y)` (u8, u8) | 0 |
| `0x1a` | `05 1a <x16> <y16>` | Set cursor `(x, y)` (u16, u16) | 33 |
| `0x1b`/`0x1c` | `02 1b <id>` / `01 1c` | Insert character **given name** (`name_tbl[id*2]` at `0x800603F0`) | 1,017 |
| `0x1d`/`0x1e` | `02 1d <id>` / `01 1e` | Insert family name | 1,087 |
| `0x1f` | `01 1f` | Insert string pointer from arg list `0x18($s0)` | 0 |
| `0x20` | `02 20 <dx>` | Advance cursor X by signed `dx` px | 0 |
| `0x21` | `02 21 <dy>` | Scroll window vertically by signed `dy` px | 0 |
| `0x22` | `02 22 22` on disc | Print auto-width decimal integer from arg list | 11 |
| `0x23` | `02 23 <d>` | Print `d`-digit hex integer from arg list (`0x8005EA2C` `０..Ｆ`) | 0 |
| `0x24` | `03 24 <a> <b>` | Insert dynamic string via `0x80018DF0(a, b, 0)` | 0 |

### Character name table (`0x800603F0`, 24 pointers = 12 characters)
Used by `0x1b` (given = `2*id`) and `0x1d` (family = `2*id+1`). Default strings live in `.sdata` at `0x800758B4..0x80075948` (8-byte slots):
- `0`: `圭介` / `秋山` (Keisuke Akiyama — protagonist, player-editable via `NAME.BIN`)
- `1`: `省吾` / `一条` (Shogo Ichijo)
- `2`: `舞子` / `植田` (Maiko Ueda)
- `3`: `直樹` / `遠藤` (Naoki Endo)
- `4`: `美沙` / `神田` (Misa Kanda)
- `5`: `浩二` / `緒方` (Koji Ogata)
- `6`: `可奈` / `緒方` (Kana Ogata)
- `7`: `葵` / `佐倉` (Aoi Sakura)
- `8`: `聡` / `佐倉` (Satoshi Sakura)
- `9`: `雅経` / `` (Masatsune)
- `10`: `家隆` / `` (Ietaka)
- `11`: `みどり` / `` (Midori)

## Font format (**verified** via `0x80015A50`, `0x80015C24`, and decoding all 6,579 glyphs in `FONT.GRP`)
All 19 font `.BIN` files share one exact binary format:
1. **Lead-byte index** at offset `0x00`: array of 8-byte entries `{ u32 lead_and_sec_off; u32 bmp_off; }`, terminated by `{0, 0}`:
   - `lead = word0 & 0xFF`
   - `sec_off = word0 >> 8` (byte offset to this lead byte's secondary table)
   - `bmp_off = word1` (byte offset to first glyph bitmap for this lead byte)
2. **Secondary tables**: array of 4-byte descriptors `{ u8 lo_byte; u8 word_count; u8 width; u8 height; }`, terminated by `{0, 0, 0, 0}`.
   - Bitmap byte size for each glyph is `word_count * 4` (`sll $t1, $t1, 2` at `0x80015AB4`).
   - All original fonts use `height = 15`, `width = 1..15`, and `word_count = ceil(width * height * 2 / 32)` (which equals `width` for `h = 15`).
3. **Glyph bitmaps**: row-major continuous 2-bpp bitstream packed LSB-first into little-endian 32-bit words (`0x80015E20`):
   - `0` = transparent, `1` = black 1px outline/shadow, `2` = dark/AA edge, `3` = foreground ink (expanded to 4bpp via LUT at `0x8005E79C` and masked with `(color << 1) | 1`).

### All 19 font copies across 7 archives (**IMPORTANT**: patch all copies!)
| Archive | File | Size | SHA-1 (10) | Role |
|---|---|---|---|---|
| `FONT.GRP` | `YKTFONT0.BIN` | 132,828 | `e8cc0f09df` | Main dialogue font (2,139 glyphs) |
| `FONT.GRP` | `YKTFONT1.BIN` | 14,572 | `36fbed2283` | Main UI/kana subset (289 glyphs) |
| `FONT.GRP` | `YKTFONT2.BIN` | 43,176 | `0401cc4204` | Secondary font (724 glyphs) |
| `FONT.GRP` | `DKGFONT.BIN` | 124,936 | `3d184333fa` | *DKG* / bonus font (2,001 glyphs) |
| `FONT.GRP` | `CHILLFNT.BIN` | 76,308 | `be2a034306` | *Gochachiru* scenario font (1,249 glyphs) |
| `FONT.GRP` | `ROLLFONT.BIN` | 11,576 | `171d5051dd` | Ending credits roll (`ENDING.DAT`, 177 glyphs) |
| `SYSDATA.GRP` | `NAMEFONT.BIN` | 137,408 | `fd758325d7` | Name entry font (`NAME.BIN`) |
| `DCHO.BIN` | `YKTFONT0/1/2.BIN` | 132K/14K/41K | `e8cc`/`36fb`/`5dd4` | Omake menu font copies |
| `KINGM.BIN` | `YKTFONT0/1/2.BIN`, `DKGFONT.BIN` | 132K/14K/41K/124K | `e8cc`/`36fb`/`5dd4`/`c915` | King's Marriage / 15-Puzzle font copies |
| `LONE.BIN` | `DKGFONT.BIN`, `YKTFONT2.BIN` | 124K/42K | `c915`/`1b39` | *Last One* minigame font copies |
| `DIKE.BIN` | `DKGFONT.BIN` | 124,776 | `c915de187e` | Concentration minigame font copy |
| `DKGD.BIN` | `FONT.BIN`, `DKGFONT.BIN` | 208K/124K | `b9d9`/`1ef8` | Omake trailers font copies |

## Complete text source inventory (**verified**)
1. **`SYSD.GRP`** has 157 physical `.DAT` entries and 156 distinct scripts with 6,750 translation rows. See [pool boundaries](scripts.md).
   - Main story: 26 files (`SI01_00..05`, `SI02_00..04`, `SI03_00..04`, `SI04_00..09`)
   - Gaiden / extra scenarios: 2 files (`SIOS01.DAT`, `SIOS02.DAT`)
   - *Hyakumonogatari* (100 ghost stories): 100 files (`HY01*.DAT` .. `HY99AITA.DAT`) + `HKBASE.DAT`
   - *Gochachiru* bonus scenario: `TI04_00.DAT` (+ `LASTONE.DAT`)
   - System / endings / trailers / menus: `MAIN.DAT`, `ENDING.DAT` (credits!), `MG_01.DAT`, `SISYA_Y.DAT`, `RYOKOKU.DAT`, `DBGMENU.DAT`, `JIKKEN.DAT`, plus 19 effect/helper scripts (`WOOD`, `FLOWER`, `BLOOD`, etc.)
   - `TITLE.TXT` has 52 lines matching `DATA.GRP/TABLE.PCK` and the EXE pointer table. `LABEL.TXT` and `FILELIST.TXT` hold lookup data.
2. **Main EXE** has 133 translation rows in the image unpacked at `0x80010000`.
   - File offsets include `0x2A4` for items, `0x2C4` for scene titles, `0x2A340` for Data Convert, `0x50144` for disc prompts, `0x50714` for the PS1 save title, `0x59EA0` for card menus, `0x658B4` for character names and `0x65948` for more items. Preserve the 18-byte clock at `0x50742` and the separate save identifiers.
3. **`OVERLAY.GRP` (10 active overlays loaded at `0x801CD8E0`)**:
   - `ADVMAIN.BIN` has 11 item names at `0x8 + 64*i`, then the inventory label at `0x2C8`.
   - `NAME.BIN`: name entry UI labels (`かな / カナ / 英数`, confirmation prompts)
   - `SNDTEST.BIN` uses LZSS-packed TIMs at `0x136C`, `0x9668`, `0x97E8`, `0xA4CC`. The `sound_test.png` proof shows English artwork and a number. No SJIS track-name list was found.
   - `YCRD.BIN`: Concentration minigame UI & ranks (`初段`, `２段`, ...)
   - `LONE_0.BIN` has 12 Last One rules and UI strings.
   - `KNGM_0.BIN` has 7 King’s Marriage and 15-Puzzle rules and UI strings.
   - `DCHO_0.BIN` has 123 Omake Information, fan-letter and Q&A UI strings.
   - `DKGD_0.BIN` has 16 preview dialogue strings.
   - `DCHT_0.BIN`, `DCHD_0.BIN`: digits `０１２３４５６７８９`
4. **`DCHO.BIN` Q&A database**:
   - `QDAT.DAT`: 50 fixed 50-byte Shift-JIS questions (2,500 B)
   - `ADAT.DAT`: 50 fixed 230-byte Shift-JIS answers with `^m` line breaks (11,500 B)
5. **`LONE.BIN` *Last One* minigame scripts**:
   - `EV0000.DAT` through `EV0011.DAT` hold 136 records. A byte count N precedes N image paths of 18 bytes **followed by** N records of 514 bytes (two flag bytes, then a 512-byte NUL-padded field with `^m` and `^L`).
   - The 24 `TX*.TXT` files store fields of 20, 60 and 60 bytes padded with fullwidth spaces, followed by `0D 0A 1A`.
6. **`SYSDATA.GRP/NAMEDIC.TXT`** is the kana-to-kanji input dictionary. The extractor checks its tab-separated fields as data. The Latin input design belongs in Phase 5.

## Extraction and insertion notes

Run `python -X utf8 tools/extract.py --audit work/re/data.jsonl` to fill missing JSON files and inventory non-translatable records. Only `--force` overwrites translation files. The audit includes labels, paths, controls without display text, numeric lookup tables, image paths, and developer lists such as `SISOUND.GRP/告BGM.TXT` and `YSELIST.TXT`. It excludes the dictionary. `tools/disc.py` reads physical archive entries and decompresses the EXE. The phase test always uses a fresh disc extraction.

The 204 translation files contain 7,503 entries covering 956,784 bytes. IDs use the original member stem and hexadecimal byte offset, with a PCK prefix for the nested title copy. `dup` points to the canonical EXE title by ID. `ptr` lists byte offsets of the 32-bit pointer words within that member. Script pointers are relative. EXE and overlay pointers are absolute, with only aligned literal pointers listed. MIPS address construction and indexed access still require inspection before moving any compiled string. `max` is a conservative original byte budget excluding terminators, or null for a rebuildable pool. Measure pixel widths separately. Keep fullwidth padding. The three codecs in `tools/extract.py` use `tools/tbl.py`, CP932 and the control extensions in `tbl/jp.tbl`. Token arguments are hexadecimal bytes in disc order.

`NAME.BIN` has three 220-byte keyboard grids at 0x1764, 0x1840 and 0x191C. The display reads each grid continuously, while input uses 18 pointers at 0x163C to the rows after clear/newline controls. Each row contains 17 two-byte cells. Update both paths for Latin input. No aligned literal pointer into the middle of an extracted string remains.

The coverage tests verify byte ranges and references on this revision. Graphics and generated glyphs still require visual checks. Compressed pixel data can resemble kana. A separate sweep unpacked 374 frames across the 281 type-2 assets. The graphics survey tracks visible captions.
