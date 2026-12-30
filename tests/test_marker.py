"""Marker invariants independent of the local emulator and staged output."""

import sys
import unittest
from pathlib import Path
from struct import pack_into

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import latin
import marker
from disc import members
from extract import Bank, u32


class Marker(unittest.TestCase):
    def test_keyboard(self):
        for page in range(3):
            keys = "".join(latin.grid(page * 6 + r) for r in range(6))
            self.assertEqual(len(keys), 17 * 6)
            self.assertEqual(len(latin.cells(keys)), 34 * 6)
            self.assertTrue(
                set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789") <= set(keys)
            )
            self.assertEqual(latin.cells(keys)[10:12], b"\x81\x40")

    def test_ascii_and_space(self):
        self.assertEqual(len(latin.PRINTABLE), 95)
        self.assertFalse(any(latin.mark(" ")[1]))
        for char in latin.MARKS.keys() - {" "}:
            width, bits = latin.mark(char)
            self.assertEqual(len(bits), 4 * width)
            self.assertTrue(any(bits), char)
        glyphs = {bytes((lead, ord(c))): latin.mark(c) for lead in (0x80, 0x85) for c in latin.MARKS}
        self.assertEqual(latin.read_font(latin.write_font(glyphs)), glyphs)

    def test_physical_copies(self):
        data = bytearray(6144)
        pack_into("<II", data, 0, 40, 2)
        data[32:36] = b"abc\0"
        for i in range(2):
            pack_into("<HHII", data, 8 + 12 * i, 32, 42, 4, 2048 * (i + 1))
        updated = marker.rebuild(data, {"ABC": b"x" * 2100})
        self.assertEqual(list(members(updated)), [("abc", 2048, 2100), ("abc", 6144, 2100)])
        self.assertEqual(updated[10:12], b"*\0")

    def test_pool_pointer_growth(self):
        raw = bytearray(64)
        pack_into("<I", raw, 0, 48)
        for site, target in [(17, 32), (23, 36), (28, 40)]:
            raw[site - 1] = 3
            pack_into("<I", raw, site, target)
        raw[32:40] = b"TAG\0key\0"
        raw[40:44] = b"\x02\x0e\x00X"
        raw[48:] = bytes(range(16))
        bank = Bank("SYSD.GRP/TEST.DAT", bytes(raw))
        bank.rows = [
            {"codec": "sjis", "ptr": [17], "offset": 32, "size": 3},
            {"codec": "engine", "ptr": [28], "offset": 40, "size": 4},
        ]
        bank.data = [{"codec": "sjis", "ptr": [23], "offset": 36, "size": 3, "box": "path_or_key"}]
        result = marker.repool(bank, {32: b"new caption", 40: b"\x02\x0e\x00ASCII"})
        self.assertEqual(result[32:48], b"new caption\0key\0")
        self.assertEqual(u32(result, 23), 44)
        self.assertEqual(u32(result, 28), 48)
        self.assertEqual(result[48:60], b"\x02\x0e\x00ASCII" + bytes(4))
        self.assertEqual(result[u32(result, 0) :], raw[48:])


if __name__ == "__main__":
    unittest.main()
