"""Save editor for Pandora Max Series Vol. 2: Shisha no Yobu Yakata (PS1, SLPS-02551 Rev 1).

Always edits a game-written PS1 memory card (.mcd) base rather than building from zeros.
See tools/debug/save_layout.md for the verified field map.

Usage:
    python -X utf8 tools/debug/save.py inspect work/saves/base.mcd
    python -X utf8 tools/debug/save.py edit work/saves/base.mcd work/saves/day2_unlocks.mcd \\
        --chapter day2 --unlock-all --all-items --completion 512 --affection 50 --playtime-sec 5432
"""
import argparse
import struct
import sys
from pathlib import Path

SAVE_FILENAME = b"BISLPS-02551-950YKT0"
MAGIC = b"PandoraBox950Sys"
GAME_ID = b"YKT0"

# Verified (title_idx, file_idx, label_idx) checkpoints from TITLE.TXT / FILELIST.TXT / LABEL.TXT
CHAPTERS = {
    "prologue": (0, 2, 2),    # 序章・公園 -> SI01_00.DAT (0002)
    "day1":     (2, 3, 4),    # １日目・無人駅 -> SI01_01.DAT (1001)
    "day1_end": (11, 6, 12),  # １日目・夕食 -> SI01_04.DAT (1017)
    "day2":     (14, 8, 16),  # ２日目・起床 -> SI02_00.DAT (2001)
    "day3":     (24, 13, 26), # ３日目・起床 -> SI03_00.DAT (3001)
}


def find_save_slot(mcd: bytes) -> int:
    """Return 1-based PS1 memory card slot index holding BISLPS-02551-950YKT0."""
    if len(mcd) != 131072:
        raise ValueError(f"expected 131072-byte PS1 .mcd, got {len(mcd)}")
    for slot in range(1, 16):
        hdr = mcd[slot * 128 : (slot + 1) * 128]
        if hdr[0] == 0x51 and hdr[10 : 10 + len(SAVE_FILENAME)] == SAVE_FILENAME:
            return slot
    raise ValueError("no Shisha no Yobu Yakata save slot (BISLPS-02551-950YKT0) found in card")


def fix_dir_xor(mcd: bytearray, slot: int) -> None:
    """Recompute PS1 memory card directory frame XOR byte at +0x7F."""
    base = slot * 128
    x = 0
    for b in mcd[base : base + 127]:
        x ^= b
    mcd[base + 127] = x


def payload_bounds(mcd: bytes, slot: int) -> tuple[int, int, int]:
    """Return (block_off, data_off, data_size) for the save slot."""
    blk = slot * 0x2000
    sig, gid, schema_sz = struct.unpack_from("<16s4sI", mcd, blk + 0x200)
    if sig != MAGIC or gid != GAME_ID:
        raise ValueError(f"unexpected save header sig={sig!r} gid={gid!r}")
    data_sz = struct.unpack_from("<I", mcd, blk + 0x218)[0]
    data_off = blk + 0x218 + schema_sz
    return blk, data_off, data_sz


def set_bit(buf: bytearray, base: int, idx: int, val: int = 1) -> None:
    off = base + (idx >> 3)
    mask = 1 << (idx & 7)
    if val:
        buf[off] |= mask
    else:
        buf[off] &= ~mask


def update_sc_playtime(mcd: bytearray, blk: int, frames: int) -> None:
    """Update the Shift-JIS play time digits (HHH:MM:SS) in the PS1 SC header at blk+0x32."""
    total_sec = frames // 60
    h = min(999, total_sec // 3600)
    m = (total_sec % 3600) // 60
    s = total_sec % 60
    # Fullwidth SJIS digits '０'..'９' are 0x82 0x4F..0x58
    digits = [h // 100, (h // 10) % 10, h % 10, m // 10, m % 10, s // 10, s % 10]
    offsets = [0x33, 0x35, 0x37, 0x3B, 0x3D, 0x41, 0x43]
    for off, d in zip(offsets, digits):
        mcd[blk + off] = 0x4F + d


def cmd_inspect(path: Path) -> int:
    mcd = path.read_bytes()
    slot = find_save_slot(mcd)
    blk, doff, dsz = payload_bounds(mcd, slot)
    dat = mcd[doff : doff + dsz]
    frames = struct.unpack_from("<I", dat, 0x000)[0]
    title_idx, file_idx = struct.unpack_from("<HH", dat, 0x006)
    label_idx = struct.unpack_from("<I", dat, 0x00A)[0]
    e9 = struct.unpack_from("<H", dat, 0x49D)[0]
    ea = struct.unpack_from("<H", dat, 0x49F)[0]
    comp_bits = sum(bin(b).count("1") for b in dat[0x41D : 0x49D])
    flag_bits = sum(bin(b).count("1") for b in dat[0x08A : 0x10A])
    aff = list(struct.unpack_from("<12b", dat, 0x10A))
    name_raw = dat[0x4A1 : 0x4C5]
    if name_raw[0] == 1:
        parts = name_raw[1:].split(b"\x00", 2)
        custom_name = f"{parts[0].decode('ascii', errors='replace')} {parts[1].decode('ascii', errors='replace')}"
    else:
        custom_name = "(default)"
    sc_title = mcd[blk + 4 : blk + 68].split(b"\x00")[0].decode("cp932", errors="replace")
    print(f"File: {path} (slot {slot}, data {dsz} B @ 0x{doff:x})")
    print(f"  SC title:   {sc_title!r}")
    print(f"  Playtime:   {frames} frames ({frames // 3600}m {(frames // 60) % 60}s)")
    print(f"  Checkpoint: title_idx={title_idx}, file_idx={file_idx}, label_idx={label_idx}")
    print(f"  Flags:      group04={flag_bits} bits set, completion={comp_bits}/1024 bits")
    print(f"  Sys bits:   E9=0x{e9:04x}, EA=0x{ea:04x} (omake={(ea>>1)&1}, continue={(ea>>2)&1})")
    print(f"  Name:       {custom_name}")
    print(f"  Affection:  {aff}")
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    mcd = bytearray(Path(args.base).read_bytes())
    slot = find_save_slot(mcd)
    blk, doff, _ = payload_bounds(mcd, slot)

    if args.chapter:
        t_idx, f_idx, l_idx = CHAPTERS[args.chapter]
        struct.pack_into("<HH", mcd, doff + 0x006, t_idx, f_idx)
        struct.pack_into("<I", mcd, doff + 0x00A, l_idx)
    if args.title_idx is not None:
        struct.pack_into("<H", mcd, doff + 0x006, args.title_idx)
    if args.file_idx is not None:
        struct.pack_into("<H", mcd, doff + 0x008, args.file_idx)
    if args.label_idx is not None:
        struct.pack_into("<I", mcd, doff + 0x00A, args.label_idx)

    if args.playtime_sec is not None:
        frames = args.playtime_sec * 60
        struct.pack_into("<I", mcd, doff + 0x000, frames)
        update_sc_playtime(mcd, blk, frames)

    if args.unlock_all:
        for idx in (0x2BC, 0x2BD, 0x2BE, 0x2BF, 0x2CA, 0x2CB, 0x384):
            set_bit(mcd, doff + 0x08A, idx, 1)
        set_bit(mcd, doff + 0x49D, 9, 1)  # Information
        set_bit(mcd, doff + 0x49F, 1, 1)  # Omake
        set_bit(mcd, doff + 0x49F, 2, 1)  # Continue

    if args.all_items:
        for idx in range(300, 309):
            set_bit(mcd, doff + 0x08A, idx, 1)
        for idx in range(11):
            set_bit(mcd, doff + 0x49D, idx, 1)

    if args.name:
        given, family = args.name
        blob = b"\x01" + given.encode("ascii") + b"\x00" + family.encode("ascii") + b"\x00"
        if len(blob) > 36:
            raise ValueError(f"custom name blob {len(blob)} B > 36 B")
        mcd[doff + 0x4A1 : doff + 0x4A1 + 36] = blob.ljust(36, b"\x00")

    if args.flag:
        for f in args.flag:
            set_bit(mcd, doff + 0x08A, int(f, 0), 1)

    if args.completion is not None:
        for i in range(1024):
            set_bit(mcd, doff + 0x41D, i, 1 if i < args.completion else 0)

    if args.affection is not None:
        v = max(-99, min(99, args.affection))
        for i in range(12):
            struct.pack_into("<b", mcd, doff + 0x10A + i, v)

    # Ensure Continue flag (EA bit 2) is on so the save loads directly into gameplay
    set_bit(mcd, doff + 0x49F, 2, 1)
    fix_dir_xor(mcd, slot)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(mcd)
    print(f"wrote {out}")
    return cmd_inspect(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="print fields of a save card")
    p_ins.add_argument("mcd")

    p_ed = sub.add_parser("edit", help="edit a game-written base .mcd save")
    p_ed.add_argument("base")
    p_ed.add_argument("out")
    p_ed.add_argument("--chapter", choices=sorted(CHAPTERS), help="set checkpoint preset")
    p_ed.add_argument("--title-idx", type=int)
    p_ed.add_argument("--file-idx", type=int)
    p_ed.add_argument("--label-idx", type=int)
    p_ed.add_argument("--playtime-sec", type=int)
    p_ed.add_argument("--unlock-all", action="store_true")
    p_ed.add_argument("--all-items", action="store_true")
    p_ed.add_argument("--completion", type=int, help="set first N/1024 completion bits")
    p_ed.add_argument("--affection", type=int, help="set all 12 character affection scores (-99..99)")
    p_ed.add_argument("--name", nargs=2, metavar=("GIVEN", "FAMILY"), help="set custom ASCII protagonist name")
    p_ed.add_argument("--flag", action="append", help="set specific group 0x04 bit index (dec or 0x hex)")

    a = ap.parse_args(argv)
    if a.cmd == "inspect":
        return cmd_inspect(Path(a.mcd))
    return cmd_edit(a)


if __name__ == "__main__":
    sys.exit(main())
