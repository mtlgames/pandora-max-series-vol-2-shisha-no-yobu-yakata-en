"""Extract Rev 1 Japanese text, retaining original member offsets and reference sites."""
import argparse
import json
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from struct import unpack_from

import build
import check_rom
from disc import archive, executable, members
from tbl import Table

ROOT = build.ROOT
SCRIPT = ROOT / "script"
EXE = "SLPS_025.51"
BASE = 0x80010000
OVERLAY = 0x801CD8E0


def sjis():
    for lead in range(0x81, 0xFD):
        for low in range(0x40, 0xFD):
            pair = bytes((lead, low))
            try:
                char = pair.decode("cp932")
            except UnicodeDecodeError:
                continue
            if len(char) == 1 and char.encode("cp932") == pair:
                yield f"{pair.hex()}={char}"


GLYPHS = list(sjis())
TABLES = {
    "engine": Table(GLYPHS + (ROOT / "tbl/jp.tbl").read_text(encoding="utf8").splitlines()),
    "fixed": Table(GLYPHS + ["5e6d={nl}", "5e4c={page}"]),
    "sjis": Table(GLYPHS + ["09={tab}"] + [f"{x:02X}={chr(x)}" for x in range(32, 127)]),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def u32(b, pos):
    return unpack_from("<I", b, pos)[0]


def engine_end(b, pos, limit):
    """Stop at a boundary NUL, even with embedded zeroes or unfamiliar opcodes."""
    while pos < limit and b[pos]:
        pos += b[pos] + 1 if b[pos] <= 32 else 2
    require(pos < limit, f"no terminator before {limit:#x}")
    return pos


class Bank:
    def __init__(self, source, raw, base=None):
        self.source = source
        self.raw = raw
        self.rows = []
        self.data = []
        self.pointers = defaultdict(list)
        if base is not None:
            for site in range(0, len(raw) - 3, 4):
                target = u32(raw, site) - base
                if 0 <= target < len(raw):
                    self.pointers[target].append(site)

    def add(self, start, stop, box, codec="engine", *, ptr=None, limit=None, data=False):
        prefix = "PCK_" if self.source.startswith("DATA.GRP/TABLE.PCK/") else ""
        uid = f"{prefix}{Path(self.source).stem}_{start:05X}"
        raw = self.raw[start:stop]
        table = TABLES[codec]
        jp, used = table.decode(raw, length=len(raw))
        require(used == stop - start and table.encode(jp) == raw, f"{uid}: roundtrip")
        require(not re.search(r"\[[0-9A-F]{2}\]", jp), f"{uid}: unknown bytes in {jp[:120]}")
        row = dict(id=uid, offset=start, size=used, ptr=self.pointers[start] if ptr is None else ptr,
                   codec=codec, box=box, max=limit, jp=jp)
        if data:
            self.data.append(dict(row, status="data"))
        else:
            self.rows.append(row)

    def document(self, lang):
        return dict(source=self.source, entries=[dict(r, **{lang: ""}, status="todo", notes="")
                                                 for r in self.rows])


# Each string argument is a tagged 32-bit offset. Check the full suffix of the
# instruction for the text pool, including both forms of choice index.
TEXT_OP = re.compile(rb"(?:(\x12[\x02\x0b]|\x13[\x03\x05])\x08(?:\x00.|\x08\x07\xff\xe0..\x09)\x09"
                     rb"|(\x13[\x09\x0a])\x08\x00.\x09\x08(?:\x00.|\x01..)\x09)\x03\Z", re.S)
FOOTER = bytes.fromhex("11 01 08 00 00 09 01 07")
EXTRA = bytes.fromhex("25 07 08 00 02 09 08 00 00 09 12 0b 08 00 00 09 03 3c 2c 00 00 01 07")


def scenario(bank):
    b = bank.raw
    labels = u32(b, 0)
    stop = b.rindex(FOOTER, 16, labels) + len(FOOTER)
    if b.startswith(EXTRA, stop):  # HY02MAYU has one last message after the common return.
        stop += len(EXTRA)
    first = (stop + 3) & ~3
    require(len(b) % 4 == 0 and (len(b) - labels) % 32 == 4 and b[-4:] == bytes(4), bank.source)
    for i in range(labels, len(b) - 4, 32):
        require(b[i+25:i+28] == b"\x02\x00\x01" and 16 <= u32(b, i+28) < stop, f"label {i:#x}")
        bank.add(i, b.index(0, i, i+25), "symbol", "sjis", data=True)

    refs = {}
    for match in re.finditer(b"\x03", b[16:stop-4]):
        site = match.start() + 17
        target = u32(b, site)
        if first <= target < labels:
            require(target not in refs, f"{bank.source}: repeated pointer to {target:#x}")
            refs[target] = site
    # The compiler emits two consecutive lists, each in reference order.
    starts = sorted(refs)
    second, = [q for p, q in zip(starts, starts[1:]) if refs[p] > refs[q]]
    last_key = starts[starts.index(second)-1]
    pos = first
    for p in starts:
        require(pos == p, f"{bank.source}: expected reference at {pos:#x}, got {p:#x}")
        site = refs[p]
        if p < second:
            end = b.index(0, p, second)
            if b[site-3:site-1] == b"\x01\x5c" and b[p] >= 128:
                box = "title"
            elif b[site-7:site-1] == b"\x27\x01\x08\x00\x00\x09":
                box = "debug_choice"
            else:
                box = "path_or_key"
                require(b[p] < 128 or b[site-6] == 3, f"unknown JP argument {bank.source}:{p:x}")
            bank.add(p, end, box, "sjis", ptr=[site], data=box == "path_or_key")
            pos = end + 1
            if p == last_key:
                pos = (pos + 3) & ~3
        else:
            op = TEXT_OP.search(b[site-16:site])
            require(op, f"{bank.source}: unknown text opcode at {site:#x}")
            end = engine_end(b, p, labels)
            require(b[end:end+4] == bytes(4), f"{bank.source}: short terminator at {end:#x}")
            box = "choice" if (op[1] or op[2])[0] == 0x13 else "dialogue"
            if bank.source.endswith("/ENDING.DAT") and op[1] == b"\x12\x02":
                box = "credits"
            # Formatting-only calls are still needed at insertion time.
            i = p
            while i < end and b[i] <= 32 and b[i+1] not in (0x17, 0x18, *range(0x1B, 0x20), 0x22, 0x23, 0x24):
                i += b[i] + 1
            bank.add(p, end, "format" if i == end else box, ptr=[site], data=i == end)
            pos = end + 4
    require((pos + 3) & ~3 == labels, f"{bank.source}: uncovered pool tail")


def strings(bank, start, stop, box):
    """A sequence of engine strings with optional inter-string NUL padding."""
    while start < stop:
        if bank.raw[start] == 0:
            start += 1
            continue
        end = engine_end(bank.raw, start, stop)
        bank.add(start, end, box, limit=end-start, data=box in ("digits", "format"))
        start = end + 1


def main_text(bank):
    b = bank.raw
    for p in (0x28, 0x8C, 0xFC, 0x1F8, 0x734, 0x750, 0x76C, 0x7A4, 0xA58, 0xA64,
              0xAB0, 0xADC, 0xB1C, 0xB6C, 0x5058A, 0x6589C):
        end = b.index(0, p)
        bank.add(p, end, "disc_title" if p in (0xFC, 0x5058A) else "system", "sjis", limit=end-p)
    for area in (
        (0x2A4, 0x2C4, "item"), (0x2C4, 0x688, "title"), (0x1024, 0x1045, "digits"),
        (0x2A340, 0x2A69A, "convert"), (0x2A69A, 0x2A6C4, "format"),
        (0x2A6C4, 0x2A838, "convert"),
        (0x50144, 0x501DB, "disc"), (0x59EA0, 0x5A399, "card"),
        (0x658B4, 0x65948, "name"), (0x65948, 0x65964, "item"),
        (0x659C4, 0x659D8, "format"),
    ):
        strings(bank, *area)
    bank.add(0x4EA2C, 0x4EA4C, "digits", data=True)
    bank.add(0x50714, 0x50742, "save_title", "sjis", limit=46)
    bank.add(0x50742, 0x50754, "clock", "sjis", data=True)
    bank.rows.sort(key=lambda r: r["offset"])


# Exclusive ends. Do not extend these into adjacent paths, instructions or
# compiler padding. NAME includes the keyboard grids for the phase 5 redesign.
AREAS = {
    "ADVMAIN": [(0x8, 0x2C8, "item"), (0x2C8, 0x2D7, "inventory")],
    "NAME": [(0x16CC, 0x1715, "format"), (0x1715, 0x1764, "name_entry"),
             (0x19F8, 0x1B84, "name_entry")],
    "YCRD": [(0x1DC, 0x298, "cards"), (0x2C0, 0x3C8, "rules")],
    "KNGM_0": [(0x234, 0x304, "king"), (0x428, 0x434, "king"), (0x47C, 0xA2D, "rules")],
    "LONE_0": [(0xFC0, 0x1048, "last_one"), (0x1650, 0x20A0, "rules"),
               (0x20B8, 0x221C, "rules")],
    "DCHO_0": [(0x27C, 0xB98, "info"), (0xC44, 0x1220, "question_no"),
               (0x1260, 0x1334, "qa_menu"), (0x1530, 0x1560, "unlock")],
    "DKGD_0": [(a, z, "preview") for a, z in (
        (0x160, 0x1B8), (0x1FC, 0x294), (0x338, 0x390), (0x4BC, 0x51C),
        (0x604, 0x774), (0x830, 0x894), (0x8C0, 0x8F4), (0xAF8, 0xC40),
        (0xDAC, 0xE00), (0xF74, 0x133D))],
}


def overlay(bank):
    for area in AREAS.get(Path(bank.source).stem, []):
        strings(bank, *area)
    if bank.source.endswith("/NAME.BIN"):
        # The renderer displays three grids. The input code addresses every
        # row separately, starting after the leading clear or newline.
        b = bank.raw
        for grid in range(3):
            p = 0x1764 + grid*220
            require(b[p:p+2] == b"\x01\x08" and b[p+218:p+220] == bytes(2), "grid frame")
            bank.add(p, p+2, "format", data=True)
            for row in range(6):
                site = 0x163C + 4*(grid*6 + row)
                start = u32(b, site) - OVERLAY
                require(start == p+2+36*row and b[start+34:start+36] == b"\x01\x07", "grid row")
                bank.add(start, start+34, "keyboard", limit=34)
                bank.add(start+34, start+36, "format", data=True)
        bank.rows.sort(key=lambda r: r["offset"])
    for m in re.finditer("０１２３４５６７８９".encode("cp932"), bank.raw):
        if not any(r["offset"] <= m.start() < r["offset"] + r["size"] for r in bank.rows):
            bank.add(m.start(), m.end(), "digits", data=True)


def fixed(bank):
    b = bank.raw
    name = Path(bank.source).stem
    if name.startswith("TX"):
        require(len(b) == 143 and b[140:] == b"\r\n\x1a", name)
        for p, q, box in [(0, 20, "opponent"), (20, 80, "challenge"), (80, 140, "result")]:
            bank.add(p, q, box, "fixed", limit=q-p)
        return
    if name.startswith("EV"):
        n = b[0]
        start, stride, prefix, box = 1+18*n, 514, 2, "event"
        for p in range(1, start, 18):
            bank.add(p, p+18, "image", "sjis", data=True)
    else:
        n, start, prefix = 50, 0, 0
        stride, box = {"QDAT": (50, "question"), "ADAT": (230, "answer")}[name]
    require(len(b) == start + n*stride, name)
    for i in range(start, len(b), stride):
        p, q = i+prefix, i+stride
        require(not prefix or b[i:p] in (b"\0\0", b"\1\0"), name)
        end = b.index(0, p, q)
        require(not any(b[end:q]), f"{name}: data after terminator at {end:#x}")
        bank.add(p, end, box, "fixed", limit=q-p-1)


def lines(bank):
    b = bank.raw
    pos = 0
    for line in b.splitlines(keepends=True):
        value = line.rstrip(b"\r\n\x1a")
        if value:
            title = bank.source.endswith("TITLE.TXT") and value != b"EOF"
            bank.add(pos, pos+len(value), "title" if title else "index", "sjis", data=not title)
        pos += len(line)


def extract(tree):
    bank = Bank(EXE, executable((tree / EXE).read_bytes()), BASE)
    main_text(bank)
    yield bank
    groups = ("SYSD.GRP", "OVERLAY.GRP", "LONE.BIN", "DCHO.BIN", "DATA.GRP",
              "SYSDATA.GRP", "SISOUND.GRP")
    for group in groups:
        raw = (tree / group).read_bytes()
        for name, pos, size in members(raw):
            if not name.endswith((".TXT", ".DAT", ".LBL")) and group != "OVERLAY.GRP":
                if name == "TABLE.PCK":
                    for sub, payload in archive(raw[pos:pos+size], pck=True).items():
                        bank = Bank(f"{group}/{name}/{sub.upper()}", payload)
                        lines(bank)
                        yield bank
                continue
            bank = Bank(f"{group}/{name}", raw[pos:pos+size], OVERLAY if group == "OVERLAY.GRP" else None)
            if group == "OVERLAY.GRP":
                overlay(bank)
            elif group in ("LONE.BIN", "DCHO.BIN"):
                fixed(bank)
            elif name.endswith(".DAT"):
                scenario(bank)
            elif name == "NAMEDIC.TXT":
                # Conversion dictionary, read only. Validate both fields, including empty keys.
                require(bank.raw.endswith(b"\r\x1a"), name)
                for field in re.split(rb"[\t\r]", bank.raw[:-1]):
                    text, _ = TABLES["sjis"].decode(field, length=len(field))
                    require(TABLES["sjis"].encode(text) == field, name)
            else:
                lines(bank)
            yield bank


def catalog(tree):
    banks = {}
    for bank in extract(tree):
        original = banks.setdefault(bank.source, bank)
        require(original.raw == bank.raw, f"distinct copies of {bank.source}")
    # Use the actual executable title table as translation memory. Some of
    # its 52 slots share the same string. Do not deduplicate dialogue by JP.
    titles = {r["jp"]: r["id"] for r in banks[EXE].rows if r["box"] == "title"}
    for bank in banks.values():
        for r in bank.rows:
            if r["box"] == "title" and r["jp"] in titles and r["id"] != titles[r["jp"]]:
                r["dup"] = titles[r["jp"]]
    return banks


def filename(source):
    return Path(source + ".json")


def dump(banks, out, lang, *, force=False):
    written = 0
    for source, bank in banks.items():
        if not bank.rows:
            continue
        dest = out / filename(source)
        if dest.exists() and not force:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w" if force else "x", encoding="utf8", newline="\n") as fp:
            json.dump(bank.document(lang), fp, ensure_ascii=False, indent=1)
            fp.write("\n")
        written += 1
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=SCRIPT)
    parser.add_argument("--lang", default="en")
    parser.add_argument("--force", action="store_true", help="overwrite existing translations")
    parser.add_argument("--audit", type=Path, help="optional JSONL of non-dialogue data, e.g. work/data.jsonl")
    args = parser.parse_args()
    check_rom.check()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp).relative_to(ROOT)
        build.unpack(folder / "tree", folder / "layout.xml")
        banks = catalog(ROOT / folder / "tree")
    n = dump(banks, args.out, args.lang, force=args.force)
    if args.audit:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        with args.audit.open("w", encoding="utf8") as fp:
            for bank in banks.values():
                for row in bank.data:
                    print(json.dumps(dict(source=bank.source, **row), ensure_ascii=False), file=fp)
    counts = Counter(row["box"] for bank in banks.values() for row in bank.rows)
    print(f"{n} files written, {sum(counts.values())} translatable entries, {len(counts)} groups")


if __name__ == "__main__":
    main()
