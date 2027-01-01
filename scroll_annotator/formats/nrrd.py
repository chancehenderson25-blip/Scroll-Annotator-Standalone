"""Labels as NRRD, laid out like the community's cubes of labels: the header's axes are z, y, x, z runs fastest, a voxel is 1, and
'space origin' is the first voxel. Names and colors are under the keys that 3D Slicer uses."""

import gzip
import json
import math
import re

import numpy as np

from .labels import CantDo, rgb

TYPES = {
    **dict.fromkeys(("uchar", "unsigned char", "uint8", "uint8_t"), "u1"),
    **dict.fromkeys(("signed char", "int8", "int8_t"), "i1"),
    **dict.fromkeys(("ushort", "unsigned short", "unsigned short int", "uint16", "uint16_t"), "u2"),
    **dict.fromkeys(("short", "short int", "signed short", "signed short int", "int16", "int16_t"), "i2"),
    **dict.fromkeys(("uint", "unsigned int", "uint32", "uint32_t"), "u4"),
    **dict.fromkeys(("int", "signed int", "int32", "int32_t"), "i4"),
    **dict.fromkeys(("ulonglong", "unsigned long long", "uint64", "uint64_t"), "u8"),
    **dict.fromkeys(("longlong", "long long", "int64", "int64_t"), "i8"),
}
LARGEST = 4 << 30  # voxels of a box that is written, bytes of one that is read


def write(path, layer, scan, record):
    lo, hi = layer.around()
    d, h, w = (b - a for a, b in zip(lo, hi))
    if d * h * w > LARGEST or d * h > 1 << 28:
        raise CantDo(
            f"The box around these marks is {d} x {h} x {w} voxels: too large for an NRRD, which holds all of it. Take OME-Zarr"
        )
    line = lambda t: str(t).replace("\\", "\\\\").replace("\n", "\\n").replace("\r", " ")
    head = [
        "NRRD0005",
        f"type: {layer.dtype.name}",
        "dimension: 3",
        "space: left-posterior-superior",
        f"sizes: {d} {h} {w}",
        "space directions: (1,0,0) (0,1,0) (0,0,1)",
        "kinds: domain domain domain",
        "endian: little",
        "encoding: gzip",
        "space origin: ({},{},{})".format(*(a + c for a, c in zip(lo, scan.corner))),
    ]
    for i, (n, q) in enumerate(layer.names.items()):
        head += [
            f"Segment{i}_ID:=Segment_{n}",
            f"Segment{i}_Name:={line(q['name'])}",
            f"Segment{i}_LabelValue:={n}",
            f"Segment{i}_Layer:=0",
            f"Segment{i}_Color:={' '.join(f'{v / 255:.6f}' for v in rgb(q))}",
            f"Segment{i}_Extent:=0 {d - 1} 0 {h - 1} 0 {w - 1}",
        ]
    head.append("ScrollAnnotator:=" + line(json.dumps(dict(record, first_voxel_zyx=lo))))
    step = max(1, min(64, (1 << 26) // (d * h)))
    with open(path, "wb") as f:
        f.write(("\n".join(head) + "\n\n").encode("utf8"))
        with gzip.GzipFile(filename="", fileobj=f, mode="wb", compresslevel=5, mtime=0) as g:
            for x in range(lo[2], hi[2], step):
                a = layer.box([lo[0], lo[1], x], [hi[0], hi[1], min(x + step, hi[2])])
                g.write(a.astype(a.dtype.newbyteorder("<")).transpose(2, 1, 0).tobytes())


def _vector(t):
    return [float(v) for v in t.strip("() ").split(",")]


def read(path, first="z"):
    """The whole array as z, y, x; the place of its first voxel or None; names by number; our own record or None. `first`: which axis runs
    fastest in the file, "z" as in the community's cubes or "x" as most other programs write it. A file of our own says it itself."""
    with open(path, "rb") as f:
        if not f.read(8).startswith(b"NRRD000"):
            raise CantDo("This is no NRRD file")
        f.readline()
        h, k = {}, {}
        for _ in range(100_000):
            l = f.readline(50_000_000)
            if not l.strip(b"\r\n"):
                break
            t = l.decode("utf8", "replace").rstrip("\r\n")
            if t.startswith("#"):
                continue
            m = re.match(r"([^:]+):(=| )(.*)$", t)
            if m:
                (k if m[2] == "=" else h)[m[1] if m[2] == "=" else m[1].lower()] = m[3].strip() if m[2] == " " else m[3]
        kind = TYPES.get(h.get("type", "").lower())
        if not kind:
            raise CantDo(f"Labels are whole numbers, and this file holds {h.get('type')}")
        if any(n in h for n in ("data file", "datafile")):
            raise CantDo("Its voxels lie in a file of their own. That form of NRRD isn\u2019t supported")
        try:
            sizes = [int(v) for v in h["sizes"].split()]
        except (KeyError, ValueError):
            sizes = []
        if len(sizes) != 3 or min(sizes) < 1:
            raise CantDo("It isn\u2019t one volume with three axes")
        if any(int(h.get(n, 0)) for n in ("line skip", "lineskip", "byte skip", "byteskip")):
            raise CantDo("It skips over part of its voxels. That form of NRRD isn\u2019t supported")
        dt = np.dtype(kind).newbyteorder(">" if h.get("endian") == "big" else "<")
        need = math.prod(sizes) * dt.itemsize
        if need > LARGEST:
            raise CantDo("It is larger than 4 GB unpacked: too large to read at once")
        e = h.get("encoding", "raw").lower()
        if e == "raw":
            b = f.read(need)
        elif e in ("gzip", "gz"):
            try:
                b = gzip.GzipFile(fileobj=f).read(need)
            except (OSError, EOFError) as w:
                raise CantDo(f"Its voxels can\u2019t be unpacked ({w})") from None
        else:
            raise CantDo(f"It is packed as {e}. Only raw and gzip are supported")
    if len(b) != need:
        raise CantDo("The file ends too early: it is damaged or not whole")
    a = np.frombuffer(b, dt).reshape(sizes, order="F")
    mine = None
    back = lambda t: re.sub(r"\\(.)", lambda m: "\n" if m[1] == "n" else m[1], t)
    if "ScrollAnnotator" in k:
        try:
            mine = json.loads(back(k["ScrollAnnotator"]))
        except ValueError:
            pass
    turn = first == "x" and mine is None
    if turn:
        a = a.transpose(2, 1, 0)
    at = None
    try:
        o = _vector(h["space origin"])
        ways = [_vector(v) for v in re.findall(r"\([^)]*\)", h.get("space directions", "(1,0,0) (0,1,0) (0,0,1)"))]
        if ways == [[1, 0, 0], [0, 1, 0], [0, 0, 1]] and len(o) == 3 and all(abs(v - round(v)) < 1e-6 for v in o):
            at = [round(v) for v in (o[::-1] if turn else o)]
    except (KeyError, ValueError):
        pass  # it has no place, or one that isn't in voxels: then it is asked for
    names = {}
    for q, n in k.items():
        m = re.fullmatch(r"(Segment\d+)_LabelValue", q)
        if m and re.fullmatch(r"\d{1,9}", n.strip(), re.A):
            c = None
            try:
                v = [round(float(v) * 255) for v in k.get(m[1] + "_Color", "").split()]
                if len(v) == 3 and all(0 <= u <= 255 for u in v):
                    c = "#%02x%02x%02x" % tuple(v)
            except ValueError:
                pass
            names[int(n)] = (back(k.get(m[1] + "_Name", "")), c)
    return a, at, names, mine
