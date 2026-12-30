"""Redraw text that the game keeps as pictures (docs/re/graphics.md, rows G01 onwards).

    python -X utf8 tools/gfx.py dump GROUP ...     Japanese PNGs to work/gfx/jp/ and a sheet to work/gfx/GROUP_jp.png
    python -X utf8 tools/gfx.py make GROUP ...     gfx/GROUP.json -> gfx/out/GROUP/*.png, a JP|EN sheet to work/gfx/GROUP.png
    python -X utf8 tools/gfx.py check [GROUP ..]   every survey picture has a redraw or a reason; every redraw encodes in
                                                   the original's palette and changes nothing outside its boxes

A picture id is ARCHIVE/MEMBER#N: N is the TIM in a .TIM/.FUS/.SFS or the frame in a .DIV/.ANI.
gfx/GROUP.json: {"defaults": {STYLE}, "images": {ID: {"jp": text, "keep": reason} or {"jp": text, "like": ID} or
{"jp": text, STYLE.., "ops": [{OP} ..]}}}. An OP is {"clear": [x,y,w,h], "with": "transparent"|"bg"|"inpaint"|[r,g,b]}
or {"box": [x,y,w,h], "text": "..", STYLE..} or {"copy": [x,y,w,h], "to": [x,y], "from": ID, "scale": 1.5} (a piece of
the original picture, or of another original picture ID). "clear" also takes "rows" and "columns" (see paint).
STYLE: font, size (omit to fit), max, fill, stroke [width, [r,g,b]], shadow [dx,dy,[r,g,b]], xscale, align l|c|r,
valign t|m|b, spacing, tracking, aa (false for 1-bit edges), gradient [[r,g,b],[r,g,b]], skew (0.2 = italic),
rotate (degrees anticlockwise; then "inner": [w,h] is the box before turning), knockout (cut the letters out).
An animation frame of a finished picture is {"jp": text, "of": ID, "key": [r,g,b], "swirl"|"scatter"|"fade": n}.
"""
import json
import math
import random
import sys
from functools import cache
from pathlib import Path
from struct import pack, pack_into, unpack_from

from PIL import Image, ImageDraw, ImageFont

import disc

ROOT = Path(__file__).resolve().parents[1]
TREE = ROOT / "work/disc/tree"
SPEC = ROOT / "gfx"
OUT = SPEC / "out"
WORK = ROOT / "work/gfx"
FONTS = ROOT / "fonts"


# ---- pictures: each has size, pixel storage and palette inside one member ----

class Picture:
    """raw: the member's bytes once unpacked for editing; pos: pixel data offset in raw; cluts: list of palettes."""

    def __init__(self, uid, w, h, bpp, pixels, cluts, put):
        self.uid, self.w, self.h, self.bpp, self.pixels, self.cluts, self.put = uid, w, h, bpp, pixels, cluts, put

    def indices(self):
        if self.bpp == 4:
            stride = len(self.pixels) // self.h
            return [[(self.pixels[y * stride + x // 2] >> (4 * (x & 1))) & 15 for x in range(self.w)] for y in range(self.h)]
        if self.bpp == 8:
            stride = len(self.pixels) // self.h
            return [list(self.pixels[y * stride:y * stride + self.w]) for y in range(self.h)]
        return [list(unpack_from(f"<{self.w}H", self.pixels, 2 * y * self.w)) for y in range(self.h)]

    def image(self, clut=0):
        img = Image.new("RGBA", (self.w, self.h))
        table = [rgba(c) for c in self.cluts[clut]] if self.bpp < 16 else None
        img.putdata([table[v] if table else rgba(v) for row in self.indices() for v in row])
        return img

    def encode(self, img, clut=0):
        """New pixel bytes: unchanged pixels keep their index, new ones take the nearest colour of the palette."""
        assert img.size == (self.w, self.h), f"{self.uid}: {img.size} is not {(self.w, self.h)}"
        old, now = self.image(clut), img.convert("RGBA")
        a, b = old.load(), now.load()
        index = self.indices()
        near = {}
        for y in range(self.h):
            for x in range(self.w):
                if a[x, y] != b[x, y] and not (a[x, y][3] == 0 and b[x, y][3] == 0):
                    c = b[x, y]
                    if c not in near:
                        near[c] = nearest(c, self.cluts[clut]) if self.bpp < 16 else word(c)
                    index[y][x] = near[c]
        out = bytearray(self.pixels)
        stride = len(out) // self.h
        for y, row in enumerate(index):
            if self.bpp == 4:
                for x in range(0, self.w, 2):
                    hi = row[x + 1] if x + 1 < self.w else out[y * stride + x // 2] >> 4
                    out[y * stride + x // 2] = row[x] | hi << 4
            elif self.bpp == 8:
                out[y * stride:y * stride + self.w] = bytes(row)
            else:
                pack_into(f"<{self.w}H", out, 2 * y * self.w, *row)
        return bytes(out)


def rgba(c):
    """PS1 colour. 0x0000 is see-through; the high bit only marks pixels for blending."""
    r, g, b = c & 31, c >> 5 & 31, c >> 10 & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, 0 if c == 0 else 255)


def word(c):
    if c[3] < 128:
        return 0
    v = c[0] >> 3 | c[1] >> 3 << 5 | c[2] >> 3 << 10
    return v or 0x8000  # opaque black


def nearest(c, clut):
    if c[3] < 128 and 0 in clut:
        return clut.index(0)
    options = [(sum((a - b) ** 2 for a, b in zip(rgba(v), c[:3])), i) for i, v in enumerate(clut) if v]
    return min(options)[1]


def tims(uid, raw):
    """Every TIM in the member, back to back."""
    pos, n = 0, 0
    while pos + 8 <= len(raw) and unpack_from("<I", raw, pos)[0] == 0x10:
        flags, = unpack_from("<I", raw, pos + 4)
        p, cluts = pos + 8, []
        if flags & 8:
            size, _, _, cw, ch = unpack_from("<IHHHH", raw, p)
            cluts = [list(unpack_from(f"<{cw}H", raw, p + 12 + 2 * cw * i)) for i in range(ch)]
            p += size
        size, _, _, w, h = unpack_from("<IHHHH", raw, p)
        bpp = {0: 4, 1: 8, 2: 16}[flags & 7]
        width = w * 16 // bpp
        if bpp == 8 and cluts and len(cluts[0]) < 256:
            cluts = [c + [0] * (256 - len(c)) for c in cluts]
        start = p + 12
        yield Picture(f"{uid}#{n}", width, h, bpp, raw[start:start + 2 * w * h], cluts, (start, None))
        pos, n = p + size, n + 1


def sprites(uid, raw):
    """Frames of a .DIV/.ANI. put holds (descriptor offset, palette bytes kept in front of the pixels)."""
    _, _, count, _, shared, mode, clut_at, flags = unpack_from("<HHBBBBII", raw)
    comp, bpp = flags >> 24, {0: 4, 1: 8, 2: 16}[mode]
    colours = 0 if bpp == 16 else 1 << bpp
    if comp == 1:
        return
    for n in range(count):
        at = 16 + 16 * n
        w, h, _, _, off, _ = unpack_from("<HHhhII", raw, at)
        need = w * bpp // 8 * h
        head = 0 if shared or not colours else 2 * colours
        blob = disc.decompress(raw, off) if comp == 2 else raw[off:off + head + need]
        clut = unpack_from(f"<{colours}H", raw, clut_at) if shared else unpack_from(f"<{colours}H", blob)
        yield Picture(f"{uid}#{n}", w, h, bpp, blob[head:head + need], [list(clut)], (at, blob[:head]))


@cache
def members(archive):
    """First copy of each name; ICON003.DIV alone has two different ones and holds no text."""
    raw, out = (TREE / archive).read_bytes(), {}
    for name, pos, size in disc.members(raw):
        out.setdefault(name.upper(), raw[pos:pos + size])
    return out


@cache
def load(member):
    """All pictures of ARCHIVE/MEMBER."""
    archive, name = member.split("/")
    raw = members(archive)[name]
    return list((sprites if name.endswith((".DIV", ".ANI")) else tims)(member, raw))


def picture(uid):
    member, n = uid.split("#")
    return load(member)[int(n)]


def replace(member, images):
    """The member's bytes with {n: PNG image} drawn in. Unpacked sprites are stored plain (the loader takes both)."""
    archive, name = member.split("/")
    raw = members(archive)[name]
    pics = load(member)
    if not name.endswith((".DIV", ".ANI")):
        out = bytearray(raw)
        for n, img in images.items():
            start = pics[n].put[0]
            data = pics[n].encode(img)
            out[start:start + len(data)] = data
        return bytes(out)
    shared, clut_at, flags = raw[6], unpack_from("<I", raw, 8)[0], unpack_from("<I", raw, 12)[0]
    out = bytearray(raw[:16 + 16 * raw[4]])
    pack_into("<I", out, 12, flags & 0xFFFFFF)
    if shared:
        pack_into("<I", out, 8, len(out))
        out.extend(raw[clut_at:clut_at + 2 * len(pics[0].cluts[0])])
    for n, pic in enumerate(pics):
        at, head = pic.put
        out.extend(bytes(-len(out) % 4))
        pack_into("<I", out, at + 8, len(out))
        out.extend(head + (pic.encode(images[n]) if n in images else pic.pixels))
    return bytes(out)


# ---- drawing ----

def face(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def lettering(text, style, w, h):
    """RGBA layer of w x h with the text drawn in one style; the size is fitted when the style names none."""
    stroke, colour = style.get("stroke") or (0, [0, 0, 0])
    xs, track, gap = style.get("xscale", 1.0), style.get("tracking", 0), style.get("spacing", 0)
    lines = text.split("\n")

    def measure(size):
        f = face(style["font"], size)
        widths = [sum(f.getlength(c) + track for c in line) - track if track else f.getlength(line) for line in lines]
        top, bottom = f.getbbox("Ag")[1], f.getbbox("Ag")[3]
        pitch = bottom - top + 2 * stroke + 1 + gap
        return f, widths, top, pitch, max(widths) * xs + 2 * stroke, pitch * len(lines) - 1 - gap
    size = style.get("size")
    if not size:
        size = style.get("max", 40)
        while size > 7 and (measure(size)[4] > w or measure(size)[5] > h):
            size -= 1
    f, widths, top, pitch, tw, th = measure(size)
    if tw > w + 1 or th > h + 1:
        raise ValueError(f"{text!r} at {size}px is {tw:.0f}x{th}, the box is {w}x{h}")
    full = max(1, round(max(widths))) + 2 * stroke + 4
    layer = Image.new("RGBA", (full, th + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if not style.get("aa", True):
        d.fontmode = "1"
    align = style.get("align", "c")
    for i, line in enumerate(lines):
        x = stroke + 2 + {"l": 0, "c": (max(widths) - widths[i]) / 2, "r": max(widths) - widths[i]}[align]
        y = i * pitch - top + stroke + 1
        for part in (list(line) if track else [line]):
            d.text((round(x), y), part, font=f, fill=tuple(style.get("fill", [255, 255, 255])) + (255,),
                   stroke_width=stroke, stroke_fill=tuple(colour) + (255,))
            x += f.getlength(part) + track
    if style.get("gradient"):
        a, b = style["gradient"]
        fill = tuple(style.get("fill", [255, 255, 255]))
        px = layer.load()
        for y in range(layer.height):
            t = min(1, max(0, (y % pitch) / max(1, pitch - 1)))
            c = tuple(round(p + (q - p) * t) for p, q in zip(a, b))
            for x in range(layer.width):
                if px[x, y][:3] == fill and px[x, y][3]:
                    px[x, y] = c + (px[x, y][3],)
    if xs != 1.0:
        layer = layer.resize((max(1, round(layer.width * xs)), layer.height), Image.LANCZOS)
    page = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    x = {"l": -2, "c": round((w - layer.width) / 2), "r": w - layer.width + 2}[align]
    y = {"t": -1, "m": round((h - th) / 2) - 1, "b": h - th - 1}[style.get("valign", "m")]
    if style.get("shadow"):
        dx, dy, c = style["shadow"]
        under = Image.new("RGBA", layer.size, tuple(c) + (0,))
        under.putalpha(layer.getchannel("A"))
        page.alpha_composite(under, (max(0, x + dx + 4), max(0, y + dy + 4)))
    page.alpha_composite(layer, (max(0, x + 4), max(0, y + 4)))
    return page.crop((4, 4, 4 + w, 4 + h))


def paint(pic, style, clut=0):
    """Apply a picture's ops to its Japanese original."""
    original = pic.image(clut)
    img = original.copy()
    for op in style["ops"]:
        if "clear" in op:
            x, y, w, h = op["clear"]
            how = op.get("with", "transparent")
            if how == "transparent":
                img.paste((0, 0, 0, 0), (x, y, x + w, y + h))
            elif how == "bg":  # the colour of the box's rim
                rim = [original.getpixel((min(pic.w - 1, i), j)) for i in (x, x + w - 1) for j in range(y, min(pic.h, y + h))]
                img.paste(max(set(rim), key=rim.count), (x, y, x + w, y + h))
            elif how == "rows":  # each row in the colour at its left end: bars and gradients
                for j in range(y, y + h):
                    img.paste(original.getpixel((x, j)), (x, j, x + w, j + 1))
            elif how == "columns":
                for i in range(x, x + w):
                    img.paste(original.getpixel((i, y)), (i, y, i + 1, y + h))
            elif how == "inpaint":
                img = inpaint(img, (x, y, w, h), op.get("ink"), op.get("grow", 1))
            else:
                img.paste(tuple(how) + (255,), (x, y, x + w, y + h))
        elif "copy" in op:
            x, y, w, h = op["copy"]
            piece = (picture(op["from"]).image() if "from" in op else original).crop((x, y, x + w, y + h))
            if op.get("scale"):
                piece = piece.resize((round(w * op["scale"]), round(h * op["scale"])), Image.LANCZOS)
            img.paste(piece, tuple(op["to"]))
        else:
            x, y, w, h = op["box"]
            full = {**style, **op}
            layer = slanted(op["text"], full, w, h)
            if full.get("knockout"):  # letters cut out of the picture
                img.paste((0, 0, 0, 0), (x, y), layer.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
            else:
                img.alpha_composite(layer, (x, y))
    return img


def slanted(text, style, w, h):
    """lettering() leaned by skew (0.2 = italic) and turned by rotate (degrees, anticlockwise) inside the same box."""
    skew, turn = style.get("skew", 0), style.get("rotate", 0)
    if not skew and not turn:
        return lettering(text, style, w, h)
    iw, ih = style.get("inner") or (round(w - abs(skew) * h), h)
    layer = lettering(text, style, iw, ih)
    page = Image.new("RGBA", (max(w, iw) * 2, max(h, ih) * 2), (0, 0, 0, 0))
    page.alpha_composite(layer, ((page.width - iw) // 2, (page.height - ih) // 2))
    cy = page.height / 2
    if skew:
        page = page.transform(page.size, Image.AFFINE, (1, skew, -skew * cy, 0, 1, 0), Image.BICUBIC)
    if turn:
        page = page.rotate(turn, Image.BICUBIC)
    x, y = (page.width - w) // 2, (page.height - h) // 2
    box = page.getbbox()
    if box and (box[0] < x - 1 or box[1] < y - 1 or box[2] > x + w + 1 or box[3] > y + h + 1):
        raise ValueError(f"{text!r} leaves its {w}x{h} box once turned: {box[2] - box[0]}x{box[3] - box[1]}")
    return page.crop((x, y, x + w, y + h))


def effect(img, row):
    """An animation frame made from the finished picture row["of"]: swirl (degrees at the centre), scatter (pixels) or
    fade (0..1, how much is still hidden). key: colour that becomes see-through first."""
    img = img.convert("RGBA")
    w, h = img.size
    rnd = random.Random(7)
    src = img.load()
    if "key" in row:
        for y in range(h):
            for x in range(w):
                if max(abs(a - b) for a, b in zip(src[x, y], row["key"])) < 24:
                    src[x, y] = (0, 0, 0, 0)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dst = out.load()
    noise = Image.new("L", (w // 8 + 2, h // 8 + 2))
    noise.putdata([rnd.randrange(256) for _ in range(noise.width * noise.height)])
    noise = noise.resize((w, h), Image.BICUBIC).load()
    for y in range(h):
        for x in range(w):
            if "swirl" in row:
                dx, dy = x - w / 2, y - h / 2
                r = math.hypot(dx / (w / 2), dy / (h / 2))
                a = math.radians(row["swirl"]) * max(0, 1 - r) ** 1.5
                # turn in a square space so the swirl fills the wide screen
                u, v = dx / w * h, dy
                sx = (u * math.cos(a) - v * math.sin(a)) / h * w + w / 2
                sy = u * math.sin(a) + v * math.cos(a) + h / 2
                if 0 <= sx < w and 0 <= sy < h:
                    dst[x, y] = src[int(sx), int(sy)]
            elif src[x, y][3]:
                if "scatter" in row:
                    d = row["scatter"]
                    nx, ny = round(x + rnd.gauss(0, d)), round(y + rnd.gauss(0, d))
                    if 0 <= nx < w and 0 <= ny < h:
                        dst[nx, ny] = src[x, y]
                elif noise[x, y] >= 255 * row["fade"]:
                    k = min(1, 0.35 + (noise[x, y] / 255 - row["fade"]) * 1.5) if row["fade"] else 1
                    dst[x, y] = tuple(round(c * k) for c in src[x, y][:3]) + (255,)
    return out


def inpaint(img, box, ink, grow):
    """Fill pixels near the ink colours ([r,g,b,tolerance] each; all pixels when None) from their surroundings."""
    x0, y0, w, h = box
    px = img.load()
    todo = set()
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if ink is None or any(max(abs(px[x, y][k] - c[k]) for k in range(3)) <= c[3] for c in ink):
                todo |= {(x + i, y + j) for i in range(-grow, grow + 1) for j in range(-grow, grow + 1)}
    todo = {(x, y) for x, y in todo if x0 <= x < x0 + w and y0 <= y < y0 + h}
    while todo:
        ring = {}
        for x, y in todo:
            around = [px[i, j] for i in (x - 1, x, x + 1) for j in (y - 1, y, y + 1)
                      if (i, j) not in todo and 0 <= i < img.width and 0 <= j < img.height]
            if around:
                ring[x, y] = tuple(round(sum(c[k] for c in around) / len(around)) for k in range(4))
        if not ring:
            break
        for at, c in ring.items():
            px[at] = c[:3] + (255 if c[3] >= 128 else 0,)
        todo -= set(ring)
    return img


# ---- commands ----

def spec(group):
    return json.loads((SPEC / f"{group}.json").read_text(encoding="utf-8"))


def listing(group):
    """Picture ids of a group: gfx/survey.json maps each group to members (ARCHIVE/MEMBER or ARCHIVE/MEMBER#N)."""
    out = []
    for item in json.loads((SPEC / "survey.json").read_text(encoding="utf-8"))[group]:
        out += [item] if "#" in item else [p.uid for p in load(item)]
    return out


def filename(uid):
    return uid.replace("/", "__").replace("#", "_") + ".png"


def sheet(rows, out, width=1280):
    """Rows of (label, [images]) packed left to right on a checked background, each picture at 2x when small."""
    font = ImageFont.load_default()
    cells = []
    for label, imgs in rows:
        zoom = 2 if max(i.width for i in imgs) <= 256 else 1
        big = [i.resize((i.width * zoom, i.height * zoom), Image.NEAREST) for i in imgs]
        cell = Image.new("RGB", (max(sum(i.width + 6 for i in big), 6 * len(label) + 4), max(i.height for i in big) + 14), (70, 70, 90))
        ImageDraw.Draw(cell).text((1, 1), label, font=font, fill=(255, 255, 0))
        x = 0
        for i in big:
            cell.paste(Image.new("RGB", i.size, (0, 90, 110)), (x, 13))
            cell.paste(i, (x, 13), i)
            x += i.width + 6
        cells.append(cell)
    x = y = tall = 0
    places = []
    for c in cells:
        if x and x + c.width > width:
            x, y, tall = 0, y + tall + 4, 0
        places.append((x, y))
        x, tall = x + c.width + 6, max(tall, c.height)
    page = Image.new("RGB", (max(p[0] + c.width for p, c in zip(places, cells)), y + tall), (20, 20, 20))
    for p, c in zip(places, cells):
        page.paste(c, p)
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    print(f"{out.relative_to(ROOT)} {page.width}x{page.height}, {len(cells)} pictures")


def dump(group):
    rows = []
    for uid in listing(group):
        pic = picture(uid)
        img = pic.image()
        dest = WORK / "jp" / filename(uid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest)
        rows.append((f"{uid.split('/')[1]} {pic.w}x{pic.h}x{pic.bpp}", [img]))
    sheet(rows, WORK / f"{group}_jp.png")


def make(group):
    doc = spec(group)
    done, rows = {}, []
    (OUT / group).mkdir(parents=True, exist_ok=True)
    for uid, row in doc["images"].items():
        if "keep" in row or "like" in row:
            continue
        pic = picture(uid)
        try:  # list a frame's "of" picture above it
            img = effect(done[row["of"]], row) if "of" in row else paint(pic, {**doc["defaults"], **row})
        except ValueError as err:
            sys.exit(f"{uid}: {err}")
        fixed = Picture(uid, pic.w, pic.h, pic.bpp, pic.encode(img), pic.cluts, None).image()  # as the palette shows it
        done[uid] = fixed
    for uid, row in doc["images"].items():
        if "like" in row:
            done[uid] = done[row["like"]]
    for uid, img in done.items():
        img.save(OUT / group / filename(uid))
        rows.append((uid.split("/")[1], [picture(uid).image(), img]))
    sheet(rows, WORK / f"{group}.png")


def redraws():
    """{ARCHIVE/MEMBER: {n: image}} for the build."""
    out = {}
    for group in json.loads((SPEC / "survey.json").read_text(encoding="utf-8")):
        for uid, row in spec(group)["images"].items():
            if "keep" not in row:
                member, n = uid.split("#")
                out.setdefault(member, {})[int(n)] = Image.open(OUT / group / filename(uid)).convert("RGBA")
    return out


def problems(group):
    bad = []
    if not (SPEC / f"{group}.json").exists():
        return [f"{group}: no gfx/{group}.json"]
    doc = spec(group)
    for uid in sorted(set(listing(group)) ^ set(doc["images"])):
        bad.append(f"{uid}: in only one of survey.json and {group}.json")
    for uid, row in doc["images"].items():
        if "keep" in row:
            if not row["keep"].strip():
                bad.append(f"{uid}: kept without a reason")
            continue
        path = OUT / group / filename(uid)
        if not path.exists():
            bad.append(f"{uid}: no redraw in gfx/out/{group}")
            continue
        pic, new = picture(uid), Image.open(path).convert("RGBA")
        if new.size != (pic.w, pic.h):
            bad.append(f"{uid}: {new.size} is not {(pic.w, pic.h)}")
            continue
        again = Picture(uid, pic.w, pic.h, pic.bpp, pic.encode(new), pic.cluts, None).image()
        if again.tobytes() != new.tobytes():
            bad.append(f"{uid}: has colours outside its palette (make it again)")
        if "like" in row:
            if pic.image().tobytes() != picture(row["like"]).image().tobytes():
                bad.append(f"{uid}: the Japanese picture is not the same as {row['like']}")
            continue
        if "of" in row:
            continue
        old = pic.image()
        boxes = [op.get("clear") or op.get("box") or op["to"] + [math.ceil(n * (op.get("scale") or 1)) for n in op["copy"][2:]]
                 for op in row["ops"]]
        a, b = old.load(), new.load()
        stray = sum(a[x, y] != b[x, y] and not any(i <= x < i + w and j <= y < j + h for i, j, w, h in boxes)
                    for y in range(pic.h) for x in range(pic.w))
        if stray:
            bad.append(f"{uid}: {stray} pixels changed outside its boxes")
        if old.tobytes() == new.tobytes():
            bad.append(f"{uid}: unchanged")
    return bad


def main(argv):
    if len(argv) < 1 or argv[0] not in ("dump", "make", "check"):
        sys.exit(__doc__)
    groups = argv[1:] or list(json.loads((SPEC / "survey.json").read_text(encoding="utf-8")))
    if argv[0] == "check":
        bad = [line for g in groups for line in problems(g)]
        print(f"{len(groups)} graphics groups, {len(bad)} problems")
        print("\n".join(bad[:60]))
        return 1 if bad else 0
    for g in groups:
        {"dump": dump, "make": make}[argv[0]](g)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
