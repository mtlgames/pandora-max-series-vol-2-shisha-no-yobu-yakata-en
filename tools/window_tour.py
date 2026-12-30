"""Run cold boot window traces. Optional positional scene names override the default tour."""

import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DEFAULT = [
    "prologue",
    "ch1_station",
    "name_entry",
    "data_convert",
    "load_menu",
    "ingame_save",
    "dbg_menu",
    "credits",
    "omake_info_corners",
    "omake_info_qa",
    "mg_concentration",
    "mg_lastone",
    "mg_lastone_dkg",
    "mg_15puzzle",
    "mg_kingsmarriage",
    "trailer_catch",
    "trailer_yami",
    "hyakumonogatari",
    "hyaku_story1",
    "gochachiru",
]


def run(scene, opts):
    frames = {
        line.split()[0]: int(line.split()[2])
        for line in Path("tools/debug/scenes.tsv").read_text(encoding="utf8").splitlines()
        if line and not line.startswith("#")
    }
    out = Path(opts.out, scene)
    out.mkdir(exist_ok=True, parents=True)
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        "tools/skill.py",
        "emu.py",
        opts.rom,
        "--out",
        str(out),
        "--debugger",
        "--script",
        "tools/debug/warp.lua",
        "--script",
        "tools/debug/windows.lua",
        "--var",
        f"SCENE='{scene}'",
        "--var",
        "FAST=1",
        "--frames",
        str(opts.frames or frames[scene]),
    ]
    if opts.every:
        cmd += ["--shot-every", str(opts.every)]
    if opts.route:
        cmd += ["--route-str", opts.route]
    with (out.parent / (scene + ".log")).open("wb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
    print(scene, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="*")
    parser.add_argument("--rom", default="build/shisha_en.cue")
    parser.add_argument("--out", default="work/qa/windows")
    parser.add_argument("--frames", type=int)
    parser.add_argument("--every", type=int)
    parser.add_argument("--route")
    opts = parser.parse_args()
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(lambda scene: run(scene, opts), opts.scenes or DEFAULT))


if __name__ == "__main__":
    main()
