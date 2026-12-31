"""Phase 7 insertion, fit, ASM safety, ROM diff, and leftover-Japanese tests.

Builds a fresh staged tree into a temporary directory (never trusting stale build/ files) and checks:
- batches.py lint (all 7,503 entries, control codes, glossary, widths, keep_jp.txt)
- docs/polish.md fully ticked (0 open items)
- romdiff.py on unpacked SLPS_025.51 and all 7 modified overlays against explicit allowed ranges
- ASM hook branch-target safety (no branch/call lands strictly inside any multi-instruction hook span)
- Name-entry pixel-width cap (tools/asm/name.asm MAX_PX) matches tools/textform.py {given}/{family}
- No stale EXE/overlay references to vacated Japanese EXE string addresses
- Full disc & archive member diff: untouched files/members byte-identical; only text, font, redraw, and movie overlays differ
- Both physical copies of JIKKEN.DAT and SISHALG.DIV updated identically
- Movie overlay RLE roundtrip + frame coverage (0..3655, 0..2886, touching transition 2974/2975)
- Narrow glyph rendering for QDAT_00384 in DCHO.BIN/YKTFONT0.BIN and remapped L1/L2/R1/R2 icons
- Zero leftover Japanese in rebuilt EXE (except kept key + known binary tables), overlays, SYSD display strings, QDAT/ADAT/EV/TX, TITLE.TXT
"""
import contextlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from struct import unpack_from

from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import batches
import build
import disc
import extract
import gfx
import insert
import latin
import marker
import movies
import skill
import textform

sys.path.append(skill.SCRIPTS)
import jp_left

TREE = ROOT / build.TREE
EXE_HOOK_SPANS = [
    (0x80013410, 0x80013418),
    (0x8001D350, 0x8001D364),
    (0x80016810, 0x80016814),
    (0x80016988, 0x8001698C),
    (0x800169E0, 0x800169E4),
    (0x80016C00, 0x80016C58),
    (0x800285B8, 0x800285BC),
    (0x8003C840, 0x8003C848),
    (0x80039C94, 0x80039CD0),
    (0x8003A104, 0x8003A108),
    (0x80029AEC, 0x80029AF0),
    (0x80029B00, 0x80029B04),
    (0x80017BF4, 0x80017BF8),
    (0x80017DFC, 0x80017E00),
    (0x80017E84, 0x80017E88),
    (0x80017FCC, 0x80017FD0),
    (0x80018114, 0x8001811C),
]

# Explicit non-text ASM patch spans (file offsets, inclusive) for patched overlays.
OVERLAY_ASM_RANGES = {
    "ADVMAIN.BIN": [
        (0xB20, 0xB23), (0xB28, 0xB2B), (0xBB4, 0xBB7), (0xBBC, 0xBBF),
    ],
    "DCHO_0.BIN": [
        (off, off + 3) for off in (0x7754, 0x77A4, 0x86F8, 0x8748)
    ],
    "DKGD_0.BIN": [
        (off, off + 3) for off in (
            0x2904, 0x2914, 0x306C, 0x307C, 0x3858, 0x3868, 0x4C00, 0x4C10,
            0x5694, 0x56A4, 0x5738, 0x5748, 0x6088, 0x6098, 0x6598, 0x65A8,
            0x7310, 0x7318, 0x733C, 0x74A8, 0x74B8, 0x74C8,
            0x78B8, 0x78BC, 0x78C8,
            0x8538, 0x9058, 0x9734, 0x9DB0, 0xA494, 0xAAF4,
        )
    ],
    "LONE_0.BIN": [
        (0x55CC, 0x55CF), (0x5600, 0x5603), (0x5634, 0x5637),
    ],
    "NAME.BIN": [
        (0x1614, 0x161B),  # NAME_ARGS
        (0x1084, 0x1087), (0x10B4, 0x10B7), (0x11AC, 0x11AF), (0x11BC, 0x11BF), (0x11EC, 0x11EF), (0x11F4, 0x11F7),
        (0x170, 0x173), (0x1DC, 0x1DF), (0x890, 0x893), (0xCD0, 0xCD3), (0x10A8, 0x10AB),
        (0x94, 0x97), (0x9C, 0x9F), (0xAC, 0xAF), (0xB4, 0xB7),
        (0xFC, 0xFF), (0x10C, 0x10F), (0x11C, 0x11F), (0x124, 0x127), (0x130, 0x137),
        (0xF44, 0xF47), (0xF6C, 0xF6F), (0xF9C, 0xF9F), (0xFC4, 0xFC7),
        (0x220, 0x223), (0x23C, 0x23F),
        (0x14BC, 0x14C3), (0x1464, 0x146B), (0xEA4, 0xEAB), (0x418, 0x41F), (0x79C, 0x7A3), (0x13B0, 0x13B7),
        (0x1FE4, insert.NAME_OVL_SIZE - 1),
    ],
}

# Confirmed non-screen-text SJIS runs in original SLPS_025.51 (kept loader key + binary/kana lookup tables).
EXE_JP_KNOWN = """\
28 # kept loader key SLPS_025_00028
55452 # binary data noise
579A3 # binary data noise
645FB # kana lookup table
6460F # kana lookup table
6471B # kana lookup table
6472F # kana lookup table
"""


def check_branch_targets(buf, base, spans):
    """Fail if any MIPS branch or jump within +-4 KB lands strictly inside an overwritten hook span."""
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    bad = []
    for start, end in spans:
        if end - start <= 4:
            continue  # single-instruction patch has no interior target
        lo = max(0, (start - base) - 4096)
        hi = min(len(buf), (end - base) + 4096)
        for ins in md.disasm(buf[lo:hi], base + lo):
            if start <= ins.address < end:
                continue
            if ins.mnemonic.startswith("b") or ins.mnemonic in ("j", "jal"):
                m = re.search(r"0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    target = int(m[1], 16)
                    if start < target < end:
                        bad.append(f"{ins.address:#x} ({ins.mnemonic} {ins.op_str}) lands inside {start:#x}..{end:#x}")
    return bad


def decode_movie_overlay(pack_bytes, frame_num):
    """Exact Python mirror of english.asm mov_draw RLE decoder."""
    count, = unpack_from("<I", pack_bytes, 0)
    for i in range(count):
        first, last, x0, y0, w, h, doff = unpack_from("<HHHHHHI", pack_bytes, 4 + 16 * i)
        if first <= frame_num <= last:
            ncolors, flags = unpack_from("<HH", pack_bytes, doff)
            pal_off = doff + 4
            rle_off = (pal_off + ncolors * 3 + 3) & ~3
            pal = [tuple(pack_bytes[pal_off + 3 * k : pal_off + 3 * k + 3]) for k in range(ncolors)]
            out = []
            pos = rle_off
            total = w * h
            while len(out) < total:
                b = pack_bytes[pos]
                pos += 1
                if b < 128:
                    val = pack_bytes[pos]
                    pos += 1
                    out.extend([val] * (b + 1))
                else:
                    n = b - 127
                    out.extend(pack_bytes[pos : pos + n])
                    pos += n
            assert len(out) == total
            return (first, last, x0, y0, w, h, flags, pal, out)
    return None


@unittest.skipUnless(TREE.exists(), "no work/disc/tree: run tools/build.py")
class InsertChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(dir=ROOT / "work", prefix="test-insert-")
        cls.stage = Path(cls._tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            insert.stage(cls.stage)
        cls.stree = cls.stage / "tree"
        cls.orig_exe = disc.executable((TREE / extract.EXE).read_bytes())
        cls.new_exe = (cls.stree / extract.EXE).read_bytes()[2048:]
        cls.banks = extract.catalog(TREE)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_polish_fully_ticked(self):
        text = (ROOT / "docs/polish.md").read_text(encoding="utf-8")
        open_items = [l for l in text.splitlines() if l.startswith("- [ ]")]
        self.assertEqual(open_items, [], f"open polish items remain: {open_items[:5]}")

    def test_batches_lint(self):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = batches.main(["lint"])
        self.assertEqual(code, 0, buf.getvalue())

    def test_exe_romdiff_and_writes(self):
        orig_path = self.stage / "orig_exe.bin"
        new_path = self.stage / "new_exe.bin"
        orig_path.write_bytes(self.orig_exe)
        new_path.write_bytes(self.new_exe)
        # Explicit allowed ranges: EXE_HOOK_SPANS + extended tail (BSS/hooks/reloc past original image end)
        allowed = [f"{s - extract.BASE:X}-{e - 1 - extract.BASE:X}" for s, e in EXE_HOOK_SPANS]
        allowed.append(f"{len(self.orig_exe):X}-{insert.EXE_SIZE - 1:X}")

        cmd = [sys.executable, "-X", "utf8", "tools/skill.py", "romdiff.py",
               str(orig_path), str(new_path), "--writes", str(self.stage / "exe_writes.txt"), *allowed]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_overlay_romdiffs(self):
        orig_ovls = disc.archive((TREE / "OVERLAY.GRP").read_bytes())
        new_ovls = disc.archive((self.stree / "OVERLAY.GRP").read_bytes())
        for name in sorted(orig_ovls):
            if orig_ovls[name] == new_ovls[name]:
                continue
            key = f"OVERLAY.GRP/{name}"
            self.assertIn(key, self.banks, f"unexpected modified overlay {name}")
            ranges = list(OVERLAY_ASM_RANGES.get(name, []))
            for row in self.banks[key].rows:
                i, n = row["offset"], row["max"]
                if name == "ADVMAIN.BIN" and textform.groups().get(row["id"]) == "item":
                    ranges.append((i, i + 63))
                else:
                    cap = textform.capacity({**row, "box": textform.groups().get(row["id"], row["box"])})
                    ranges.append((i, i + cap))
            orig_p = self.stage / f"orig_{name}"
            new_p = self.stage / f"new_{name}"
            orig_p.write_bytes(orig_ovls[name])
            new_p.write_bytes(new_ovls[name])
            args = [f"{s:X}-{e:X}" for s, e in ranges]
            r = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "romdiff.py",
                                str(orig_p), str(new_p), *args], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, f"OVERLAY.GRP/{name}:\n{r.stdout}{r.stderr}")

    def test_name_entry_width_cap_matches_textform(self):
        asm_text = (ROOT / "tools/asm/name.asm").read_text(encoding="utf-8")
        max_len = int(re.search(r"MAX_LEN\s+equ\s+(\d+)", asm_text)[1])
        max_px = int(re.search(r"MAX_PX\s+equ\s+(\d+)", asm_text)[1])
        family_x = int(re.search(r"FAMILY_X\s+equ\s+(\d+)", asm_text)[1])
        self.assertEqual(max_len, 10)
        self.assertEqual(max_px, textform.pixels("{given}"))
        self.assertEqual(max_px, textform.pixels("{family}"))
        self.assertLess(max_px + 8, family_x)
        self.assertLess(2 * max_px + textform.pixels(" "), 0xA0)  # fits before TIME at x=0xA0 in SLPS_025_5A33F

        # Default protagonist names fit within both MAX_LEN and MAX_PX
        en_by_id = {e["id"]: e["en"] for _, _, es in batches.docs() for e in es}
        for uid in ("SLPS_025_65938", "SLPS_025_65940"):
            name = en_by_id[uid]
            self.assertLessEqual(len(name), max_len, uid)
            self.assertLessEqual(textform.pixels(name), max_px, uid)

        # Verify assembled NAME.BIN enforces MAX_PX + 1 in both name_add_char and insert-space paths
        new_name = disc.archive((self.stree / "OVERLAY.GRP").read_bytes())["NAME.BIN"]
        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        code_off = 0x801CFC60 - extract.OVERLAY
        caps = [ins for ins in md.disasm(new_name[code_off:], 0x801CFC60)
                if ins.mnemonic == "sltiu" and ins.op_str.endswith(f", {hex(max_px + 1)}")]
        self.assertEqual(len(caps), 2, f"expected 2 MAX_PX+1 checks in NAME.BIN, found {caps}")

    def test_asm_hook_branch_targets(self):
        self.assertEqual(check_branch_targets(self.orig_exe, extract.BASE, EXE_HOOK_SPANS), [])
        orig_ovls = disc.archive((TREE / "OVERLAY.GRP").read_bytes())
        # 0x801CED9C..0x801CEDD0 is a whole replaced function (returns immediately at 0x801CED9C)
        name_spans = [(0x801CDA10, 0x801CDA18), (0x801CED9C, 0x801CEDD0), (0x801CED44, 0x801CED4C),
                      (0x801CE784, 0x801CE78C), (0x801CDCF8, 0x801CDD00), (0x801CE07C, 0x801CE084),
                      (0x801CEC90, 0x801CEC98)]
        self.assertEqual(check_branch_targets(orig_ovls["NAME.BIN"], extract.OVERLAY, name_spans), [])

    def test_no_stale_exe_string_refs(self):
        # Every relocated EXE string's old VA must no longer appear as a pointer word or lui+addiu in new EXE/overlays
        exe_bank = self.banks[extract.EXE]
        vacated = {extract.BASE + r["offset"] for r in exe_bank.rows
                   if textform.groups().get(r["id"], "key") in textform.FREE_BYTES and r["id"] != "SLPS_025_000FC"}
        # Check all pointer words in new EXE
        for off in range(0, len(self.new_exe) - 3, 4):
            w, = unpack_from("<I", self.new_exe, off)
            self.assertNotIn(w, vacated, f"stale EXE pointer word at {extract.BASE + off:#x} -> {w:#x}")
        # Check SLPS_025_5058A lui+addiu was rewritten into RELOC range
        lui_w, addiu_w = unpack_from("<II", self.new_exe, 0x79A8)
        hi = (lui_w & 0xFFFF) << 16
        lo = addiu_w & 0xFFFF
        simm = lo - 0x10000 if lo >= 0x8000 else lo
        target = (hi + simm) & 0xFFFFFFFF
        self.assertTrue(insert.RELOC_START <= target < insert.RELOC_END, f"5058A target {target:#x}")
        end = self.new_exe.index(0, target - extract.BASE)
        self.assertEqual(self.new_exe[target - extract.BASE : end], b"Shisha no Yobu Yakata")

    def test_archive_leaves_and_duplicates(self):
        allowed_members = {("DATA.GRP", "TABLE.PCK"), ("SYSG.GRP", "MOV_DKG.OVL"), ("SYSG.GRP", "MOV_RIS.OVL")}
        for key, bank in self.banks.items():
            if bank.rows and "/" in key:
                parts = key.split("/")
                allowed_members.add((parts[0], parts[1].upper()))
        for member in gfx.redraws():
            arc, mname = member.split("/")
            allowed_members.add((arc, mname.upper()))
        for arc in marker.FONT_ARCHIVES:
            for mname, _, _ in disc.members((TREE / arc).read_bytes()):
                if mname.endswith(("FONT.BIN", "FNT.BIN", "FONT0.BIN", "FONT1.BIN", "FONT2.BIN")):
                    allowed_members.add((arc, mname.upper()))

        for orig_path in sorted(TREE.iterdir()):
            new_path = self.stree / orig_path.name
            self.assertTrue(new_path.exists(), f"missing {orig_path.name}")
            if orig_path.name in (extract.EXE, "ROTENTRY.BIN"):
                continue
            raw0 = orig_path.read_bytes()
            raw1 = new_path.read_bytes()
            if orig_path.suffix.upper() not in (".GRP", ".BIN") or not any(raw0[:64]):
                self.assertEqual(raw0, raw1, f"untouched file {orig_path.name} changed")
                continue
            e0 = list(disc.members(raw0))
            e1 = list(disc.members(raw1))
            m0 = [n for n, _, _ in e0]
            m1 = [n for n, _, _ in e1]
            if orig_path.name == "SYSG.GRP":
                self.assertEqual(m1, m0 + ["MOV_DKG.OVL", "MOV_RIS.OVL"])
            else:
                self.assertEqual(m1, m0, f"leaf list changed in {orig_path.name}")
            for (n0, p0, sz0), (n1, p1, sz1) in zip(e0, e1):
                self.assertEqual(n0, n1)
                if (orig_path.name, n0.upper()) not in allowed_members:
                    self.assertEqual(raw0[p0 : p0 + sz0], raw1[p1 : p1 + sz1],
                                     f"untouched member {orig_path.name}/{n0} changed")

        # Verify both physical copies of JIKKEN.DAT agree (and all redrawn duplicate members agree)
        raw_sysd = (self.stree / "SYSD.GRP").read_bytes()
        copies = [raw_sysd[p : p + n] for nm, p, n in disc.members(raw_sysd) if nm.upper() == "JIKKEN.DAT"]
        self.assertEqual(len(copies), 2)
        self.assertEqual(copies[0], copies[1], "SYSD.GRP/JIKKEN.DAT copies diverged")
        for member in gfx.redraws():
            arc, mname = member.split("/")
            raw_arc = (self.stree / arc).read_bytes()
            mcopies = [raw_arc[p : p + n] for nm, p, n in disc.members(raw_arc) if nm.upper() == mname.upper()]
            self.assertGreaterEqual(len(mcopies), 1)
            self.assertTrue(all(c == mcopies[0] for c in mcopies), f"{member} physical copies diverged")

        # Verify ROTENTRY.BIN matches SYSG.GRP's new hdr_size
        sysg_hdr, = unpack_from("<I", (self.stree / "SYSG.GRP").read_bytes(), 0)
        rot = (self.stree / "ROTENTRY.BIN").read_bytes()
        cnt, = unpack_from("<I", rot, 0)
        rot_sysg = None
        for i in range(cnt):
            noff, _, _, _, hsz, _ = unpack_from("<HBBIII", rot, 4 + 16 * i)
            if rot[noff : rot.index(0, noff)].decode("cp932").upper() == "SYSG.GRP":
                rot_sysg = hsz
        self.assertEqual(rot_sysg, sysg_hdr)

    def test_fonts_icons_and_narrow_qdat(self):
        # All 19 font copies have 0x80 ASCII + remapped 0x86 icons where original had them
        copies = 0
        for arc in marker.FONT_ARCHIVES:
            for name, raw in disc.archive((self.stree / arc).read_bytes()).items():
                if name.endswith(("FONT.BIN", "FNT.BIN", "FONT0.BIN", "FONT1.BIN", "FONT2.BIN")):
                    g = latin.read_font(raw)
                    self.assertIn(b"\x80A", g, f"{arc}/{name} missing ASCII")
                    copies += 1
                    if arc == "SYSDATA.GRP" and name == "NAMEFONT.BIN":
                        for code in (b"\x86_", b"\x86L", b"\x86l", b"\x86R", b"\x86r"):
                            self.assertIn(code, g, f"NAMEFONT missing {code!r}")
                    if name == "YKTFONT0.BIN":
                        for i in range(20):
                            self.assertIn(bytes((0x87, 0x40 + i)), g, f"{arc}/{name} missing narrow glyph {i}")
        self.assertEqual(copies, 19)

    def test_movie_overlays_rle_roundtrip(self):
        sysg = disc.archive((self.stree / "SYSG.GRP").read_bytes())
        mdoc = movies.load()
        for mname, ovl_name, probe_frames in (
            ("DKG.STR", "MOV_DKG.OVL", [0, 11, 240, 2974, 2975, 2993, 3655]),
            ("RISUTORA.STR", "MOV_RIS.OVL", [0, 70, 420, 1780, 2886]),
        ):
            pack_bytes = sysg[ovl_name]
            rows = mdoc["movies"][mname]["rows"]
            captioned = [r for r in rows if "clean" not in r]
            count, = unpack_from("<I", pack_bytes, 0)
            self.assertEqual(count, len(captioned))
            for f in probe_frames:
                expected = next((r for r in captioned if r["frames"][0] <= f <= r["frames"][1]), None)
                got = decode_movie_overlay(pack_bytes, f)
                if expected is None:
                    self.assertIsNone(got, f"{mname} frame {f} should be clean")
                else:
                    self.assertIsNotNone(got, f"{mname} frame {f} missing overlay")
                    first, last, x0, y0, w, h, flags, pal, idxs = got
                    self.assertEqual((first, last), tuple(expected["frames"]))
                    self.assertEqual(x0 % 2, 0)
                    self.assertEqual(w % 2, 0)
                    self.assertTrue(0 <= x0 < x0 + w <= 320 and 0 <= y0 < y0 + h <= 240)
            # Confirm touching transition on DKG.STR 2974 -> 2975 moves overlay up
            if mname == "DKG.STR":
                a = decode_movie_overlay(pack_bytes, 2974)
                b = decode_movie_overlay(pack_bytes, 2975)
                self.assertEqual(a[1], 2974)
                self.assertEqual(b[0], 2975)
                self.assertLess(b[3], a[3], "2975 caption should sit higher than 2974")

    def test_jp_left_clean(self):
        # 1. Rebuilt EXE (with --orig and known kept key + binary/kana tables)
        orig_exe_p = self.stage / "jpl_orig_exe.bin"
        new_exe_p = self.stage / "jpl_new_exe.bin"
        known_p = self.stage / "jpl_exe_known.txt"
        orig_exe_p.write_bytes(self.orig_exe)
        new_exe_p.write_bytes(self.new_exe)
        known_p.write_text(EXE_JP_KNOWN, encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
                            str(new_exe_p), "--orig", str(orig_exe_p), "--sjis", "--min", "3",
                            "--known", str(known_p)], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, f"SLPS_025.51:\n{r.stdout}")

        # 2. All modified overlays (--orig --sjis --min 3, zero known runs needed)
        orig_ovls = disc.archive((TREE / "OVERLAY.GRP").read_bytes())
        new_ovls = disc.archive((self.stree / "OVERLAY.GRP").read_bytes())
        for name in sorted(orig_ovls):
            if orig_ovls[name] == new_ovls[name]:
                continue
            p0 = self.stage / f"jpl_o_{name}"
            p1 = self.stage / f"jpl_n_{name}"
            p0.write_bytes(orig_ovls[name])
            p1.write_bytes(new_ovls[name])
            r = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
                                str(p1), "--orig", str(p0), "--sjis", "--min", "3"],
                               cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, f"OVERLAY.GRP/{name}:\n{r.stdout}")

        # 3. Every display string in all 156 rebuilt SYSD.GRP/*.DAT scripts (DBCS walk)
        nsys = disc.archive((self.stree / "SYSD.GRP").read_bytes())
        sysd_bad = []
        for name, raw in sorted(nsys.items()):
            if not name.endswith(".DAT"):
                continue
            for row in self.banks[f"SYSD.GRP/{name}"].rows:
                (p,) = row["ptr"]
                off = extract.u32(raw, p)
                end_mark = b"\x00\x00\x00\x00" if row["codec"] == "engine" else b"\x00"
                seg = raw[off : raw.index(end_mark, off)]
                i = 0
                while i < len(seg):
                    if seg[i] >= 0x80 and jp_left.sjis_char(seg, i) == 2:
                        sysd_bad.append((name, row["id"], seg[i : i + 2].decode("cp932", "replace")))
                        break
                    i += 2 if seg[i] >= 0x80 else 1
        self.assertEqual(sysd_bad, [], f"SYSD display strings with leftover JP: {sysd_bad[:10]}")

        # 4. Zero SJIS runs >= 2 chars in rebuilt QDAT, ADAT, EV*, TX*, TITLE.TXT
        for arc, names in (
            ("DCHO.BIN", ["QDAT.DAT", "ADAT.DAT"]),
            ("SYSD.GRP", ["TITLE.TXT"]),
        ):
            m = disc.archive((self.stree / arc).read_bytes())
            for name in names:
                p = self.stage / f"jpl_{arc}_{name}"
                p.write_bytes(m[name])
                r = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
                                    str(p), "--sjis", "--min", "2"], cwd=ROOT, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                self.assertEqual(r.returncode, 0, f"{arc}/{name}:\n{r.stdout}")
        lone = disc.archive((self.stree / "LONE.BIN").read_bytes())
        for name, raw in lone.items():
            if name.startswith(("EV", "TX")) and name.endswith((".DAT", ".TXT")):
                p = self.stage / f"jpl_lone_{name}"
                p.write_bytes(raw)
                r = subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
                                    str(p), "--sjis", "--min", "2"], cwd=ROOT, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                self.assertEqual(r.returncode, 0, f"LONE.BIN/{name}:\n{r.stdout}")

    def test_flow_pagination_no_unread_scroll(self):
        # Every dialogue (8), speech (4), caption (3), and event (4) unpaused segment fits its box height.
        import json
        grps = textform.groups()
        over = []
        for p in sorted((ROOT / "script").rglob("*.json")):
            for row in json.loads(p.read_text(encoding="utf-8"))["entries"]:
                uid, en = row["id"], row["en"]
                box = grps.get(uid)
                if box not in insert.FLOW_BREAK:
                    continue
                if "{xy:" in en or "{xy16:" in en or en.startswith("{speed:00}"):
                    continue
                width, _ = textform.limit(box)
                paged = insert.paginate_flow(en, box, width)
                max_rows = textform.FLOW[box]
                fresh = True
                for i, part in enumerate(insert.FLOW_SEG_SPLIT.split(paged)):
                    if i % 2 == 1:
                        fresh = part in ("{page}", "{clear}")
                    else:
                        n = len(insert.flow_lines(part, width, fresh))
                        if n > max_rows:
                            over.append((uid, box, n, max_rows))
        self.assertEqual(over, [], f"Unpaused segments exceeding box height: {over[:10]}")

    def test_special_entries_and_spaces_preserved(self):
        # Kept loader key
        self.assertIn("宝箱処理お助け".encode("cp932"), self.new_exe[0x28:0x40])
        # Control-only HKBASE_05D5E preserved verbatim
        sysd = disc.archive((self.stree / "SYSD.GRP").read_bytes())
        self.assertIn(b"\x01\x08\x02\x0e\x00\x02\x17\x03\x00\x00\x00\x00", sysd["HKBASE.DAT"])
        # Leading spaces preserved on HY04TAKA_02904 and SI04_09_0942D
        self.assertIn(b" a real blow", sysd["HY04TAKA.DAT"])
        self.assertIn(b' Huh?"\x01\x06', sysd["SI04_09.DAT"])
        # Save detail has space between Given and Family
        self.assertIn(b"\x01\x1f\x01\x07\x01\x1f \x01\x1f", self.new_exe[0x5A33F:0x5A380])


if __name__ == "__main__":
    unittest.main()
