"""A scan, read piece by piece through the zarr package, and how one page looks at it.

A place is in one of two states: OK (a number; a piece the scan leaves out is empty by the format's own rule, so it is 0) or NOT (a broken
file, or no answer from the address). NOT is never taken for dark scan: the page masks it and paints nothing."""

import collections
import json
import math
import os
import threading
import time
import base64
import itertools
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np

from . import store, surface

OK, NOT = 0, 1
F = 256
AGAIN = 10  # seconds until a piece that couldn't be read is asked for again
SHARP = (
    "full sharpness",
    "half its sharpness",
    "a quarter of its sharpness",
    "an eighth of its sharpness",
    "a 16th of its sharpness",
    "a 32nd of its sharpness",
    "a 64th of its sharpness",
    "a 128th of its sharpness",
    "a 256th of its sharpness",
    "a 512th of its sharpness",
)


class NotHere(ValueError):
    """A tool was asked to work across ground that couldn't be read; the message is for the page."""


class Kept:
    """Unpacked pieces, the last used ones, while there is room."""

    def __init__(self, room):
        self.room = room
        self.d = collections.OrderedDict()
        self.n = 0
        self.lock = threading.Lock()

    def get(self, k, default=None):
        with self.lock:
            if k not in self.d:
                return default
            self.d.move_to_end(k)
            return self.d[k]

    def put(self, k, a):
        size = lambda v: 200 + (0 if v is None else v.nbytes)
        with self.lock:
            if k in self.d:
                self.n -= size(self.d.pop(k))
            self.d[k] = a
            self.n += size(a)
            while self.n > self.room and len(self.d) > 1:
                self.n -= size(self.d.popitem(last=False)[1])


KEPT = Kept(1000_000_000)
READERS = ThreadPoolExecutor(12, "piece")
_number = itertools.count()
_away = object()


class Copy:
    """One size of a scan: a zarr array. `part` is how large the pieces are that are unpacked at once. A piece comes as 8-bit numbers
    (depth, height, width), None where it is empty, or False where it couldn't be read."""

    def __init__(self, array, window=None, lead=0):
        self.array = array
        self.lead = (0,) * lead  # axes before z, such as channels: the first of each is shown
        self.shape = [int(v) for v in array.shape[lead:]]
        self.part = [int(v) for v in array.chunks[lead:]]
        self.window = window
        self.number = next(_number)
        self.unread = {}  # piece -> when it failed
        self.busy = {}
        self.lock = threading.Lock()

    def _read(self, p):
        n = [min(s, m - i * s) for i, s, m in zip(p, self.part, self.shape)]
        a = np.asarray(self.array[self.lead + tuple(slice(i * s, i * s + k) for i, s, k in zip(p, self.part, n))])
        if self.window is not None:
            lo, hi = self.window
            a = np.nan_to_num(a.astype(np.float32), nan=lo, posinf=hi, neginf=lo)
            a = np.clip((a - lo) * (255 / (hi - lo)), 0, 255).round()
        a = a.astype(np.uint8)
        if not a.any():
            return None
        if n != self.part:
            a = np.pad(a, [(0, s - k) for s, k in zip(self.part, n)])
        return a

    def piece(self, p):
        # Missing packed layers are known gaps, not transient I/O failures.
        layers = getattr(self.array, "layers", None)
        if layers and p[0] * self.part[0] // 128 not in layers:
            return False
        k = (self.number, 0, p)
        a = KEPT.get(k, _away)
        if a is not _away:
            return a
        with self.lock:
            if time.time() - self.unread.get(p, 0) < AGAIN:
                return False
            f = self.busy.get(p)
            mine = f is None
            if mine:
                f = self.busy[p] = Future()
        if not mine:
            return f.result()  # somebody else is fetching it just now
        a = False
        try:
            a = self._read(p)
            KEPT.put(k, a)
        except Exception as e:  # whatever goes wrong in a codec, a file or the network, the place couldn't be read
            if p not in self.unread:
                print(f"Couldn't read piece {'/'.join(map(str, p))} of {self.array.store}: {type(e).__name__}: {e}")
        finally:
            with self.lock:
                del self.busy[p]
                if a is False:
                    self.unread[p] = time.time()
                else:
                    self.unread.pop(p, None)
            f.set_result(a)
        return a

    def parts(self, l):
        """Pieces by number: (z, y, x) -> piece."""
        l = list(l)
        return dict(zip(l, map(self.piece, l) if len(l) < 2 else READERS.map(self.piece, l)))

    def less(self, p, d):
        """A piece with each slice made smaller: every number the mean of 2^d x 2^d."""
        if not d:
            return self.piece(p)
        k = (self.number, d, p)
        a = KEPT.get(k, _away)
        if a is not _away:
            return a
        a = self.piece(p)
        if a is False:
            return a
        if a is not None:
            f = 1 << d
            a = (
                a.reshape(a.shape[0], a.shape[1] // f, f, a.shape[2] // f, f)
                .mean((2, 4), dtype=np.float32)
                .round()
                .astype(np.uint8)
            )
        KEPT.put(k, a)
        return a


class Scan:
    """One entry of the shelf, opened: its sizes, and its marks in a file of their own."""

    def __init__(self, entry, copies, folder, said):
        self.id = entry["id"]
        self.entry = entry
        self.copies = copies  # level -> Copy; each level is 2^level times smaller than the full size
        self.base = min(copies)
        self.said = said  # scale, units and shift in the scan's own words
        self.volume = said["volume"]
        # A scan that was cut out of a larger one says where: files that count voxels count those of the larger one
        o = [t / s for t, s in zip(said["translation"], said["scale"])]
        self.corner = tuple(map(round, o)) if all(v > -1e-6 and abs(v - round(v)) < 1e-6 for v in o) else (0, 0, 0)
        # the number of a file for slice 0: that of the scan's own files, if it is kept in such
        self.first = said.get("first", 0)
        self.lock = threading.RLock()
        self.sheets = {}  # the surfaces laid over it, as far as they were read
        self.reading = threading.Lock()
        self.saves = {}  # page -> how many lines it saved
        self.file = f"{folder}/{self.id}/marks.jsonl"
        self.S = store.load(self.file)
        if self.S["skipped"]:
            print(f"{self.file}: {self.S['skipped']} damaged line(s) passed over, the rest counts")

    def sheet(self, i):
        """A surface that lies over this scan, by its id."""
        with self.reading:
            if i not in self.sheets:
                q = next(q for q in self.entry.get("surfaces") or [] if q["id"] == i)
                self.sheets[i] = surface.Surface(surface.clean(q["address"]), self.corner)
            return self.sheets[i]

    def ground(self):
        """The line that says which scan the file belongs to."""
        e = self.entry
        remote = "://" in e["address"]
        return dict(
            event="ground",
            op="ground-" + os.urandom(6).hex(),
            scan=self.id,
            name=e["name"],
            voxel_um=e["um"],
            shape=e["shape"],
            order="z, y, x",
            whole="voxel middle",
            **({"address": e["address"]} if remote else {}),
        )

    def write(self, *new):
        """Lines into the file, all of them or none."""
        s = self.S
        new = [e for e in new if e["op"] not in s["seen"]]
        if not new:
            return False
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        lines, cut = [], False
        if os.path.exists(self.file) and os.path.getsize(self.file):
            with open(self.file, "rb") as f:
                f.seek(-1, 2)
                cut = f.read(1) != b"\n"  # a line cut short by a power loss must not take the next one with it
        g = s["ground"]
        if g and g.get("scan") != self.id:
            raise PermissionError("this marks file belongs to another scan")
        if not g or any(g.get(k) != self.entry[v] for k, v in (("name", "name"), ("voxel_um", "um"), ("shape", "shape"))):
            lines.append(self.ground())
        lines += new
        with open(self.file, "a", encoding="utf8", newline="\n") as f:
            f.write("\n" * cut + "".join(json.dumps(l, separators=(",", ":")) + "\n" for l in lines))
            f.flush()
            os.fsync(f.fileno())
        for l in lines:
            store.apply(s, l)
        return True

    def save(self, e, level):
        """One line of the page into this scan's file. What isn't meant for this scan and size is refused."""
        if not store.fits(e) or e["event"] == "ground":
            raise PermissionError("the program doesn't understand this line")
        if e.get("scan") != self.id:
            raise PermissionError("this mark belongs to another scan")
        if e["event"] in ("stroke", "undo", "examined") and (int(e.get("level") or 0) != level or e["z"] % (1 << level)):
            raise PermissionError("this mark was made at another size")
        if e["event"] in ("stroke", "undo", "examined") and e["z"] >= self.entry["shape"][0]:
            raise PermissionError("this scan has no such slice")
        with self.lock:
            if self.write(e):
                w = str(e.get("page"))
                self.saves[w] = self.saves.get(w, 0) + 1


def _or(at, tiles):
    """Tiles laid over others, together."""
    for n, b in tiles.items():
        at[n] = b if n not in at else store._b64(store._num(at[n]) | store._num(b))


class View:
    """A scan at the size one page has open. z, y, x and all sizes here are voxels of that size."""

    def __init__(self, scan, level):
        self.scan = scan
        self.b = level
        self.f = 1 << level
        self.copy = scan.copies[level]
        self.lock = scan.lock
        d, h, w = (min(a, -(-b // self.f)) for a, b in zip(self.copy.shape, scan.entry["shape"]))
        self.B = dict(z0=0, y0=0, x0=0, d=d, h=h, w=w, voxel_um=[v * self.f for v in scan.entry["um"]])

    # ---- its marks, as slices of this size
    @property
    def S(self):
        """The marks, those of this size as if there were no other."""
        s = self.scan.S
        if not self.b:
            return s
        q = s["coarse"].get(self.b) or dict(marks={}, examined={})
        return dict(
            s,
            marks={z // self.f: by for z, by in q["marks"].items()},
            examined={z // self.f: v for z, v in q["examined"].items()},
        )

    def others(self):
        """The marks made at other sizes: level, and the marks by the full-size number of their first slice."""
        if self.b and self.scan.S["marks"]:
            yield 0, self.scan.S["marks"]
        for l, q in self.scan.S["coarse"].items():
            if l != self.b:
                yield l, q["marks"]

    def far(self, z):
        """What was marked on this slice at another size, as it was made: [{level, by}]. Of a sharper one all slices that lie in this one."""
        a, out = z * self.f, {}
        for l, marks in self.others():
            for q in [a >> l << l] if l > self.b else [k for k in marks if a <= k < a + self.f]:
                for i, t in marks.get(q, {}).items():
                    _or(out.setdefault(l, {}).setdefault(i, {}), t)
        return [dict(level=l, by=by) for l, by in sorted(out.items())]

    def far_where(self):
        out = {}
        for l, marks in self.others():
            n = max(1, (1 << l) // self.f)  # a coarse mark goes through several slices of a sharper size
            for z, by in marks.items():
                for i, t in by.items():
                    if t:
                        out.setdefault(i, set()).update(range(z // self.f, min(self.B["d"], z // self.f + n)))
        return {i: sorted(v) for i, v in out.items()}

    # ---- the scan itself
    def held(self, z):
        return 0 <= z < self.B["d"]

    def box(self, z0, z1, y0, y1, x0, x1, only=None):
        """The numbers of a box and the state of each. Beyond the scan 0 and OK. `only`: which pieces (y, x) are needed, else all."""
        n = (z1 - z0, y1 - y0, x1 - x0)
        a, st = np.zeros(n, np.uint8), np.zeros(n, np.uint8)
        c, o = self.copy, (z0, y0, x0)
        lo = [max(0, v) for v in o]
        hi = [min(e, m) for e, m in zip((z1, y1, x1), (self.B["d"], self.B["h"], self.B["w"]))]
        if any(p >= q for p, q in zip(lo, hi)):
            return a, st
        r = [range(p // s, (q - 1) // s + 1) for p, q, s in zip(lo, hi, c.part)]
        only = None if only is None else set(only)
        todo = [p for p in itertools.product(*r) if only is None or p[1:] in only]
        for i in range(0, len(todo), 48):  # not all at once, so that a large box never lies in memory twice
            for p, v in c.parts(todo[i : i + 48]).items():
                k = [j * s for j, s in zip(p, c.part)]
                u = [max(i, j) for i, j in zip(k, lo)]
                w = [min(i + s, j) for i, s, j in zip(k, c.part, hi)]
                t = tuple(slice(i - q, j - q) for i, j, q in zip(u, w, o))
                if v is False:
                    st[t] = NOT
                elif v is not None:
                    a[t] = v[tuple(slice(i - q, j - q) for i, j, q in zip(u, w, k))]
        return a, st

    def patch(self, z, y0, y1, x0, x1, near=None):
        """The voxels of one slice, for a tool: it stops where anything it needs (all, or what `near` picks) couldn't be read."""
        a, st = self.box(z, z + 1, y0, y1, x0, x1)
        if (st[0] if near is None else st[0][near]).any():
            raise NotHere("Part of this couldn\u2019t be read: nothing works across ground nobody can see")
        return a[0]

    def pieces(self, z):
        """Which parts of a slice couldn't be read, as far as anybody asked for them: cells of `cell` voxels a side, one byte each, row by
        row."""
        c = self.copy
        layers = getattr(c.array, "layers", None)
        if layers and z // 128 not in layers:
            return dict(all=NOT)
        with c.lock:
            bad = [p[1:] for p in c.unread if p[0] == z // c.part[0]]
        if not bad:
            return dict(all=OK)
        cell = math.gcd(c.part[1], c.part[2])
        ny, nx = -(-self.B["h"] // cell), -(-self.B["w"] // cell)
        q = np.zeros((ny, nx), np.uint8)
        u, v = c.part[1] // cell, c.part[2] // cell
        for y, x in bad:
            q[y * u : y * u + u, x * v : x * v + v] = NOT
        return dict(cell=cell, ny=ny, nx=nx, map=base64.b64encode(q.tobytes()).decode())

    def tile(self, l, z, ty, tx):
        """256 x 256 numbers of slice z, each the mean of 2^l x 2^l voxels, and whether all of it could be read; 0 where it couldn't. A
        smaller size of the scan is used where there is one, else it is made while reading."""
        s = next((s for s in range(self.b + l, self.b, -1) if s in self.scan.copies), self.b)
        c, k, d = self.scan.copies[s], z >> s - self.b, self.b + l - s
        k = min(k, c.shape[0] - 1)
        g, m, out, whole = 1 << d, F << d, np.zeros((F, F), np.uint8), True
        py, px = c.part[1:]
        fast = not (py % g or px % g)
        big = None if fast else np.zeros((m, m), np.uint8)
        y0, x0 = ty * m, tx * m
        l2 = [
            (k // c.part[0], y, x)
            for y in range(y0 // py, min(y0 + m - 1, c.shape[1] - 1) // py + 1)
            for x in range(x0 // px, min(x0 + m - 1, c.shape[2] - 1) // px + 1)
        ]
        for i in range(0, len(l2), 64):  # few at a time, so that a whole slice of the full size never lies in memory unpacked
            part = l2[i : i + 64]
            read = (lambda p: c.less(p, d)) if fast else c.piece
            for p, a in zip(part, map(read, part) if len(part) < 2 else READERS.map(read, part)):
                if a is False:
                    whole = False
                if a is None or a is False:
                    continue
                to, q = (out, g) if fast else (big, 1)
                a = a[k % c.part[0]]
                u, v = (p[1] * py - y0) // q, (p[2] * px - x0) // q
                i0, j0 = max(0, u), max(0, v)
                w = a[i0 - u : to.shape[0] - u, j0 - v : to.shape[1] - v]
                to[i0 : i0 + w.shape[0], j0 : j0 + w.shape[1]] = w
        if not fast:
            out = big.reshape(F, g, F, g).mean((1, 3), dtype=np.float32).round().astype(np.uint8)
        return out.tobytes(), whole

    def about(self):
        """What the page has to know when it opens."""
        e, s, where = self.scan.entry, self.S, {}
        for z, by in s["marks"].items():
            for k, t in by.items():
                if t:
                    where.setdefault(k, []).append(z)
        layers = getattr(getattr(self.copy, "array", None), "layers", None)
        default_z = ((min(layers) * 128 + 64) >> self.b) if layers else None
        return dict(
            self.B,
            default_z=default_z,
            packed_z=[min(layers) * 128, min((max(layers) + 1) * 128, self.copy.shape[0]) - 1] if layers else None,
            scan=self.scan.id,
            scroll=e["name"],
            address=e["address"],
            um=e["um"],
            level=self.b,
            f=self.f,
            sharp=SHARP[self.b],
            full=e["shape"],
            sizes=sorted(self.scan.copies),
            value=e.get("window"),
            channels=e.get("channels"),
            unread=e.get("unread") or [],
            structures=list(s["structures"].values()),
            examined=sorted(z for z, d in s["examined"].items() if d),
            where=where,
            far=self.far_where(),
            places=list(s["places"].values()),
            points=[
                dict(
                    {k: c.get(k) for k in ("id", "name", "kind", "batch", "file")},
                    n=len(c["points"]),
                    at=c["points"][0][:3] if c["points"] else None,
                )
                for c in store.collections(s)
            ],
            surfaces=[{k: q[k] for k in ("id", "name", "color", "slices")} for q in e.get("surfaces") or []],
            regions=[q for q in s["regions"].values() if int(q.get("level") or 0) == self.b],
        )
