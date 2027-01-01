"""Marks as volumes of labels: which structure gets which number, and the voxels of any box, made from the tiles when they are asked for,
so that a volume as large as the scan never lies in memory."""

import functools
import re

import numpy as np

from .. import __version__, store

T = store.T
KEPT = ("id", "name", "type", "parents", "of", "color", "opacity", "identity", "notes", "was")


class CantDo(ValueError):
    """It can't be saved or read so; the message is for the page."""


@functools.lru_cache(4096)
def _bits(b):
    a = store.bits(b).astype(bool)
    a.setflags(write=False)
    return a


def number_in(name):
    """The number in a structure's name, 12 in "Wrap 012", or None. A count that was put behind a name taken twice isn't it."""
    l = re.findall(r"\d+", re.sub(r" \(\d+\)$", "", name), re.A)
    return int(l[-1]) if l and 0 < int(l[-1][-6:]) < 65536 and len(l[-1]) < 7 else None


def marks_of(s, i):
    """level -> first full-size slice -> tile (row, column) -> bits, of one structure. The caller holds the scan's lock."""
    out = {}
    for level, marks in ((0, s["marks"]), *((l, c["marks"]) for l, c in s["coarse"].items())):
        d = {z: {store.corner(t): b for t, b in by[i].items()} for z, by in marks.items() if by.get(i)}
        if d:
            out[level] = d
    return out


def _meet(a, b):
    """Have two structures a voxel in common?"""
    for l1, m1 in a.items():
        for l2, m2 in b.items():
            (fine, l), (rough, m) = ((m1, l1), (m2, l2)) if l1 <= l2 else ((m2, l2), (m1, l1))
            k = m - l
            for z, tiles in fine.items():
                other = rough.get(z >> m << m)
                if not other:
                    continue
                for (ty, tx), q in tiles.items():
                    r = other.get((ty >> k, tx >> k))
                    if r is None:
                        continue
                    y, x = (np.arange(T) + T * (v & (1 << k) - 1) >> k for v in (ty, tx))
                    if (_bits(q) & _bits(r)[np.ix_(y, x)]).any():
                        return True
    return False


class Layer:
    """One volume of labels. `names`: number -> structure."""

    def __init__(self, shape, dtype="u2"):
        self.shape = tuple(shape)
        self.dtype = np.dtype(dtype)
        self.names = {}
        self.members = []
        self.at = {}  # full-size slice -> [(number, level, tiles)]

    def add(self, n, q, marks):
        self.names.setdefault(n, q)
        self.members.append(marks)
        for level, by in marks.items():
            for z0, tiles in by.items():
                for z in range(z0, min(z0 + (1 << level), self.shape[0])):
                    self.at.setdefault(z, []).append((n, level, tiles))

    def around(self):
        """The smallest box of whole tiles around all marks, cut off at the scan's edge: first voxel, and one past the last."""
        lo, hi = [min(self.at), 1 << 40, 1 << 40], [max(self.at) + 1, 0, 0]
        for m in self.members:
            for level, by in m.items():
                for tiles in by.values():
                    for t in tiles:
                        for i in (0, 1):
                            lo[i + 1] = min(lo[i + 1], t[i] * T << level)
                            hi[i + 1] = max(hi[i + 1], t[i] + 1 << level + 6)
        return lo, [min(a, b) for a, b in zip(hi, self.shape)]

    def chunks(self, origin, size):
        """The numbers of all chunks of this size that hold a mark, counted from origin."""
        out = set()
        for m in self.members:
            for level, by in m.items():
                f = 1 << level
                for z0, tiles in by.items():
                    zs = range((z0 - origin[0]) // size, (min(z0 + f, self.shape[0]) - 1 - origin[0]) // size + 1)
                    for t in tiles:
                        (y0, y1), (x0, x1) = (
                            ((v * T * f - o) // size, (min((v + 1) * T * f, n) - 1 - o) // size)
                            for v, o, n in zip(t, origin[1:], self.shape[1:])
                        )
                        out.update((z, y, x) for z in zs for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))
        return out

    def box(self, lo, hi):
        """The numbers of a box: first voxel, one past the last, both z, y, x. Beyond the scan it is 0."""
        a = np.zeros([q - p for p, q in zip(lo, hi)], self.dtype)
        y1, x1 = min(hi[1], self.shape[1]), min(hi[2], self.shape[2])
        for z in range(max(lo[0], 0), min(hi[0], self.shape[0])):
            for n, level, tiles in self.at.get(z, ()):
                size = T << level
                for ty in range(lo[1] // size, (y1 - 1) // size + 1):
                    for tx in range(lo[2] // size, (x1 - 1) // size + 1):
                        b = tiles.get((ty, tx))
                        if b is None:
                            continue
                        u0, v0 = max(lo[1], ty * size), max(lo[2], tx * size)
                        u1, v1 = min(y1, (ty + 1) * size), min(x1, (tx + 1) * size)
                        m = _bits(b)
                        if level:
                            m = m[
                                np.ix_(
                                    np.arange(u0 - ty * size, u1 - ty * size) >> level,
                                    np.arange(v0 - tx * size, v1 - tx * size) >> level,
                                )
                            ]
                        else:
                            m = m[u0 - ty * T : u1 - ty * T, v0 - tx * T : v1 - tx * T]
                        a[z - lo[0], u0 - lo[1] : u1 - lo[1], v0 - lo[2] : v1 - lo[2]][m] = n
        return a


def chosen(scan, what):
    """The structures that go out, each with its marks: "wraps", "all", or the id of one. Those without a mark stay out."""
    with scan.lock:
        s = scan.S
        l = [dict(q) for q in s["structures"].values() if not q.get("removed")]
        if what == "wraps":
            l = [q for q in l if q["type"] == "wrap"]
        elif what != "all":
            l = [q for q in l if q["id"] == what]
        return [(q, m) for q in l if (m := marks_of(s, q["id"]))]


def numbered(l):
    """Structure id -> number. A wrap gets the number in its name; one that has none, or one that is taken, a free number after all
    others, and so does whatever isn't a wrap. Also gives the names of the wraps that had to take a free one."""
    out, odd = {}, []
    for q, _ in l:
        n = number_in(q["name"]) if q["type"] == "wrap" else None
        if n and n not in out.values():
            out[q["id"]] = n
    free = max(out.values(), default=0) + 1
    for q, _ in l:
        if q["id"] not in out:
            if q["type"] == "wrap":
                odd.append(q["name"])
            out[q["id"]] = free
            free += 1
    if free > 65536:
        raise CantDo("There are more structures, or higher numbers, than 16 bits can hold")
    return out, odd


def layers(shape, l):
    """The structures in as few volumes as possible: a voxel holds one number, so what overlaps goes into another volume. Wraps never share
    one with anything else."""
    n, odd = numbered(l)
    out = []
    for wraps in (True, False):
        mine = []
        for q, m in l:
            if (q["type"] == "wrap") is not wraps:
                continue
            to = next((v for v in mine if not any(_meet(m, o) for o in v.members)), None)
            if to is None:
                to = Layer(shape)
                mine.append(to)
            to.add(n[q["id"]], q, m)
        out += [(f"{'wraps' if wraps else 'others'}{f'-{i}' if i > 1 else ''}", v) for i, v in enumerate(mine, 1)]
    return out, odd


def surface(shape, l):
    """All of them as one surface, 0 and 255."""
    v = Layer(shape, "u1")
    v.names[255] = dict(name="surface", type="unidentified", color="#ffffff")
    for _, m in l:
        v.add(255, None, m)
    return v


def record(scan, layer, origin):
    """What a file says of itself, in a place of its own: enough to bring every structure back as it was."""
    e = scan.entry
    return dict(
        app="scroll-annotator",
        version=__version__,
        scan=dict(volume=scan.volume, name=e["name"], shape=e["shape"], voxel_um=e["um"], cut_from=list(scan.corner)),
        first_voxel_zyx=list(origin),
        labels=[dict(value=n, **{k: q[k] for k in KEPT if k in q}) for n, q in layer.names.items()],
    )


def rgb(q):
    c = q.get("color") or "#ffffff"
    return [int(c[i : i + 2], 16) for i in (1, 3, 5)]
