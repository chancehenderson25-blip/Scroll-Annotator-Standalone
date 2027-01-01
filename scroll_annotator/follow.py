"""Helpers that carry a trace on: the page asks for one by name, <name>/<structure>/<slice>, and shows what comes as a suggestion that a
person keeps, shifts or drops. A helper takes (view, structure, slice) and gives dict(tiles=..., a=slice it came from, ...) or
dict(why=...). Nothing here writes a mark. The page shows the buttons of those that are listed in HELPERS: "follow" and "suggest" are the
two it knows. docs/follower.md says how they work and where they fail."""

import numpy as np
from scipy import ndimage

from .store import T, box_of, mask, pack

EVERY = 5  # slices at most between two pictures that are held against each other


def traces(v, i):
    """The slices with a trace of this structure, and its tiles there."""
    with v.lock:
        return {z: dict(by[i]) for z, by in v.S["marks"].items() if by.get(i)}


def pack_tiles(m, oy, ox):
    """A mask whose corner is the voxel oy, ox (multiples of 64) as tiles."""
    out = {}
    for y in range(0, m.shape[0], T):
        for x in range(0, m.shape[1], T):
            q = m[y : y + T, x : x + T]
            if q.any():
                out[f"{(oy + y) // T},{(ox + x) // T}"] = pack(q)
    return out


def suggest(v, i, z):
    """A trace between the nearest two, before and after: the shape in between by the way distances from the edge go. The scan is not
    looked at."""
    l = traces(v, i)
    a, b = max((k for k in l if k < z), default=None), min((k for k in l if k > z), default=None)
    if z in l:
        return dict(why="This slice already has a trace of it")
    if a is None or b is None:
        return dict(why="It needs a trace on a slice before and on one after")
    if b - a > 200:
        return dict(why=f"The two nearest traces are {(b - a) << v.b} slices apart: too far to guess between")
    box = box_of(l[a], l[b])
    if (box[2] - box[0]) * (box[3] - box[1]) > 4000:
        return dict(why="The traces are too large to work between")
    d = [ndimage.distance_transform_edt(m) - ndimage.distance_transform_edt(~m) for m in (mask(l[a], box), mask(l[b], box))]
    w = (z - a) / (b - a)
    out = pack_tiles(d[0] * (1 - w) + d[1] * w > 0, box[0] * T, box[1] * T)
    return dict(tiles=out, a=a, b=b) if out else dict(why="The two traces lie too far apart sideways: nothing in between")


def step(a, b, m, R=9, P=20):
    """Carries a mask from picture a to picture b: small squares around the trace are looked for in b, their shifts smoothed over the
    neighbors, and the mask bent so. Also how alike the squares were."""
    ys, xs = np.nonzero(m)
    cell = np.unique((ys // 24) * 100000 + xs // 24, return_inverse=True)[1]
    n = np.bincount(cell)
    py, px = (np.bincount(cell, ys) / n).astype(int), (np.bincount(cell, xs) / n).astype(int)
    ok = (py >= P + R) & (px >= P + R) & (py < m.shape[0] - P - R) & (px < m.shape[1] - P - R)
    py, px = py[ok], px[ok]
    if len(py) > 300:
        k = np.linspace(0, len(py) - 1, 300).astype(int)
        py, px = py[k], px[k]
    if not len(py):
        return m, 0.0, 0.0
    d, w = [], []
    for y, x in zip(py, px):
        t = a[y - P : y + P + 1, x - P : x + P + 1]
        if t.max() == t.min():  # masked air, one even number: nothing to look for, so no shift and no weight
            d.append((0, 0))
            w.append(0.0)
            continue
        t = t - t.mean()
        s = np.lib.stride_tricks.sliding_window_view(b[y - P - R : y + P + R + 1, x - P - R : x + P + R + 1], t.shape)
        c = np.einsum("ijkl,kl->ij", s, t) / (np.sqrt((t * t).sum()) * np.maximum(1e-3, s.std((2, 3)) * t.shape[0]))
        i, j = np.unravel_index(c.argmax(), c.shape)
        d.append((i - R, j - R))
        w.append(max(0.0, c[i, j]))
    d, w = np.array(d, float), np.array(w)
    near = (py[:, None] - py[None]) ** 2 + (px[:, None] - px[None]) ** 2 < 90**2
    med = np.array([np.median(d[r], 0) for r in near])
    d = np.where(np.abs(d - med).max(1, keepdims=True) > 3, med, d)  # one that goes its own way goes with its neighbors
    q = np.zeros((3,) + m.shape, np.float32)
    np.add.at(q[0], (py, px), w * w + 0.01)
    np.add.at(q[1], (py, px), (w * w + 0.01) * d[:, 0])
    np.add.at(q[2], (py, px), (w * w + 0.01) * d[:, 1])
    q = np.stack([ndimage.gaussian_filter(p, 28, truncate=5) for p in q])
    u = np.maximum(q[0], 1e-12)
    gy, gx = np.mgrid[: m.shape[0], : m.shape[1]].astype(np.float32)
    return (
        ndimage.map_coordinates(m.astype(np.float32), [gy - q[1] / u, gx - q[2] / u], order=1) > 0.5,
        float(np.median(w)),
        float(np.hypot(d[:, 0], d[:, 1]).max()) if len(d) else 0.0,
    )


def follow(v, i, z):
    """The nearest trace, carried to this slice by looking at the scan, at most five slices at a time."""
    l = traces(v, i)
    if z in l:
        return dict(why="This slice already has a trace of it")
    a = min(l, key=lambda k: abs(k - z), default=None)
    if a is None:
        return dict(why="There is no trace of it yet to follow")
    if abs(a - z) > 60:
        return dict(why=f"The nearest trace is {abs(a - z) << v.b} slices away: too far to follow")
    box = box_of(l[a])
    if (box[2] - box[0]) * (box[3] - box[1]) > 1500:
        return dict(why="The trace is too large to follow at once")
    m = mask(l[a], box)

    def see(c):
        """A slice around the trace. It stops where something the squares need couldn't be read: half a square and its search (29), the
        blur (4), and a square's middle, which can lie 23 beside the trace."""
        near = ndimage.maximum_filter(m, 2 * (29 + 4 + 23) + 1)
        return ndimage.gaussian_filter(v.patch(c, box[0] * T, box[2] * T, box[1] * T, box[3] * T, near).astype(np.float32), 1)

    n = -(-abs(z - a) // EVERY)
    zs = [a + round((z - a) * j / n) for j in range(n + 1)]
    sure = 1.0
    shift_max = 0.0
    prev_img = see(zs[0])
    src_mean = float(prev_img[m].mean()) if m.any() else 0.0
    for c in zs[1:]:
        cur_img = see(c)
        m, q, sh = step(prev_img, cur_img, m)
        sure = min(sure, q)
        shift_max = max(shift_max, sh)
        prev_img = cur_img
    dst_mean = float(prev_img[m].mean()) if m.any() else 0.0
    intensity_ratio = round(dst_mean / max(src_mean, 1.0), 2) if src_mean > 1.0 else 1.0
    ys, xs = np.nonzero(m)
    b_info = getattr(v, "B", None) or {}
    vh, vw = b_info.get("h"), b_info.get("w")
    if len(ys) and vh and vw:
        gy_abs, gx_abs = ys + box[0] * T, xs + box[1] * T
        near_edge = (gy_abs < 30) | (gx_abs < 30) | (gy_abs >= vh - 30) | (gx_abs >= vw - 30)
        edge_frac = round(float(near_edge.mean()), 2)
    else:
        edge_frac = 0.0
    reasons = []
    if intensity_ratio < 0.85:
        reasons.append(f"brightness dropped {round((1 - intensity_ratio) * 100)}% (may have slipped into gap)")
    if shift_max > 6.0:
        reasons.append(f"large shift ({shift_max:.1f} px)")
    if edge_frac > 0.1:
        reasons.append("near scan edge")
    out = pack_tiles(m, box[0] * T, box[1] * T)
    if not out:
        return dict(why="The trace was lost on the way")
    return dict(
        tiles=out,
        a=a,
        sure=round(sure, 2),
        shift_max=round(shift_max, 1),
        intensity_ratio=intensity_ratio,
        edge_frac=edge_frac,
        drift_warn=bool(reasons),
        drift_why="; ".join(reasons),
    )


HELPERS = dict(follow=follow, suggest=suggest)
