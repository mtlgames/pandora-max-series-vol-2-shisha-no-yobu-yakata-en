"""Phase 5 gate. From a clean work directory build, verify and tour the marker disc."""

import filecmp
import hashlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import disc
import marker
import width_test
import window_tour

import build

QA = Path("work/qa/marker")
ROM = "build/shisha_en.cue"
PY = [sys.executable, "-X", "utf8"]
INPUT = (
    "1160 -;6 circle;34 -;6 right;34 -;6 circle;34 -;6 r2;44 -;6 circle;"
    "44 -;6 r2;44 -;6 circle;60 -;6 square;60 -;6 start;90 -;6 circle;40 -"
)
CHOICE = "1200 -;" + "5 circle;90 -;" * 25 + "200 -"


def packed():
    with tempfile.TemporaryDirectory(dir="work", prefix="proof-") as tmp:
        unpacked = Path(tmp).resolve().relative_to(build.ROOT)
        build.run(build.tool("dumpsxiso"), "-x", str(unpacked), "-s", str(unpacked / "layout.xml"), ROM)
        for f in (marker.STAGE / "tree").iterdir():
            if f.name in marker.FONT_ARCHIVES or f.name in (
                "SYSD.GRP",
                "SLPS_025.51",
                "OVERLAY.GRP",
                "DATA.GRP",
            ):
                assert filecmp.cmp(f, unpacked / f.name, shallow=False), f.name
        raw = (unpacked / "SYSD.GRP").read_bytes()
        twins = [raw[p : p + n] for name, p, n in disc.members(raw) if name == "JIKKEN.DAT"]
        assert len(twins) == 2 and twins[0] == twins[1] and b"The quick" in twins[0]
    rows = (marker.STAGE / "text.tsv").read_text(encoding="utf8").splitlines()[1:]
    ids, groups = set(), set()
    for row in rows:
        uid, g, jp, en = row.split("\t")
        assert uid not in ids and jp and en and en.isascii(), uid
        ids.add(uid)
        groups.add(g)
    assert len(ids) == 7502 and groups == marker.limits().keys()
    print(f"Packed files match staging. {len(ids)} IDs in {len(groups)} groups.", flush=True)


def tour(scene):
    if scene == "stress":
        width_test.main()
        return
    if scene in ("smoke", "diagnostic"):
        args = (
            ["--frames", "2600", "--smoke"]
            if scene == "smoke"
            else ["--frames", "1030", "--debugger", "--script", "tools/debug/diagnostic.lua", "--smoke"]
        )
        subprocess.run(PY + ["tools/skill.py", "emu.py", ROM, "--out", f"work/qa/{scene}", *args], check=True)
        if scene == "diagnostic":
            assert "DIAGNOSTIC " in Path("work/qa/diagnostic/log.txt").read_text(encoding="utf8")
        return
    opts = SimpleNamespace(rom=ROM, out=QA, frames=None, every=None, route=None)
    if scene == "name_entry":
        opts.frames, opts.every, opts.route = 1704, 40, INPUT
    if scene == "prologue":
        opts.frames, opts.every, opts.route = 3775, 40, CHOICE
    window_tour.run(scene, opts)
    log = (QA / scene / "log.txt").read_text(encoding="utf8")
    assert "WARP " + scene in log and "DRAW " in log, scene
    if scene == "prologue":
        assert "289x184" in log and "289x70" in log and "245x41" in log
        ys = [int(l.split()[1]) for l in log.splitlines() if l.startswith("OPTION_ROW")]
        assert len(ys) == 2 and max(ys) + 16 <= 41, ys
    elif scene == "name_entry":
        assert "85418542856285310000" in log and "272x32" in log  # ABb1, then confirm
    elif scene == "omake_info_qa":
        assert "288x128" in log and "805b80" in log
    elif scene == "credits":
        assert all(dim in log for dim in ("160x256", "220x256", "240x64"))


def main():
    if not __debug__:
        sys.exit("Phase checks require Python assertions")
    subprocess.run(PY + ["tools/build.py", "--marker"], check=True)
    packed()
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                tour,
                [
                    "smoke",
                    "stress",
                    "prologue",
                    "name_entry",
                    "diagnostic",
                    "omake_info_qa",
                    "mg_lastone",
                    "credits",
                    "ingame_save",
                    "data_convert",
                    "dbg_menu",
                ],
            )
        )
    subprocess.run(PY + ["tools/skill.py", "boxes.py", "work/marker/text.tsv", "docs/boxes.tsv"], check=True)
    with open("build/shisha_en.bin", "rb") as f:
        print("Marker SHA-1", hashlib.file_digest(f, "sha1").hexdigest())


if __name__ == "__main__":
    main()
