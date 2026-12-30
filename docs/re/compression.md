# Compression

## Pandora Box 32-bit bitstream LZSS (**verified** byte-exact on `SLPS_025.51` and 281 `.DIV`/`.ANI` graphics)

Two identical implementations exist on disc:
1. **`SLPS_025.51` self-extractor stub**: entry `0x8012F464` calls decompressor `0x8012F48C(src=0x80100000, dst=0x8000FFF8)`, then jumps to `*(u32*)0x8000FFFC` (`0x800133D4`). Unpacks `0x66008` (417,800) bytes; first 8 bytes at `0x8000FFF8` are `(load_addr=0x80010000, entry_pc=0x800133D4)`, followed by the `0x66000`-byte main EXE image.
2. **Runtime asset decompressor**: `0x8001D2E8(src)` allocates `*(u32*)src` bytes and calls `0x8001CF08(src, dst)`. Used by `.DIV`/`.ANI` files with compression flag `2` (281 files across `SIGRAPH.GRP`, `TGRAPH.GRP`, `RUGRAPHY.GRP`, `DATA.GRP/ENDING00.PCK`).

No `.DAT` script, `.GRP` header, `.FONT`, `.TIM`, `.FUS`, `.SFS`, `.PCK`, or overlay is compressed.

### Stream layout
- `0x00`: `i32 uncompressed_size` (little-endian)
- `0x04..`: interleaved 32-bit little-endian words feeding **three separate refill-on-empty buffers** from the same input cursor `a0`:
  - **Bit buffer** (`v0`, `v1` remaining bits): pulls a `u32` when `v1 == 0`, reads MSB-first (`bit = v0 >> 31`, `v0 <<= 1`). Multi-bit reads (`get_bits(n)`) span across a `u32` refill.
  - **Byte buffer** (`t6`, `t7` remaining bytes): pulls a `u32` when `t7 == 0`, yields bytes LSB-first (`b = t6 & 0xFF`, `t6 >>= 8`).
  - **Halfword buffer** (`t8`, `t9` remaining halfwords): pulls a `u32` when `t9 == 0`, yields `u16`s LSB-first (`h = t8 & 0xFFFF`, `t8 >>= 16`).

### Decoding loop (while `remaining > 0`)
1. Read 1 bit:
   - **`0` (literal)**: output `get_byte()`, `remaining -= 1`.
   - **`1` (match)**: read 1 more bit:
     - **`0` (short match)**:
       - `disp = get_byte() - 256` (`-256 .. -1`)
       - `c = get_bits(2)`
       - if `c != 3`: `length = c + 2` (`2..4`)
       - else: `length = 5 + ext_len()`
     - **`1` (long match)**:
       - `h = get_u16()`
       - `t4 = (h >> 13) & 7`
       - `disp = (h | 0xE000) - 0x10000` (`-8192 .. -1`)
       - if `t4 != 7`: `length = t4 + 3` (`3..9`)
       - else: `length = 10 + ext_len()`
2. `ext_len()`: count consecutive `1` bits until a `0` bit -> `t0`. If `t0 == 0`, add `0`; else add `1 + get_bits(t0)`.
3. Copy `length` bytes from `out[len(out) + disp]` (if `disp == -1`, repeat `out[-1]` `length` times; overlapping copies proceed byte-by-byte).

### Recompression notes
- For `.DIV`/`.ANI` graphics we edit (e.g., `YMOJI*.DIV`, `IC_*.DIV`), we can either recompress with this LZSS format (trivial greedy encoder + exact interleaving of the 3 streams) or store them uncompressed (`comp = 0`, changing byte `0x0F` of the `.DIV` header from `0x02` to `0x00` — the loader `0x80014994` natively supports `comp = 0`!). Test both in Phase 5/6.

## Type-1 `.DIV` MDEC/BS compression (**verified** via `0x800149C8`)
- 45 full-screen photographic backgrounds in `SIGRAPH.GRP` (`B052_1.DIV`, `YB*.DIV`, `LO*.DIV`) have header byte `0x0F == 1` and decode via `0x8001354C`/`0x80013648` (PS1 MDEC). None of them are UI or caption assets.
