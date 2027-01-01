"""Surfaces to look at over the scan: tifxyz, the form VC3D and the spiral fit keep a sheet in. Nothing here touches a mark.

A folder with x.tif, y.tif and z.tif, pictures of the same size. A pixel is a point of the sheet, its three numbers the place in voxels of
the scan, a whole number a voxel's middle. No point: one of the three is below 0 or no number, or mask.tif has 0 there. Neighbours in the
pictures are neighbours on the sheet, so four of them span a piece of it."""

import hashlib
import json
import os

import numpy as np
from PIL import Image

from .formats import tiff  # noqa: F401  (it lets Pillow open pictures this large)
from .formats.labels import CantDo

MOST = 50_000_000  # points
COLORS = ("#ff5ad6", "#5affc8", "#ffd23c", "#7aa8ff", "#ff8a3c", "#c8ff5a")


def clean(path):
    a = str(path or "").strip().strip("\"'").strip()
    if not a:
        raise CantDo("Give the folder of a surface")
    if "://" in a:
        raise CantDo("A surface is opened from a folder on the computer that runs the app. Download it first")
    a = os.path.abspath(os.path.expanduser(a))
    if not os.path.exists(a):
        raise CantDo("There is no such folder on the computer that runs the app")
    if not os.path.isdir(a) or not all(os.path.isfile(f"{a}/{n}.tif") for n in "xyz"):
        raise CantDo("A tifxyz surface is a folder with x.tif, y.tif, z.tif and meta.json. This isn\u2019t one")
    return a


def _picture(folder, name):
    with Image.open(f"{folder}/{name}", formats=["TIFF"]) as im:
        if im.width * im.height > MOST * (1 if name != "mask.tif" else 16):
            raise CantDo(f"{name} has more than {MOST:,} points: too large for this app")
        return np.asarray(im)


class Surface:
    def __init__(self, folder, corner=(0, 0, 0)):
        """`corner`: the first voxel of the scan it is laid over, when that was cut out of a larger one."""
        name = os.path.basename(folder.rstrip("/\\"))
        try:
            if os.path.isfile(folder + "/meta.json"):
                with open(folder + "/meta.json", encoding="utf8") as f:
                    said = json.load(f).get("format", "tifxyz")
                if said != "tifxyz":
                    raise CantDo(f"Its meta.json says that it is in another form: {str(said)[:40]}")
            p = [_picture(folder, n + ".tif") for n in "zyx"]
            if any(a.ndim != 2 or a.shape != p[0].shape for a in p) or min(p[0].shape) < 2:
                raise CantDo("x.tif, y.tif and z.tif have to be gray pictures of the same size, two points wide or more")
            p = [a.astype(np.float32) for a in p]
            there = np.logical_and.reduce([np.isfinite(a) & (a >= 0) for a in p])
            if os.path.isfile(folder + "/mask.tif"):
                m = _picture(folder, "mask.tif")
                m = m if m.ndim == 2 else m[..., 0]
                (h, w), (y, x) = there.shape, m.shape
                if y % h or x % w:
                    raise CantDo("Its mask.tif doesn\u2019t fit the size of x.tif")
                there &= (m != 0).reshape(h, y // h, w, x // w).all((1, 3))
        except CantDo:
            raise
        except Exception as e:  # whatever is wrong with a file
            raise CantDo(f"The surface {name} can\u2019t be read ({type(e).__name__})") from e
        self.p = [a - c for a, c in zip(p, corner)]
        self.there = there
        # the lowest and the highest slice of each piece between four points; one that lacks a point is on none
        q = np.where(there, self.p[0], np.nan)
        q = np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]])
        self.lo, self.hi = q.min(0), q.max(0)
        self.n = int(there.sum())
        if np.isnan(self.lo).all():
            raise CantDo("There is no piece of a sheet in it: no four points side by side")
        self.slices = [int(np.floor(np.nanmin(self.lo))) + 1, int(np.floor(np.nanmax(self.hi)))]

    def lines(self, z):
        """Where it cuts the plane z: rows of y, x, y, x, a short straight line each."""
        r, c = np.nonzero((self.lo < z) & (self.hi >= z))
        rows, cols = np.stack([r, r, r + 1, r + 1]), np.stack([c, c + 1, c + 1, c])  # the four points, round about
        zz, yy, xx = (a[rows, cols].astype(np.float64) for a in self.p)
        up = zz >= z
        cut = up != np.roll(up, -1, 0)  # the side from each point to the next one
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (z - zz) / (np.roll(zz, -1, 0) - zz)
            at = np.stack([a + t * (np.roll(a, -1, 0) - a) for a in (yy, xx)], -1)
        n = np.arange(len(r))
        two = cut.sum(0) == 2
        a = np.argmax(cut, 0)
        b = 3 - np.argmax(cut[::-1], 0)
        out = [np.concatenate([at[a, n], at[b, n]], 1)[two]]
        # cut on all four sides: the middle says which two corners hang together
        with_first = up[0] == (zz.mean(0) >= z)
        for i, j, on in ((0, 1, with_first), (2, 3, with_first), (3, 0, ~with_first), (1, 2, ~with_first)):
            out.append(np.concatenate([at[i], at[j]], 1)[~two & on])
        return np.concatenate(out)


def told(folder, scan):
    """A surface, read and held against a scan: itself, and what the shelf keeps of it."""
    s = Surface(folder, scan.corner)
    shape = scan.entry["shape"]
    inside = s.there & np.logical_and.reduce([(a >= -0.5) & (a <= n - 0.5) for a, n in zip(s.p, shape)])
    n = int(inside.sum())
    if not n:
        span = ", ".join(f"{k} {a[s.there].min():.0f} to {a[s.there].max():.0f}" for k, a in zip("zyx", s.p))
        raise CantDo(
            f"No point of it lies in this scan. It goes over {span}; the scan has {' x '.join(map(str, shape))} voxels. Was it made on another scan?"
        )
    a, b = max(0, s.slices[0]), min(shape[0] - 1, s.slices[1])
    name = os.path.basename(folder.rstrip("/\\"))
    name = name[:-7] if name.lower().endswith(".tifxyz") else name
    e = dict(
        id=hashlib.sha256(folder.encode()).hexdigest()[:12],
        name=name[:120],
        address=folder,
        slices=[a, b],
    )
    zs, ys, xs = (q[inside] for q in s.p)
    i = np.argmin(np.abs(zs - np.median(zs)))
    return s, e, dict(points=s.n, outside=s.n - n, at=[int(min(b, max(a, round(float(zs[i]))))), float(ys[i]), float(xs[i])])
