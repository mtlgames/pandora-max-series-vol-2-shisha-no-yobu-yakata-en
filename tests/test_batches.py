"""The translation adapter: compact text, wrapping, limits, and writing the disc text back unchanged."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches
import textform


class Compact(unittest.TestCase):
    def test_noise_goes_and_layout_stays(self):
        jp = "女{nl}{pair}「{indent}あ{keep:01}あ、{speed:03}{delay}{speed:7F}もう{bang}」{unindent}{page}"
        self.assertEqual(textform.compact(jp, "speech"), "女{nl}「ああ、もう！！」{page}")

    def test_long_pause_is_one_code(self):
        jp = "{speed:06}{delay}{delay}{speed:7F}僕は"
        self.assertEqual(textform.compact(jp, "dialogue"), "{beat:062}僕は")

    def test_choice_leading(self):
        self.assertEqual(textform.compact("{leading:05}…はい{leading:01}{nl}いいえ", "choice_208"), "…はい{nl}いいえ")


class Fit(unittest.TestCase):
    def test_wrap_keeps_every_word(self):
        text = "{color:04}The Forest{color:7F} of the Lost lies deep in the mountains, far from any road or village."
        lines = textform.wrap(text, 272)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), text)
        self.assertTrue(all(textform.pixels(line) <= 272 for line in lines))

    def test_limits(self):
        choice = dict(box="choice_80", jp="はい", max=None)
        self.assertFalse(textform.problems(choice, "Yes"))
        self.assertTrue(textform.problems(choice, "Yes, " * 20))
        question = dict(box="question", jp="x", max=49, codec="fixed")
        text = "Can I fight the Three Dragon Knights of Dawn?"
        self.assertTrue(textform.problems(question, text))
        self.assertFalse(textform.problems(question, textform.NARROW + text))
        self.assertEqual("".join(c for c, _ in textform.narrow_cells(text)), text)
        self.assertLessEqual(max(w for _, w in textform.narrow_cells(text)), 15)
        card = dict(box="card", jp="x", max=10, codec="engine")
        self.assertTrue(textform.problems(card, "Longer than ten"))


class Files(unittest.TestCase):
    def test_every_script_file_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            for path, doc, entries in batches.docs():
                before = json.loads(path.read_text(encoding="utf-8"))
                out = Path(tmp) / "x.json"
                batches.write_doc(out, doc)
                self.assertEqual(json.loads(out.read_text(encoding="utf-8")), before, path)


if __name__ == "__main__":
    unittest.main()
