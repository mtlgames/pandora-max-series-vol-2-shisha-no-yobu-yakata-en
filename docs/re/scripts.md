# Script bytecode and pointers (`SYSD.GRP/*.DAT`)

All findings below are **verified** by disassembly of the unpacked main EXE (`0x80028690..0x8002EFB0`, `0x80038244..0x800396DC`) and scanning all 157 `.DAT` files in `SYSD.GRP`.

## File layout (all 157 `.DAT` files)
Every `.DAT` file in `SYSD.GRP` has three contiguous sections:

| Range | Contents |
|---|---|
| `0x0000 .. 0x0003` | `u32 label_table_off` (`w0`) — byte offset to Section 3 |
| `0x0004 .. 0x000F` | 12 bytes unused compiler heap garbage (preserve verbatim for identity roundtrip) |
| `0x0010 .. str_pool_start - 1` | **Bytecode** (PC starts at `script_base + 0x10`, verified at `0x8002879C`) |
| `str_pool_start .. w0 - 1` | **String pool** — NUL-terminated ASCII paths, label names, and dialogue strings (with self-framing `0x01..0x20` control codes) |
| `w0 .. EOF` | **Label / symbol table** — `N` × 32-byte records + 4-byte `0x00000000` terminator (`(file_size - w0) % 32 == 4` holds for 157/157 files) |

### Label table record (32 bytes)
- `0x00 .. 0x18` holds a NUL-terminated ASCII or Shift-JIS name of up to 24 bytes plus terminator and compiler residue.
- `0x19 .. 0x1B` holds `02 00 01`.
- `0x1C .. 0x1F`: `u32 bytecode_off` (file offset into Section 1)

## VM instruction & pointer format
- **Opcode fetch (`0x80038348..0x80038458`)**: reads 2 bytes `(group_byte, subop_byte)`.
  - `group_byte` is looked up in the 17-byte table at `0x8006BD5C`:
    `[0x01, 0x11, 0x12, 0x13, 0x15, 0x16, 0x17, 0x18, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0xF0]`
  - Dispatches via `0x8006BD70[group_idx](subop_byte)`, which indexes per-group handler tables (e.g., group `0x01` at `0x8006B888`, 309 entries total across the contiguous handler tables).
- **Expression / argument evaluator (`0x8002EA1C`)**:
  - Reads a 1-byte type tag `t`:
    - `t = 0`: `i8` (1 byte)
    - `t = 1` or `5`: `i16` (2 bytes)
    - `t = 2`, `4`, or `6`: `u32` (4 bytes)
    - **`t = 3`**: **`u32 file_offset` (4 bytes)** — used for **both** bytecode jump/call offsets (`< str_pool_start`) and **string pool offsets (`>= str_pool_start`)**!
    - `t = 7`: variable lookup (`u8 scope`, `u8 sub`, `i16 index` -> `0x80028A28`)
    - `t = 8..0x1C`: expression operators (`0x08` = `(`, `0x09` = `)` / end-of-expr, arithmetic/comparison ops via jump table `0x80010824`)
- **String resolution (`0x800287A8`)**: computes `script_base + offset` and copies up to `0xFFFF` bytes until `0x00` (or passes `script_base + offset` directly to `0x800164AC`).

## Repointing strategy (for Phase 4 / Phase 5 / Phase 7)
- Keep Section 1 (**bytecode**, `0x10 .. str_pool_start`) at its **exact original offsets** — then **zero** bytecode jump/call offsets or label-table offsets need to move!
- Rebuild only Section 2 (**string pool**, `str_pool_start .. new_w0`), append Section 3 (**label table**) unchanged at `new_w0`, update `u32 w0` at offset `0x0000`, and update every `03 <u32>` pointer in Section 1 whose original target lay in `[str_pool_start .. old_w0)`.

### Exact pool boundaries (verified by `tests/test_extract.py` on Rev 1)

All 157 entries end their common code with `11 01 08 00 00 09 01 07`. In `HY02MAYU.DAT` another 23 bytes follow, including a final message pointer at 0x2262. Round the end of code up to 4 bytes. From there to the symbol table every byte belongs to two successive pools and their alignment. In each pool the references appear in increasing code order. The single reversal in reference order separates them.

1. 8,622 C strings with **one NUL** each. Translate the title operand of `01 5C` and the first (display) operand of `27 01`. Preserve paths, empty arguments and jump keys, even Japanese ones identical to the display text. Align to 4 bytes, retaining any original filler in an identity build.
2. 9,615 text-engine strings with **four NULs** after the last whole token, then align the pool to 4 bytes. Walk controls by their length byte. The extractor validates the instruction and expression suffix for every text reference (`12 02`, `12 0B`, `13 03/05/09/0A`). Formatting-only calls remain in the data inventory.

The test independently enumerates every unaligned `03 <u32>` targeting the pools, checks all 18,237 starts, consumes 1,141,548 pool bytes including padding and verifies 12,460 symbols. No interior targets remain. The 12 unused header bytes and alignment bytes can contain fragments of compiler input. No three-character Shift-JIS runs were found inside code proper. Both copies of `JIKKEN.DAT` have identical bytes and use the same translation IDs. Patch both physical directory entries.

## Phase 2 debug-tool lead (`DBGMENU.DAT` & `MAIN.DAT`)
- **`SYSD.GRP/DBGMENU.DAT`** is a complete developer debug menu shipped on the retail disc! Its labels include `デバッグメニュー` (`0x001F`), `序章` (`0x00F0`), `１章` (`0x0140`), effect tests (`花びら`, `血しぶきＡ/Ｂ`, `攻撃`, `フラッシュＢ`, `みどり`, `死体Ａ/Ｂ`, `断末魔１..３`), etc.
- **`SYSD.GRP/MAIN.DAT`** contains:
  - Label `0x00C7` (`メインメニュー`) referencing `\SYSD.GRP\DBGMENU.DAT` at bytecode offset `0x013F`.
  - Label `0x031A` (`色々ラベルジャンプ`) has chapter and label warp entries. The executable table at 0x80060498 matches all 52 title lines before EOF.
- In Phase 2, triggering `DBGMENU.DAT` or patching the script loader/VM state (`*(u32*)0x8007598C`) from Lua gives instant cold-boot warps to every scene, ending, minigame, and Omake screen!
