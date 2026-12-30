"""Exercise pixel budgets with real window allocation, glyph blits and page waits."""

import shutil
import subprocess
import sys
from pathlib import Path

import disc
import latin
import marker

OUT = Path("work/qa/width")
RUN = OUT / "viewer"
# Actual canvas for fields that occupy only part of a line, or need cursor space.
CANVAS = {
    "dialogue": (289, 184),
    "caption": (260, 53),
    "promo": (289, 184),
    "choice": (260, 53),
    "speech": (289, 70),
    "debug_menu": (304, 208),
    "debug_choice": (304, 208),
    "keyboard": (288, 108),
    "name": (144, 20),
    "item": (288, 32),
    "inventory": (288, 32),
    "title": (288, 32),
    "continue": (288, 64),
    "card_label": (64, 16),
    "slot_label": (80, 16),
    "convert_label": (112, 16),
    "tabs": (128, 16),
    "convert": (288, 64),
    "question": (288, 18),
    "question_no": (64, 18),
    "qa_menu": (240, 18),
    "qa_label": (80, 18),
    "info_header": (256, 18),
    "unlock": (256, 18),
    "hotspot": (304, 20),
    "rank": (32, 18),
    "retire": (128, 64),
    "king": (256, 20),
    "opponent": (160, 20),
    "challenge": (160, 64),
    "result": (160, 64),
    "unit": (20, 20),
    "last_one": (64, 20),
    "spark": (20, 20),
    "disc_title": (288, 32),
    "cards": (255, 18),
    "story_help": (156, 116),
    "story_no": (136, 23),
    "staff": (160, 256),
    "staff_wide": (220, 256),
    "copyright": (240, 64),
    "event": (280, 80),
    "rules": (280, 240),
    "answer": (288, 128),
    "preview": (250, 78),
    "info": (288, 208),
    "info_small": (256, 240),
    "convert_help": (288, 160),
}


def exact(s, w, alpha):
    """Fill to precisely w, with a visible final glyph."""
    if w <= 32:
        s = ""
    while latin.extent(s, alpha) > w - 16:
        s = s[:-1]
    suffix = {0: ""}
    for i in range(w + 2):
        if i in suffix:
            for c in "WmaxI!.":
                suffix.setdefault(i + alpha[c][0] + 1, suffix[i] + c)
    text = s + suffix[w + 1 - sum(alpha[c][0] + 1 for c in s)]
    assert latin.extent(text, alpha) == w
    return text


def cases(alpha):
    torture = latin.PRINTABLE[:24] + "  " + latin.PRINTABLE[24:]
    lines = [torture[i : i + 23] for i in range(0, len(torture), 23)]
    yield (
        "ascii",
        289,
        184,
        b"\x01\x07".join(s.encode() for s in lines),
        max(latin.extent(s, alpha) for s in lines),
        len(torture),
    )
    samples = {}
    for line in (marker.STAGE / "text.tsv").read_text(encoding="utf8").splitlines()[1:]:
        _, g, _, en = line.split("\t")
        samples.setdefault(g, en.split("\\n")[0])
    for g, w in marker.limits().items():
        if g in ("keyboard", "system"):
            continue  # actual keyboard and SDK font are independently toured
        width, height = CANVAS.get(g, (w, 32))
        text = exact(samples[g], w, alpha)
        data = text.encode()
        if g.startswith("choice_") or g == "choice":
            if g.startswith("choice_"):
                width, height = int(g.split("_")[1]), 41
            data = b"\x03\x19\x20\x00" + data
            yield g, width, height, data, width, len(text)
        elif g in ("dialogue", "speech", "caption"):
            lines = {"dialogue": 8, "speech": 4, "caption": 3}[g]
            leading = 8 if lines == 8 else 2
            data = bytes([2, 16, leading]) + b"\x01\x07".join([data] * lines)
            yield g, width, height, data + b"\x01\x06" + data, w, len(text) * lines
        else:
            yield g, width, height, data, w, len(text)
    yield "names", 289, 184, bytes.fromhex("02 1b 00 02 1d 00 01 07 02 1b 01 02 1d 01"), None, None


def main():
    RUN.mkdir(parents=True, exist_ok=True)
    alpha = latin.alphabet(
        latin.read_font(disc.archive((marker.TREE / "FONT.GRP").read_bytes())["YKTFONT0.BIN"])
    )
    data = list(cases(alpha))
    path = OUT / "stress.tsv"
    path.write_text("".join(f"{g}\t{b.hex()}\t{x}x{y}\n" for g, x, y, b, _, _ in data), encoding="utf8")
    subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "tools/skill.py",
            "emu.py",
            "build/shisha_en.cue",
            "--out",
            str(RUN),
            "--debugger",
            "--script",
            "tools/debug/msgview.lua",
            "--var",
            f"STRINGS_TSV='{path.resolve().as_posix()}'",
            "--var",
            "WIDTH_TEST=1",
            "--frames",
            "6000",
        ],
        check=True,
    )
    log = (RUN / "log.txt").read_text(encoding="utf8")
    assert f"MSGVIEW_DONE count={len(data)} " in log and "MISSING" not in log, log[-500:]
    results = [line.split() for line in log.splitlines() if line.startswith("MEASURE ")]
    for i, (g, x, y, _, target, count) in enumerate(data, 1):
        for page in range(1, 3 if g in ("dialogue", "speech", "caption") else 2):
            _, key, dims, right, bottom, drawn = results.pop(0)
            assert g == key and dims == f"{x}x{y}" and int(bottom) <= y, (g, key, dims, bottom)
            assert target is None or (int(right) == target and int(drawn) == count), (
                g,
                right,
                target,
                drawn,
                count,
            )
            assert int(drawn) > 0
            shutil.copyfile(
                RUN / f"m_{i:04}_{g}_p{page:02}.png", OUT / (g + ("_2" if page > 1 else "") + ".png")
            )
    assert not results
    print(f"Measured {len(data)} windows, including ASCII, names and two full pages")


if __name__ == "__main__":
    main()
