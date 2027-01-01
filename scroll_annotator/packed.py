"""Read-only reader for local packed scroll slabs and multi-layer `.dat` + `.idx.npy` folders.

Supports:
- Single-slab folders: `slab.ok`, `slab.dat`, `slab.idx.npy` (e.g. `paris4-10192-whole`)
- Multi-layer folders: `<n>.ok`, `<n>.dat`, `<n>.idx.npy` (e.g. `paris4-depths`, `paris4-tip`)

128 slices per layer in 16 x 256 x 256 Blosc-zstd blocks (level 0 raw voxels, levels 2-5
downsampled). Missing layers raise FileNotFoundError so scans.Copy marks them unavailable
(blue stripes) rather than crashing or treating them as empty air.
"""

import functools
import json
import os
import re
import threading

import numpy as np
from numcodecs import Blosc, blosc

D = 16
F = 256
LAYER_SLICES = 128
DEFAULT_H, DEFAULT_W = 7888, 8096
DEFAULT_DEEP = 14376
DEFAULT_UM = [7.91, 7.91, 7.91]

_PACK = Blosc("zstd", 5, 0)
blosc.use_threads = False


def _layer_ids(folder):
    ids = []
    try:
        entries = os.listdir(folder)
    except OSError:
        return ids
    names = set(entries)
    for n in entries:
        if n.endswith(".ok") and n[:-3].isdigit():
            k = n[:-3]
            if f"{k}.dat" in names and f"{k}.idx.npy" in names:
                ids.append(int(k))
    return sorted(ids)


class PackedArray:
    """Array-like read-only interface (shape, dtype, chunks, ndim, store, __getitem__) for scans.Copy."""

    ndim = 3
    dtype = np.dtype(np.uint8)

    def __init__(self, folder, mode, shape, layers=None):
        self.store = folder
        self.mode = mode  # "slab" or "layers"
        self.shape = tuple(int(v) for v in shape)
        self.chunks = (D, F, F)
        self.layers = set(layers or ())
        self._lock = threading.Lock()
        self._files = functools.lru_cache(maxsize=32)(self._open_layer)

    def _open_layer(self, key):
        prefix = os.path.join(self.store, "slab" if key == "slab" else str(key))
        data = np.memmap(prefix + ".dat", np.uint8, "r")
        idx = np.load(prefix + ".idx.npy", mmap_mode="r")
        return data, idx

    def _unpack_block(self, key, b, ty, tx, level=0):
        with self._lock:
            data, idx = self._files(key)
        if level >= idx.shape[0] or b < 0 or b >= idx.shape[1] or ty < 0 or ty >= idx.shape[2] or tx < 0 or tx >= idx.shape[3]:
            return None
        at, size = int(idx[level, b, ty, tx, 0]), int(idx[level, b, ty, tx, 1])
        if size <= 0:
            return None
        return np.frombuffer(_PACK.decode(bytes(data[at : at + size])), np.uint8).reshape(D, F, F)

    def preview(self):
        """Sample uniform depths from the 32x XY reduction when available."""
        hi, h, w = self.shape
        lo = min(self.layers) * LAYER_SLICES if self.layers else 0
        if max(h, w) > F * 32 or hi <= lo:
            return None
        samples = []
        for z in np.linspace(lo, hi-1, min(36, hi-lo)).round().astype(int):
            key, offset = divmod(int(z), LAYER_SLICES) if self.layers else ("slab", int(z))
            if self.layers and key not in self.layers:
                return None
            block = self._unpack_block(key, offset // D, 0, 0, level=5)
            if block is None:
                return None
            samples.append(block[offset % D, :(h+31)//32, :(w+31)//32].copy())
        return np.stack(samples), [(hi-lo)/len(samples), 32, 32]

    def __getitem__(self, box):
        zs, ys, xs = box
        z0, z1, _ = zs.indices(self.shape[0])
        y0, y1, _ = ys.indices(self.shape[1])
        x0, x1, _ = xs.indices(self.shape[2])
        out = np.zeros((max(0, z1 - z0), max(0, y1 - y0), max(0, x1 - x0)), np.uint8)
        if not out.size:
            return out

        ty0, ty1 = y0 // F, (y1 - 1) // F + 1
        tx0, tx1 = x0 // F, (x1 - 1) // F + 1

        if self.mode == "slab":
            b0, b1 = z0 // D, (z1 - 1) // D + 1
            for b in range(b0, b1):
                bz0, bz1 = max(z0, b * D), min(z1, (b + 1) * D)
                for ty in range(ty0, ty1):
                    by0, by1 = max(y0, ty * F), min(y1, (ty + 1) * F)
                    for tx in range(tx0, tx1):
                        bx0, bx1 = max(x0, tx * F), min(x1, (tx + 1) * F)
                        q = self._unpack_block("slab", b, ty, tx)
                        if q is not None:
                            out[bz0 - z0 : bz1 - z0, by0 - y0 : by1 - y0, bx0 - x0 : bx1 - x0] = q[
                                bz0 - b * D : bz1 - b * D, by0 - ty * F : by1 - ty * F, bx0 - tx * F : bx1 - tx * F
                            ]
            return out

        # Multi-layer mode: check that every touched layer exists on disk
        l0, l1 = z0 // LAYER_SLICES, (z1 - 1) // LAYER_SLICES + 1
        for lay in range(l0, l1):
            if lay not in self.layers:
                raise FileNotFoundError(f"packed layer {lay} (slices {lay * LAYER_SLICES}..{(lay + 1) * LAYER_SLICES - 1}) is not present")
            lz0, lz1 = max(z0, lay * LAYER_SLICES), min(z1, (lay + 1) * LAYER_SLICES)
            rel0, rel1 = lz0 - lay * LAYER_SLICES, lz1 - lay * LAYER_SLICES
            for b in range(rel0 // D, (rel1 - 1) // D + 1):
                bz0 = max(lz0, lay * LAYER_SLICES + b * D)
                bz1 = min(lz1, lay * LAYER_SLICES + (b + 1) * D)
                for ty in range(ty0, ty1):
                    by0, by1 = max(y0, ty * F), min(y1, (ty + 1) * F)
                    for tx in range(tx0, tx1):
                        bx0, bx1 = max(x0, tx * F), min(x1, (tx + 1) * F)
                        q = self._unpack_block(lay, b, ty, tx)
                        if q is not None:
                            out[bz0 - z0 : bz1 - z0, by0 - y0 : by1 - y0, bx0 - x0 : bx1 - x0] = q[
                                bz0 - (lay * LAYER_SLICES + b * D) : bz1 - (lay * LAYER_SLICES + b * D),
                                by0 - ty * F : by1 - ty * F,
                                bx0 - tx * F : bx1 - tx * F,
                            ]
        return out


def look_into(folder):
    """Inspect `folder` for a single packed slab or multi-layer packed scroll. Returns dict or None."""
    if not os.path.isdir(folder):
        return None
    slab_ok = os.path.join(folder, "slab.ok")
    if (
        os.path.exists(slab_ok)
        and os.path.exists(os.path.join(folder, "slab.dat"))
        and os.path.exists(os.path.join(folder, "slab.idx.npy"))
    ):
        with open(slab_ok, encoding="utf8") as f:
            meta = json.load(f)
        shape = tuple(int(v) for v in meta["shape"])
        um = [float(v) for v in meta["voxel_um"]] if isinstance(meta.get("voxel_um"), list) and len(meta["voxel_um"]) == 3 else list(DEFAULT_UM)
        m = re.search(r"(\d{4,5})", os.path.basename(folder.rstrip("/\\")))
        corner = int(m.group(1)) if m else 0
        return dict(array=PackedArray(folder, "slab", shape), um=um, corner=corner, layers=[])

    layers = _layer_ids(folder)
    if not layers:
        return None
    sample_idx = np.load(os.path.join(folder, f"{layers[0]}.idx.npy"), mmap_mode="r")
    ny, nx = int(sample_idx.shape[2]), int(sample_idx.shape[3])
    h = DEFAULT_H if ny == 31 else ny * F
    w = DEFAULT_W if nx == 32 else nx * F
    top_z = (layers[-1] + 1) * LAYER_SLICES
    depth = min(DEFAULT_DEEP, top_z) if (h, w) == (DEFAULT_H, DEFAULT_W) and layers[-1] * LAYER_SLICES < DEFAULT_DEEP else top_z
    return dict(
        array=PackedArray(folder, "layers", (depth, h, w), layers=layers),
        um=list(DEFAULT_UM),
        corner=0,
        layers=layers,
    )
