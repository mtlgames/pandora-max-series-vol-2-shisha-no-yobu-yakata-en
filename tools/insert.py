"""Rev 1 full English disc insertion: text, fonts, ASM hooks, graphics redraws, and movie overlays.

    python -X utf8 tools/build.py                  -> build/shisha_en.bin + .cue (English)
    python -X utf8 tools/build.py --identity       -> identity repack
    python -X utf8 tools/build.py --marker         -> phase 5 marker disc

Never edits rom/ or work/disc/tree/. Stages into work/en/ and verifies every write and invariant."""
import json
import math
import re
import shutil
from pathlib import Path
from struct import pack, pack_into, unpack_from

from PIL import Image, ImageDraw, ImageFont

import batches
import build
import disc
import extract
import gfx
import latin
import marker
import movies
import textform

ROOT = build.ROOT
STAGE = ROOT / "work/en"
TREE = ROOT / build.TREE
EXE_SIZE = 0x80000
RELOC_START = 0x8008E000
RELOC_END = 0x80090000
NAME_OVL_SIZE = 0x2C00

# Remapped low-lead icons -> 0x86 xx (kept in every patched font by latin.py)
ICON_BYTES = {
    "{L1}": b"\x86L",
    "{L2}": b"\x86l",
    "{R1}": b"\x86R",
    "{R2}": b"\x86r",
    "{cursor}": b"\x86_",
}

# Abbreviations whose trailing period should not trigger a sentence pause.
ABBREV = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|St|No|Vol|vs|etc|Inc|Jr|Sr)\.$")
PAUSE_SPLIT = re.compile(r"(\{[^{}]*\})")
HARD_SPLIT = re.compile(r"(\{page\}|\{clear\}|\{nl\}|\{waitline\}|\{xy:[^}]*\}|\{xy16:[^}]*\})")
FLOW_SEG_SPLIT = re.compile(r"(\{page\}|\{clear\}|\{waitline\})")
FLOW_SENT_END = re.compile(r"(?:(?:\.\.\.|[.!?])[\"'’”)]*(?:\{color:7F\})?)(?:\s+|\{nl\})(?=\S)")
FLOW_CLAUSE_END = re.compile(r"(?:[,;—\-\)](?:\{color:7F\})?)(?:\s+|\{nl\})(?=\S)")
FLOW_BREAK = {"dialogue": "{page}", "speech": "{page}", "caption": "{page}", "event": "{page}"}


def load_symbols():
    out = {}
    for line in (ROOT / "tbl/symbols.tbl").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            hx, ch = line.split("=", 1)
            out[ch] = bytes.fromhex(hx)
    return out


def render_narrow_glyphs(text):
    """Render each cell of textform.narrow_cells(text) as a 2bpp 15 px glyph with 1 px black rim."""
    font = ImageFont.truetype(str(ROOT / textform.NARROW_FONT[0]), textform.NARROW_FONT[1])
    cells = textform.narrow_cells(text)
    glyphs = {}
    code_map = {}
    for idx, (letters, width) in enumerate(cells):
        code = bytes((0x87, 0x40 + idx))
        code_map[(letters, width)] = code
        img = Image.new("1", (40, 30), 0)
        d = ImageDraw.Draw(img)
        d.fontmode = "1"
        x = 1
        ink = set()
        for ch in letters:
            tmp = Image.new("1", (40, 30), 0)
            td = ImageDraw.Draw(tmp)
            td.fontmode = "1"
            td.text((10, 14), ch, font=font, fill=1, anchor="ls")
            bb = tmp.getbbox()
            if bb:
                cw = bb[2] - bb[0]
                for py in range(bb[1], bb[3]):
                    for px in range(bb[0], bb[2]):
                        if tmp.getpixel((px, py)):
                            gx = x + (px - bb[0])
                            gy = py - 2  # baseline at y=12 inside 15 px cell (0..14)
                            if 0 <= gx < width and 0 <= gy < 15:
                                ink.add((gx, gy))
                x += cw + 2
            else:
                x += 4
        rim = {(gx + dx, gy + dy) for gx, gy in ink for dx in (-1, 0, 1) for dy in (-1, 0, 1)
               if 0 <= gx + dx < width and 0 <= gy + dy < 15}
        rows = [[3 if (gx, gy) in ink else (1 if (gx, gy) in rim else 0) for gx in range(width)] for gy in range(15)]
        glyphs[code] = latin.glyph(rows)
    return glyphs, code_map


def flow_lines(seg, width, fresh_page):
    """Wrapped visual rows for one unpaused segment; leading {nl} on a fresh page is a engine no-op."""
    s = re.sub(r"^(\{nl\})+", "", seg) if fresh_page else seg
    if not s:
        return []
    out = []
    for hard in s.split("{nl}"):
        out.extend(textform.wrap(hard, width))
    return out


def _is_stub_line(lines):
    if not lines:
        return False
    plain = textform.TOKEN.sub("", lines[-1]).strip()
    return len(plain) < 10 and " " not in plain


def paginate_flow(en, box, width):
    """Split unpaused segments exceeding FLOW[box] rows so top lines never scroll off unread."""
    brk = FLOW_BREAK.get(box)
    if not brk or not width or "{xy:" in en or "{xy16:" in en or en.startswith("{speed:00}"):
        return en
    max_rows = textform.FLOW[box]

    def split_seg(seg, fresh_page):
        if len(flow_lines(seg, width, fresh_page)) <= max_rows:
            return seg
        lead = ""
        body = seg
        if fresh_page:
            m = re.match(r"^(\{nl\})+", body)
            if m:
                lead = m.group(0)
                body = body[len(lead):]

        def rec(text):
            ls = flow_lines(text, width, False)
            if len(ls) <= max_rows:
                return text
            k = math.ceil(len(ls) / max_rows)
            ideal = len(ls) / k
            for pat in (FLOW_SENT_END, FLOW_CLAUSE_END):
                best = None
                for m in pat.finditer(text):
                    sep = re.search(r"(?:\s+|\{nl\})$", m.group(0))
                    cut = m.end() - len(sep.group(0))
                    left = text[:cut].rstrip()
                    if pat is FLOW_SENT_END and ABBREV.search(left):
                        continue
                    right = text[m.end() :].lstrip()
                    if not left or not right or left.count("{") != left.count("}"):
                        continue
                    l_lines = flow_lines(left, width, False)
                    ll = len(l_lines)
                    if ll < 1 or ll > max_rows:
                        continue
                    r_lines = flow_lines(right, width, False)
                    rl = len(r_lines)
                    if rl >= len(ls):
                        continue
                    chunks = 1 + math.ceil(rl / max_rows)
                    if chunks > k:
                        continue
                    in_quote = 1 if left.count('"') % 2 == 1 else 0
                    stub_pen = 1 if (_is_stub_line(l_lines) or (rl <= max_rows and _is_stub_line(r_lines))) else 0
                    para_bonus = 0 if sep.group(0) == "{nl}" else 1
                    score = (chunks, in_quote, stub_pen, para_bonus, abs(ll - ideal), 0 if rl >= 2 else 1)
                    if best is None or score < best[0]:
                        best = (score, left, right)
                if best is not None:
                    # Mid-sentence clause splits in scrolling boxes (speech/caption) use {waitline} so the sentence stays visible.
                    joiner = "{waitline}" if (pat is FLOW_CLAUSE_END and box in ("speech", "caption")) else brk
                    return best[1] + joiner + rec(best[2])
            take = min(max_rows, math.ceil(len(ls) / k))
            joiner = "{waitline}" if box in ("speech", "caption") else brk
            return "{nl}".join(ls[:take]) + joiner + rec("{nl}".join(ls[take:]))

        return lead + rec(body)

    parts = FLOW_SEG_SPLIT.split(en)
    fresh = True
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
            fresh = part in ("{page}", "{clear}")
        else:
            out.append(split_seg(part, fresh))
    return "".join(out)


def wrap_preserve(en, width):
    """Wrap each hard segment with textform.wrap() while preserving exact leading/trailing spaces."""
    if not width:
        return en
    parts = HARD_SPLIT.split(en)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
            continue
        if not part:
            continue
        if not part.strip(" "):
            out.append(part)
            continue
        trail = len(part) - len(part.rstrip(" "))
        wrapped = textform.wrap(part, width)
        if trail:
            wrapped[-1] += " " * trail
        out.append("{nl}".join(wrapped))
    return "".join(out)


def add_pauses(text):
    """Insert natural punctuation pauses like the original Japanese, skipping instant-speed spans."""
    parts = PAUSE_SPLIT.split(text)
    out = []
    instant = False
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            if part == "{speed:00}":
                instant = True
            elif part.startswith("{speed:") or part in ("{clear}", "{page}"):
                instant = False
            out.append(part)
            continue
        if instant or not part:
            out.append(part)
            continue
        # Only add pause when followed by space + more text (not right at end of a quote/page)
        res = []
        i, n = 0, len(part)
        while i < n:
            ch = part[i]
            if ch in ".!?," and i + 1 < n:
                # Consume full punctuation + closing quote run
                j = i
                while j < n and part[j] in ".!?,\"'":
                    j += 1
                run = part[i:j]
                if j < n and part[j] == " " and any(c not in " \"'" for c in part[j:]):
                    prefix = part[:i + 1]
                    if run == ",":
                        res.append(run + "{speed:03}{delay}{speed:7F}")
                    elif any(c in ".!?" for c in run) and not (run == "." and ABBREV.search(prefix)):
                        res.append(run + "{speed:05}{delay}{speed:7F}")
                    else:
                        res.append(run)
                    i = j
                    continue
            res.append(ch)
            i += 1
        out.append("".join(res))
    return "".join(out)


def expand_beats(text):
    return re.sub(r"\{beat:([0-9A-Fa-f]{2})(\d+)\}",
                  lambda m: f"{{speed:{m[1]}}}" + "{delay}" * int(m[2]) + "{speed:7F}", text)


def encode_string(entry, en, jp_disc, box, symbols, narrow_map):
    """Encode one translated string into disc bytes."""
    uid = entry["id"]
    codec = entry["codec"]
    if uid == "SLPS_025_00028":
        raise AssertionError("key entry handled verbatim")
    if box == "save_title":
        full = "".join("　" if c == " " else chr(ord(c) + 0xFEE0) for c in en)
        raw = full.ljust(23, "　").encode("cp932")
        assert len(raw) == 46, (uid, len(raw))
        return raw
    if en.startswith(textform.NARROW):
        cells = textform.narrow_cells(en[len(textform.NARROW):])
        return b"".join(narrow_map[c] for c in cells)
    if uid == "SLPS_025_5A33F":
        en = en.replace("{string}{nl}{string}{string}", "{string}{nl}{string} {string}").replace("{xy:B010}", "{xy:A010}")
    if uid in ("ENDING_0365A", "JIKKEN_04EC6"):
        en = en.replace("{spacing:07}", "{spacing:01}")
    if uid == "NAME_019F8":
        # Proportional ':' is 4 px wide; original JP fullwidth kerning (-2/-4 px) crushes 'START:OK'.
        en = en.replace("{spacing:FE}", "{spacing:FF}").replace("{spacing:FC}", "{spacing:FF}")

    # Paginate & wrap non-choice / multi-line strings to their measured box width and row height
    width, _ = textform.limit(box)
    en_paged = paginate_flow(en, box, width) if width else en
    text = wrap_preserve(en_paged, width) if width and box not in ("save_title", "title", "item", "inventory", "name", "disc_title") else en_paged
    text = expand_beats(text)

    # Restore Japanese-style pauses in SYSD.GRP dialogue/speech/caption/promo pools
    if entry.get("max") is None and box in ("dialogue", "speech", "caption", "promo") and "{delay}" in jp_disc:
        text = add_pauses(text)

    out = bytearray()
    for part in PAUSE_SPLIT.split(text):
        if not part:
            continue
        if part.startswith("{") and part.endswith("}"):
            if codec == "fixed":
                if part == "{nl}":
                    out.extend(b"^m")
                elif part == "{page}":
                    out.extend(b"^L")
                else:
                    raise ValueError(f"{uid}: unsupported fixed token {part}")
            elif codec == "sjis":
                if part == "{tab}":
                    out.append(9)
                elif part == "{nl}":
                    out.append(10)
                else:
                    raise ValueError(f"{uid}: unsupported sjis token {part}")
            else:
                if part in ICON_BYTES:
                    out.extend(ICON_BYTES[part])
                else:
                    out.extend(extract.TABLES["engine"].encode(part))
        else:
            for ch in part:
                if " " <= ch <= "~":
                    out.append(ord(ch))
                elif ch in symbols:
                    out.extend(symbols[ch])
                else:
                    raise ValueError(f"{uid}: unencodable char {ch!r} in {en!r}")
    return bytes(out)


def pack_movie_overlay(movie_name, doc):
    """Build compact quantized 255-color RLE overlay pack for one .STR movie."""
    rows = [r for r in doc["movies"][movie_name]["rows"] if "clean" not in r]
    header = bytearray(4 + 16 * len(rows))
    pack_into("<I", header, 0, len(rows))
    body = bytearray()
    for idx, row in enumerate(rows):
        first, last = row["frames"]
        path = movies.OUT / f"{Path(movie_name).stem}_{first:04d}.png"
        im = Image.open(path).convert("RGBA")
        bb = im.getbbox()
        assert bb is not None, f"{path} is empty"
        x0, y0, x1, y1 = bb
        x0 &= ~1
        x1 = (x1 + 1) & ~1
        w, h = x1 - x0, y1 - y0
        crop = im.crop((x0, y0, x1, y1))
        rgba = list(crop.getdata())
        opaque_flags = all(c[3] >= 128 for c in rgba)
        # Quantize visible colors to <= 255 palette entries (0 = transparent)
        vis_rgb = [(c[0], c[1], c[2]) for c in rgba if c[3] >= 128]
        uniq = sorted(set(vis_rgb))
        if len(uniq) <= 255:
            pal = uniq
            lut = {c: i + 1 for i, c in enumerate(pal)}
            idxs = [0 if c[3] < 128 else lut[(c[0], c[1], c[2])] for c in rgba]
        else:
            rgb_im = Image.new("RGB", (w, h))
            rgb_im.putdata([(c[0], c[1], c[2]) for c in rgba])
            q = rgb_im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            raw_pal = q.getpalette()[:255 * 3]
            qdata = list(q.getdata())
            used = sorted({qdata[i] for i, c in enumerate(rgba) if c[3] >= 128})
            remap = {old: new + 1 for new, old in enumerate(used)}
            pal = [tuple(raw_pal[old * 3 : old * 3 + 3]) for old in used]
            idxs = [0 if rgba[i][3] < 128 else remap[qdata[i]] for i in range(len(rgba))]

        # RLE encode: [0..127] = run of (b+1) of next byte; [128..255] = literal (b-127) bytes
        rle = bytearray()
        i, n = 0, len(idxs)
        while i < n:
            j = i + 1
            while j < n and idxs[j] == idxs[i] and j - i < 128:
                j += 1
            if j - i >= 3:
                rle.append(j - i - 1)
                rle.append(idxs[i])
                i = j
            else:
                start = i
                while i < n and i - start < 128:
                    if i + 2 < n and idxs[i] == idxs[i + 1] == idxs[i + 2]:
                        break
                    i += 1
                rle.append(128 + (i - start) - 1)
                rle.extend(idxs[start:i])

        # Align entry to 4 bytes
        body.extend(bytes(-len(body) % 4))
        data_off = len(header) + len(body)
        pack_into("<HHHHHHI", header, 4 + 16 * idx, first, last, x0, y0, w, h, data_off)
        body.extend(pack("<HH", len(pal), 1 if opaque_flags else 0))
        for r, g, b in pal:
            body.extend((r, g, b))
        body.extend(bytes(-len(body) % 4))
        body.extend(rle)
    body.extend(bytes(-len(body) % 4))
    return bytes(header + body)


def rebuild_grp_with_extras(data, changes, extras):
    """Rebuild a .GRP archive, replacing existing members and appending new (name, payload) members."""
    entries = list(disc.members(data))
    names = [name for name, _, _ in entries] + [name for name, _ in extras]
    payloads = [changes.get(name.upper(), data[p : p + n]) for name, p, n in entries] + [p for _, p in extras]
    count = len(names)
    name_pool = bytearray()
    name_offs = []
    str_base = 8 + 12 * count
    for name in names:
        name_offs.append(str_base + len(name_pool))
        name_pool.extend(name.encode("cp932") + b"\0")
    hdr_size = str_base + len(name_pool)
    out = bytearray(hdr_size)
    pack_into("<II", out, 0, hdr_size, count)
    out[str_base:hdr_size] = name_pool
    out.extend(bytes(-len(out) % 2048))
    for i, (noff, payload) in enumerate(zip(name_offs, payloads)):
        pack_into("<HHII", out, 8 + 12 * i, noff, 0, len(payload), len(out))
        out.extend(payload)
        out.extend(bytes(-len(out) % 2048))
    # Verify directory roundtrip
    got = list(disc.members(out))
    assert len(got) == count
    for (gname, gp, gn), name, payload in zip(got, names, payloads):
        assert gname == name and out[gp : gp + gn] == payload
    return bytes(out), hdr_size


def patch_rotentry(raw, archive_name, new_hdr_size):
    """Mirror updated archive hdr_size into ROTENTRY.BIN."""
    out = bytearray(raw)
    cnt, = unpack_from("<I", out, 0)
    hits = 0
    for i in range(cnt):
        noff, typ, flg, lba, hsz, ptr = unpack_from("<HBBIII", out, 4 + 16 * i)
        nm = out[noff : out.index(0, noff)].decode("cp932")
        if nm.upper() == archive_name.upper():
            pack_into("<I", out, 4 + 16 * i + 8, new_hdr_size)
            hits += 1
    assert hits == 1, f"{archive_name} matched {hits} times in ROTENTRY.BIN"
    return bytes(out)


def patch_dat_bytecode(bank, en_by_id):
    """Widen choice frames (E1[1]) and ENDING/JIKKEN narrow staff frames in-place (zero byte shift)."""
    b = bytearray(bank.raw)
    # 1. Choice frames
    by_fw = {}
    for r in bank.rows:
        g = marker.group(r)
        if g.startswith("choice_"):
            site = r["ptr"][0]
            m = list(marker.FRAME_WIDTH.finditer(bank.raw, max(0, site - 520), site))[-1]
            by_fw.setdefault((m.start(1), m.end(1), m[1]), []).append(en_by_id[r["id"]])
    for (s, e, expr), ens in by_fw.items():
        orig_w = int.from_bytes(expr[1 : 2 + expr[0]], "little")
        if len(expr) > 3:
            orig_w += expr[-1] if expr[-3] == 10 else -expr[-1]
        need = max(max(textform.pixels(l) for p in textform.pages(en, textform.CHOICE_PX) for l in p) for en in ens) + 32
        if need <= orig_w:
            continue
        new_w = min(288, need)
        if len(expr) == 2:
            assert new_w <= 255, (bank.source, hex(s), new_w)
            rep = bytes((0, new_w))  # 128..255 sign-extends negative; e1_hook masks & 0xFF only for 08 00 <u8> 09
        elif len(expr) == 3:
            rep = b"\x01" + pack("<H", new_w)
        elif len(expr) == 6:
            rep = b"\x01" + pack("<H", new_w) + b"\x0a\x00\x00"
        else:
            raise ValueError(f"unexpected FRAME_WIDTH length {len(expr)} in {bank.source}")
        assert len(rep) == len(expr)
        b[s:e] = rep

    # 2. Staff roll narrow frames (160 -> 220 px) in ENDING.DAT and JIKKEN.DAT
    if bank.source.endswith(("/ENDING.DAT", "/JIKKEN.DAT")):
        needle = bytes.fromhex("0801a000090801000109")
        repl = bytes.fromhex("0801dc00090801000109")
        hits = 0
        pos = 0
        w0 = extract.u32(b, 0)
        while True:
            idx = b.find(needle, pos, w0)
            if idx == -1:
                break
            b[idx : idx + len(needle)] = repl
            hits += 1
            pos = idx + len(needle)
        assert hits == 4, f"{bank.source}: expected 4 narrow staff frames, got {hits}"
    return bytes(b)


def patch_exe(bank, edits, en_by_id, stage_dir=STAGE):
    """Apply in-place strings, relocate FREE_BYTES strings to 0x8008E000+, assemble english.asm."""
    orig = bank.raw
    img = bytearray(orig) + bytearray(EXE_SIZE - len(orig))
    writes = []

    def put(off, data, label):
        exp = orig[off : off + len(data)] if off < len(orig) else b""
        exp = exp.ljust(len(data), b"\x00")
        writes.append((off, exp, data, label))
        img[off : off + len(data)] = data

    reloc_cursor = RELOC_START
    va_by_id = {}
    for row in bank.rows:
        uid = row["id"]
        box = textform.groups().get(uid, "key")
        i, n = row["offset"], row["max"]
        if box == "key":
            va_by_id[uid] = extract.BASE + i
            continue
        val = edits[i]
        if box in textform.FREE_BYTES and (len(val) > n or uid == "SLPS_025_5058A" or box in ("title", "name", "item")):
            # Relocate to 0x8008E000+ and wipe old Japanese bytes
            reloc_cursor = (reloc_cursor + 3) & ~3
            new_va = reloc_cursor
            assert new_va + len(val) + 1 <= RELOC_END, f"EXE reloc overflow at {uid}"
            va_by_id[uid] = new_va
            put(new_va - extract.BASE, val + b"\x00", f"reloc:{uid}")
            reloc_cursor = new_va + len(val) + 1
            put(i, bytes(row["size"]), f"wipe:{uid}")
            if uid == "SLPS_025_5058A":
                # Patch lui/addiu at 0x800179a8 / 0x800179ac
                assert orig[0x79A8:0x79B0] == bytes.fromhex("0680053c8a05a524"), "unexpected 5058A lui/addiu"
                hi = (new_va + 0x8000) >> 16
                lo = new_va & 0xFFFF
                ins = pack("<II", (0x0F << 26) | (5 << 16) | hi, (0x09 << 26) | (5 << 21) | (5 << 16) | lo)
                put(0x79A8, ins, f"lui:{uid}")
            else:
                assert row["ptr"], f"no pointer slots for relocated {uid}"
                old_va = extract.BASE + i
                for p in row["ptr"]:
                    assert extract.u32(orig, p) == old_va, f"{uid}: ptr {p:#x} != {old_va:#x}"
                    put(p, pack("<I", new_va), f"ptr:{uid}")
        else:
            va_by_id[uid] = extract.BASE + i
            cap = textform.capacity({**row, "box": box})
            if len(val) > cap:
                raise ValueError(f"{uid}: {len(val)}B > cap {cap}B")
            if len(val) > n:
                # Verify alignment slack + NUL are all zero in original
                assert not any(orig[i + row["size"] : i + len(val) + 1]), f"{uid}: non-zero slack"
                put(i, val + b"\x00", f"inplace_slack:{uid}")
            else:
                put(i, val.ljust(n, b"\x00"), f"inplace:{uid}")

    # Assemble english.asm onto staged image.bin
    img_path = stage_dir / "image.bin"
    pre_asm = bytes(img)
    img_path.write_bytes(pre_asm)
    build.run("tools/armips/armips.exe", "tools/asm/english.asm", "-erroronwarning",
              "-strequ", "EXE_IMG", str(img_path).replace("\\", "/"))
    patched = img_path.read_bytes()
    assert len(patched) == EXE_SIZE

    # Verify armips only touched allowed hook sites and 0x8008D8E0..0x8008E000
    allowed_words = {
        0x3410, 0x3414,
        0xD350, 0xD354, 0xD358, 0xD35C, 0xD360,
        0x6810, 0x6988, 0x69E0,
        0x185B8, 0x2C840, 0x2C844, 0x19AEC, 0x19B00,
        0x7BF4, 0x7DFC, 0x7E84, 0x7FCC, 0x8114, 0x8118,
        *range(0x29C94, 0x29CD0, 4),
        0x2A104,
    }
    for off, (a, b) in enumerate(zip(pre_asm, patched)):
        if a != b:
            ok = (off in range(0x6C00, 0x6C58) or off in range(0x7D8E0, 0x7E000) or (off & ~3) in allowed_words)
            assert ok, f"unexpected ASM byte change at EXE offset {off:#x} (VA {extract.BASE + off:#x})"

    # Write log for romdiff audit (romdiff treats bytes past len(orig) as 0xFF)
    (stage_dir / "exe_writes.txt").write_text(
        "".join(
            f"{o:X} {(orig[o:o+len(d)].ljust(len(d), b'\xff') if o < len(orig) else b'\xff' * len(d)).hex()} {d.hex()} {lbl}\n"
            for o, _, d, lbl in writes
        ),
        encoding="utf-8",
        newline="\n",
    )

    header = bytearray((TREE / extract.EXE).read_bytes()[:2048])
    pack_into("<IIII", header, 16, 0x800133D4, 0, extract.BASE, EXE_SIZE)
    return bytes(header) + patched, va_by_id


def patch_fixed_bank(bank, edits):
    """Insert into QDAT, ADAT, EV*, TX* using 1-byte ASCII (and narrow cells for QDAT_00384)."""
    b = bytearray(bank.raw)
    name = Path(bank.source).stem
    if name.startswith("TX"):
        assert len(b) == 143 and b[140:] == b"\r\n\x1a"
        for row in bank.rows:
            i, n = row["offset"], row["max"]
            val = edits[i]
            assert len(val) <= n, f"{row['id']}: {len(val)} > {n}"
            b[i : i + n] = val.ljust(n, b"\x00")
        return bytes(b)
    for row in bank.rows:
        i, n = row["offset"], row["max"]
        val = edits[i]
        assert len(val) <= n, f"{row['id']}: {len(val)} > {n}"
        b[i : i + n + 1] = val.ljust(n + 1, b"\x00")
    return bytes(b)


def patch_overlay(bank, edits, stage_dir=STAGE):
    """Insert strings into an overlay and run armips for ADVMAIN / DKGD_0 / NAME."""
    name = Path(bank.source).name
    orig = bank.raw
    b = bytearray(orig)
    for row in bank.rows:
        uid = row["id"]
        box = textform.groups().get(uid, "key")
        i, n = row["offset"], row["max"]
        val = edits[i]
        if name == "ADVMAIN.BIN" and box == "item":
            # Each ADVMAIN item record is 64 bytes (0x8 + 64*i)
            assert len(val) <= 63, f"{uid}: {len(val)} > 63"
            assert not any(orig[i + row["size"] : i + 64]), f"{uid}: non-zero in 64B slot"
            b[i : i + 64] = val.ljust(64, b"\x00")
            continue
        cap = textform.capacity({**row, "box": box})
        assert len(val) <= cap, f"{uid}: {len(val)} > cap {cap}"
        if len(val) > n:
            assert not any(orig[i + row["size"] : i + len(val) + 1]), f"{uid}: non-zero slack"
            b[i : i + len(val) + 1] = val + b"\x00"
        else:
            b[i : i + n] = val.ljust(n, b"\x00")

    if name == "DCHO_0.BIN":
        # Shift Hint Corner Qnn: label Y down by 2 px (-18 -> -16) so shifted Latin glyphs clear the y=64 top mask.
        for off in (0x7754, 0x77A4, 0x86F8, 0x8748):
            assert unpack_from("<I", b, off)[0] == 0x2442FFEE, (hex(off), hex(unpack_from("<I", b, off)[0]))
            pack_into("<I", b, off, 0x2442FFF0)
    if name == "LONE_0.BIN":
        # Shift the 3 opponent "Left" label X positions left by 6 px so "Left" has clean space before the count.
        for off, old_x, new_x in ((0x55CC, 0x4D, 0x47), (0x5600, 0x9D, 0x97), (0x5634, 0xED, 0xE7)):
            assert unpack_from("<I", b, off)[0] == (0x24020000 | old_x), (hex(off), hex(unpack_from("<I", b, off)[0]))
            pack_into("<I", b, off, 0x24020000 | new_x)
    if name == "NAME.BIN":
        assert len(b) <= NAME_OVL_SIZE
        b.extend(bytes(NAME_OVL_SIZE - len(b)))
        name_path = stage_dir / "NAME.BIN"
        name_path.write_bytes(b)
        build.run("tools/armips/armips.exe", "tools/asm/name.asm", "-erroronwarning",
                  "-strequ", "NAME_IMG", str(name_path).replace("\\", "/"))
        return name_path.read_bytes()
    return bytes(b)


def stage(out_stage=None):
    """Stage full English disc tree into work/en/ (or out_stage) and return layout.xml path."""
    st = Path(out_stage) if out_stage else STAGE
    out = st / "tree"
    st.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(ROOT / build.LAYOUT, st / "layout.xml")

    # 1. Load translated English from script/
    en_by_id = {}
    jp_disc_by_id = {}
    for _, _, entries in batches.docs():
        for e in entries:
            en_by_id[e["id"]] = e["en"]
            jp_disc_by_id[e["id"]] = e["_disc"][0]

    # 2. Fonts & narrow glyphs
    symbols = load_symbols()
    alpha = latin.alphabet(latin.read_font(disc.archive((TREE / "FONT.GRP").read_bytes())["YKTFONT0.BIN"]))
    narrow_en = en_by_id["QDAT_00384"][len(textform.NARROW):]
    narrow_glyphs, narrow_map = render_narrow_glyphs(narrow_en)

    # 3. Encode all 7,503 entries across all banks
    banks = extract.catalog(TREE)
    sysd_arc = disc.archive((TREE / "SYSD.GRP").read_bytes())
    filelist = [x.strip().split("\\")[-1].upper()
                for x in sysd_arc["FILELIST.TXT"].decode("cp932").splitlines()
                if x.strip() and not x.strip().startswith("//")]
    filelist_idx = {nm: idx for idx, nm in enumerate(filelist)}
    files = {}
    encoded_count = 0
    string_rows = ["# id\thex_id"]
    text_rows = ["id\tgroup\tjp\ten"]
    viewer_rows = ["# hex_id\thex_bytes\tgroup\tid"]
    other_bank_idx = 0
    for key, bank in banks.items():
        if not bank.rows:
            continue
        marker.classify(bank)
        edits = {}
        for r in bank.rows:
            uid = r["id"]
            box = marker.group(r)
            if box == "key":
                p = r["offset"]
                edits[p] = bank.raw[p : p + r["size"]]
            elif box == "keyboard":
                p = r["offset"] - 0x1766
                s = latin.grid(p // 220 * 6 + p % 220 // 36)
                edits[r["offset"]] = latin.cells(s)
            else:
                edits[r["offset"]] = encode_string(r, en_by_id[uid], jp_disc_by_id[uid], box, symbols, narrow_map)
            encoded_count += 1

        if key == extract.EXE:
            files[key], exe_va = patch_exe(bank, edits, en_by_id, st)
            for r in bank.rows:
                uid = r["id"]
                box = marker.group(r)
                hid = exe_va[uid]
                string_rows.append(f"{uid}\t{hid:08X}")
                if box != "key":
                    text_rows.append("\t".join((uid, box, r["jp"], en_by_id[uid])))
                    viewer_rows.append(f"{hid:08X}\t{edits[r['offset']].hex()}\t{box}\t{uid}")
        elif key.startswith("SYSD.GRP/") and key.endswith(".DAT"):
            bank.raw = patch_dat_bytecode(bank, en_by_id)
            rebuilt_dat = marker.repool(bank, edits)
            files[key] = rebuilt_dat
            fidx = filelist_idx.get(Path(key).name.upper(), 159)
            for r in bank.rows:
                uid = r["id"]
                box = marker.group(r)
                new_off = extract.u32(rebuilt_dat, r["ptr"][0])
                hid = (0x10 << 24) | (fidx << 18) | new_off
                string_rows.append(f"{uid}\t{hid:08X}")
                text_rows.append("\t".join((uid, box, r["jp"], en_by_id[uid])))
                viewer_rows.append(f"{hid:08X}\t{edits[r['offset']].hex()}\t{box}\t{uid}")
        elif key.startswith("OVERLAY.GRP/"):
            files[key] = patch_overlay(bank, edits, st)
            ovl_id = bank.raw[0]
            for r in bank.rows:
                uid = r["id"]
                box = marker.group(r)
                hid = (0x20 << 24) | (ovl_id << 16) | r["offset"]
                string_rows.append(f"{uid}\t{hid:08X}")
                text_rows.append("\t".join((uid, box, r["jp"], en_by_id[uid])))
                viewer_rows.append(f"{hid:08X}\t{edits[r['offset']].hex()}\t{box}\t{uid}")
        elif key.startswith(("DCHO.BIN/", "LONE.BIN/")):
            files[key] = patch_fixed_bank(bank, edits)
            other_bank_idx += 1
            for r in bank.rows:
                uid = r["id"]
                box = marker.group(r)
                hid = (0x30 << 24) | (other_bank_idx << 16) | r["offset"]
                string_rows.append(f"{uid}\t{hid:08X}")
                text_rows.append("\t".join((uid, box, r["jp"], en_by_id[uid])))
                viewer_rows.append(f"{hid:08X}\t{edits[r['offset']].hex()}\t{box}\t{uid}")
        elif key.endswith("TITLE.TXT"):
            b = bytearray(bank.raw)
            for row in reversed(bank.rows):
                i = row["offset"]
                b[i : i + row["size"]] = edits[i]
            files[key] = bytes(b)
            other_bank_idx += 1
            for r in bank.rows:
                uid = r["id"]
                box = marker.group(r)
                hid = (0x30 << 24) | (other_bank_idx << 16) | r["offset"]
                string_rows.append(f"{uid}\t{hid:08X}")
                text_rows.append("\t".join((uid, box, r["jp"], en_by_id[uid])))
                viewer_rows.append(f"{hid:08X}\t{edits[r['offset']].hex()}\t{box}\t{uid}")
        else:
            raise ValueError(f"unhandled bank {key}")

    assert encoded_count == 7504, f"expected 7504 entries, got {encoded_count}"
    assert len(string_rows) - 1 == 7504
    assert len({row.split("\t")[1] for row in string_rows[1:]}) == 7504, "duplicate hex_id in strings.tsv"
    (st / "strings.tsv").write_text("\n".join(string_rows) + "\n", encoding="utf-8", newline="\n")
    (st / "text.tsv").write_text("\n".join(text_rows) + "\n", encoding="utf-8", newline="\n")
    (st / "viewer.tsv").write_text("\n".join(viewer_rows) + "\n", encoding="utf-8", newline="\n")
    if out_stage is None:
        (ROOT / "build").mkdir(exist_ok=True, parents=True)
        shutil.copyfile(st / "strings.tsv", ROOT / "build/strings.tsv")
        shutil.copyfile(st / "text.tsv", ROOT / "build/text.tsv")

    # Assemble ADVMAIN.BIN and DKGD_0.BIN overlay code patches
    adv_path = st / "ADVMAIN.BIN"
    dkgd_path = st / "DKGD_0.BIN"
    adv_path.write_bytes(files["OVERLAY.GRP/ADVMAIN.BIN"])
    dkgd_path.write_bytes(files["OVERLAY.GRP/DKGD_0.BIN"])
    build.run("tools/armips/armips.exe", "tools/asm/overlays.asm", "-erroronwarning",
              "-strequ", "ADV_IMG", str(adv_path).replace("\\", "/"),
              "-strequ", "DKGD_IMG", str(dkgd_path).replace("\\", "/"))
    files["OVERLAY.GRP/ADVMAIN.BIN"] = adv_path.read_bytes()
    files["OVERLAY.GRP/DKGD_0.BIN"] = dkgd_path.read_bytes()

    # 4. Re-import all redrawn graphics (gfx/out/<group>/*.png)
    gfx_by_archive = {}
    for member, imgs in gfx.redraws().items():
        arc, name = member.split("/")
        gfx_by_archive.setdefault(arc, {})[name.upper()] = gfx.replace(member, imgs)

    # 5. Build movie overlay packs (MOV_DKG.OVL, MOV_RIS.OVL) for SYSG.GRP
    mdoc = movies.load()
    mov_dkg = pack_movie_overlay("DKG.STR", mdoc)
    mov_ris = pack_movie_overlay("RISUTORA.STR", mdoc)
    sysg_extras = [("MOV_DKG.OVL", mov_dkg), ("MOV_RIS.OVL", mov_ris)]

    # 6. Assemble staged disc tree
    out.mkdir(exist_ok=True)
    font_copies = 0
    gfx_members = 0
    sysg_hdr_size = None
    for path in sorted(TREE.iterdir()):
        dest = out / path.name
        if path.name == extract.EXE:
            dest.write_bytes(files[path.name])
            continue
        if path.name == "ROTENTRY.BIN":
            continue  # written after SYSG.GRP once new hdr_size is known
        changes = {k.split("/")[1].upper(): v for k, v in files.items() if k.startswith(path.name + "/")}
        # Add graphics redraws
        for gname, gbytes in gfx_by_archive.get(path.name, {}).items():
            assert gname not in changes, f"collision on {path.name}/{gname}"
            changes[gname] = gbytes
            gfx_members += 1
        # Patch all 19 font copies
        if path.name in marker.FONT_ARCHIVES:
            for name, raw in disc.archive(path.read_bytes()).items():
                if name.endswith(("FONT.BIN", "FNT.BIN", "FONT0.BIN", "FONT1.BIN", "FONT2.BIN")):
                    extra = narrow_glyphs if name == "YKTFONT0.BIN" else None
                    changes[name.upper()] = latin.font(raw, alpha, name == "NAMEFONT.BIN", extra=extra)
                    font_copies += 1
        if path.name == "DATA.GRP":
            pck = disc.archive(path.read_bytes())["TABLE.PCK"]
            changes["TABLE.PCK"] = marker.rebuild(pck, {"TITLE.TXT": files["DATA.GRP/TABLE.PCK/TITLE.TXT"]}, pck=True)
        if path.name == "SYSG.GRP":
            rebuilt, sysg_hdr_size = rebuild_grp_with_extras(path.read_bytes(), changes, sysg_extras)
            dest.write_bytes(rebuilt)
        elif changes:
            dest.write_bytes(marker.rebuild(path.read_bytes(), changes))
        elif not dest.exists() or dest.stat().st_size != path.stat().st_size:
            shutil.copyfile(path, dest)

    assert sysg_hdr_size is not None and font_copies == 19
    (out / "ROTENTRY.BIN").write_bytes(patch_rotentry((TREE / "ROTENTRY.BIN").read_bytes(), "SYSG.GRP", sysg_hdr_size))

    print(f"staged English: {encoded_count} entries, {font_copies} fonts, {gfx_members} graphics members, "
          f"movie overlays {len(mov_dkg) + len(mov_ris):,} B")
    return str(st / "layout.xml")
