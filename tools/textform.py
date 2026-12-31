"""The compact text form translators and script/*.json "en" use, and the box limits it is checked against.

The disc text carries a kinsoku or pause code after nearly every phrase. compact() hides the ones the insertion step
regenerates from English punctuation: {keep} {pair} {indent} {unindent} {nowrap} and the {speed}{delay}{speed:7F}
pause after punctuation. Longer pauses become {beat:SSN} (speed SS, N delays). wrap() is the one line breaker:
batches.py checks with it and the build inserts with it.

{narrow} at the start of a one-row line sets it in the narrow lettering: narrow_cells() packs its letters into 15 px
glyph cells, which the build draws and puts on unused Japanese codes of that archive's font (docs/re/insertion.md).
"""
import re
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
NARROW = "{narrow}"
NARROW_FONT = ("fonts/LiberationSansNarrow-Bold.ttf", 12)
TOKEN = re.compile(r"\{[^{}\n]*\}")
PAUSE = re.compile(r"\{speed:0[1-9]\}\{delay\}\{speed:7F\}")
BEAT = re.compile(r"\{speed:(0[0-9])\}((?:\{delay\}){2,})\{speed:7F\}")
NOISE = re.compile(r"\{(?:keep:..|pair|indent|unindent|nowrap|delay)\}")
PADDED = {"opponent", "challenge", "result", "save_title", "inventory"}  # trailing pad cells are the build's job

# Rows per page. Flow boxes page automatically when the English runs over; the others must fit.
FLOW = {"dialogue": 8, "speech": 4, "caption": 3, "event": 4, "rules": 12, "promo": 8}
# Never fewer rows than the shipped Japanese fills (preview 8, card 4, staff 15).
ROWS = {"system": 2, "convert_choice": 2, "convert": 4, "convert_help": 10, "disc": 2, "slot": 2, "card": 4,
        "yesno": 2, "save_detail": 4, "continue": 2, "answer": 6, "challenge": 3, "result": 3, "info": 10,
        "info_small": 12, "preview": 8, "retire": 3, "name_help": 2, "name_confirm": 2, "staff": 15,
        "staff_wide": 15, "copyright": 3, "story_help": 6}
# docs/boxes.tsv measured these groups in the generic viewer window, narrower than what the game gives them: items
# draw up to 225 px of Japanese, a scene title runs to the "No." column at x=232, names are drawn inside other text
# (or the name-entry window), and the build widens the narrow staff frame to staff_wide (docs/re/insertion.md).
WIDE = {"item": 232, "inventory": 232, "name": 100, "title": 226, "staff": 220, "preview": 264, "question": 296}
FREE_BYTES = {"name", "title", "item", "disc_title"}  # reached through pointers: the build relocates them
RECORD = {"inventory": 31}  # ADVMAIN: 11 records of 64 bytes, still two bytes per character there
CHOICE_PX = 256  # the build widens every choice frame up to the engine's 288 px window (docs/re/insertion.md)


@cache
def groups():
    return dict(line.split("\t") for line in (ROOT / "tbl/groups.tsv").read_text(encoding="utf-8").splitlines()[1:])


@cache
def boxes():
    rows = [line.split("\t") for line in (ROOT / "docs/boxes.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    return {r[0]: int(r[2]) for r in rows}


@cache
def glyphs():
    """Pixel width per character of the English font (tools/latin.py; tbl/widths.tsv is its committed copy)."""
    rows = (ROOT / "tbl/widths.tsv").read_text(encoding="utf-8").splitlines()
    return {r[0]: int(r[2:]) for r in rows if r}


@cache
def token_sizes():
    sizes = {}
    for line in (ROOT / "tbl/jp.tbl").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            code, name = line.split("=", 1)
            args = re.search(r":(\d+)\}", name)
            sizes[name.strip("{}").split(":")[0]] = len(code) // 2 + (int(args[1]) if args else 0)
    return sizes


def compact(jp, box):
    jp = BEAT.sub(lambda m: f"{{beat:{m[1]}{m[2].count('{delay}')}}}", PAUSE.sub("", jp))
    jp = NOISE.sub("", jp).replace("{bang}", "！！").replace("{interrobang}", "！？")
    if box.startswith("choice"):
        jp = re.sub(r"\{(?:leading|spacing):..\}", "", jp)
    return jp.rstrip("　") if box in PADDED else jp


@cache
def narrow_ink(c):
    """Pixel width of one narrow letter without its rim; a space is 2 px."""
    font = ImageFont.truetype(str(ROOT / NARROW_FONT[0]), NARROW_FONT[1])
    img = Image.new("1", (40, 30))
    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"
    draw.text((10, 14), c, font=font, fill=1, anchor="ls")
    box = img.getbbox()
    return box[2] - box[0] if box else 2


def narrow_cells(text):
    """[(letters, glyph width)]: letters 2 px apart; the engine's own 1 px between glyphs is half of that gap."""
    out = []
    for c in text:
        w = narrow_ink(c) + 1
        if out and out[-1][1] + 1 + w <= 15:
            out[-1] = (out[-1][0] + c, out[-1][1] + 1 + w)
        else:
            out.append((c, w))
    return out


def pixels(text, names=None):
    """Width of one line. A name code counts as the default name, or the longest one it may hold."""
    if text.startswith(NARROW):
        return sum(w + 1 for _, w in narrow_cells(text[len(NARROW):]))
    total = 0
    for part in re.split(r"(\{[^{}]*\})", text):
        if part.startswith("{") and part.endswith("}"):
            total += {"given": 72, "family": 72, "string": 80, "number": 27, "decimal": 27}.get(part[1:-1].split(":")[0], 0)
        else:
            total += sum(glyphs().get(c, 15) + 1 for c in part)
    return total


def wrap(text, width):
    """Greedy word wrap of one hard line; codes stay attached to the word they touch. An overlong word stands alone."""
    lines, cur = [], ""
    for word in re.findall(r" *(?:\{[^{}]*\}|[^ ])+| +", text):
        trial = cur + word
        if cur.strip() and pixels(trial.rstrip()) > width:
            lines.append(cur.rstrip())
            cur = word.lstrip()
        else:
            cur = trial
    return lines + [cur.rstrip()]


def pages(en, width):
    """[[rendered line, ..] per page], split at {page} and {clear}; {waitline} also ends its line."""
    return [[w for hard in re.split(r"\{nl\}|\{waitline\}|(?=\{xy:....\}[^{])", page) for w in wrap(hard, width)]
            for page in re.split(r"\{page\}|\{clear\}", en)]


def size(en, codec):
    """Bytes once inserted: one per ASCII character, plus codes. A narrow line is two per glyph cell."""
    if en.startswith(NARROW):
        return 2 * len(narrow_cells(en[len(NARROW):]))
    n = 0
    for part in re.split(r"(\{[^{}]*\})", en):
        if part.startswith("{") and part.endswith("}"):
            name = part[1:-1].split(":")[0]
            n += 2 if codec == "fixed" else 9 if name == "beat" else token_sizes().get(name, 2)
        else:
            n += sum(2 if c > "~" else 1 for c in part)
    return n


def capacity(entry):
    """Bytes the field takes. The compiler pads a string's NUL up to 4 bytes, so an aligned one has that slack."""
    box, n = entry["box"], entry.get("max")
    if box in RECORD:
        return RECORD[box]
    if n and entry.get("codec") == "engine" and entry.get("offset", 1) % 4 == 0:
        return n // 4 * 4 + 3
    return n


def limit(box):
    """(pixels per line, rows or None when the box pages by itself)."""
    if box.startswith("choice_") or box == "choice":
        return CHOICE_PX, None
    return WIDE.get(box) or boxes().get(box, 0), FLOW.get(box) and None or ROWS.get(box, 1)


def problems(entry, en):
    box = entry["box"]
    width, rows = limit(box)
    if not width:
        return []
    bad = []
    if "...." in en:
        bad.append("over three dots in a row (glossary.md: always three)")
    shown = pages(en, width)
    if long := [line for page in shown for line in page if pixels(line) > width]:
        bad.append(f"a line is over {width} px: {long[0]!r} is {pixels(long[0])}")
    if box.startswith("choice"):
        rows = entry["jp"].count("{nl}") + 1
    if box not in FLOW and max(map(len, shown)) > rows:
        bad.append(f"{max(map(len, shown))} rows after wrapping, the box holds {rows}")
    if entry.get("max") and box not in FREE_BYTES:
        extra = sum(len(page) - 1 for page in shown) - len(re.findall(r"\{nl\}|\{waitline\}", en))
        n = size(en, entry.get("codec")) + max(extra, 0)
        if n > capacity(entry):
            bad.append(f"{n} bytes, the field holds {capacity(entry)}")
    return bad


def label(entry):
    """The limit column of a batch."""
    box = entry["box"]
    width, rows = limit(box)
    if box in FLOW:
        text = "flow"
    elif box.startswith("choice"):
        text = f"{width}px x{entry['jp'].count('{nl}') + 1}"
    else:
        text = f"{width}px x{rows}"
    return text + (f" {capacity(entry)}B" if entry.get("max") and box not in FREE_BYTES else "")
