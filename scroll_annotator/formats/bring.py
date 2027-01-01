"""Bringing marks in from a file. First it is only read and told; what a person then takes is added as new structures and new points.
Nothing that stands is ever changed by it."""

import json
import math
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import zarr

from .. import shelf, store
from . import nrrd, points, tiff
from .labels import KEPT, CantDo

T = store.T
KINDS = {
    "wrap",
    "strip",
    "unidentified",
    "ply",
    "ply fragment",
    "surface",
    "delamination",
    "intra-wrap gap",
    "inter-wrap gap",
    "inter-wrap contact",
    "fracture",
    "fold",
    "compression",
    "boundary",
    "fiber direction",
    "unknown",
}
LOOSE = {"wrap", "strip", "unidentified"}
COLORS = (
    "#19c8ff",
    "#ffb300",
    "#7ee081",
    "#ff6f91",
    "#b388ff",
    "#ffe14d",
    "#4dd0c1",
    "#ff8a50",
    "#9fb8ff",
    "#e57eff",
    "#c0e35c",
    "#ff5252",
)
MOST_TILES, MOST_LABELS, MOST_PIECES = 400_000, 1000, 5000


class Gathered:
    """Labels as tiles: number -> level -> first full-size slice -> tile -> bits as one large number."""

    def __init__(self, scan, box):
        self.shape = scan.entry["shape"]
        self.box = [box.get(k) or [0, n] for k, n in zip("zyx", self.shape)]
        if not all(isinstance(q, list) and len(q) == 2 and all(isinstance(v, int) for v in q) and q[0] < q[1] for q in self.box):
            raise CantDo("The part to take has to go from a smaller to a larger number")
        self.d = {}
        self.outside = 0
        self.words = []
        self.tiles = 0

    def room(self, level):
        """First voxel and one past the last that is wanted, in voxels of that level."""
        f = 1 << level
        return [max(0, a // f) for a, _ in self.box], [min(-(-b // f), -(-n // f)) for (_, b), n in zip(self.box, self.shape)]

    def add(self, a, at, level):
        """A block of labels whose first voxel lies at `at`, in voxels of the level."""
        if a.dtype.kind == "i" and a.size and a.min() < 0:
            raise CantDo("It holds numbers below 0, so these aren\u2019t labels")
        f = 1 << level
        end = [-(-n // f) for n in self.shape]
        inside = a[tuple(slice(max(0, -o), max(0, n - o)) for o, n in zip(at, end))]
        self.outside += int(np.count_nonzero(a)) - int(np.count_nonzero(inside))
        lo, hi = self.room(level)
        a = a[tuple(slice(max(0, p - o), max(0, q - o)) for o, p, q in zip(at, lo, hi))]
        if not a.size or not a.any():
            return
        z0, y0, x0 = (max(p, o) for p, o in zip(lo, at))
        py, px = y0 % T, x0 % T
        for i in np.flatnonzero(a.any((1, 2))):
            m = np.pad(a[i], [(py, -(py + a.shape[1]) % T), (px, -(px + a.shape[2]) % T)])
            m = m.reshape(m.shape[0] // T, T, m.shape[1] // T, T).transpose(0, 2, 1, 3)
            for u, v in np.argwhere(m.any((2, 3))):
                q = m[u, v]
                for n in np.unique(q):
                    if not n:
                        continue
                    tiles = self.d.setdefault(int(n), {}).setdefault(level, {}).setdefault(int(z0 + i) * f, {})
                    if len(self.d) > MOST_LABELS:
                        raise CantDo(f"It holds more than {MOST_LABELS:,} different numbers. Is it a scan, and not labels?")
                    k = (int(y0 // T + u), int(x0 // T + v))
                    b = int.from_bytes(np.packbits(q == n).tobytes(), "big")
                    if k not in tiles:
                        self.tiles += 1
                        if self.tiles > MOST_TILES:
                            raise CantDo(
                                "That is more than this app can hold as marks. Take only a part of it: some slices, or what is in view"
                            )
                    tiles[k] = tiles.get(k, 0) | b


# ---- where the first voxel lies
def _given(at):
    if at in (None, "", []):
        return None
    l = at if isinstance(at, list) else re.split(r"[ ,;]+", str(at).strip())
    try:
        l = [int(v) for v in l]
    except (TypeError, ValueError):
        l = []
    if len(l) != 3:
        raise CantDo("The place of the first voxel has to be three whole numbers: z, y, x")
    return l


ASK = "The file doesn\u2019t say where in the scan it lies, and it isn\u2019t as large as the scan. Give the place of its first voxel: z, y, x"


def _as_large(scan, shape):
    """The level at which the scan has this very size, or None."""
    return next((k for k in range(10) if [-(-n >> k) for n in scan.entry["shape"]] == list(shape)), None)


def _array_place(scan, shape, at, given):
    """Of an NRRD or a TIFF: they count voxels, of the scan this one was cut from if it was."""
    if given:
        return 0, given
    k = _as_large(scan, shape)
    if at is None:
        if k is None:
            raise CantDo(ASK)
        return k, [0, 0, 0]
    if at[1] is None:  # a folder of whole slices
        if list(shape[1:]) != scan.entry["shape"][1:]:
            raise CantDo(ASK)
        return 0, [at[0] - scan.first, 0, 0]
    return 0, [a - c for a, c in zip(at, scan.corner)]


def _zarr_place(scan, shape, m, given):
    """Of an OME-Zarr: by scale and shift, held against the scan's own."""
    k = _as_large(scan, shape)
    if m is None:
        if given:
            return 0, given
        if k is None:
            raise CantDo(ASK)
        return k, [0, 0, 0]
    d = m["datasets"][0].get("coordinateTransformations")
    axes = (m.get("axes") or ["z", "y", "x"])[-3:]
    n = len(m.get("axes") or axes)
    scale = shelf._numbers(d, "scale", n) or [1.0] * n
    over = shelf._numbers(m.get("coordinateTransformations"), "scale", n) or [1.0] * n
    move = shelf._numbers(d, "translation", n)
    scale = [a * b for a, b in zip(scale, over)][-3:]
    units = [a.get("unit") if isinstance(a, dict) else None for a in axes]
    said, per, start = scan.said, [], []
    for i, u in enumerate(units):
        own = said["units"][i]
        if u == own:
            per.append(said["scale"][i])
            start.append(said["translation"][i])
        elif u is None:  # it counts voxels
            per.append(1.0)
            start.append(float(scan.corner[i]))
        else:
            um = shelf.UNITS.get(str(u).lower())
            if um is None:
                raise CantDo(f"Its unit, {u}, isn\u2019t one this app knows")
            per.append(scan.entry["um"][i] / um)
            start.append(
                said["translation"][i] * shelf.UNITS[own.lower()] / um
                if own and own.lower() in shelf.UNITS
                else scan.corner[i] * per[-1]
            )
    r = [a / b for a, b in zip(scale, per)]
    level = round(math.log2(r[0])) if r[0] > 0 else -1
    f = 2.0**level
    if not 0 <= level <= 9 or any(abs(v / f - 1) > 1e-4 for v in r):
        raise CantDo(
            f"Its voxels are {' x '.join(f'{v:g}' for v in r)} times as large as the scan\u2019s. They have to be as large, or 2, 4, 8 ... times"
        )
    if given:
        if any(v % int(f) for v in given):
            raise CantDo(f"At this size the place has to be a multiple of {int(f)}")
        return level, [v // int(f) for v in given]
    if move is None:
        if k == level:
            return level, [0, 0, 0]
        # no shift means that it begins where the scan does; of a piece, where the scan does that the piece was cut from. That is believed
        # of a file which covers all of this one, and not of a small one that may have forgotten to say it
        o = [-c / f for c in scan.corner]
        if any(scan.corner) and all(
            v == int(v) and n * f + c >= m for v, n, c, m in zip(o, shape, [-c for c in scan.corner], scan.entry["shape"])
        ):
            return level, [int(v) for v in o]
        raise CantDo(ASK)
    o = [(t - s) / p for t, s, p in zip(move[-3:], start, per)]
    for shift in ((f - 1) / 2, 0):  # with or without the half voxel by which a smaller size is shifted
        q = [(v - shift) / f for v in o]
        if all(abs(v - round(v)) < 0.02 for v in q):
            return level, [round(v) for v in q]
    raise CantDo("It lies between the voxels of this scan, so its labels wouldn\u2019t fit")


# ---- files
def _pieces(a, n):
    """The pieces an array on this computer really has, by number; None when that can't be seen from outside."""
    if not isinstance(a.store, zarr.storage.LocalStore) or a.fill_value not in (0, None, False):
        return None
    root = os.path.join(str(a.store.root), a.path)
    out = set()
    for r, _, files in os.walk(root):
        rel = os.path.relpath(r, root).replace("\\", "/")
        for f in files:
            m = re.fullmatch(r"(?:\./)?(?:c[/.])?((?:\d+[/.]){%d}\d+)" % (n - 1), f"{rel}/{f}", re.A)
            if m:
                out.add(tuple(map(int, re.split(r"[/.]", m[1]))))
    return out


def _zarr(scan, path, g, given):
    at = shelf._store(path)
    try:
        node = zarr.open(at, mode="r")
    except Exception as e:
        raise CantDo(f"There is no OME-Zarr that can be read ({type(e).__name__})") from e
    m, mine, names, a = None, None, {}, node
    if isinstance(node, zarr.Group):
        attrs = dict(node.attrs)
        ome = attrs.get("ome") if isinstance(attrs.get("ome"), dict) else attrs
        if not ome.get("multiscales"):
            raise CantDo("This folder has no volume in it that says it is an OME-Zarr")
        m, mine = ome["multiscales"][0], attrs.get("scroll-annotator")
        order = [str(q.get("name") if isinstance(q, dict) else q).lower() for q in m.get("axes") or "zyx"]
        if order[-3:] != ["z", "y", "x"]:
            raise CantDo(f"Its axes are in the order {', '.join(order)}. This app reads z, y, x")
        try:
            a = node[str(m["datasets"][0]["path"])]
        except KeyError:
            raise CantDo("Its full size isn\u2019t there") from None
        q = ome.get("image-label") if isinstance(ome.get("image-label"), dict) else {}
        colors = {c.get("label-value"): c.get("rgba") for c in q.get("colors") or [] if isinstance(c, dict)}
        for p in q.get("properties") or []:
            if isinstance(p, dict) and isinstance(p.get("label-value"), int):
                c = colors.get(p["label-value"])
                ok = isinstance(c, list) and len(c) > 2 and all(isinstance(v, int) and 0 <= v < 256 for v in c)
                names[p["label-value"]] = (str(p.get("name") or ""), "#%02x%02x%02x" % tuple(c[:3]) if ok else None)
    if a.ndim < 3 or any(n != 1 for n in a.shape[: a.ndim - 3]) or a.dtype.kind not in "bui":
        raise CantDo("Labels are one volume of whole numbers. This is something else")
    lead, shape = a.ndim - 3, a.shape[a.ndim - 3 :]
    level, o = _zarr_place(scan, shape, m, given)
    grid = (getattr(a, "shards", None) or a.chunks)[lead:]
    if math.prod(grid) * a.dtype.itemsize > shelf.LARGEST:
        raise CantDo("Its pieces are too large to read one at a time (over 1 GB each)")
    lo, hi = g.room(level)
    want = [range(max(0, (p - v) // s), min(-(-n // s), -(-(q - v) // s))) for p, q, v, s, n in zip(lo, hi, o, grid, shape)]
    there = _pieces(a, a.ndim)
    if there is None:
        if math.prod(map(len, want)) > MOST_PIECES:
            raise CantDo(
                f"It has {math.prod(map(len, want)):,} pieces to look through. Take only a part of it: some slices, or what is in view"
            )
        todo = [(z, y, x) for z in want[0] for y in want[1] for x in want[2]]
        if any(v < 0 or v + n > m for v, n, m in zip(o, shape, [-(-n >> level) for n in g.shape])):
            g.words.append("It is larger than this scan. Only the part inside was looked at")
    else:
        if g.box == [[0, n] for n in g.shape]:
            want = [range(-(-n // s)) for n, s in zip(shape, grid)]  # so that what lies outside of the scan is seen and told
        todo = sorted(p for p in (q[lead:] for q in there) if all(i in r for i, r in zip(p, want)))
    read = lambda p: np.asarray(a[(0,) * lead + tuple(slice(i * s, min(n, (i + 1) * s)) for i, s, n in zip(p, grid, shape))])
    with ThreadPoolExecutor(6) as pool:
        for i in range(0, len(todo), 12):
            for p, b in zip(todo[i : i + 12], pool.map(read, todo[i : i + 12])):
                g.add(b, [v + j * s for v, j, s in zip(o, p, grid)], level)
    return names, mine


def _nrrd(scan, path, g, given, first):
    a, at, names, mine = nrrd.read(path, first)
    level, o = _array_place(scan, a.shape, at, given)
    for i in range(0, a.shape[0], 32):
        g.add(a[i : i + 32], [o[0] + i, *o[1:]], level)
    return names, mine


def _tiff(scan, path, g, given):
    shape, _, at, mine, page = tiff.read(path)
    try:
        level, o = _array_place(scan, shape, at, given)
        for i in range(shape[0]):
            if g.box[0][0] >> level <= o[0] + i <= g.box[0][1] >> level:
                g.add(page(i)[None], [o[0] + i, *o[1:]], level)
            elif not 0 <= o[0] + i < g.shape[0]:
                g.outside += int(np.count_nonzero(page(i)))
    except CantDo:
        raise
    except Exception as e:
        raise CantDo(f"This TIFF can\u2019t be read ({type(e).__name__})") from e
    finally:
        page.close()
    return {}, mine


def _record(scan, j):
    """The app's own JSON of everything: marks at each size they were made at."""
    if j["source"].get("shape") != scan.entry["shape"]:
        raise CantDo("These marks were made on a scan of another size")
    out = []
    num = lambda t: {store.corner(k): store._num(b) for k, b in t.items()}
    for q in j["structures"]:
        if not store._structure(q):
            raise CantDo("A structure in it is damaged")
        d = {0: q.get("slices") or {}, **{int(l): v for l, v in (q.get("coarse_slices") or {}).items()}}
        if not all(isinstance(v, dict) and all(k.isdigit() and store._tiles(t) for k, t in v.items()) for v in d.values()):
            raise CantDo("The marks in it are damaged")
        out.append(
            dict({k: q[k] for k in KEPT if k in q}, marks={l: {int(z): num(t) for z, t in v.items()} for l, v in d.items() if v})
        )
    return (
        out,
        [p for p in j.get("places") or [] if store.fits(dict(op="x", event="place", p=p))],
        [c for c in j.get("point_collections") or [] if store._points(c)],
    )


def _structures(g, names, mine, alone):
    """What was gathered, each with a name: its own from the file, else one made of its number."""
    said = {}
    if isinstance(mine, dict):
        for q in mine.get("labels") or []:
            if isinstance(q, dict) and isinstance(q.get("value"), int):
                said[q["value"]] = q
    out = []
    for n, marks in sorted(g.d.items()):
        q = {k: v for k, v in said.get(n, {}).items() if k in KEPT}
        name, color = names.get(n, ("", None))
        one = alone and len(g.d) == 1 and n in (1, 255) and not (q or name)  # a mask, and no number of a wrap
        q.setdefault("name", name or (f"Label {n}" if one else f"Wrap {n:03d}"))
        q.setdefault("type", "unidentified" if one or name == "surface" else "wrap")
        q.setdefault("color", color or COLORS[(n - 1) % len(COLORS)])
        q.setdefault("parents", [])
        q["value"] = n
        if not store._structure(dict(q, id="x")):
            q = dict(value=n, name=f"Wrap {n:03d}", type="wrap", color=COLORS[(n - 1) % len(COLORS)], parents=[])
        out.append(dict(q, marks=marks))
    return out


def clean(path):
    a = str(path or "").strip().strip("\"'").strip()
    if not a:
        raise CantDo("Give a file, a folder or an address")
    if re.match(r"https?://", a, re.I):
        return a.split("#")[0].rstrip("/")
    a = os.path.abspath(os.path.expanduser(a))
    if not os.path.exists(a):
        raise CantDo("There is no such file or folder on the computer that runs the app")
    return a


def _files(path):
    """What lies at a path: [(kind, path)]. A folder may be one volume, a file for each slice, or several files that belong together."""
    if "://" in path:
        return [("zarr", path)]
    if os.path.isfile(path):
        kind = {".nrrd": "nrrd", ".tif": "tiff", ".tiff": "tiff", ".json": "json"}.get(os.path.splitext(path)[1].lower())
        if not kind:
            raise CantDo("This app brings in OME-Zarr, NRRD, TIFF and JSON")
        return [(kind, path)]
    l = sorted(os.listdir(path))
    if {".zgroup", ".zarray", ".zattrs", "zarr.json"} & set(l):
        return [("zarr", path)]
    many = [
        (k, os.path.join(path, n))
        for n in l
        for e, k in ((".zarr", "zarr"), (".nrrd", "nrrd"), (".json", "json"))
        if n.lower().endswith(e)
    ]
    tiffs = [n for n in l if re.search(r"\.tiff?$", n, re.I)]
    if tiffs and all(re.fullmatch(r"\d+-(wraps|others)(-\d+)?\.tif", n) for n in tiffs):
        many += [("tiff", os.path.join(path, n)) for n in tiffs]
    elif tiffs:
        many.append(("tiff", path))
    elif not many:  # several volumes, each as a folder of slices
        many = [("tiff", os.path.join(path, n)) for n in l if re.fullmatch(r"\d+-(wraps|others)(-\d+)?", n)]
    if not many:
        raise CantDo("There is nothing in this folder that this app can bring in")
    if len(many) > 5000:
        raise CantDo("There are more than 5,000 files in this folder")
    return many


def look(scan, path, box=None, at=None, first="z", scale=None):
    """Reads it all and changes nothing: what is in it, ready to be taken."""
    path = clean(path)
    files, given = _files(path), _given(at)
    try:
        scale = float(scale) if scale not in (None, "") else None
    except (TypeError, ValueError):
        scale = -1
    if scale is not None and not 0 < scale < 1e6:
        raise CantDo("The units in a voxel have to be a number above 0")
    out = dict(name=os.path.basename(path.rstrip("/\\"))[:120], structures=[], places=[], points=[], outside=0, words=[])
    numbers = []
    for kind, f in files:
        mine = None
        if kind == "json":
            try:
                with open(f, encoding="utf8") as h:
                    j = json.load(h)
            except (ValueError, RecursionError) as e:
                raise CantDo(f"{os.path.basename(f)} is no JSON that can be read") from e
            if not isinstance(j, dict):
                raise CantDo(f"{os.path.basename(f)} holds neither marks, nor points, nor a line")
            if isinstance(j.get("structures"), list) and isinstance(j.get("source"), dict):
                try:
                    a, b, c = _record(scan, j)
                except (AttributeError, KeyError, TypeError, ValueError) as e:
                    raise e if isinstance(e, CantDo) else CantDo("The marks in it are damaged") from e
                out["structures"] += a
                out["places"] += b
                out["points"] += c
            else:
                l, volume = points.read(scan, j, os.path.basename(f).removesuffix(".json"), scale)
                out["points"] += l
                if volume and volume != scan.volume and scan.volume not in str(volume):
                    out["words"].append(f"The points name another scan: {str(volume)[:80]}. This one is {scan.volume}")
            continue
        g = Gathered(scan, box or {})
        names, mine = (
            _zarr(scan, f, g, given)
            if kind == "zarr"
            else _nrrd(scan, f, g, given, first)
            if kind == "nrrd"
            else _tiff(scan, f, g, given)
        )
        out["structures"] += _structures(g, names, mine, len(files) == 1)
        out["outside"] += g.outside
        out["words"] += g.words
        numbers += g.d
        was = mine.get("scan") if isinstance(mine, dict) and isinstance(mine.get("scan"), dict) else {}
        if was.get("volume") and was["volume"] != scan.volume:
            out["words"].append(f"It was saved from another scan: {str(was['volume'])[:80]}. This one is {scan.volume}")
    far = sum(
        not all(-0.5 <= v <= n - 0.5 for v, n in zip(p[:3], scan.entry["shape"])) for c in out["points"] for p in c["points"]
    )
    if far:
        out["words"].append(f"{far:,} of its points lie outside of this scan. They are kept, and can\u2019t be seen")
    if not out["structures"] and not out["points"] and not out["places"]:
        raise CantDo(
            "There is no label in it"
            + (", at least not inside this scan" if out["outside"] else " in the part you want" if box else "")
        )
    out["words"] = list(dict.fromkeys(out["words"]))
    return out


def size_of(marks):
    """Full-size voxels, as many as the marks stand for if none reaches past the scan's edge."""
    return sum(b.bit_count() << 3 * level for level, by in marks.items() for t in by.values() for b in t.values())


def told(scan, r):
    """What was found, for the page."""
    with scan.lock:
        names = {q["name"] for q in scan.S["structures"].values() if not q.get("removed")}
        there = {c["id"] for c in store.collections(scan.S)}
    l = r["structures"]
    zs = [z for q in l for by in q["marks"].values() for z in by] + [p[0] for c in r["points"] for p in c["points"]]
    return dict(
        name=r["name"],
        structures=[
            dict(name=q["name"], type=q["type"], color=q["color"] if "color" in q else "#ffffff", voxels=size_of(q["marks"]))
            for q in l
        ],
        taken=sum(q["name"] in names for q in l),
        collections=len(r["points"]),
        points=sum(len(c["points"]) for c in r["points"]),
        standing=sum(c["id"] in there for c in r["points"]),
        places=len(r["places"]),
        slices=[math.floor(min(zs)), math.ceil(max(zs))] if zs else None,
        outside=r["outside"],
        words=r["words"],
    )


def take(scan, r):
    """Adds what was found: new structures, each under a name nobody has yet, new points, new places."""
    new = lambda: os.urandom(8).hex()
    batch, at = new(), time.strftime("%Y-%m-%dT%H:%M:%S%z")
    line = lambda event, **more: dict(event=event, op=new(), by="file", at=at, scan=scan.id, saved=at, **more)
    with scan.lock:
        s = scan.S
        names = {q["name"] for q in s["structures"].values() if not q.get("removed")}
        used, ids, lines = set(s["structures"]), {}, []
        for i, q in enumerate(r["structures"]):
            k = q.get("id")
            ids[i] = k if k and k not in used else new()
            used.add(ids[i])
        # who belongs to whom, inside of what is brought in only: never to something that stood before
        now = {q["id"]: ids[i] for i, q in enumerate(r["structures"]) if q.get("id")}
        made = dict(structures=0, points=0, places=0, batch=batch)
        for i, q in enumerate(r["structures"]):
            name, n = q["name"], 2
            while name in names:
                name = f"{q['name']} ({n})"
                n += 1
            names.add(name)
            kind = q["type"] if q["type"] in KINDS else "unknown"
            w = dict(
                id=ids[i],
                type=kind,
                name=name,
                parents=[now[p] for p in q["parents"] if p in now],
                color=q.get("color") or "#ffffff",
                opacity=q["opacity"] if isinstance(q.get("opacity"), (int, float)) else 45,
                visible=True,
                identity=q.get("identity") or "candidate",
                notes=q.get("notes") or "",
                made="file",
                file=r["name"],
                batch=batch,
            )
            if q.get("of") in now:
                w["of"] = now[q["of"]]
            if "was" in q:
                w["was"] = q["was"]
            if kind not in LOOSE and not w["parents"]:
                w.update(type="unidentified", was=kind)
            lines.append(line("structure", s=w))
            made["structures"] += 1
            for level, by in q["marks"].items():
                for z, tiles in sorted(by.items()):
                    lines.append(
                        line(
                            "stroke",
                            id=ids[i],
                            z=z,
                            how="from a file",
                            **({"level": level} if level else {}),
                            on={f"{a},{b}": store._b64(v) for (a, b), v in tiles.items()},
                        )
                    )
        for c in r["points"]:
            if c["id"] in s["points"] and not s["points"][c["id"]].get("removed"):
                continue  # these very ones stand already
            lines.append(line("points", c=dict(c, batch=batch, file=r["name"], removed=False)))
            made["points"] += 1
        for p in r["places"]:
            if p["id"] not in s["places"]:
                lines.append(line("place", p=p))
                made["places"] += 1
        if any(not store.fits(e) for e in lines):
            raise CantDo("Something in it doesn\u2019t fit into the marks file. Nothing was brought in")
        if lines:
            scan.write(*lines)
            scan.saves["file"] = scan.saves.get("file", 0) + 1
    return made
