"""Phase 4. Prove coverage against a fresh copy of the supported disc."""
import hashlib
import json
import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from struct import pack, unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
import check_rom
import disc
import extract as ex


@unittest.skipUnless((ROOT / build.BIN).exists(), "no dump in rom/")
class Extract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        check_rom.check()
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            folder = Path(tmp).relative_to(ROOT)
            build.unpack(folder / "tree", folder / "layout.xml")
            tree = ROOT / folder / "tree"
            cls.banks = ex.catalog(tree)
            group = (tree / "SYSD.GRP").read_bytes()
            cls.dat = [cls.banks["SYSD.GRP/" + name] for name, _, _ in disc.members(group)
                       if name.endswith(".DAT")]
        cls.exe = cls.banks[ex.EXE]

    def test_script_files_against_original(self):
        ids = set()
        files = set()
        for source, bank in self.banks.items():
            if not bank.rows:
                continue
            path = ex.SCRIPT / ex.filename(source)
            files.add(path)
            doc = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(doc["source"], source)
            self.assertEqual(len(doc["entries"]), len(bank.rows), source)
            for row, saved in zip(bank.rows, doc["entries"]):
                key = row["id"]
                self.assertNotIn(key, ids)
                ids.add(key)
                for field in ("id", "offset", "size", "ptr", "codec", "jp", "dup"):
                    self.assertEqual(saved.get(field), row.get(field), (key, field))
                self.assertIsInstance(saved["en"], str)
                p = saved["offset"]
                self.assertEqual(ex.TABLES[saved["codec"]].encode(saved["jp"]),
                                 bank.raw[p:p + saved["size"]], key)
        self.assertEqual(files, set(ex.SCRIPT.rglob("*.json")))
        self.assertEqual((len(files), len(ids)), (204, 7503))
        self.assertEqual(sum(r["size"] for b in self.banks.values() for r in b.rows), 956784)

    def test_both_pools_all_references_and_symbols(self):
        self.assertEqual(len(self.dat), 157)
        self.assertEqual(len(set(b.source for b in self.dat)), 156)
        totals = Counter()
        for bank in self.dat:
            b = bank.raw
            labels = ex.u32(b, 0)
            rows = sorted(bank.rows + bank.data, key=lambda r: r["offset"])
            start = rows[0]["offset"]
            totals["pool bytes"] += labels - start
            # Search independently across the bytecode, including unaligned
            # words. Any interior reference must have its own record.
            refs = {(i+1, ex.u32(b, i+1)) for i in range(16, start-4)
                    if b[i] == 3 and start <= ex.u32(b, i+1) < labels}
            self.assertEqual(refs, {(i, r["offset"]) for r in rows for i in r["ptr"]}, bank.source)
            self.assertIsNone(re.search(SJIS_RUN, b[16:start]), bank.source)
            pos = start
            last = "sjis"
            for row in rows:
                p = row["offset"]
                if row["box"] == "symbol":
                    if last != "symbol":
                        pos = (pos + 3) & ~3
                        self.assertEqual(pos, labels)
                    self.assertEqual(p, pos)
                    self.assertEqual(b[p + row["size"]], 0)
                    pos += 32
                    last = "symbol"
                else:
                    if last != row["codec"]:
                        self.assertEqual((last, row["codec"]), ("sjis", "engine"))
                        pos = (pos + 3) & ~3
                    self.assertEqual(p, pos, row["id"])
                    last = row["codec"]
                    pos += row["size"]
                    terminator = 4 if last == "engine" else 1
                    self.assertEqual(b[pos:pos+terminator], bytes(terminator))
                    pos += terminator
                totals[last] += 1
            self.assertEqual(pos + 4, len(b))
        self.assertEqual(totals, {"pool bytes": 1141548, "symbol": 12460,
                                  "sjis": 8622, "engine": 9615})

    def test_names_titles_and_table_copies(self):
        b = self.exe.raw
        self.assertEqual(hashlib.sha1(b).hexdigest(), "9761ce865c699034dfc314315523aa6af19d9590")
        for f in ("TITLE.TXT", "LABEL.TXT", "FILELIST.TXT"):
            self.assertEqual(self.banks["SYSD.GRP/"+f].raw, self.banks["DATA.GRP/TABLE.PCK/"+f].raw)
        titles = self.banks["SYSD.GRP/TITLE.TXT"].rows
        self.assertEqual(len(titles), 52)
        by_offset = {r["offset"]: r for r in self.exe.rows}
        for i, title in enumerate(titles):
            address = ex.u32(b, 0x50498 + i*4)
            row = by_offset[address - ex.BASE]
            self.assertEqual((row["id"], row["jp"]), (title["dup"], title["jp"]))
        names = unpack_from("<24I", b, 0x503F0)
        self.assertEqual({p - ex.BASE for p in names if b[p - ex.BASE]},
                         {p for p, r in by_offset.items() if r["box"] == "name"})
        self.assertEqual([r["offset"] for r in self.banks["OVERLAY.GRP/ADVMAIN.BIN"].rows
                          if r["box"] == "item"], list(range(8, 0x2C8, 64)))

    def test_unmasked_executable_and_overlay_runs(self):
        names = [r["jp"].encode("cp932") for r in self.exe.rows
                 if r["box"] == "name" and len(r["jp"]) > 1]
        counts = {}
        for source, bank in self.banks.items():
            if source != ex.EXE and not source.startswith("OVERLAY.GRP/"):
                continue
            counts[Path(source).stem] = len(bank.rows)
            b = bank.raw
            covered = bytearray(len(b))
            for row in bank.rows + bank.data:
                p, size = row["offset"], row["size"]
                self.assertFalse(any(covered[p:p+size]), row["id"])
                covered[p:p+size] = b"\1" * size
                self.assertFalse(any(bank.pointers.get(i) for i in range(p+1, p+size)), row["id"])
                for site in row["ptr"]:
                    base = ex.BASE if source == ex.EXE else ex.OVERLAY
                    self.assertEqual(b[site:site+4], pack("<I", base+p))
            for name in names:
                for m in re.finditer(re.escape(name), b):
                    self.assertTrue(all(covered[m.start():m.end()]), (source, m.start()))
            for m in re.finditer(SJIS_RUN, b):
                p = m.start()
                try:
                    jp = m[0].decode("cp932")
                except UnicodeDecodeError:
                    continue
                if not re.search("[ぁ-ヿ！-～　-】]", jp):
                    continue
                # Pixel/packed data, plus the SDK's punctuation conversion table.
                if source == ex.EXE and (0x52700 <= p < 0x58000 or p == 0x5F06D):
                    continue
                if source.endswith("/SNDTEST.BIN") and 0x136C <= p < 0xB100:
                    continue
                self.assertTrue(all(covered[p:m.end()]), (source, hex(p), jp))
        self.assertEqual(counts, dict(SLPS_025=133, ADVMAIN=12, NAME=26, YCRD=12, LONE_0=12,
                                      KNGM_0=7, DCHO_0=123, DKGD_0=16, SNDTEST=0,
                                      DCHT_0=0, DCHD_0=0, WLDMAIN=0, MOVE2D=0))
        sound = self.banks["OVERLAY.GRP/SNDTEST.BIN"].raw
        for offset in (0x136C, 0x9668, 0x97E8, 0xA4CC):
            self.assertEqual(ex.u32(disc.decompress(sound, offset), 0), 0x10)

    def test_fixed_records(self):
        totals = Counter()
        for source, bank in self.banks.items():
            if not source.startswith(("LONE.BIN/", "DCHO.BIN/")):
                continue
            rows, b = bank.rows, bank.raw
            totals.update(r["box"] for r in rows)
            if source.endswith(".TXT"):
                self.assertEqual([(r["offset"], r["size"]) for r in rows], [(0, 20), (20, 60), (80, 60)])
                continue
            if source.startswith("LONE"):
                n, stride, width = b[0], 514, 512
                start = 1 + 18*n + 2
                self.assertEqual(len(bank.data), n)
            else:
                n, start = 50, 0
                stride = width = 50 if source.endswith("QDAT.DAT") else 230
            self.assertEqual(len(rows), n)
            for i, r in enumerate(rows):
                p = start + i*stride
                self.assertEqual(r["offset"], p)
                self.assertEqual(ex.TABLES["fixed"].encode(r["jp"]).ljust(width, b"\0"), b[p:p+width])
        self.assertEqual(totals, dict(opponent=24, challenge=24, result=24, event=136, question=50, answer=50))

    def test_dump_preserves_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            banks = {ex.EXE: self.exe}
            self.assertEqual(ex.dump(banks, path, "en"), 1)
            dest = path / ex.filename(ex.EXE)
            dest.write_text("previous work", encoding="utf8")
            self.assertEqual(ex.dump(banks, path, "en"), 0)
            self.assertEqual(dest.read_text(encoding="utf8"), "previous work")


SJIS_RUN = rb"(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){3,}"


if __name__ == "__main__":
    if not (ROOT / build.BIN).exists():
        sys.exit("missing original disc")
    unittest.main()
