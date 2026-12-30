# Save File Layout (`BISLPS-02551-950YKT0`, PS1 Memory Card `.mcd`)

All offsets below are **verified** by disassembly (`0x80018B98..0x80019454`, schema at `0x8006059C`) and inspection of a game-written memory card (`work/saves/base.mcd`).

## PS1 Memory Card Container (`.mcd`, 131,072 bytes = 16 × 8 KB blocks)
- **Block 0 (`0x0000..0x1FFF`)**: Standard PS1 MC header (`0x0000..0x007F`) + 15 directory frames (`0x0080..0x07FF`, 128 bytes each).
  - Slot 1 directory frame (`0x0080..0x00FF`):
    - `+0x00` (`u8`): `0x51` (in-use single-block file)
    - `+0x04` (`u32`): `0x00002000` (8,192 bytes)
    - `+0x0A..0x1E`: `"BISLPS-02551-950YKT0\0"`
    - `+0x7F` (`u8`): XOR checksum of bytes `0x00..0x7E` of the frame
- **Save Block (`0x2000..0x3FFF` for slot 1, 8,192 bytes)**:
  - `0x000..0x07F`: PS1 `SC` header (`SC\x13\x01`), 64-byte Shift-JIS title (`死者の呼ぶ館　…　０００：００：００`, play time digits at `+0x32..+0x43`), CLUT (`+0x60..+0x7F`).
  - `0x080..0x1FF`: 3 × 128-byte 4bpp save icons.
  - `0x200..0x20F`: 16-byte Pandora Max magic `"PandoraBox950Sys"`.
  - `0x210..0x213`: 4-byte Game ID `"YKT0"`.
  - `0x214..0x217`: `u32 schema_size = 0x00000174` (372 bytes).
  - `0x218..0x38B`: Embedded variable schema table (verbatim copy of `0x8006059C`, first `u32 = 0x000004C7` data size).
  - `0x38C..0x852`: Variable data buffer (`0x4C7` = 1,223 bytes; no extra game-level checksum).

## Variable Data Buffer (`block + 0x38C`, 1,223 bytes)

| Offset | Scope | Group | Type | Meaning |
|---|---|---|---|---|
| `+0x000` | `-2` | `0x05` | `u32` | Play time in frames (60 fps) |
| `+0x004` | `-2` | `0x06` | `bit` | System flag |
| `+0x005` | `-2` | `0x0B` | `bit` | Save-present / converted flag |
| `+0x006` | `-2` | `0x07` | `u16` | `TITLE.TXT` checkpoint title index (`0..51`) |
| `+0x008` | `-2` | `0x08` | `u16` | `FILELIST.TXT` checkpoint `.DAT` index |
| `+0x00A` | `-2` | `0x09` | `u32` | `LABEL.TXT` checkpoint label index (`1..52`) |
| `+0x00E` | `-2` | `0x0A` | `u32[7]` | Options (sound, vibration, volume, text speed, window, choice color) |
| `+0x02A` | `-2` | `0x0C` | `u32[12]` | System counters |
| `+0x05A` | `-1` | `0x03` | `u8[48]` | Global byte array |
| `+0x08A` | `-1` | `0x04` | `bit[1024]` | Story, item (`300..308`), minigame (`0x2BC..0x2BF`, `0x384`), and Omake (`0x2CA..0x2CB`) flags |
| `+0x10A` | `-1` | `0x1F` | `i8[12]` | Character affection scores (`-99..99`) |
| `+0x116` | `-1` | `0xE0` | `u32[192]` | General script variables |
| `+0x416` | `-1` | `0xE2` | `u32` | Misc script u32 |
| `+0x41A` | `-1` | `0xE3` | `u16` | Misc script u16 |
| `+0x41C` | `-1` | `0xE6` | `u8` | Master game mode (`0..10`) |
| `+0x41D` | `-1` | `0xE7` | `bit[1024]` | Completion-rate (`達成率`) seen flags |
| `+0x49D` | `-1` | `0xE9` | `bit[16]` | System bits (`bit 9` = Information unlocked) |
| `+0x49F` | `-1` | `0xEA` | `bit[16]` | System bits (`bit 1` = Omake unlocked, `bit 2` = Continue enabled) |
| `+0x4A1` | `0` | `0x10` | `u8[36]` | Custom protagonist name (all-zero = default `秋山 圭介`) |
| `+0x4C5` | `0` | `0x20` | `u8` | Stat 0 (`0..99`) |
| `+0x4C6` | `0` | `0x21` | `u8` | Stat 1 (`0..99`) |
