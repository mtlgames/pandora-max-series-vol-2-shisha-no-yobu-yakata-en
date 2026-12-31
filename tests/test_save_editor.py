"""Unit tests for tools/debug/save.py (works in a fresh clone without work/saves/)."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/debug"))
import save  # noqa: E402


def make_synthetic_mcd() -> bytes:
    mcd = bytearray(131072)
    # Slot 1 directory entry
    mcd[128] = 0x51
    struct.pack_into("<I", mcd, 128 + 4, 0x2000)
    mcd[128 + 10 : 128 + 10 + len(save.SAVE_FILENAME)] = save.SAVE_FILENAME
    save.fix_dir_xor(mcd, 1)
    # Block 1 SC header + PandoraBox950Sys payload
    blk = 0x2000
    mcd[blk : blk + 4] = b"SC\x13\x01"
    title = "死者の呼ぶ館".encode("cp932") + b"\x81\x40" * 17 + "０００：００：００".encode("cp932")
    mcd[blk + 4 : blk + 4 + len(title)] = title
    struct.pack_into("<16s4sI", mcd, blk + 0x200, save.MAGIC, save.GAME_ID, 0x174)
    struct.pack_into("<I", mcd, blk + 0x218, 0x4C7)
    return bytes(mcd)


class TestSaveEditor(unittest.TestCase):
    def test_edit_and_inspect_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base.mcd"
            out = Path(td) / "edited.mcd"
            base.write_bytes(make_synthetic_mcd())

            rc = save.main([
                "edit", str(base), str(out),
                "--chapter", "day2",
                "--unlock-all", "--all-items",
                "--completion", "512",
                "--affection", "77",
                "--playtime-sec", "7325",
                "--name", "AAAAAA", "WWWWWW",
            ])
            self.assertEqual(rc, 0)

            mcd = out.read_bytes()
            slot = save.find_save_slot(mcd)
            self.assertEqual(slot, 1)
            # Check PS1 MC directory frame XOR
            x = 0
            for b in mcd[128:255]:
                x ^= b
            self.assertEqual(x, mcd[255])

            blk, doff, dsz = save.payload_bounds(mcd, slot)
            self.assertEqual(dsz, 0x4C7)
            self.assertEqual(struct.unpack_from("<I", mcd, doff)[0], 7325 * 60)
            self.assertEqual(struct.unpack_from("<HH", mcd, doff + 6), (14, 8))
            self.assertEqual(struct.unpack_from("<I", mcd, doff + 10)[0], 16)
            self.assertEqual(struct.unpack_from("<12b", mcd, doff + 0x10A), (77,) * 12)
            self.assertEqual(mcd[doff + 0x4A1 : doff + 0x4A1 + 15], b"\x01AAAAAA\x00WWWWWW\x00")
            self.assertEqual(struct.unpack_from("<H", mcd, doff + 0x49D)[0] & 0x7FF, 0x7FF)
            # SC header playtime 002:02:05
            self.assertIn("００２：０２：０５".encode("cp932"), mcd[blk + 4 : blk + 68])
            # Omake + Continue bits set in EA
            ea = struct.unpack_from("<H", mcd, doff + 0x49F)[0]
            self.assertEqual((ea >> 1) & 1, 1)
            self.assertEqual((ea >> 2) & 1, 1)


if __name__ == "__main__":
    unittest.main()
