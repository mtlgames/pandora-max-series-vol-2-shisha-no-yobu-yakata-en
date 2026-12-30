"""The coverage check fails when a surveyed picture or a whole movie is left out. Needs the unpacked disc (tools/build.py)."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import gfx
import movies


@unittest.skipUnless(gfx.TREE.exists(), "no work/disc/tree: run tools/build.py")
class Coverage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.spec = Path(tmp.name)
        for path in gfx.SPEC.glob("*.json"):
            shutil.copy(path, self.spec)
        shutil.copytree(movies.OUT, self.spec / "movies")
        for module, name, value in ((gfx, "SPEC", self.spec), (movies, "SPEC", self.spec / "movies.json"),
                                    (movies, "OUT", self.spec / "movies")):
            patch = mock.patch.object(module, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def edit(self, name, change):
        path = self.spec / name
        doc = json.loads(path.read_text(encoding="utf-8"))
        change(doc)
        path.write_text(json.dumps(doc), encoding="utf-8")

    def bad(self, check):
        with contextlib.redirect_stdout(io.StringIO()):
            return check()

    def test_complete(self):
        self.assertEqual(self.bad(gfx.coverage), [])
        self.assertEqual(self.bad(movies.problems), [])

    def test_lost_picture(self):
        for group, uid in (("opening", "DCHD.BIN/OPTIM.FUS#12"), ("gochachiru", "TGRAPH.GRP/N006_0.ANI#0"),
                           ("omake", "DCHO.BIN/APSERIES.FUS#6")):
            with self.subTest(uid):
                self.edit("survey.json", lambda doc: doc[group].remove(uid))
                self.edit(f"{group}.json", lambda doc: doc["images"].pop(uid))
                self.assertTrue(any(uid in line for line in self.bad(gfx.coverage)))

    def test_lost_movie(self):
        self.edit("movies.json", lambda doc: doc["movies"].pop("DKG.STR"))
        for path in movies.OUT.glob("DKG_*.png"):
            path.unlink()
        self.assertEqual(sum("DKG.STR" in line for line in self.bad(movies.problems)), 2)


if __name__ == "__main__":
    unittest.main()
