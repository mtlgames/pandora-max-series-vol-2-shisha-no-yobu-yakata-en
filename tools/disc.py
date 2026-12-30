"""Read the original Pandora Box archives and the compressed PS-X executable."""
from struct import unpack_from


def members(data, *, pck=False):
    """Yield (name, offset, size) in directory order. See docs/re/disc.md."""
    if pck and not data.startswith(b"DATALINKER_V1.00"):
        raise ValueError("missing PCK magic")
    start = 20 if pck else 8
    count, = unpack_from("<I", data, start - 4)
    for i in range(count):
        name, size, offset = unpack_from("<III" if pck else "<H2xII", data, start + 12 * i)
        if offset + size > len(data):
            raise ValueError(f"member {i} extends past EOF")
        yield data[name:data.index(0, name)].decode("cp932"), offset, size


def archive(data, *, pck=False):
    """Collect by name only if copies agree. Use members() for physical locations."""
    files = {}
    for name, pos, size in members(data, pck=pck):
        payload = data[pos:pos + size]
        if files.setdefault(name, payload) != payload:
            raise ValueError(f"distinct copies of {name}")
    return files


def decompress(data, pos=0):
    """Three independent word buffers with one shared input cursor."""
    size, = unpack_from("<I", data, pos)
    pos += 4

    def units(width):
        nonlocal pos
        while True:
            word, = unpack_from("<I", data, pos)
            pos += 4
            shifts = range(31, -1, -1) if width == 1 else range(0, 32, width)
            for shift in shifts:
                yield (word >> shift) & ((1 << width) - 1)

    bits, literals, halves = units(1), units(8), units(16)

    def read(n):
        value = 0
        for _ in range(n):
            value = 2 * value + next(bits)
        return value

    out = bytearray()
    while len(out) < size:
        if not next(bits):
            out.append(next(literals))
            continue
        if next(bits):
            h = next(halves)
            distance = 8192 - (h & 8191)
            length = 3 + (h >> 13)
            extended = length == 10
        else:
            distance = 256 - next(literals)
            length = 2 + read(2)
            extended = length == 5
        if extended:
            n = 0
            while next(bits):
                n += 1
            if n:
                length += 1 + read(n)
        for _ in range(length):
            out.append(out[-distance])
    if len(out) != size:
        raise ValueError("match extends past declared size")
    return bytes(out)


def executable(data):
    image = decompress(data, 0x800)
    if unpack_from("<II", image) != (0x80010000, 0x800133D4):
        raise ValueError("unexpected PS-X load address or entry")
    return image[8:]
