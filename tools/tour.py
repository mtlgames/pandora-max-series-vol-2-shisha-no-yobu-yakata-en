"""Comprehensive Phase 8 visual QA tour + text-coverage runner built on pool.py.

Runs cold-boot warps and save-file routes on either the English build (default) or the original Japanese disc
(--jp), builds readable contact sheets (--div 1 for menus/graphics/full screens, --zoom 2 text-box crops for
dialogue and stress-save name/number fields), and logs live "TEXT <HEX8>" reads into --cover for textcover.py
and qa_gate.py scope.

Usage:
    python -X utf8 tools/tour.py                          # full English tour -> work/qa/tour
    python -X utf8 tools/tour.py --jp                     # matching JP reference tour -> work/qa/tour_jp
    python -X utf8 tools/tour.py prologue options         # targeted re-tour of named cases
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import skill  # noqa: E402

sys.path.append(skill.SCRIPTS)
import pool  # noqa: E402

EN_ROM = "build/shisha_en.cue"
JP_ROM = build.CUE
PY = [sys.executable, "-X", "utf8"]
SHEET = [sys.executable, "-X", "utf8", str(Path(skill.SCRIPTS) / "sheet.py")]

# Dialogue box crop (full sound-novel window, 320x224 native -> 304x204 @ 2x)
DLG_CROP = "8,12,304,204"
# Save-list / options / HUD zoom crops
LOAD_CROP = "8,24,304,168"
OPT_CROP = "16,24,288,184"
INV_CROP = "16,12,296,204"

SAV_LOAD_ROUTE = (
    "1000 -;6 start;120 -;6 start;900 -;6 down;40 -;6 circle;360 -;"
    "6 circle;360 -;6 up;30 -;6 circle;240 -;6 circle;800 -;6 circle;400 -"
)

# Each case dict:
#   kind: "warp" (default) | "sav_route" | "movie"
#   scene: warp.lua SCENE name (defaults to case name)
#   route: optional --route-str
#   every: --shot-every N
#   frames: --frames N
#   sav: optional --sav .mcd path
#   en_only: True for stress saves with ASCII custom names (skip on JP reference tour)
#   dlg_crop: True to also emit a 2x zoomed dialogue text-box contact sheet
#   zoom_crop: optional "x,y,w,h" to also emit a 2x zoomed crop contact sheet
#   max_tiles: max tiles per contact sheet page (default 8)
#   changed: sheet.py --changed threshold (default 0.015)
CASES = {
    # --- Group 1: Core System, Title, Opening, Menus ---
    "title": dict(
        route="1100 -;6 down;45 -;6 down;45 -;6 down;45 -;6 down;45 -",
        every=45, frames=1700, zoom=2, max_tiles=4,
    ),
    "opening": dict(
        every=110, frames=6400, max_tiles=8,
    ),
    "options": dict(
        route="1050 -;6 right;45 -;6 down;45 -;6 right;45 -;6 down;45 -;6 down;45 -;6 down;45 -;6 right;45 -;6 down;45 -;6 right;45 -",
        every=50, frames=1750, zoom_crop=OPT_CROP,
    ),
    "name_entry": dict(
        route=(
            "1160 -;6 circle;34 -;6 circle;34 -;6 circle;34 -;6 circle;34 -;"
            "6 circle;34 -;6 circle;34 -;6 circle;34 -;6 r2;44 -;6 circle;44 -;"
            "6 r2;44 -;6 circle;60 -;6 square;60 -;6 start;90 -;6 circle;40 -"
        ),
        every=60, frames=1950, zoom=2, max_tiles=4,
    ),
    "data_convert": dict(
        route="1080 -;6 circle;80 -;6 down;45 -;6 circle;80 -",
        every=60, frames=1550, zoom=2, max_tiles=4,
    ),
    "load_menu": dict(
        sav="work/saves/day1_full.mcd",
        route="1100 -;6 circle;120 -;6 circle;120 -",
        every=80, frames=1600, zoom_crop=LOAD_CROP,
    ),
    "save_menu": dict(
        sav="work/saves/day1_full.mcd",
        every=80, frames=1500, zoom_crop=LOAD_CROP,
    ),
    "ingame_save": dict(
        sav="work/saves/day1_full.mcd",
        route="1400 -;6 down;45 -;6 circle;120 -",
        every=60, frames=1800,
    ),
    "dbg_menu": dict(
        route="1050 -;6 down;35 -;6 down;35 -;6 circle;60 -",
        every=50, frames=1450, zoom=2, max_tiles=4,
    ),
    "credits": dict(
        every=110, frames=3400, zoom=2, max_tiles=4,
    ),

    # --- Group 2: Stress Saves (EN-only, zoomed crops for name/number fields) ---
    "stress_load_max": dict(
        scene="load_menu", sav="work/saves/stress_maxname.mcd", en_only=True,
        route="1100 -;6 circle;120 -",
        every=80, frames=1600, zoom_crop=LOAD_CROP,
    ),
    "stress_load_short": dict(
        scene="load_menu", sav="work/saves/stress_short.mcd", en_only=True,
        route="1100 -;6 circle;120 -",
        every=80, frames=1600, zoom_crop=LOAD_CROP,
    ),
    "stress_load_day3": dict(
        scene="load_menu", sav="work/saves/stress_day3.mcd", en_only=True,
        route="1100 -;6 circle;120 -",
        every=80, frames=1600, zoom_crop=LOAD_CROP,
    ),
    "stress_inventory": dict(
        scene="stress_inventory", en_only=True,
        route="1300 -;160 r1;20 -",
        every=35, frames=1460, from_frame=1330, zoom=2, max_tiles=4,
    ),
    "stress_dialogue_max": dict(
        kind="sav_route", sav="work/saves/stress_maxname.mcd", en_only=True,
        route=SAV_LOAD_ROUTE + ";800 -;" + "6 circle;150 -;" * 16,
        every=140, frames=8600, from_frame=7400, dlg_only=True,
    ),
    "stress_completion_max": dict(
        scene="completion", extra_vars=["COMP_BITS=1024"], en_only=True,
        every=100, frames=2300, from_frame=1550, zoom=2, max_tiles=4,
    ),
    "stress_completion_zero": dict(
        scene="completion", extra_vars=["COMP_BITS=0"], en_only=True,
        every=100, frames=2300, from_frame=1550, zoom=2, max_tiles=4,
    ),

    # --- Group 3: Omake, Info, Fan Corners, Q&A, Sound Test, Minigame & Trailer Select ---
    "omake": dict(
        route="1050 -;" + "6 right;35 -;" * 11 + "6 down;35 -;" + "6 left;35 -;" * 5,
        every=50, frames=2200, zoom=2, max_tiles=4,
    ),
    "omake_info": dict(
        every=80, frames=1500,
    ),
    "omake_info_corners": dict(
        route="1350 -;6 right;50 -;6 circle;90 -;6 cross;60 -;6 right;50 -;6 circle;90 -;6 cross;60 -;6 down;50 -;6 circle;90 -",
        every=70, frames=2200, zoom=2, max_tiles=4,
    ),
    "omake_info_qa": dict(
        route="1650 -;6 circle;100 -;6 cross;60 -;6 down;25 -;6 down;25 -;6 circle;100 -;6 cross;60 -;6 down;25 -;6 down;25 -;6 circle;100 -",
        every=75, frames=2600, from_frame=1500, zoom=2, max_tiles=4,
    ),
    "sound_test": dict(
        route="1100 -;6 down;40 -;6 circle;60 -",
        every=60, frames=1500,
    ),
    "completion": dict(
        every=100, frames=2300, from_frame=1550, zoom=2, max_tiles=4,
    ),
    "minigame_menu": dict(
        route="1050 -;6 down;40 -;6 down;40 -;6 down;40 -;6 circle;60 -;6 down;40 -",
        every=45, frames=1650, zoom_crop="32,32,256,160",
    ),
    "trailer_menu": dict(
        route="1050 -;6 right;45 -;6 right;45 -;6 right;45 -;6 right;45 -",
        every=45, frames=1650, zoom=2, max_tiles=4,
    ),

    # --- Group 4: All 5 Minigames (G16, G17, G18) ---
    "mg_concentration": dict(
        route="1200 -;6 start;120 -;6 circle;60 -;6 right;30 -;6 circle;90 -;6 start;60 -",
        every=65, frames=1950, zoom=2, max_tiles=4,
    ),
    "mg_15puzzle": dict(
        route="1150 -;6 start;120 -;" + "6 right;40 -;" * 6 + "6 circle;120 -;6 start;60 -",
        every=60, frames=2100, zoom=2, max_tiles=4,
    ),
    "mg_kingsmarriage": dict(
        route="1150 -;6 start;140 -;6 down;40 -;6 circle;120 -;6 circle;120 -;6 start;60 -",
        every=65, frames=2100, zoom=2, max_tiles=4,
    ),
    "mg_lastone": dict(
        route="1150 -;6 down;40 -;6 circle;120 -;6 circle;120 -;6 cross;60 -;6 up;40 -;6 circle;90 -;6 circle;160 -;6 circle;140 -;6 circle;140 -",
        every=65, frames=2600, zoom=2, max_tiles=4,
    ),
    "mg_lastone_dkg": dict(
        route="1150 -;6 circle;120 -;6 circle;140 -;6 circle;140 -;6 circle;140 -",
        every=75, frames=2200, zoom=2, max_tiles=4,
    ),

    # --- Group 5: Main Story Dialogue, Choices, Day Cards, Signs & Endings ---
    "prologue": dict(
        route="1100 -;" + "6 circle;75 -;" * 16,
        every=75, frames=2600, dlg_only=True,
    ),
    "day1_station": dict(
        scene="ch1_station",
        route="1100 -;" + "6 circle;75 -;" * 12,
        every=70, frames=2350, zoom=2, max_tiles=4,
    ),
    "ch1_mansion": dict(
        route="1200 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2250, dlg_only=True,
    ),
    "ch1_explore": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ch1_dinner": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ch1_night": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "day2_start": dict(
        scene="ch2_start",
        route="1100 -;" + "6 circle;75 -;" * 12,
        every=70, frames=2350, zoom=2, max_tiles=4,
    ),
    "ch2_search": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "day3_start": dict(
        scene="ch3_start",
        route="1100 -;" + "6 circle;75 -;" * 12,
        every=70, frames=2350, zoom=2, max_tiles=4,
    ),
    "ch3_climax": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ch4_ending_a": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ch4_ending_b": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ch4_ending_c": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "ending_good": dict(
        route="1100 -;" + "6 circle;80 -;" * 8,
        every=80, frames=2150, dlg_only=True,
    ),
    "ending_bad": dict(
        route="1100 -;" + "6 circle;80 -;" * 8,
        every=80, frames=2250, dlg_only=True,
    ),
    "ending_kann": dict(
        every=40, frames=1350, zoom=2, max_tiles=4,
    ),
    "sign_station": dict(
        every=50, frames=1450, zoom=2, max_tiles=4,
    ),
    "sign_glorious_sepia": dict(
        every=50, frames=1450, zoom=2, max_tiles=4, zoom_crop="80,68,140,44",
    ),
    "sign_glorious_color": dict(
        route="1100 -;6 circle;80 -;6 circle;80 -;6 circle;80 -",
        every=60, frames=1800, zoom=2, max_tiles=4, zoom_crop="80,68,140,44",
    ),

    # --- Group 6: Bonus Scenarios & Hyakumonogatari (G05, G19, G25) ---
    "gaiden1": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "gaiden2": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),
    "gochachiru": dict(
        route="1100 -;" + "6 circle;70 -;" * 14,
        every=65, frames=2450, dlg_crop=True, zoom=2, max_tiles=4,
    ),
    "gochachiru_p2": dict(
        route="1100 -;" + "6 circle;65 -;" * 10,
        every=60, frames=2050, zoom=2, max_tiles=4,
    ),
    "gochachiru_p3": dict(
        route="1100 -;" + "6 circle;65 -;" * 10,
        every=60, frames=2050, zoom=2, max_tiles=4,
    ),
    "gochachiru_p4": dict(
        route="1100 -;" + "6 circle;65 -;" * 10,
        every=60, frames=2050, zoom=2, max_tiles=4,
    ),
    "hyakumonogatari": dict(
        route="1400 -;6 down;45 -;6 down;45 -;6 circle;120 -;6 circle;90 -",
        every=40, frames=1950, zoom=2, max_tiles=4,
    ),
    "hyaku_story1": dict(
        route="1100 -;" + "6 circle;75 -;" * 10,
        every=75, frames=2150, dlg_only=True,
    ),

    # --- Group 7: Omake Trailers & Movies (G07, G20, G21, G22, G23) ---
    "trailer_shisha": dict(
        every=100, frames=4200, zoom=2, max_tiles=4,
    ),
    "trailer_rubbish": dict(
        every=100, frames=4500, zoom=2, max_tiles=4,
    ),
    "trailer_catch": dict(
        every=100, frames=4200, zoom=2, max_tiles=4,
    ),
    "trailer_yami": dict(
        every=100, frames=4200, zoom=2, max_tiles=4,
    ),
    "trailer_risutora_slides": dict(
        every=100, frames=3600, zoom=2, max_tiles=4,
    ),
    "trailer_dkg_slides": dict(
        every=70, frames=3600, zoom=2, max_tiles=4,
    ),
    "movie_dkg": dict(
        kind="movie", trailer=0, en_only=True,
        shot_frames=[0, 15, 250, 900, 1800, 2974, 2975, 2985],
        frames=22000, max_tiles=8,
    ),
    "movie_risutora": dict(
        kind="movie", trailer=2, en_only=True,
        shot_frames=[0, 20, 400, 600, 1100, 1800, 2500, 2886],
        frames=24000, max_tiles=8,
    ),
}


def make_sheet(src_args, out_png, cols=2, div=1, max_tiles=8, changed=0.015, crop=None, zoom=None, from_frame=None):
    cmd = SHEET + list(src_args) + ["--cols", str(cols), "--max", str(max_tiles), "--out", str(out_png)]
    if changed is not None:
        cmd += ["--changed", str(changed)]
    if from_frame is not None:
        cmd += ["--from", str(from_frame)]
    if crop:
        cmd += ["--crop", crop]
    if zoom:
        cmd += ["--zoom", str(zoom)]
    elif div is not None:
        cmd += ["--div", str(div)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, errors="replace")
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def clean_old_sheets(out_dir: Path, name: str):
    for p in out_dir.glob(f"{name}*.png"):
        if p.stem == name or p.stem.startswith((f"{name}_", f"{name}_dlg", f"{name}_zoom")):
            # Only remove sheets belonging exactly to this case name
            rest = p.stem[len(name):]
            if rest == "" or rest.startswith(("_dlg", "_zoom")) or (rest.startswith("_") and rest[1:].isdigit()):
                p.unlink()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", nargs="*", help="optional subset of case names to run")
    ap.add_argument("--rom", help="disc .cue path (defaults to EN or JP based on --jp)")
    ap.add_argument("--jp", action="store_true", help="run JP reference tour into work/qa/tour_jp")
    ap.add_argument("--out", help="output directory for sheets (default work/qa/tour or work/qa/tour_jp)")
    ap.add_argument("--cover", default="work/qa/cover", help="coverage log dir for EN runs")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--force", action="store_true", help="ignore cached done.key markers")
    a = ap.parse_args(argv)

    rom = a.rom or (JP_ROM if a.jp else EN_ROM)
    out_dir = ROOT / (a.out or ("work/qa/tour_jp" if a.jp else "work/qa/tour"))
    raw_dir = out_dir / "_raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    cover_dir = None if a.jp else (ROOT / a.cover)
    if cover_dir:
        cover_dir.mkdir(parents=True, exist_ok=True)
        if (ROOT / "build/strings.tsv").exists():
            shutil.copyfile(ROOT / "build/strings.tsv", cover_dir / "strings.tsv")

    selected = a.cases or list(CASES)
    unknown = [c for c in selected if c not in CASES]
    if unknown:
        sys.exit(f"unknown case(s): {', '.join(unknown)}")
    if a.jp:
        selected = [c for c in selected if not CASES[c].get("en_only")]

    rom_path = (ROOT / rom).resolve()
    bin_path = rom_path.with_suffix(".bin") if rom_path.suffix.lower() == ".cue" else rom_path
    base_sig = hashlib.sha1(
        f"{bin_path.name}:{bin_path.stat().st_size}:{bin_path.stat().st_mtime_ns}:"
        f"{(ROOT / 'tools/debug/warp.lua').read_bytes().hex()[:64]}:"
        f"{(ROOT / 'tools/debug/cover_hook.lua').read_bytes().hex()[:64]}".encode()
    ).hexdigest()

    def key_for(name):
        if a.force:
            return None
        return hashlib.sha1(f"{base_sig}:{name}:{sorted(CASES[name].items())}".encode()).hexdigest()

    errors = {}

    def run_case(name):
        cfg = CASES[name]
        kind = cfg.get("kind", "warp")
        run_dir = raw_dir / name
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)

        cmd = PY + ["tools/skill.py", "emu.py", rom, "--out", str(run_dir), "--frames", str(cfg["frames"])]
        if cfg.get("sav"):
            cmd += ["--sav", cfg["sav"]]
        if kind == "movie":
            frames_lua = "{" + ",".join(str(x) for x in cfg["shot_frames"]) + "}"
            cmd += [
                "--debugger",
                "--script", "tools/debug/movie_probe.lua",
                "--var", f"TRAILER={cfg['trailer']}",
                "--var", f"SHOT_FRAMES={frames_lua}",
            ]
        elif kind == "sav_route":
            cmd += ["--debugger", "--route-str", cfg["route"], "--shot-every", str(cfg["every"])]
            if not a.jp:
                cmd += ["--script", "tools/debug/cover_hook.lua"]
        else:
            scene = cfg.get("scene", name)
            cmd += [
                "--debugger",
                "--script", "tools/debug/warp.lua",
                "--var", f"SCENE='{scene}'",
                "--var", "FAST=1",
                "--shot-every", str(cfg["every"]),
            ]
            if not a.jp:
                cmd += ["--script", "tools/debug/cover_hook.lua"]
            for ev in cfg.get("extra_vars", ()):
                cmd += ["--var", ev]
            if cfg.get("route"):
                cmd += ["--route-str", cfg["route"]]

        code = pool.run_cmd(cmd, raw_dir / f"{name}.log", a.timeout)
        if code:
            errors[name] = f"emu exit {code}"
            return code

        # Copy coverage log into work/qa/cover/<name>/log.txt for qa_gate.py scope + textcover.py
        if cover_dir and (run_dir / "log.txt").exists():
            cdir = cover_dir / name
            cdir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run_dir / "log.txt", cdir / "log.txt")

        # Build contact sheet(s)
        clean_old_sheets(out_dir, name)
        if kind == "movie":
            pngs = sorted(p for p in run_dir.glob("mov_*.png") if not p.name.startswith("mov_last_"))
            if not pngs:
                errors[name] = "no mov_*.png captured"
                return 2
            ok, msg = make_sheet([str(p) for p in pngs], out_dir / f"{name}.png",
                                 cols=2, div=1, max_tiles=cfg.get("max_tiles", 8), changed=0.0)
            if not ok:
                errors[name] = f"sheet failed: {msg}"
                return 3
        else:
            pngs = sorted(run_dir.glob("f*.png"))
            if not pngs:
                errors[name] = "no f*.png captured"
                return 2
            lo = cfg.get("from_frame", 950)
            if not cfg.get("dlg_only"):
                ok, msg = make_sheet([str(run_dir)], out_dir / f"{name}.png",
                                     cols=2, div=None if cfg.get("zoom") else 1,
                                     zoom=cfg.get("zoom"),
                                     max_tiles=cfg.get("max_tiles", 8),
                                     changed=cfg.get("changed", 0.015), from_frame=lo)
                if not ok:
                    errors[name] = f"sheet failed: {msg}"
                    return 3
            if cfg.get("dlg_crop") or cfg.get("dlg_only"):
                ok2, msg2 = make_sheet([str(run_dir)], out_dir / f"{name}_dlg.png",
                                       cols=2, max_tiles=4, changed=0.015, crop=DLG_CROP, zoom=2, from_frame=lo)
                if not ok2:
                    errors[name] = f"dlg sheet failed: {msg2}"
                    return 3
            if cfg.get("zoom_crop"):
                ok3, msg3 = make_sheet([str(run_dir)], out_dir / f"{name}_zoom.png",
                                       cols=2, max_tiles=4, changed=0.015, crop=cfg["zoom_crop"], zoom=2, from_frame=lo)
                if not ok3:
                    errors[name] = f"zoom sheet failed: {msg3}"
                    return 3

        errors.pop(name, None)
        print(f"ok  {name} ({len(pngs)} raw frames)", flush=True)
        return 0

    results = pool.run_pool(
        selected,
        run_case,
        workers=a.jobs,
        key=None if a.force else key_for,
        marker=None if a.force else (lambda n: raw_dir / n / "done.key"),
        cost=lambda n: CASES[n]["frames"],
    )
    failed = {n: status for n, status in results.items() if status.startswith("FAIL")}
    print(f"tour ({'JP' if a.jp else 'EN'}): {len(selected) - len(failed)}/{len(selected)} cases ok")
    for n, status in failed.items():
        print(f"FAIL {n}: {status} ({errors.get(n, '')})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
