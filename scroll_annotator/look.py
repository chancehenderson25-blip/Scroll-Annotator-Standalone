"""What the page asks of a scan and its marks beside the bare tiles: a profile along a line, cuts through the slices, widths, overlaps.
`v` is a scans.View everywhere. Nothing here writes."""

import numpy as np
from scipy import ndimage

from . import store
from .store import bits, box_of, corner, mask, pack


def profile(v, z, ya, xa, yb, xb):
    """The scan along a line, a sample every half voxel, each taken between the four voxels around it. A voxel's middle is at its number
    + 0.5."""
    n = max(2, int(np.ceil(np.hypot(yb - ya, xb - xa) * 2)) + 1)
    if n > 8001:
        raise ValueError
    y, x = np.linspace(ya, yb, n) - 0.5, np.linspace(xa, xb, n) - 0.5
    y0, x0 = int(np.floor(y.min())), int(np.floor(x.min()))
    y1, x1 = int(np.floor(y.max())) + 2, int(np.floor(x.max())) + 2
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    u, w = y - i, x - j
    i -= y0
    j -= x0
    on = np.zeros((y1 - y0, x1 - x0), bool)
    on[i, j] = on[i + 1, j] = on[i, j + 1] = on[i + 1, j + 1] = True
    a = v.patch(z, y0, y1, x0, x1, on).astype(np.float32)
    return (
        (a[i, j] * (1 - u) * (1 - w) + a[i + 1, j] * u * (1 - w) + a[i, j + 1] * (1 - u) * w + a[i + 1, j + 1] * u * w)
        .round(1)
        .tolist()
    )


def normal(v, z, y, x):
    """Which way is square to the strip at this voxel, within the slice (y, x of a unit arrow), and how sure: 0 no direction, 1 clear
    stripes."""
    a = ndimage.gaussian_filter(v.patch(z, y - 32, y + 33, x - 32, x + 33).astype(np.float32), 1.5)
    gy, gx = np.gradient(a)
    r = np.arange(-32, 33)
    w = np.exp(-(r[:, None] ** 2 + r[None] ** 2) / 288.0)
    e, q = np.linalg.eigh([[(w * gy * gy).sum(), (w * gy * gx).sum()], [(w * gy * gx).sum(), (w * gx * gx).sum()]])
    n = q[:, 1] if q[1, 1] >= 0 else -q[:, 1]
    return [round(float(n[0]), 4), round(float(n[1]), 4), round(float((e[1] - e[0]) / (e[1] + e[0] + 1e-6)), 3)]


def _lines(y, x, way):
    """The voxels under two crossing lines, 256 long: along x and y, or turned by `way`, first along it, then square to it."""
    t = np.arange(-128, 128)
    if way is None:
        return [(np.full(256, y), x + t), (y + t, np.full(256, x))]
    ny, nx = way
    return [(np.round(y + t * a).astype(int), np.round(x + t * b).astype(int)) for a, b in ((ny, nx), (-nx, ny))]


def plane(v, top, start, y, x, dy, dx):
    """A single vertical tile. Fixed-point direction and rounding match the brush,
    including negative columns. Only read chunks intersected by the sample line.
    """
    if not (0 <= top < v.B["d"] and 0 <= y < v.B["h"] and 0 <= x < v.B["w"]
            and abs(start) <= v.B["w"] + v.B["h"] + 256 and 9998 <= np.hypot(dy, dx) <= 10002):
        raise ValueError
    t = start + np.arange(256, dtype=np.int64)
    ys = y + (t * dy + 5000) // 10000
    xs = x + (t * dx + 5000) // 10000
    y0, x0 = ys.min(), xs.min()
    data, state = v.box(top, top + 256, y0, ys.max() + 1, x0, xs.max() + 1,
                        zip(ys // v.copy.part[1], xs // v.copy.part[2]))
    rows = (slice(None), ys - y0, xs - x0)
    status = state[rows]
    status[v.B["d"] - top:] = 9
    status[:, (ys < 0) | (ys >= v.B["h"]) | (xs < 0) | (xs >= v.B["w"])] = 9
    return data[rows].tobytes() + status.tobytes()


def cuts(v, top, y, x, way=None):
    """Two cuts through 256 slices from `top`, nearest voxels, nothing blended; after them the state of each voxel where one of them
    isn't plain scan: 1 couldn't be read, 9 beyond the scan."""
    a, st = np.zeros((2, 2, 256, 256), np.uint8)
    for k, (ys, xs) in enumerate(_lines(y, x, way)):
        y0, x0 = ys.min(), xs.min()
        p, q = v.box(
            top,
            top + 256,
            y0,
            ys.max() + 1,
            x0,
            xs.max() + 1,
            zip((ys // v.copy.part[1]).tolist(), (xs // v.copy.part[2]).tolist()),
        )
        a[k], st[k] = p[:, ys - y0, xs - x0], q[:, ys - y0, xs - x0]
        z = np.arange(top, top + 256)
        st[k, (z < 0) | (z >= v.B["d"])] = 9
        st[k][:, (ys < 0) | (ys >= v.B["h"]) | (xs < 0) | (xs >= v.B["w"])] = 9
    return a.tobytes() + (st.tobytes() if st.any() else b"")


def cut_marks(v, top, y, x, way=None):
    """The marks on the same two cuts: id -> two pictures of 256 x 256 bits."""
    out = {}
    lines = _lines(y, x, way)
    for z, by in v.S["marks"].items():
        if not top <= z < top + 256:
            continue
        for i, tiles in by.items():
            for k, (ys, xs) in enumerate(lines):
                for ty, tx in set(zip((ys >> 6).tolist(), (xs >> 6).tolist())):
                    b = tiles.get(f"{ty},{tx}")
                    if not b:
                        continue
                    on = (ys >> 6 == ty) & (xs >> 6 == tx)
                    out.setdefault(i, np.zeros((2, 256, 256), np.uint8))[k, z - top, on] = bits(b)[ys[on] & 63, xs[on] & 63]
    return {i: [pack(p) for p in q] for i, q in out.items() if q.any()}


def widths(v, i):
    """How wide the painted marks of a structure are, slice by slice: twice the way to the edge along the middle line. The width of the
    paint, not of the papyrus."""
    with v.lock:
        l = {z: dict(by[i]) for z, by in v.S["marks"].items() if by.get(i)}
    out = []
    u = v.B["voxel_um"][1:]
    u = None if u[0] == u[1] else [2 * q / sum(u) for q in u]  # voxels that aren't square count by their true sides
    for z in sorted(l):
        e = ndimage.distance_transform_edt(mask(l[z], box_of(l[z])), u)
        w = 2 * e[(e > 0) & (e >= ndimage.maximum_filter(e, 5))] - 1
        out.append([z, *(round(float(q), 1) for q in np.percentile(w, (10, 50, 90)))])
    return out


def overlaps(v):
    """Where two different wraps carry the same voxels: slice, the two, how many, and a voxel in the middle of them."""
    with v.lock:
        s = v.S
        w = {i for i, q in s["structures"].items() if q["type"] == "wrap" and not q.get("removed")}
        l = {z: {i: dict(t) for i, t in by.items() if i in w and t} for z, by in s["marks"].items()}
    out = []
    for z, by in sorted(l.items()):
        ids = sorted(by)
        for n, i in enumerate(ids):
            for j in ids[n + 1 :]:
                at = [
                    np.argwhere(bits(by[i][t]) & bits(by[j][t])) + np.array(corner(t)) * 64 for t in by[i].keys() & by[j].keys()
                ]
                at = np.concatenate(at) if at else np.zeros((0, 2), int)
                if len(at):
                    m = at[((at - np.median(at, 0)) ** 2).sum(1).argmin()]
                    out.append(dict(z=z, a=i, b=j, n=len(at), y=int(m[0]), x=int(m[1])))
    return out


def points(v):
    """For the look in 3D: up to 3000 marked voxels of each structure, evenly picked, only from slices somebody marked."""
    with v.lock:
        q = v.S
        s = dict(store.new(), marks={z: {i: dict(t) for i, t in by.items()} for z, by in q["marks"].items()})
        ids = [i for i, q in q["structures"].items() if not q.get("removed")]
    out = {}
    for i in ids:
        p = [np.insert(yx, 0, a, 1) for _, a, _, yx in store.patches(s, i)]
        if p:
            p = np.concatenate(p)
            out[i] = p[:: max(1, len(p) // 3000)].tolist()
    return out


def dots(v, z):
    """The points that lie in one slice of the open size: which collection by its place in about()["points"], y and x in full-size voxels,
    and the wrap number."""
    lo, hi = z * v.f - 0.5, (z + 1) * v.f - 0.5
    return [[i, p[1], p[2], p[3]] for i, c in enumerate(store.collections(v.scan.S)) for p in c["points"] if lo <= p[0] < hi]
