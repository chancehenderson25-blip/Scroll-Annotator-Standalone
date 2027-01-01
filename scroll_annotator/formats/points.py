"""Points with the numbers of their wraps, and lines, as VC3D and the spiral fit take them in: JSON, places as x, y, z in voxels.

Out of the marks come three kinds of collection:
    same       points along one trace on one slice: all on one wrap, without a number
    relative   one point on each wrap, going outward across the traces of one slice, with the number in each wrap's name: only the
               differences count
    absolute   the same, when a person says that the numbers are counted from the core
What was brought in from such files goes out again as it was."""

import json
import math
import os
import time
import uuid

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse import csgraph

from .. import store
from .labels import CantDo, number_in, rgb

NAMES = dict(same="same_windings.json", relative="relative_windings.json", absolute="abs_winding.json")
SPACE = uuid.uuid5(uuid.NAMESPACE_URL, "scroll-annotator")


def middle(m):
    """The middle lines of a mask, each as [[y, x], ...] from one end to the other, the longest first. A patch that is as long as it is
    wide has none."""
    m = np.pad(m, 1)
    deep = ndimage.distance_transform_edt(m)
    out, left = [], m.copy()
    while True:
        lab, n = ndimage.label(left, np.ones((3, 3)))
        found = False
        for i, box in enumerate(ndimage.find_objects(lab), 1):
            on = lab[box] == i
            if max(on.shape) < 6:
                left[box][on] = False
                continue
            l = _way(on, deep[box])
            wide = 2 * max(deep[box][tuple(p)] for p in l)
            o = np.array([s.start for s in box])
            # the line and all that is as near to it as the mask is wide are done; a ring or a fork leaves something over
            line = np.ones(on.shape, bool)
            line[tuple(l.T)] = False
            left[box][on & (ndimage.distance_transform_edt(line) <= wide)] = False
            if len(l) > max(6, 1.5 * wide):
                out.append(l + o - 1)
                found = True
        if not found and not left.any():
            break
    return sorted(out, key=len, reverse=True)


def _way(on, deep):
    """The way between the two ends of a patch that lie farthest from each other, along its middle."""
    yx = np.argwhere(on)
    at = np.full(on.shape, -1)
    at[on] = np.arange(len(yx))
    rows, cols, far = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = at[: on.shape[0] - dy, max(0, -dx) : on.shape[1] - max(0, dx)]
        b = at[dy:, max(0, dx) : on.shape[1] + min(0, dx)]
        k = (a >= 0) & (b >= 0)
        rows.append(a[k])
        cols.append(b[k])
        far.append(np.full(k.sum(), math.hypot(dy, dx)))
    rows, cols, far = map(np.concatenate, (rows, cols, far))
    n = len(yx)
    plain = sparse.csr_matrix((far, (rows, cols)), (n, n))
    ends = csgraph.dijkstra(plain, directed=False, indices=0)
    a = int(ends.argmax())
    b = int(csgraph.dijkstra(plain, directed=False, indices=a).argmax())
    d = deep[on]
    dear = far * (1 + (d.max() / np.minimum(d[rows], d[cols])) ** 2)  # near the edge a step costs more
    _, back = csgraph.dijkstra(
        sparse.csr_matrix((dear, (rows, cols)), (n, n)), directed=False, indices=a, return_predecessors=True
    )
    l = [b]
    while l[-1] != a:
        l.append(int(back[l[-1]]))
    l = np.array(l[::-1])
    good = np.flatnonzero(d[l] >= 0.7 * np.median(d[l]))  # the last bit runs into a corner of the blunt end
    return yx[l[good[0] : good[-1] + 1]]


def _smooth(l):
    """A line of voxels without its steps."""
    return (
        ndimage.uniform_filter1d(l.astype(float), min(9, len(l) | 1), axis=0, mode="nearest") if len(l) > 2 else l.astype(float)
    )


def _every(l, step):
    """Points at even distances along a line, both ends among them."""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]
    n = max(1, round(d[-1] / step))
    return np.stack([np.interp(np.linspace(0, d[-1], n + 1), d, l[:, i]) for i in (0, 1)], 1)


def traces(l, nth):
    """The middle lines of structures, of every nth slice that has any of them marked: (structure, slice as the middle of its marks, the
    line in full-size voxels, its number on that slice). `l` is what labels.chosen gives."""
    zs = sorted({(level, z) for _, m in l for level, by in m.items() for z in by})
    use = {level: set([z for k, z in zs if k == level][::nth]) for level, _ in zs}
    for q, m in l:
        for level, by in m.items():
            f = 1 << level
            for z in sorted(use[level] & by.keys()):
                tiles = {f"{a},{b}": v for (a, b), v in by[z].items()}
                box = store.box_of(tiles)
                for n, p in enumerate(middle(store.mask(tiles, box))):
                    p = _smooth(p) + np.array(box[:2]) * store.T
                    yield q, z + (f - 1) / 2, (p + 0.5) * f - 0.5, n


def _color(q):
    return [round(v / 255, 6) for v in rgb(q)]


def _collection(scan, key, name, kind, color, points):
    """One collection as the marks file would hold it. Its name in the world comes from what it was made of, so that the same marks give
    the same one again."""
    i = str(uuid.uuid5(SPACE, f"{scan.id}/{key}"))
    return dict(
        id=i,
        name=name,
        kind=kind,
        more=dict(color=color),
        points=[[round(v, 3) for v in p[:3]] + [p[3], n] for n, p in enumerate(points, 1)],
    )


def of_marks(scan, l, step, nth, absolute):
    """Collections out of traces, and how many wraps have no number to go by."""
    same, on = [], {}
    for q, z, p, n in traces(l, nth):
        dots = _every(p, step)
        same.append(
            _collection(
                scan,
                f"{q['id']}/{z}/{n}/{step}",
                f"{q['name']}, slice {z:g}{f', piece {n + 1}' if n else ''}",
                "same",
                _color(q),
                [(z, *d, None) for d in dots],
            )
        )
        if q["type"] == "wrap" and number_in(q["name"]):
            on.setdefault(z, {}).setdefault(number_in(q["name"]), []).append(p)
    across = []
    kind = "absolute" if absolute else "relative"
    for z, by in on.items():
        # from the middle of the longest trace of the lowest wrap outward, each time to the nearest place on the next one. Where that is
        # the end of a trace, the next wrap wasn't drawn there, and going round to it could slip into another turn: a new row begins
        rows, row = [], []
        for n in sorted(by):
            if row:
                p = np.concatenate(by[n])
                ends = np.concatenate([np.isin(np.arange(len(t)), (0, 1, len(t) - 2, len(t) - 1)) for t in by[n]])
                k = int(np.hypot(*(p - row[-1][1:3]).T).argmin())
                if not ends[k]:
                    row.append((z, *p[k], float(n)))
                    continue
                rows.append(row)
            t = max(by[n], key=len)
            row = [(z, *t[len(t) // 2], float(n))]
        rows.append(row)
        for i, row in enumerate(r for r in rows if len(r) > 1):
            across.append(
                _collection(
                    scan,
                    f"across/{z}/{i}/{kind}",
                    f"Across the wraps, slice {z:g}{f', row {i + 1}' if i else ''}",
                    kind,
                    [1.0, 0.85, 0.2],
                    row,
                )
            )
    return same + across, sorted({q["name"] for q, _ in l if q["type"] == "wrap" and not number_in(q["name"])})


def _xyz(scan, p):
    return [p[2] + scan.corner[2], p[1] + scan.corner[1], p[0] + scan.corner[0]]


def _where(volume):
    return dict(volume_uuid=volume, scale_factor=1)


def as_file(scan, l, volume=None):
    """Collections as one file. A point's number has to be the only one in the file: a collection whose numbers are taken gets new ones, in
    the same order."""
    out, used, now = {}, set(), int(time.time() * 1000)
    for i, c in enumerate(l, 1):
        more, each = dict(c.get("more") or {}), c.get("more_points") or {}
        pts, mine = sorted(c["points"], key=lambda p: p[4]), {p[4] for p in c["points"]}
        new = {}
        if mine & used:
            top = max(used)
            new = {p[4]: top + k for k, p in enumerate(pts, 1)}
            each = {k: {a: b for a, b in v.items() if a != "links"} for k, v in each.items()}  # they name points by number
        used |= set(new.values()) or mine
        absolute = c["kind"] == "absolute"
        meta = dict(more.pop("metadata", None) or {}, winding_is_absolute=absolute)
        out[str(i)] = {
            "color": [1.0, 0.85, 0.2],
            **more,
            "uuid": c["id"],
            "name": c["name"],
            "metadata": meta,  # VC3D's window reads "absolute" here,
            "winding_is_absolute": absolute,  # and the store that feeds the spiral fit here
            "points": {
                str(new.get(p[4], p[4])): {"creation_time": now, **each.get(str(p[4]), {}), "p": _xyz(scan, p), "wind_a": p[3]}
                for p in pts
            },
        }
    return {"vc_pointcollections_json_version": "1", "coordinates": _where(volume or scan.volume), "collections": out}


def write(folder, scan, l, step, nth, absolute, volume=None):
    """Up to three files in a folder, by the names the spiral fit looks for. Gives a few words on what went in."""
    made, without = of_marks(scan, l, step, nth, absolute)
    with scan.lock:
        there = [c for c in store.collections(scan.S) if c["kind"] in NAMES]
    ids = {c["id"] for c in there}
    all_ = [c for c in made if c["id"] not in ids] + there
    if not all_:
        raise CantDo("There is no trace long enough to put points on, and no points were brought in")
    os.makedirs(folder)
    words = []
    for kind, name in NAMES.items():
        k = [c for c in all_ if c["kind"] == kind]
        if k:
            _write(os.path.join(folder, name), as_file(scan, k, volume))
            words.append(f"{name}: {sum(len(c['points']) for c in k)} points in {len(k)} collection{'s' * (len(k) != 1)}")
    if without:
        words.append(
            f"Without a number in the name, so not in a row across the wraps: {', '.join(without[:8])}{' ...' * (len(without) > 8)}"
        )
    return words


def write_lines(folder, scan, l, step, nth, volume=None):
    """Each trace as a line annotation, a file for each: a point for every voxel or so, a control point every `step` voxels."""
    os.makedirs(folder)
    out = []
    for q, z, p, n in traces(l, nth):
        fine, hold = _every(p, 1), max(1, round(step))
        keep = sorted({*range(0, len(fine), hold), len(fine) - 1})
        i = str(uuid.uuid5(SPACE, f"{scan.id}/line/{q['id']}/{z}/{n}/{step}"))
        name = f"{q['name']}, slice {z:g}{f', piece {n + 1}' if n else ''}"
        out.append(
            dict(
                id=i,
                name=name,
                kind="line",
                more=dict(optimization_mode="lasagna", tags=[]),
                control=keep,
                points=[[round(v, 3) for v in (z, *d)] + [None, k] for k, d in enumerate(fine, 1)],
            )
        )
    with scan.lock:
        there = [c for c in store.collections(scan.S) if c["kind"] == "line"]
    ids = {c["id"] for c in there}
    out = [c for c in out if c["id"] not in ids] + there
    if not out:
        raise CantDo("There is no trace long enough to be a line, and no lines were brought in")
    for i, c in enumerate(out, 1):
        p = [_xyz(scan, q) for q in c["points"]]
        more = dict(c.get("more") or {})
        held = more.pop("control_points", None) or [{} for _ in c["control"]]
        _write(
            os.path.join(folder, f"line-{i:04d}.json"),
            {
                **more,
                "type": "vc3d_fiber",
                "version": 4,
                "uuid": c["id"],
                "name": c["name"],
                "coordinates": _where(volume or scan.volume),
                "line_points": p,
                "control_points": [{**h, "position": p[k]} for h, k in zip(held, c["control"])],
            },
        )
    return [f"{len(out)} lines, a file for each"]


def _write(path, j):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(j, f, indent=1)


# ---- reading
def _scale(j):
    c = j.get("coordinates")
    if not isinstance(c, dict):
        return None, None
    s = c.get("scale_factor", 1)
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s < 1e6:
        raise CantDo("It gives a scale_factor that is no number above 0")
    return s, c.get("volume_uuid")


def _place(scan, p, scale):
    if not (
        isinstance(p, list)
        and len(p) == 3
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e9 for v in p)
    ):
        raise CantDo("A point in it has no place")
    return [p[i] / scale - scan.corner[2 - i] for i in (2, 1, 0)]


def _id(u):
    return u if isinstance(u, str) and store._text(u) else str(uuid.uuid4())


def read(scan, j, name, scale=None):
    """The collections or the line in one file, as the marks file holds them, and the scan it names. `scale`: how many units of the file
    make a voxel, for files that don't say it."""
    said, volume = _scale(j)
    if said is None and scale is None:
        raise CantDo(
            "The file doesn\u2019t say which scan it belongs to, nor how large its unit is. Give the units in a voxel: 1 if it counts voxels of the full size, 0.25 if it counts voxels four times as large"
        )
    scale = said or scale
    if j.get("type") == "vc3d_fiber":
        l, held = j.get("line_points"), j.get("control_points") or []
        if not isinstance(l, list) or len(l) < 2 or not all(isinstance(h, dict) for h in held):
            raise CantDo("The line in it has no points")
        control, k = [], 0
        for h in held:
            while k < len(l) and l[k] != h.get("position"):
                k += 1
            if k == len(l):
                raise CantDo("A control point of the line isn\u2019t one of its points")
            control.append(k)
        more = {
            a: b
            for a, b in j.items()
            if a not in ("type", "version", "uuid", "name", "coordinates", "line_points", "control_points")
        }
        each = [{a: b for a, b in h.items() if a != "position"} for h in held]
        if any(each):
            more["control_points"] = each
        points = [[*_place(scan, p, scale), None, n] for n, p in enumerate(l, 1)]
        return [
            dict(
                id=_id(j.get("uuid")),
                name=str(j.get("name") or name)[:300],
                kind="line",
                more=more,
                control=control,
                points=points,
            )
        ], volume
    sets = j.get("collections")
    if not isinstance(sets, dict) or "vc_pointcollections_json_version" not in j:
        raise CantDo("This JSON holds neither marks of this app, nor points, nor a line")
    out = []
    for c in sets.values():
        if not isinstance(c, dict) or not isinstance(c.get("points"), dict):
            raise CantDo("A collection in it has no points")
        meta = c.get("metadata") if isinstance(c.get("metadata"), dict) else {}
        absolute = c.get("winding_is_absolute", meta.get("winding_is_absolute"))
        if absolute is None:
            absolute = name.lower().startswith("abs_winding")
        points, each = [], {}
        for n, p in c["points"].items():
            if not (n.isascii() and n.isdigit()) or not isinstance(p, dict):
                raise CantDo("A point in it has no number of its own")
            w = p.get("wind_a")
            if w is not None and (isinstance(w, bool) or not isinstance(w, (int, float)) or w != w):
                raise CantDo("A point in it has a wrap number that is no number")
            points.append([*_place(scan, p.get("p"), scale), w, int(n)])
            rest = {a: b for a, b in p.items() if a not in ("p", "wind_a")}
            if rest:
                each[str(int(n))] = rest
        kind = "same" if all(p[3] is None for p in points) else "absolute" if absolute else "relative"
        more = {a: b for a, b in c.items() if a not in ("uuid", "name", "points", "winding_is_absolute")}
        out.append(
            dict(
                id=_id(c.get("uuid")),
                name=str(c.get("name") or "")[:300],
                kind=kind,
                more=more,
                more_points=each,
                points=points,
            )
        )
    return out, volume
