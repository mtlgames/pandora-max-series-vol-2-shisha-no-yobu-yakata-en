# Disc, archives, and memory map

All addresses are for `SLPS-02551` Rev 1 (`rom.sha1`).

## Disc
- One Mode 2/2352 track, serial `SLPS-02551`, Rev 1. **verified** (`tools/check_rom.py`)
- `dumpsxiso` + `mkpsxiso` 2.30 rebuild byte-identical: `tests/test_identity.py`. **verified**
- `SYSTEM.CNF`: boots `SLPS_025.51`, `TCB = 4`, `EVENT = 10`, `STACK = 801fff00`. **verified**
- Zero-padding files (**verified** by full-file byte scan, 0 non-zero bytes in all 15 files):
  - `DUMMY.BIN` (31,752,000 B)
  - 14 files of exactly 921,600 B (450 × 2048 B = 6 s CD-ROM buffer padding after `.STR` movies): `DKGA.BIN`, `PANDORA_.BIN`, `RISUTORB.BIN`, `ZMV01.BIN`..`ZMV06.BIN`, `ZMV08.BIN`..`ZMV12.BIN`. They contain no graphics or text.
- `.STR` movies (15 files, Mode 2 Form 2, 2336 B/sector):
  - `PANDORA.STR`: 189 frames (224×192), Pandora Box logo (English only).
  - `ZMV00.STR`..`ZMV06.STR`, `ZMV08.STR`..`ZMV11.STR` (11 files, no `ZMV07`): 320×240, 85–633 frames each, main-story horror FMVs (music/SFX only, no burnt-in Japanese text; verified by sampling + `ocr_jp.py`).
  - `DKG.STR` (89.9 MB, 3656 frames, 320×240) and `RISUTORA.STR` (33.7 MB, 2887 frames, 320×240): Omake promo trailers with burnt-in Japanese captions.
  - `RBDEMO0.STR` (1.3 MB, 373 audio sectors, 0 video sectors): audio-only XA stream for the *Rubbish Blazing* trailer (`RYOKOKU.DAT`).

## `.GRP` archive format (**verified** via disassembly of loader `0x80019FD4` and parsing all 19 archives)
Used by all 12 `*.GRP` files **and** all 7 archive `*.BIN` files (`DCHD.BIN`, `DCHO.BIN`, `DCHT.BIN`, `DIKE.BIN`, `DKGD.BIN`, `KINGM.BIN`, `LONE.BIN`).

| Offset | Field |
|---|---|
| `0x00` | `u32 hdr_size` — header size in bytes (entries + filename strings; matches `ROTENTRY.BIN` word 2) |
| `0x04` | `u32 count` — number of entries |
| `0x08` | `count` × 12-byte entries: `u16 name_off`, `u16 unk` (ignored by `0x80019FD4`), `u32 size` (bytes), `u32 data_off` (byte offset, always a multiple of `0x800`, shifted `>> 11` by `0x8001A14C` to get sector offset) |
| after table | NUL-terminated CP932 filenames (mostly ASCII, also `告BGM.TXT`) |
| `align(hdr_size, 0x800)` | Entry payloads, each padded to a `0x800`-byte sector boundary |

### `ROTENTRY.BIN` (904 bytes, **verified** via `0x80019FD4`)
Root table of 34 (`0x22`) disc files (`u32 count`, then 34 × 16-byte records, followed by NUL-terminated filenames):
- `0x00` (`u16`): `name_off` into the trailing filename pool
- `0x02` (`u8`): type (`0` = `.GRP`/`.BIN` archive, `2`/`3` = `.STR` movie)
- `0x03` (`u8`): flag (`0` or `1`)
- `0x04` (`u32`): `0` on disc (populated at runtime with the file's disc LBA)
- `0x08` (`u32`): `hdr_size` for `.GRP`/`.BIN` archives (number of bytes `0x8001A070` reads from sector 0 of the archive), or sector count for `.STR` movies
- `0x0C` (`u32`): `0` on disc (runtime cached header pointer)

Repacking an archive without changing its entry count or filenames keeps `hdr_size` identical, so `ROTENTRY.BIN` needs no edit. If `hdr_size` ever grows, mirror it in `ROTENTRY.BIN`.

## `DATALINKER_V1.00` (`.PCK`) container (**verified** on all 3 `.PCK` files in `DATA.GRP`)
- `0x00`: 16-byte ASCII magic `"DATALINKER_V1.00"`
- `0x10`: `u32 count`
- `0x14`: `count` × 12-byte entries: `u32 name_off`, `u32 size`, `u32 data_off`
- followed by NUL-terminated filenames, then raw file payloads.
- Used by `DATA.GRP/TABLE.PCK` (`filelist.txt`, `label.txt`, `title.txt`), `ENDING00.PCK` (8 `.DIV` + 8 `.TIM`), and `ENDING01.PCK` (16 `.TIM`).

## Archive inventory (**verified**)
All 7 non-padding `.BIN` archives are active parts of *Shisha no Yobu Yakata* (`DCH` = *Dead Call House*), not unused demos:

| Archive | Entries | Contents |
|---|---|---|
| `SLPS_025.51` | 1 | LZSS-compressed PS-X EXE (196 KB on disc -> 418 KB unpacked at `0x80010000`) |
| `OVERLAY.GRP` | 12 | Code overlays (`ADVMAIN`, `NAME`, `SNDTEST`, `DCHT_0`, `YCRD`, `LONE_0`, `KNGM_0`, `DCHD_0`, `DCHO_0`, `DKGD_0`; plus 4-byte stubs `MOVE2D`, `WLDMAIN`) |
| `SYSD.GRP` | 160 | 157 `.DAT` scenario/system/bonus/hyakumonogatari scripts + `FILELIST.TXT`, `TITLE.TXT`, `LABEL.TXT` |
| `DATA.GRP` | 30 | `TABLE.PCK`, `ENDING00.PCK`, `ENDING01.PCK`, 27 `SI*.LBL` scene label lists |
| `FONT.GRP` | 6 | `YKTFONT0/1/2.BIN`, `DKGFONT.BIN`, `CHILLFNT.BIN`, `ROLLFONT.BIN` |
| `SYSDATA.GRP` | 6 | `NAMEFONT.BIN`, `NAMEDIC.TXT` (39,127-line kanji conversion dict), `DANCE.ANI`, `SYSSE.VAB`, `GCBGM16.VAB/.SEQ` |
| `SYSG.GRP` | 3 | `WARNING.TIM` (missing-image fallback), `RSHIKAKU.ANI`, `TIRATIRA.TIM` |
| `SIGRAPH.GRP` | 433 | Main-game backgrounds/portraits/effects/trailer captions (413 `.DIV` incl. 45 MDEC, 17 `.ANI`, 3 `.TIM`) |
| `TGRAPH.GRP` | 484 | *Gochachiru* bonus scenario graphics (228 `.DIV`, 256 `.ANI`) |
| `RUGRAPHY.GRP` | 153 | *Rubbish Blazing* trailer graphics (132 `.DIV`, 6 `.ANI`, 15 `.TIM`) |
| `DCHT.BIN` | 4 | Title screen (`TITLESET.SFS`, BGM/SFX) |
| `DCHD.BIN` | 7 | Opening demo (`OPTIM.FUS`, `OP06.TIM`, `OP17.TIM`, `N002.TIM`, BGM/SFX) |
| `DCHO.BIN` | 46 | Omake & Options menus (`AP*.TIM`, `APSERIES.FUS`, `INFOICON.SFS`, `YOKOKUP.FUS`, `QDAT.DAT`, `ADAT.DAT`, font copies) |
| `DIKE.BIN` | 21 | Concentration (*Shinkei Suijaku*) minigame graphics/audio + `DKGFONT.BIN` copy |
| `KINGM.BIN` | 34 | King's Marriage & 15-Puzzle minigames + 4 font copies |
| `LONE.BIN` | 191 | *Last One* card minigame (12 `EV*.DAT`, 24 `TX*.TXT`, UI/portrait TIMs/FUS/SFS + 2 font copies) |
| `DKGD.BIN` | 212 | Omake *Yokoku* (Trailers) assets for *DKG*, *Catch!*, *Risutora*, *Yami no Sanagi* + 2 font copies |
| `SISOUND.GRP`, `RUSOUNDY.GRP`, `SYSSOUND.GRP` | 401 | Audio `.VAB`/`.SEQ` (plus `YSELIST.TXT`, 87 B list) |

## PS1 RAM memory map & free space (**verified** via disassembly of `0x800133D4`, `0x8001D350`, `0x8001D4D4`)

| RAM range | Size | Purpose |
|---|---|---|
| `0x80010000 .. 0x80075A50` | `0x65A50` (416 KB) | Main EXE `.text` + `.rodata` + `.data` (unpacked from `SLPS_025.51`; entry `0x800133D4`, `$gp = 0x80075888`) |
| `0x80075A50 .. 0x8008D8E0` | `0x17E90` (98 KB) | Main EXE `.bss` (zeroed at startup `0x800133D4..0x800133F4`) |
| `0x8008D8E0 .. 0x801CD8E0` | `0x140000` (1.25 MB) | Main heap (`init_heap(0x8008D8E0, 0x140000)` at `0x8001D350`) |
| `0x801CD8E0 .. 0x801D948C` | `0xBBAC` max (48 KB) | Overlay load buffer (`0x8001D4EC` loads every `OVERLAY.GRP/*.BIN` to `0x801CD8E0`) |
| `0x801D948C .. 0x801FFF00` | ~154 KB | Stack (grows down from `0x801FFF00`) |

### Free space for code/data patches
- **Disc space**: `.GRP` archives can grow freely (repacked by `mkpsxiso` — plenty of CD space; `DUMMY.BIN` alone is 31.7 MB).
- **Main EXE**: `SLPS_025.51` is unpacked at boot to `0x80010000..0x80076000`. Note that the PS-X EXE stub loads at `0x80100000..0x8012F800` and self-extracts to `0x8000FFF8`. When patching the EXE, either recompress with the exact LZSS compressor (`docs/re/compression.md`) or ship an uncompressed EXE loaded directly at `0x80010000` (freeing us from recompression size constraints — verify in Phase 5). For small hooks or expanded string tables in RAM, we can either place them in unused EXE tail / extend the EXE slightly (adjusting BSS/heap start if needed) or keep strings in-place / use the 1-byte ASCII patch so English shrinks relative to 2-byte Shift-JIS!
- **Overlays**: every overlay loads at `0x801CD8E0` (largest is 48,044 B = `0xBBAC`; stack is 154 KB above it). Growing an overlay slightly (appending relocated English strings past its end, updating `lui`/`addiu` or pointer table refs) stays safely below the stack — verify peak stack usage with a write watch if growing an overlay past `0x801E0000`.
