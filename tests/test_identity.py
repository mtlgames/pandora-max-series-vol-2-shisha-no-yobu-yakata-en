"""Unpack then repack with no edits gives the original disc, byte for byte."""
import filecmp
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402


@unittest.skipUnless((ROOT / build.BIN).exists(), "no dump in rom/")
class Identity(unittest.TestCase):
    def test_repack_is_identical(self):
        out = "work/test_identity/game.bin"
        self.addCleanup(shutil.rmtree, ROOT / "work/test_identity", ignore_errors=True)
        build.unpack()
        build.pack(build.LAYOUT, out)
        self.assertTrue(filecmp.cmp(ROOT / out, ROOT / build.BIN, shallow=False), "repacked disc differs")


if __name__ == "__main__":
    unittest.main()
