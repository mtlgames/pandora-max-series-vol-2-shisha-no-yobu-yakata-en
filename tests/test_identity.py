"""Unpack then repack with no edits gives the original disc, byte for byte."""
import filecmp
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import check_rom  # noqa: E402


@unittest.skipUnless((ROOT / build.BIN).exists(), "no dump in rom/")
class Identity(unittest.TestCase):
    def test_repack_is_identical(self):
        # Always extract from the disc, even if the normal build has a cached tree.
        work = ROOT / "work"
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work, prefix="identity-") as tmp:
            folder = Path(tmp).relative_to(ROOT)
            layout = folder / "layout.xml"
            out = folder / "game.bin"
            build.unpack(folder / "tree", layout)
            build.pack(layout, out)
            self.assertTrue(filecmp.cmp(ROOT / out, ROOT / build.BIN, shallow=False), "repacked disc differs")


if __name__ == "__main__":
    # The standalone phase check must fail if the supported dump is absent.
    check_rom.check()
    unittest.main()
