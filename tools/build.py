"""Build the disc: check the dump, unpack it once, repack it -> build/shisha_en.bin + .cue.

    python -X utf8 tools/build.py [--out build/shisha_en.bin] [--identity | --marker]

Default: full English build. --identity repacks the original untouched; --marker builds the phase 5 marker disc."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

NAME = "Pandora Max Series Vol. 2 - Shisha no Yobu Yakata (Japan) (Rev 1)"
CUE = f"rom/{NAME}.cue"
BIN = f"rom/{NAME}.bin"
TREE = "work/disc/tree"
LAYOUT = "work/disc/layout.xml"


def tool(name):
    hits = sorted((ROOT / "tools/mkpsxiso").glob(f"**/{name}*"))
    hits = [h for h in hits if h.stem == name and h.is_file()]
    if not hits:
        sys.exit(f"{name} not found: python tools/skill.py fetch_emu.py mkpsxiso")
    return str(hits[0])


def run(*cmd):
    if not Path(cmd[0]).is_absolute() and (ROOT / cmd[0]).exists():
        cmd = (str(ROOT / cmd[0]), *cmd[1:])
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit(f"{Path(cmd[0]).name} failed ({r.returncode}):\n{(r.stdout + r.stderr)[-2000:]}")


def unpack(tree=TREE, layout=LAYOUT):
    """Pristine disc tree. layout.xml is written last, so its presence means the unpack finished."""
    if not (ROOT / layout).exists():
        (ROOT / layout).parent.mkdir(parents=True, exist_ok=True)
        # relative -x: dumpsxiso writes the path into layout.xml as given
        run(tool("dumpsxiso"), "-x", tree, "-s", layout, CUE)


def pack(layout, out):
    out = Path(out)
    (ROOT / out).parent.mkdir(parents=True, exist_ok=True)
    run(tool("mkpsxiso"), "-y", "-q", "-o", str(out), "-c", str(out.with_suffix(".cue")), layout)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="build/shisha_en.bin")
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args()
    run(sys.executable, "-X", "utf8", "tools/check_rom.py")
    unpack()
    if a.identity:
        pack(LAYOUT, a.out)
    elif a.marker:
        import marker
        pack(marker.stage(), a.out)
    else:
        import insert
        pack(insert.stage(), a.out)
    print(f"built {a.out}")


if __name__ == "__main__":
    main()
