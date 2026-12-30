"""English captions for the two trailers that are movies (docs/re/graphics.md, row G23).

    python -X utf8 tools/movies.py make     gfx/movies.json -> gfx/out/movies/*.png, a JP|EN sheet per movie to work/gfx/
    python -X utf8 tools/movies.py check    every frame of both movies is captioned or clean; tools/gfx.py check runs this

The movies stay as they are on the disc (re-encoding them would put 124 MB of the game's own footage in the patch):
the build draws each overlay on top of the decoded frames. gfx/movies.json: {"defaults": {STYLE}, "movies": {NAME:
{"frames": count, "rows": [ROW ..]}}, "clean": {NAME: why the movie needs no captions}}. Frames count from 0; the video
sector headers count from 1 (header n = frame n - 1). Rows follow each other without a gap. A ROW is {"frames": [first, last],
"clean": why no caption is needed} or {"frames": .., "jp": text, "like": ID or [ID ..], "ops": [{OP} ..]}: STYLE and OP
as in tools/gfx.py, on an empty 320x240 screen. "like" names the picture (ARCHIVE/MEMBER#N) or script line whose
reviewed English the caption repeats; without it the row says in "new" why its wording is its own.
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from struct import unpack_from

from PIL import Image

import gfx

SPEC = gfx.SPEC / "movies.json"
OUT = gfx.OUT / "movies"
SCREEN = (320, 240)
SECTOR = 2336  # Mode 2 Form 2 as dumped: 8 bytes of subheader, then the video sector header


class Screen:
    """An empty frame, for gfx.paint."""
    w, h = SCREEN

    def image(self, clut=0):
        return Image.new("RGBA", SCREEN)


def load():
    return json.loads(SPEC.read_text(encoding="utf-8"))


def captions(doc):
    """(movie, row, overlay path) of every captioned row."""
    return [(name, row, OUT / f"{Path(name).stem}_{row['frames'][0]:04d}.png")
            for name, movie in doc["movies"].items() for row in movie["rows"] if "clean" not in row]


def draw(doc, row):
    return gfx.paint(Screen(), {**doc["defaults"], **row})


def words(text):
    return " ".join(re.sub(r"\{[^{}]*\}", " ", text).split())


def shown(row):
    return words(" ".join(op["text"] for op in row.get("ops", []) if "text" in op))


def reviewed():
    """{picture or script id: English}, to compare "like" rows with."""
    out = {}
    for group in json.loads((gfx.SPEC / "survey.json").read_text(encoding="utf-8")):
        for uid, row in gfx.spec(group)["images"].items():
            out[uid] = shown(row)
    doc = json.loads((gfx.ROOT / "script/OVERLAY.GRP/DKGD_0.BIN.json").read_text(encoding="utf-8"))
    for entry in doc if isinstance(doc, list) else next(v for v in doc.values() if isinstance(v, list)):
        out[entry["id"]] = re.sub(r"\s+([.,!?]|\"$)", r"\1", words(entry["en"]))
    return out


def frames_on_disc(name):
    """Frame number of the movie's last video sector."""
    raw = (gfx.TREE / name).read_bytes()
    for at in range(len(raw) - SECTOR, 0, -SECTOR):
        magic, _, _, _, frame = unpack_from("<HHHHI", raw, at + 8)
        if magic == 0x160:
            return frame


def problems():
    doc, bad = load(), []
    have, disc_has = set(doc["movies"]), {p.name for p in gfx.TREE.glob("*.STR")}
    bad += [f"{name}: in only one of movies.json and the survey rows of graphics.md" for name in sorted(have ^ gfx.movie_rows())]
    bad += [f"{name}: movies.json must list each movie on the disc once, under movies or clean"
            for name in sorted(disc_has ^ have ^ set(doc["clean"]))]
    for name, movie in doc["movies"].items():
        if (count := frames_on_disc(name)) != movie["frames"]:
            bad.append(f"{name}: {movie['frames']} frames in movies.json, {count} on the disc")
        due = 0
        for row in movie["rows"]:
            first, last = row["frames"]
            if first != due or last < first:
                bad.append(f"{name} {row['frames']}: should start at frame {due}")
            due = last + 1
            if "clean" in row and not row["clean"].strip():
                bad.append(f"{name} {row['frames']}: clean without a reason")
        if due != movie["frames"]:
            bad.append(f"{name}: rows end at frame {due - 1}, the movie at {movie['frames'] - 1}")
    known, paths = reviewed(), set()
    for name, row, path in captions(doc):
        where, text = f"{name} {row['frames']}", shown(row)
        paths.add(path)
        if "...." in text:
            bad.append(f"{where}: over three dots in a row")
        if "like" in row:
            ids = row["like"] if isinstance(row["like"], list) else [row["like"]]
            if missing := [i for i in ids if i not in known]:
                bad.append(f"{where}: no such text {missing}")
            elif text.replace(" ", "") not in "".join(known[i] for i in ids).replace(" ", ""):  # some stack letters
                bad.append(f"{where}: {text!r} is not the wording of {ids}")
        elif not row.get("new"):
            bad.append(f"{where}: neither \"like\" nor \"new\"")
        if not path.exists():
            bad.append(f"{where}: no overlay in gfx/out/movies")
        elif Image.open(path).convert("RGBA").tobytes() != draw(doc, row).tobytes():
            bad.append(f"{where}: the overlay is not what movies.json draws (make it again)")
    bad += [f"{p.name}: no row in movies.json" for p in sorted(OUT.glob("*.png")) if p not in paths]
    print(f"{len(doc['movies'])} movies, {len(paths)} captions, {len(bad)} problems")
    return bad


def movie_copy(name):
    """work/movie/NAME.mkv, a lossless copy ffmpeg can seek in. ffmpeg reads whole 2352-byte sectors, so each gets its
    sync pattern and address back first."""
    movie = gfx.ROOT / f"work/movie/{Path(name).stem}.mkv"
    if not movie.exists():
        movie.parent.mkdir(parents=True, exist_ok=True)
        raw, sectors = (gfx.TREE / name).read_bytes(), movie.with_suffix(".str")
        with sectors.open("wb") as out:
            for n in range(len(raw) // SECTOR):
                address = bytes(int(str(v), 16) for v in ((n + 150) // 4500, (n + 150) // 75 % 60, (n + 150) % 75))
                out.write(b"\0" + b"\xff" * 10 + b"\0" + address + b"\2" + raw[n * SECTOR:(n + 1) * SECTOR])
        part = movie.with_suffix(".part.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(sectors), "-map", "0:v:0", "-fps_mode", "passthrough",
                        "-c:v", "ffv1", str(part)], check=True)
        part.replace(movie)
    return movie


def frame(name, n):
    """One decoded frame."""
    movie = gfx.ROOT / f"work/movie/{Path(name).stem}.mkv"
    got = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{n / 15:.3f}", "-i", str(movie), "-frames:v", "1", "-pix_fmt",
                          "rgba", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, check=True).stdout
    return Image.frombytes("RGBA", SCREEN, got)


def make():
    doc = load()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    rows, bad, todo = {}, [], captions(doc)
    for name in doc["movies"]:
        movie_copy(name)
    with ThreadPoolExecutor(6) as pool:
        frames = list(pool.map(lambda c: frame(c[0], sum(c[1]["frames"]) // 2), todo))
    for (name, row, path), jp in zip(todo, frames):
        try:
            img = draw(doc, row)
        except ValueError as err:
            bad.append(f"{name} {row['frames']}: {err}")
            continue
        img.save(path)
        rows.setdefault(name, []).append((f"{row['frames']}", [jp, Image.alpha_composite(jp, img)]))
    for name, cells in rows.items():
        gfx.sheet(cells, gfx.WORK / f"movie_{Path(name).stem}.png", 1400)
    if bad:
        sys.exit("\n".join(bad))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["make"]:
        make()
    elif sys.argv[1:] == ["check"]:
        lines = problems()
        print("\n".join(lines))
        sys.exit(bool(lines))
    else:
        sys.exit(__doc__)
