"""Rev 1 marker-disc insertion. Never edit the source dump or pristine extracted tree."""

import re
import shutil
from pathlib import Path
from struct import pack_into

import disc
import extract
import latin

import build

STAGE = Path("work/marker")
TREE = Path(build.TREE)
FONT_ARCHIVES = ("FONT.GRP", "SYSDATA.GRP", "DCHO.BIN", "KINGM.BIN", "LONE.BIN", "DIKE.BIN", "DKGD.BIN")
DATA_IDS = {"SLPS_025_00028"}  # script loader label argument, not a message
FRAME_WIDTH = re.compile(
    rb"\x01\x08\x08\x08\x07\xff\xe1\x01\x00\x09\x09\x08"
    rb"((?:\x00.|\x01..)(?:[\x0a\x0b]\x00.)?)\x09\x01\x06\x06",
    re.DOTALL,
)


def classify(bank):
    """Resolve shared display helpers and the choice frame width in E1[1]."""
    if not (bank.source.startswith("SYSD.GRP/") and bank.source.endswith(".DAT")):
        return
    b = bank.raw
    labels = {extract.u32(b, r["offset"] + 28): r["jp"] for r in bank.data if r["box"] == "symbol"}
    calls = []
    for m in re.finditer(rb"\x01\x06\x06....", b, re.DOTALL):
        name = labels.get(m.start() + int.from_bytes(m[0][3:], "little", signed=True) - 9, "")
        if name.startswith(("DSP_MSG", "DSP_WIN", "DEL_WIN", "DSP_TWIN", "DSP_TSW", "DSP_TTS")):
            calls.append((m.start(), name))
    for r in bank.rows:
        site = r["ptr"][0]
        if group(r) in ("choice", "choice_multi"):
            helper = next((name for p, name in reversed(calls) if p < site and name.startswith("DSP_T")), "")
            if helper.startswith("DSP_TSW"):
                m = list(FRAME_WIDTH.finditer(b, max(0, site - 520), site))[-1]
                expr = m[1]
                width = int.from_bytes(expr[1 : 2 + expr[0]], "little")
                if len(expr) > 3:
                    width += expr[-1] if expr[-3] == 10 else -expr[-1]
                assert 80 <= width <= 288
                r["box"] = f"choice_{width}"
        elif group(r) == "dialogue":
            helper = next(
                (
                    name
                    for p, name in reversed(calls)
                    if p < site and not name.startswith(("DSP_TSW", "DSP_TTS", "DSP_WIN_I", "DEL_WIN_I"))
                ),
                "",
            )
            if helper.startswith("DSP_WIN"):
                r["box"] = "speech"
            elif helper.startswith("DSP_TWIN"):
                r["box"] = "caption"


def group(row):
    box, uid, p = row["box"], row["id"], row["offset"]
    if uid in DATA_IDS:
        return "key"
    if box == "dialogue":
        if "画像選択エ" in row["jp"]:
            return "error"
        if uid.startswith("HKBASE") and 0x5CBF <= p < 0x5D40:
            return "story_help"
        if uid.startswith("HKBASE") and p >= 0x5D40:
            return "story_no"
        if uid.startswith("JIKKEN") and 0x4DF0 <= p <= 0x51FE:
            box = "credits"
        elif uid == "RYOKOKU_06580":
            return "spark"
        elif uid.startswith(("RYOKOKU", "SISYA_Y")):
            return "promo"
        elif row["jp"].startswith("{clear}{speed:00}"):
            return "hotspot"
        elif uid.startswith("MG_01"):
            return "speech"
        elif uid.startswith("LASTONE"):
            return "caption"
    if box == "credits":
        if p in (0x398E, 0x51FE):
            return "copyright"
        return "staff_wide" if p in (0x371F, 0x4F8B) else "staff"
    if box == "choice":
        if uid.startswith(("MAIN_", "DBGMENU")):
            return "debug_menu"
        return "choice_multi" if "{nl}" in row["jp"] else "choice"
    if box == "name_entry":
        return "tabs" if p < 0x1764 else "name_help" if p < 0x1B2C else "name_confirm"
    if box == "convert":
        return {
            0x2A340: "convert_label",
            0x2A34F: "convert_choice",
            0x2A35C: "convert_choice",
            0x2A36B: "slot_label",
            0x2A6EF: "convert_help",
        }.get(p, box)
    if box == "card":
        return {
            0x59EA0: "card_label",
            0x59EA9: "card_label",
            0x59EB2: "slot",
            0x59F90: "yesno",
            0x5A33F: "save_detail",
            0x5A36C: "continue",
        }.get(p, box)
    if box == "info":
        return "info_header" if row["jp"].startswith("募集告知") else "info_small" if p >= 0x784 else box
    if box == "qa_menu":
        return "qa_label" if p < 0x1284 else box
    if box in ("cards", "last_one", "king"):
        if row["jp"].startswith("リタイア"):
            return "retire"
        if box == "cards" and p >= 0x26C:
            return "rank"
        if box == "last_one" and p in (0xFCC, 0xFE4):
            return "unit"
    return box


def code(n):
    digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return (code(n // 36) if n >= 36 else "") + digits[n % 36]


def repool(bank, edits):
    """Build both pools from their original pointer inventories, including non-text."""
    records = sorted(bank.rows + [r for r in bank.data if r["box"] != "symbol"], key=lambda r: r["offset"])
    b = bank.raw
    old = extract.u32(b, 0)
    out = bytearray(b[: records[0]["offset"]])
    for codec, end in (("sjis", 1), ("engine", 4)):
        for row in records:
            if row["codec"] != codec:
                continue
            (p,) = row["ptr"]
            i = row["offset"]
            assert b[p - 1] == 3 and extract.u32(b, p) == i
            pack_into("<I", out, p, len(out))
            out.extend(edits.get(i, b[i : i + row["size"]]))
            out.extend(bytes(end))
        out.extend(bytes(-len(out) % 4))
    pack_into("<I", out, 0, len(out))
    return bytes(out) + b[old:]


def rebuild(data, changes, pck=False):
    entries = list(disc.members(data, pck=pck))
    out = bytearray(data[: min(p for _, p, _ in entries)])
    for index, (name, p, n) in enumerate(entries):
        payload = changes.get(name.upper(), data[p : p + n])
        pack_into("<II", out, (24 if pck else 12) + 12 * index, len(payload), len(out))
        out.extend(payload)
        out.extend(bytes(-len(out) % (4 if pck else 2048)))
    for name, p, n in disc.members(out, pck=pck):
        if name.upper() in changes:
            assert out[p : p + n] == changes[name.upper()]
    return bytes(out)


def insert(bank, edits):
    if bank.source.endswith(".DAT") and bank.source.startswith("SYSD.GRP/"):
        return repool(bank, edits)
    b = bytearray(bank.raw)
    if bank.source.endswith("TITLE.TXT"):
        for row in reversed(bank.rows):
            i = row["offset"]
            b[i : i + row["size"]] = edits[i]
    else:
        for row in bank.rows:
            i, n = row["offset"], row["max"]
            value = edits[i]
            if len(value) > n:
                raise ValueError(f"{row['id']} needs {len(value)} bytes, has {n}")
            b[i : i + n] = value.ljust(n, b"\0")
        if bank.source.endswith("NAME.BIN"):
            for start in (0x16D2, 0x16DE, 0x16F9):
                assert b[start : start + 8] == b"__" * 4
                b[start : start + 8] = b"\x86_" * 4
    return bytes(b)


def patch_exe(image):
    path = STAGE / "image.bin"
    path.write_bytes(image)
    build.run("tools/armips/armips.exe", "tools/asm/latin.asm", "-erroronwarning")
    patched = path.read_bytes()
    assert len(patched) == len(image)
    assert all(
        i in range(0x6C00, 0x6C58) or i & ~3 in (0x6810, 0x6988, 0x69E0)
        for i, (a, b) in enumerate(zip(image, patched))
        if a != b
    )
    # The BIOS accepts the expanded image directly. Keep stack and licence.
    header = bytearray((TREE / extract.EXE).read_bytes()[:2048])
    pack_into("<IIII", header, 16, 0x800133D4, 0, extract.BASE, len(patched))
    return bytes(header) + patched


def limits():
    result = {}
    for line in Path("docs/boxes.tsv").read_text(encoding="utf8").splitlines()[1:]:
        key, _, width, _, _ = line.split("\t")
        result[key] = int(width)
    return result


def fill(prefix, width, count, alpha):
    s = prefix
    for ch in " The quick brown fox jumps over the lazy dog." * 2:
        if len(s) >= count or latin.extent(s + ch, alpha) > width:
            break
        s += ch
    return s.rstrip()


def sample(row, tag, width, alpha):
    box = group(row)
    if box == "keyboard":
        p = row["offset"] - 0x1766
        s = latin.grid(p // 220 * 6 + p % 220 // 36)
        return s, latin.cells(s)
    n = row["max"] or 80
    if box == "system":
        n = min(n, 25)
    if box == "save_title":
        s = "[" + tag + "]"
        return s, "".join(chr(ord(c) + 0xFEE0) for c in s).ljust(23, "　").encode("cp932")
    paired = box in ("opponent", "challenge", "result", "question", "answer", "event", "inventory") or (
        row["id"].startswith("ADVMAIN_") or row["id"] in ("SLPS_025_65938", "SLPS_025_65940")
    )
    if paired:
        n //= 2
    prefix = "[" + tag + "]"
    if len(prefix) > n or latin.extent(prefix, alpha) > width:
        prefix = tag
    s = fill(prefix, width, n, alpha)
    value = s.encode("ascii")
    if paired:
        value = b"".join(bytes((0x80, c)) for c in value)
        if box in ("opponent", "challenge", "result"):
            value += b"\x80 " * (n - len(s))
        elif box == "event":
            value += b"^L"
    elif box in ("tabs", "name_help"):
        value = b"\x01\x08" + value
        if len(value) > n:
            value = value[:n]
            s = value[2:].decode()
    elif box in ("dialogue", "speech", "caption", "promo", "hotspot", "error", "story_help", "story_no"):
        value = b"\x01\x08\x02\x0e\x00" + value
        if "{page}" in row["jp"] or "{wait}" in row["jp"] or "{waitline}" in row["jp"]:
            value += b"\x01\x06"
    elif box in ("staff", "staff_wide", "copyright", "debug_menu", "choice_multi"):
        value = b"\x02\x10\x00" + value
    elif box.startswith("choice_"):
        if "{leading:05}" in row["jp"]:
            value = b"\x02\x10\x05" + value
    elif box in ("slot", "convert_choice", "yesno", "continue"):
        value = (prefix + "\x01\x07" + tag).encode("ascii")
        s = prefix + "\\n" + tag
    elif box == "rules":
        value += b"\x01\x06"
    if box not in ("slot", "convert_choice", "yesno", "continue"):
        assert tag in s and latin.extent(s, alpha) <= width, (row["id"], tag, s, width)
    return s, value


def stage():
    out = STAGE / "tree"
    STAGE.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(build.LAYOUT, STAGE / "layout.xml")
    alpha = latin.alphabet(latin.read_font(disc.archive((TREE / "FONT.GRP").read_bytes())["YKTFONT0.BIN"]))
    (STAGE / "widths.tsv").write_text("".join(f"{c}\t{g[0]}\n" for c, g in alpha.items()), encoding="utf8")
    banks = extract.catalog(TREE)
    rows = [r for b in banks.values() for r in b.rows]
    ordered = sorted(rows, key=lambda r: (0 if group(r) in ("unit", "spark") else r["max"] or 9999, r["id"]))
    tags = {r["id"]: code(i) for i, r in enumerate(ordered)}
    widths = limits()
    files = {}
    report = ["id\tgroup\tjp\ten"]
    for key, bank in banks.items():
        if not bank.rows:
            continue
        classify(bank)
        edits = {}
        for r in bank.rows:
            g = group(r)
            if g == "key":
                p = r["offset"]
                edits[p] = bank.raw[p : p + r["size"]]
                continue
            label, value = sample(r, tags[r["id"]], widths[g], alpha)
            edits[r["offset"]] = value
            report.append("\t".join((r["id"], g, r["jp"], label)))
        files[key] = insert(bank, edits)
    (STAGE / "text.tsv").write_text("\n".join(report) + "\n", encoding="utf8")
    out.mkdir(exist_ok=True)
    copies = 0
    for path in TREE.iterdir():
        dest = out / path.name
        if path.name == extract.EXE:
            dest.write_bytes(patch_exe(files[path.name]))
            continue
        changes = {k.split("/")[1]: v for k, v in files.items() if k.startswith(path.name + "/")}
        if path.name in FONT_ARCHIVES:
            for name, b in disc.archive(path.read_bytes()).items():
                if name.endswith(("FONT.BIN", "FNT.BIN", "FONT0.BIN", "FONT1.BIN", "FONT2.BIN")):
                    changes[name] = latin.font(b, alpha, name == "NAMEFONT.BIN")
                    copies += 1
        if path.name == "DATA.GRP":
            pck = disc.archive(path.read_bytes())["TABLE.PCK"]
            changes["TABLE.PCK"] = rebuild(pck, {"TITLE.TXT": changes["TABLE.PCK"]}, pck=True)
        if changes:
            dest.write_bytes(rebuild(path.read_bytes(), changes))
        elif not dest.exists() or dest.stat().st_size != path.stat().st_size:
            shutil.copyfile(path, dest)
    assert len(rows) == 7503 and copies == 19
    print(f"{len(report) - 1} display entries, {len(DATA_IDS)} keys preserved, {copies} fonts")
    return str(STAGE / "layout.xml")
