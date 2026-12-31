"""Proportional ASCII, fixed keyboard cells and legacy controls for Pandora Box."""

from collections import defaultdict
from struct import pack, pack_into, unpack_from

PRINTABLE = "".join(map(chr, range(32, 127)))
# Small outlined punctuation missing from the original Latin set.
MARKS = {
    "@": "000111100/001000010/010011101/100100101/100100101/100100101/100011010/010000000/001000010/000111100",
    " ": "000/000",
    '"': "101/101/101",
    "'": "1/1/1",
    "#": "01010/01010/11111/01010/11111/01010/01010",
    "$": "00100/01111/10100/10100/01110/00101/00101/11110/00100",
    ",": "011/011/010/100",
    ".": "11/11",
    "-": "11111",
    ":": "11/11/00/00/00/11/11",
    ";": "011/011/000/000/000/011/011/010/100",
    "*": "00100/10101/01110/10101/00100",
    "<": "0001/0010/0100/1000/0100/0010/0001",
    ">": "1000/0100/0010/0001/0010/0100/1000",
    "[": "111/100/100/100/100/100/100/100/100/100/111",
    "]": "111/001/001/001/001/001/001/001/001/001/111",
    "\\": "10000/10000/01000/01000/00100/00100/00010/00010/00001/00001",
    "^": "00100/01010/10001",
    "_": "111111",
    chr(96): "10/01",
    "{": "011/010/010/010/010/100/010/010/010/010/011",
    "|": "/".join(["1"] * 11),
    "}": "110/010/010/010/010/001/010/010/010/010/110",
    "~": "0110001/1001001/1000110",
}


def read_font(raw):
    result = {}
    for i in range(0, len(raw), 8):
        block, pos = unpack_from("<II", raw, i)
        if not block:
            break
        j = block >> 8
        while raw[j]:
            lo, words, w, h = raw[j : j + 4]
            assert h == 15 and words == w
            result[bytes((block & 255, lo))] = (w, raw[pos : pos + 4 * w])
            j += 4
            pos += 4 * w
    return result


def write_font(glyphs):
    groups = defaultdict(list)
    for key, glyph in sorted(glyphs.items()):
        groups[key[0]].append((key[1], glyph))
    blob = bytearray((len(groups) + 1) * 8)
    base = len(blob) + (len(groups) + len(glyphs)) * 4
    pictures = bytearray()
    for i, (lead, group) in enumerate(groups.items()):
        pack_into("<II", blob, i * 8, len(blob) * 256 + lead, base + len(pictures))
        for lo, (w, data) in group:
            blob.extend(pack("4B", lo, w, w, 15))
            pictures.extend(data)
        blob.extend(bytes(4))
    return bytes(blob + pictures)


def glyph(lines):
    width = len(lines[0])
    n = sum(v << (2 * i) for i, v in enumerate(v for line in lines for v in line))
    return width, n.to_bytes(4 * width, "little")


def mark(ch):
    mask = MARKS[ch].split("/")
    y = (
        1 if ch in "\"'^" + chr(96) else
        10 if ch in ".," else
        12 if ch == "_" else
        5 if ch in ":;" else
        6 - len(mask) // 2
    )
    ink = {(i + 1, j + y) for j, line in enumerate(mask) for i, v in enumerate(line) if v == "1"}
    rim = {(i + x, j + y) for i, j in ink for x in (-1, 0, 1) for y in (-1, 0, 1)}
    return glyph(
        [[3 if (i, j) in ink else int((i, j) in rim) for i in range(len(mask[0]) + 2)] for j in range(15)]
    )


def shift_up(g, dy):
    if not dy:
        return g
    w, data = g
    bits = int.from_bytes(data, "little")
    rows = [
        [((bits >> (2 * ((y + dy) * w + x))) & 3) if y + dy < 15 else 0 for x in range(w)]
        for y in range(15)
    ]
    return glyph(rows)


def alphabet(original):
    out = {}
    for c in PRINTABLE:
        if c in MARKS:
            out[c] = mark(c)
        else:
            g = original[chr(ord(c) + 0xFEE0).encode("cp932")]
            dy = 0 if c in "gjpqy!%()/?" else 1 if c == "Q" else 2
            out[c] = shift_up(g, dy)
    return out


def keyboard_cell(g):
    w, data = g
    bits = int.from_bytes(data, "little")
    return glyph(
        [
            [
                (bits >> (2 * (y * w + x))) & 3 if 0 <= x < w else 0
                for x in range(-((15 - w) // 2), 15 - (15 - w) // 2)
            ]
            for y in range(15)
        ]
    )


def font(raw, alpha, keyboard=False, extra=None):
    # Keep system symbols and digits. Kanji banks are unnecessary on the
    # English disc. Never increase a font allocation or move a following member.
    source = read_font(raw)
    result = {k: v for k, v in source.items() if k[0] == 0x81 or k[0] == 0x82 and k[1] < 0x80}
    result.update({bytes((0x80, ord(c))): g for c, g in alpha.items()})
    if keyboard or len(raw) >= 40000:
        result.update({bytes((0x85, ord(c))): keyboard_cell(g) for c, g in alpha.items()})
    # Remap low-lead button/underline icons above 0x80 so 1-byte ASCII never eats them.
    for old, new in ((b"__", b"\x86_"), (b"LL", b"\x86L"), (b"Ll", b"\x86l"), (b"RR", b"\x86R"), (b"Rr", b"\x86r")):
        if old in source:
            result[new] = source[old]
    if extra:
        result.update(extra)
    packed = write_font(result)
    assert len(packed) <= len(raw) and read_font(packed) == result
    return packed.ljust(len(raw), b"\0")


def extent(text, alpha, spacing=1):
    return sum(alpha[c][0] + spacing for c in text) - (spacing if text else 0)


def grid(row):
    # 17 cells on 17px centres. The two gutters and unused cells are
    # the engine's native blank so the input routine skips them.
    page, line = divmod(row, 6)
    blocks = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", "0123456789.-'!?&+/@#()[]:,%")
    order = ((0, 1, 2), (1, 0, 2), (2, 0, 1))[page]
    return " ".join(blocks[i].ljust(30)[5 * line : 5 * line + 5] for i in order)


def cells(value):
    return b"".join(b"\x81\x40" if c == " " else bytes((0x85, ord(c))) for c in value)
