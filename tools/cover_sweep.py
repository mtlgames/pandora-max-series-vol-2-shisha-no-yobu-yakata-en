"""Run msgview.lua over all built strings from work/en/viewer.tsv in parallel blocks via pool.py.

Proves two things on the real English disc in PCSX-Redux:
1. Every rendered string draws with zero MISSING glyphs through the game's own VWF engine.
2. Logs "TEXT <HEX8>" for textcover.py under work/qa/cover/viewer_NN/log.txt.

Usage:
    python -X utf8 tools/cover_sweep.py [--rom build/shisha_en.cue] [--out work/qa/cover] [--block-size 250] [--jobs 4]
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import skill  # noqa: E402

sys.path.append(skill.SCRIPTS)
import pool  # noqa: E402

# Groups/IDs not fed raw into VM opcode 12 0B (shown live in scenes or waived in docs/text_unshown.tsv)
SKIP_GROUPS = {"keyboard", "system", "save_title"}
SKIP_IDS = {"SLPS_025_50144", "SLPS_025_5018A", "SLPS_025_5A33F"}
FIXED_GROUPS = {"question", "answer", "event", "opponent", "challenge", "result"}


def preprocess_fixed(raw: bytes) -> bytes:
    """Mirror the game's fixed-record preprocessor: ^m -> {nl} (01 07), ^L -> {page} (01 06)."""
    return raw.replace(b"^m", b"\x01\x07").replace(b"^L", b"\x01\x06")


def load_items(viewer_tsv: Path):
    items = []
    for line in viewer_tsv.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        hid, hx, group, uid = line.split("\t")
        if group in SKIP_GROUPS or uid in SKIP_IDS:
            continue
        raw = bytes.fromhex(hx)
        if not raw:
            continue
        if group in FIXED_GROUPS:
            raw = preprocess_fixed(raw)
        items.append((hid, raw.hex(), group, uid))
    return items


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default="build/shisha_en.cue")
    ap.add_argument("--viewer", default="work/en/viewer.tsv")
    ap.add_argument("--strings", default="build/strings.tsv")
    ap.add_argument("--out", default="work/qa/cover")
    ap.add_argument("--block-size", type=int, default=250)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--frames", type=int, default=60000)
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args(argv)

    out_dir = ROOT / a.out
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / a.strings, out_dir / "strings.tsv")

    items = load_items(ROOT / a.viewer)
    blocks = {}
    tsv_dir = out_dir / "_blocks"
    tsv_dir.mkdir(parents=True, exist_ok=True)
    for idx in range(0, len(items), a.block_size):
        chunk = items[idx : idx + a.block_size]
        name = f"viewer_{idx // a.block_size:02d}"
        tsv = tsv_dir / f"{name}.tsv"
        tsv.write_text("".join(f"{hid}\t{hx}\n" for hid, hx, _, _ in chunk), encoding="utf-8", newline="\n")
        blocks[name] = (tsv, len(chunk))

    rom_path = (ROOT / a.rom).resolve()
    bin_path = rom_path.with_suffix(".bin") if rom_path.suffix.lower() == ".cue" else rom_path
    base_sig = hashlib.sha1(
        f"{bin_path.stat().st_size}:{bin_path.stat().st_mtime_ns}:"
        f"{(ROOT / 'tools/debug/msgview.lua').read_bytes().hex()[:64]}".encode()
    ).hexdigest()

    def key_for(name):
        tsv, _ = blocks[name]
        return hashlib.sha1((base_sig + tsv.read_text(encoding="utf-8")).encode()).hexdigest()

    errors = {}

    def run_block(name):
        tsv, count = blocks[name]
        run_dir = out_dir / name
        run_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable, "-X", "utf8", "tools/skill.py", "emu.py", a.rom,
            "--out", str(run_dir),
            "--debugger",
            "--script", "tools/debug/msgview.lua",
            "--var", f"STRINGS_TSV='{tsv.resolve().as_posix()}'",
            "--var", "SHOT=0",
            "--var", "WIDTH_TEST=1",
            "--frames", str(a.frames),
        ]
        log_file = out_dir / f"{name}.log"
        code = pool.run_cmd(cmd, log_file, a.timeout)
        if code:
            errors[name] = f"emu exit {code}"
            return code
        log_path = run_dir / "log.txt"
        if not log_path.exists():
            errors[name] = "no log.txt produced"
            return 2
        log = log_path.read_text(encoding="utf-8", errors="replace")
        missing = [l for l in log.splitlines() if l.startswith("MISSING ")]
        if missing:
            errors[name] = f"{len(missing)} MISSING glyph(s): {missing[:5]}"
            return 3
        if f"MSGVIEW_DONE count={count} " not in log:
            seen = sum(1 for l in log.splitlines() if l.startswith("TEXT "))
            errors[name] = f"incomplete: saw {seen}/{count} strings before frame limit"
            return 4
        errors.pop(name, None)
        print(f"ok  {name} ({count} strings)", flush=True)
        return 0

    names = sorted(blocks)
    results = pool.run_pool(
        names,
        run_block,
        workers=a.jobs,
        key=key_for,
        marker=lambda n: out_dir / n / "done.key",
    )
    failed = {n: status for n, status in results.items() if status.startswith("FAIL")}
    print(f"cover_sweep: {len(names) - len(failed)}/{len(names)} blocks ok ({len(items)} strings)")
    for n, status in failed.items():
        print(f"FAIL {n}: {status} ({errors.get(n, '')})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
