# Disc and archives

First look from phase 0. Phase 1 finishes the recon (text encoding, pointers, compression, graphics survey).

## Disc
- One Mode 2/2352 track, serial SLPS-02551, Rev 1. **verified**
- `dumpsxiso` + `mkpsxiso` 2.30 rebuild it byte-identical: `tests/test_identity.py`. **verified**
- `SYSTEM.CNF`: boots `SLPS_025.51`, `TCB = 4`, `EVENT = 10`, `STACK = 801fff00`.
- All files sit in the root folder: `*.GRP` archives (below), `*.STR` movies, and many `*.BIN` of exactly 921600 bytes
  that share a stem with a movie (`ZMV01.BIN`/`ZMV01.STR`). **guess**: 921600 = 640x480x3, so raw 24-bit stills.

## `.GRP` archive
Read with a throwaway script; entry names and sizes come out sane in the nine archives tried. **verified by reading,
no roundtrip test yet**

| Offset | Field |
|---|---|
| 0 | u32 header size in bytes |
| 4 | u32 entry count |
| 8 | entries, 12 bytes each: u16 name offset, u16 unknown (hash or sort key?), u32 size, u32 data offset |
| after | NUL-terminated names |

Data starts at 0x800 and each entry is padded to 0x800 (seen in the first entries).

`ROTENTRY.BIN` (904 bytes): u32 count 0x22, then 16-byte rows. Rows hold values equal to the `.GRP` header sizes (0x11B
`OVERLAY`, 0x95 `SYSDATA`, 0x9D `FONT`, 0x2D7 `DATA`), so it is a root index of the archives. A size change in a header
must probably be mirrored here. **guess**

## Where the text probably is
| Archive | Entries | Likely content (**guess**, from names) |
|---|---|---|
| `SYSD.GRP` | 160 `.DAT`: `MAIN`, `MG_01`, `SISYA_Y`, `SI01_00`... | scenario scripts |
| `DATA.GRP` | `TABLE.PCK`, `ENDING00/01.PCK`, `SI01_xx.LBL` | labels beside the scripts, endings |
| `FONT.GRP` | `DKGFONT`, `CHILLFNT`, `YKTFONT0-2`, `ROLLFONT` | fonts; `ROLLFONT` for the credits roll? |
| `SYSDATA.GRP` | `NAMEFONT.BIN`, `NAMEDIC.TXT` (293 KB), ... | name entry font and a name dictionary |
| `OVERLAY.GRP` | `ADVMAIN`, `NAME`, `SNDTEST`, `DCHT_0`, `LONE_0`, `KNGM_0`... | code overlays; `NAME` = name entry |
| `SYSG.GRP` | `WARNING.TIM`, `RSHIKAKU.ANI`, `TIRATIRA.TIM` | system graphics; `WARNING` may hold drawn text |
| `SIGRAPH`, `TGRAPH`, `RUGRAPHY` | 433 `.ANI`, 484 `.DIV`, 153 `.DIV` | scene graphics |

`DCHD/DCHO/DCHT`, `DIKE`, `KINGM`, `LONE`, `DKGD` `.BIN` and `DKG.STR`, `RBDEMO0.STR` look like demos or minigames of other Pandora Box
titles (**guess**): check whether the player can reach them, and whether they hold text.

## Boot
Left alone from a cold boot, the game plays an intro: at frame 2600 it shows a white and red caption on black,
「一行は、『迷いの森』の中で、一軒の館を発見する。」 Phase 1: find out whether that is movie footage or drawn text.
