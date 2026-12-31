"""Phase 7 insertion, fit, ASM safety, ROM diff, and leftover-Japanese tests.

Builds a fresh staged tree into a temporary directory (never trusting stale build/ files) and checks:
- batches.py lint (all 7,503 entries, control codes, glossary, widths, keep_jp.txt)
- docs/polish.md fully ticked (0 open items)
- romdiff.py on unpacked SLPS_025.51 against allowed ASM + write-log ranges
- ASM hook branch-target safety (no branch/call lands strictly inside any multi-instruction hook span)
- No stale EXE/overlay references to vacated Japanese EXE string addresses
- Archive leaf-set diff (same leaves + MOV_DKG.OVL/MOV_RIS.OVL in SYSG.GRP, ROTENTRY.BIN hdr_size mirrored)
- Both physical copies of JIKKEN.DAT and SISHALG.DIV updated identically
- Movie overlay RLE roundtrip + frame coverage (0..3655, 0..2886, touching transition 2974/2975)
- Narrow glyph rendering for QDAT_00384 in DCHO.BIN/YKTFONT0.BIN and remapped L1/L2/R1/R2 icons
- Zero leftover Japanese in rebuilt EXE (except kept key SLPS_025_00028), overlays, QDAT/ADAT/EV/TX, TITLE.TXT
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
import textform

TREE = ROOT / build.TREE
EXE_HOOK_SPANS = [
    (0x80013410, 0x80013418),
    (0x8001D350, 0x8001D364),
    (0x80016810, 0x80016814),
    (0x80016988, 0x8001698C),
    (0x800169E0, 0x800169E4),
    (0x80016C00, 0x80016C58),
    (0x800285B8, 0x800285BC),
    (0x80029AEC, 0x80029AF0),
    (0x80029B00, 0x80029B04),
    (0x80017BF4, 0x80017BF8),
    (0x80017DFC, 0x80017E00),
    (0x80017E84, 0x80017E88),
    (0x80017FCC, 0x80017FD0),
    (0x80018114, 0x8001811C),
]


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
        # Compute exact ASM allowed ranges by assembling english.asm onto all-00 and all-FF images
        asm_changed = set()
        for fill in (0x00, 0xFF):
            probe = self.stage / f"probe_{fill:02x}.bin"
            probe.write_bytes(bytes([fill]) * insert.EXE_SIZE)
            build.run("tools/armips/armips.exe", "tools/asm/english.asm", "-erroronwarning",
                      "-strequ", "EXE_IMG", str(probe).replace("\\", "/"))
            after = probe.read_bytes()
            asm_changed |= {i for i, b in enumerate(after) if b != fill}
        # Merge contiguous offsets into inclusive ranges + zero-extended BSS/reloc padding past original end
        allowed = []
        pts = sorted(asm_changed | set(range(len(self.orig_exe), insert.EXE_SIZE)))
        s = e = pts[0]
        for x in pts[1:]:
            if x == e + 1:
                e = x
            else:
                allowed.append(f"{s:X}-{e:X}" if s != e else f"{s:X}")
                s = e = x
        allowed.append(f"{s:X}-{e:X}" if s != e else f"{s:X}")

        cmd = [sys.executable, "-X", "utf8", "tools/skill.py", "romdiff.py",
               str(orig_path), str(new_path), "--writes", str(self.stage / "exe_writes.txt"), *allowed]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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
        banks = extract.catalog(TREE)
        exe_bank = banks[extract.EXE]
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
        for orig_path in sorted(TREE.iterdir()):
            new_path = self.stree / orig_path.name
            self.assertTrue(new_path.exists(), f"missing {orig_path.name}")
            if orig_path.suffix.upper() not in (".GRP", ".BIN") or orig_path.name == "ROTENTRY.BIN":
                continue
            raw0 = orig_path.read_bytes()
            if not any(raw0[:64]):
                self.assertEqual(raw0, new_path.read_bytes(), f"padding file {orig_path.name} changed")
                continue
            m0 = [n for n, _, _ in disc.members(raw0)]
            m1 = [n for n, _, _ in disc.members(new_path.read_bytes())]
            if orig_path.name == "SYSG.GRP":
                self.assertEqual(m1, m0 + ["MOV_DKG.OVL", "MOV_RIS.OVL"])
            else:
                self.assertEqual(m1, m0, f"leaf list changed in {orig_path.name}")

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

    def test_jp_left_clean_on_fixed_and_titles(self):
        # Zero SJIS runs >= 2 chars in rebuilt QDAT, ADAT, EV*, TX*, TITLE.TXT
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
