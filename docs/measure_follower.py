"""How long does Follow stay on the right wrap? Measured on the made-up scroll, where the number of the wrap at every voxel is known. The
numbers in docs/follower.md come from here.

    python docs/measure_follower.py fives | ones | line | between | jump

fives     each whole wrap, traced perfectly once on slice 5, is carried on five slices at a time to slice 255. Every suggestion is kept as
          it comes, and the next one starts from it: nobody corrects anything
ones      the same from slice 5 to 85, one slice at a time, for three of the wraps: the innermost, one that touches the
          next, and the outermost
line      as fives, but the first trace is only a line of up to 5 voxels along the middle of the wrap, a quarter of it
between   Suggest, in the middle between two perfect traces 10 to 200 slices apart
jump      one look at a time: slice 5 against the same slice moved sideways by 3 to 20 voxels

Of a trace's voxels: `right` lie on its own wrap, `other` on another one, the rest on no papyrus. `covered` is the share of the true wrap
that the trace covers. A wrap counts as lost from the first slice on where more than 10 in 100 of the voxels lie on another wrap."""

import os
import sys
import threading
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from scipy import ndimage

from scroll_annotator import follow, sample
from scroll_annotator.store import box_of, mask

FIRST, LOST = 5, 0.10
JOBS = min(4, os.cpu_count())
WRAPS = range(1, sample.wraps(sample.SHAPE) + 1)


class View:
    """The made-up scroll as the helpers see a scan, each slice made when it is asked for."""

    b = 0

    def __init__(self):
        self.S, self.lock, self.make, self.kept = dict(marks={}), threading.Lock(), sample.maker(sample.SHAPE), {}

    def slice(self, z):
        if z not in self.kept:
            self.kept = {k: v for k, v in self.kept.items() if abs(k - z) < 10} | {z: self.make(z)}
        return self.kept[z]

    def patch(self, z, y0, y1, x0, x1, near=None):
        a = self.slice(z)[0]
        p = max(0, -y0, -x0, y1 - a.shape[0], x1 - a.shape[1])
        return np.pad(a, p)[y0 + p : y1 + p, x0 + p : x1 + p]


def score(view, tiles, z, w):
    true = view.slice(z)[1]
    m = np.zeros(true.shape, bool)
    if tiles:
        box = box_of(tiles)
        a, (h, k) = mask(tiles, box), true.shape
        y, x = np.nonzero(a)
        y, x = y + box[0] * 64, x + box[1] * 64
        on = (y >= 0) & (x >= 0) & (y < h) & (x < k)
        m[y[on], x[on]] = True
    n, right = max(1, int(m.sum())), int((m & (true == w)).sum())
    return right / n, int((m & (true != w) & (true > 0)).sum()) / n, right / int((true == w).sum())


def middle(m):
    """A line of up to 5 voxels along the middle of a band."""
    e = ndimage.distance_transform_edt(m)
    ridge = m & (e >= ndimage.maximum_filter(e, 5)) & (e > 3)
    return ndimage.binary_dilation(ridge, ndimage.generate_binary_structure(2, 1), 2) & m


def chain(job):
    """One wrap, carried on and on: slice -> right, other, covered, likeness."""
    w, by, last, line = job
    v, out = View(), {}
    m = v.slice(FIRST)[1] == w
    v.S["marks"][FIRST] = {"w": follow.pack_tiles(middle(m) if line else m, 0, 0)}
    out[FIRST] = (*score(v, v.S["marks"][FIRST]["w"], FIRST, w), 1.0)
    for z in range(FIRST + by, last + 1, by):
        a = follow.follow(v, "w", z)
        if "why" in a:
            break
        v.S["marks"] = {z: {"w": a["tiles"]}}
        out[z] = (*score(v, a["tiles"], z, w), a["sure"])
    return w, out


def between(job):
    w, gap = job
    v, a = View(), FIRST + 20
    for z in (a, a + gap):
        v.S["marks"][z] = {"w": follow.pack_tiles(v.slice(z)[1] == w, 0, 0)}
    s = follow.suggest(v, "w", a + gap // 2)
    return gap, score(v, s.get("tiles"), a + gap // 2, w)


def jump(job):
    """Slice 5 and, as the next one, the same slice moved."""
    w, by = job
    a, true = sample.maker(sample.SHAPE)(FIRST)
    v = View()
    v.kept = {FIRST: (a, true), FIRST + 1: (np.roll(a, by, 1), np.roll(true, by, 1))}
    v.S["marks"][FIRST] = {"w": follow.pack_tiles(true == w, 0, 0)}
    r = follow.follow(v, "w", FIRST + 1)
    return by, (*score(v, r.get("tiles"), FIRST + 1, w), r.get("sure", 0))


def main(what):
    if what == "jump":
        ways = (3, 6, 9, 10, 12, 15, 20)
        with ProcessPoolExecutor(JOBS) as pool:
            l = list(pool.map(jump, [(w, d) for d in ways for w in WRAPS]))
        print("moved   right  other  covered  likeness   (percent and likeness, mean of the wraps)")
        for d in ways:
            q = np.array([s for k, s in l if k == d]).mean(0)
            print(f"{d:5}   {q[0] * 100:5.1f}  {q[1] * 100:5.1f}  {q[2] * 100:7.1f}  {q[3]:8.2f}")
        return
    if what == "between":
        gaps = (10, 20, 40, 60, 100, 200)
        with ProcessPoolExecutor(JOBS) as pool:
            l = list(pool.map(between, [(w, g) for g in gaps for w in WRAPS]))
        print("apart   right  other  covered   worst wrap: right  other  covered   (percent, mean of the wraps)")
        for g in gaps:
            q = np.array([s for k, s in l if k == g]) * 100
            print(
                f"{g:5}   {q[:, 0].mean():5.1f}  {q[:, 1].mean():5.1f}  {q[:, 2].mean():7.1f}   {q[:, 0].min():17.1f}  {q[:, 1].max():5.1f}  {q[:, 2].min():7.1f}"
            )
        return
    by, last, which = dict(fives=(5, 255, WRAPS), ones=(1, 85, (1, 6, 10)), line=(5, 255, WRAPS))[what]
    with ProcessPoolExecutor(JOBS) as pool:
        l = list(pool.map(chain, [(w, by, last, what == "line") for w in which]))
    show = [z for z in range(FIRST, last + 1, by) if (z - FIRST) % (10 if last < 100 else 25) == 0]
    for k, name in enumerate(("right", "other", "covered")):
        print(f"\n{name}, percent\nwrap  slice" + "".join(f"{z:6}" for z in show))
        for w, out in l:
            print(f"{w:4}       " + "".join(f"{out[z][k] * 100:6.1f}" if z in out else "     -" for z in show))
    print("\nwrap  lost from slice  slices carried before   likeness: lowest while right   lowest after")
    for w, out in l:
        z = next((z for z in out if out[z][1] > LOST), None)
        ok = [out[k][3] for k in out if z is None or k < z]
        bad = [] if z is None else [out[k][3] for k in out if k >= z]
        print(f"{w:4}  {z or 'never':>15}  {(z or max(out) + by) - by - FIRST:21}   {min(ok):29}   {min(bad, default='-'):>12}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("fives", "ones", "line", "between", "jump"):
        sys.exit(__doc__)
    main(sys.argv[1])
