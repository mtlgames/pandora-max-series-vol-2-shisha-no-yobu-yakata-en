"""Release-time verification checks on the actual built disc image (build/shisha_en.bin + .cue).

    python -X utf8 tools/release_checks.py jp-left
    python -X utf8 tools/release_checks.py debug-off
"""
import argparse
import filecmp
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import disc  # noqa: E402
import extract  # noqa: E402
import skill  # noqa: E402

sys.path.append(skill.SCRIPTS)
import jp_left  # noqa: E402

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


def unpack_built(tmp: Path) -> Path:
    unpacked = tmp / "disc"
    rel = unpacked.relative_to(ROOT)
    build.run(build.tool("dumpsxiso"), "-x", str(rel), "-s", str(rel / "layout.xml"), "build/shisha_en.cue")
    return unpacked


def check_jp_left() -> int:
    orig_tree = ROOT / build.TREE
    banks = extract.catalog(orig_tree)
    with tempfile.TemporaryDirectory(dir=ROOT / "work", prefix="rel-jpl-") as td:
        tmp = Path(td)
        built = unpack_built(tmp)

        orig_exe = disc.executable((orig_tree / extract.EXE).read_bytes())
        new_exe = (built / extract.EXE).read_bytes()[2048:]
        p0, p1, kp = tmp / "orig_exe.bin", tmp / "new_exe.bin", tmp / "exe_known.txt"
        p0.write_bytes(orig_exe)
        p1.write_bytes(new_exe)
        kp.write_text(EXE_JP_KNOWN, encoding="utf-8")
        r = subprocess.run(
            [sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
             str(p1), "--orig", str(p0), "--sjis", "--min", "3", "--known", str(kp)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if r.returncode:
            print(f"FAIL SLPS_025.51:\n{r.stdout}", file=sys.stderr)
            return 1

        orig_ovls = disc.archive((orig_tree / "OVERLAY.GRP").read_bytes())
        new_ovls = disc.archive((built / "OVERLAY.GRP").read_bytes())
        for name in sorted(orig_ovls):
            if orig_ovls[name] == new_ovls[name]:
                continue
            o0, o1 = tmp / f"o_{name}", tmp / f"n_{name}"
            o0.write_bytes(orig_ovls[name])
            o1.write_bytes(new_ovls[name])
            r = subprocess.run(
                [sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py",
                 str(o1), "--orig", str(o0), "--sjis", "--min", "3"],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if r.returncode:
                print(f"FAIL OVERLAY.GRP/{name}:\n{r.stdout}", file=sys.stderr)
                return 1

        nsys = disc.archive((built / "SYSD.GRP").read_bytes())
        sysd_bad = []
        for name, raw in sorted(nsys.items()):
            if not name.endswith(".DAT"):
                continue
            for row in banks[f"SYSD.GRP/{name}"].rows:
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
        if sysd_bad:
            print(f"FAIL SYSD.GRP leftover JP: {sysd_bad[:10]}", file=sys.stderr)
            return 1

        for arc, names in (("DCHO.BIN", ["QDAT.DAT", "ADAT.DAT"]), ("SYSD.GRP", ["TITLE.TXT"])):
            m = disc.archive((built / arc).read_bytes())
            for name in names:
                f = tmp / f"{arc}_{name}"
                f.write_bytes(m[name])
                r = subprocess.run(
                    [sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py", str(f), "--sjis", "--min", "2"],
                    cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                if r.returncode:
                    print(f"FAIL {arc}/{name}:\n{r.stdout}", file=sys.stderr)
                    return 1

        lone = disc.archive((built / "LONE.BIN").read_bytes())
        for name, raw in lone.items():
            if name.startswith(("EV", "TX")) and name.endswith((".DAT", ".TXT")):
                f = tmp / f"lone_{name}"
                f.write_bytes(raw)
                r = subprocess.run(
                    [sys.executable, "-X", "utf8", "tools/skill.py", "jp_left.py", str(f), "--sjis", "--min", "2"],
                    cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                if r.returncode:
                    print(f"FAIL LONE.BIN/{name}:\n{r.stdout}", file=sys.stderr)
                    return 1

    print("jp-left: clean across SLPS_025.51, overlays, 156 SYSD scripts, QDAT/ADAT, EV*/TX*, TITLE.TXT")
    return 0


def check_debug_off() -> int:
    stage_tree = ROOT / "work/en/tree"
    with tempfile.TemporaryDirectory(dir=ROOT / "work", prefix="rel-dbg-") as td:
        built = unpack_built(Path(td))
        exe_bytes = (built / extract.EXE).read_bytes()
        sysd_bytes = (built / "SYSD.GRP").read_bytes()
        for needle in (b"The quick brown fox", b"[SI01_00_", b"WARP ", b"DEBUG_WARP"):
            if needle in exe_bytes or needle in sysd_bytes:
                print(f"FAIL debug/marker artifact found in built disc: {needle!r}", file=sys.stderr)
                return 1
        if not filecmp.cmp(built / extract.EXE, stage_tree / extract.EXE, shallow=False):
            print("FAIL built SLPS_025.51 does not match release staging work/en/tree/SLPS_025.51", file=sys.stderr)
            return 1
        if not filecmp.cmp(built / "SYSD.GRP", stage_tree / "SYSD.GRP", shallow=False):
            print("FAIL built SYSD.GRP does not match release staging work/en/tree/SYSD.GRP", file=sys.stderr)
            return 1
    print("debug-off: ok (no marker strings or compiled debug hooks in build/shisha_en.bin)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["jp-left", "debug-off"])
    a = ap.parse_args()
    sys.exit(check_jp_left() if a.cmd == "jp-left" else check_debug_off())


if __name__ == "__main__":
    main()
