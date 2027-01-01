"""Labels as OME-Zarr: zarr 2, NGFF 0.4, chunks of 128, zlib. Only chunks with a mark in them are written; the format takes a missing one
for 0."""

import json
import os
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .labels import rgb

C = 128


def halve(a):
    """Half the size, for labels: of each 2 x 2 x 2 the commonest number that isn't 0, the lowest on a tie."""
    n = [s // 2 for s in a.shape]
    b = a.reshape(n[0], 2, n[1], 2, n[2], 2).transpose(0, 2, 4, 1, 3, 5).reshape(-1, 8)
    some = b.any(1)
    b = b[some]
    best, most = np.zeros(len(b), a.dtype), np.zeros(len(b), np.uint8)
    for k in range(8):
        c = ((b == b[:, k : k + 1]) & (b != 0)).sum(1).astype(np.uint8)
        take = (c > most) | ((c == most) & (c > 0) & (b[:, k] < best))
        best[take], most[take] = b[take, k], c[take]
    out = np.zeros(some.shape, a.dtype)
    out[some] = best
    return out.reshape(n)


def _put(path, j):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(j, f, indent=1)


def write(path, layer, scan, record, whole, name):
    """whole: as large as the scan. Else the box around the marks alone, which says where it lies. Scale, units and place are the scan's
    own, word for word: a program that lays one over the other goes by them."""
    lo, hi = ([0, 0, 0], list(layer.shape)) if whole else layer.around()
    size = [b - a for a, b in zip(lo, hi)]
    levels = 1
    while levels < 6 and max(size) >> levels - 1 > 256:
        levels += 1
    dt = layer.dtype.newbyteorder("<").str
    todo, shape, sets, said = layer.chunks(lo, C), size, [], scan.said
    file = lambda n, p: os.path.join(path, str(n), *map(str, p))

    def first(p):
        at = [o + i * C for o, i in zip(lo, p)]
        return layer.box(at, [min(v + C, h) for v, h in zip(at, hi)])

    def next_(n, p):
        a = np.zeros((2 * C,) * 3, layer.dtype)
        for z in (0, 1):
            for y in (0, 1):
                for x in (0, 1):
                    try:
                        with open(file(n - 1, (2 * p[0] + z, 2 * p[1] + y, 2 * p[2] + x)), "rb") as f:
                            b = np.frombuffer(zlib.decompress(f.read()), dt).reshape(C, C, C)
                    except FileNotFoundError:
                        continue
                    a[z * C : z * C + C, y * C : y * C + C, x * C : x * C + C] = b
        return halve(a)

    def one(n, p):
        a = next_(n, p) if n else first(p)
        if not a.any():
            return
        if a.shape != (C, C, C):
            a = np.pad(a, [(0, C - s) for s in a.shape])
        os.makedirs(os.path.dirname(file(n, p)), exist_ok=True)
        with open(file(n, p), "wb") as f:
            f.write(zlib.compress(a.astype(dt).tobytes(), 5))

    with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        for n in range(levels):
            os.makedirs(os.path.join(path, str(n)), exist_ok=True)
            _put(
                os.path.join(path, str(n), ".zarray"),
                dict(
                    zarr_format=2,
                    shape=shape,
                    chunks=[C] * 3,
                    dtype=dt,
                    order="C",
                    fill_value=0,
                    filters=None,
                    compressor=dict(id="zlib", level=5),
                    dimension_separator="/",
                ),
            )
            list(pool.map(one, [n] * len(todo), sorted(todo)))
            f = 1 << n
            sets.append(
                dict(
                    path=str(n),
                    coordinateTransformations=[
                        dict(type="scale", scale=[s * f for s in said["scale"]]),
                        # the middle of a smaller size's first voxel is the middle of the block it was made from
                        dict(
                            type="translation",
                            translation=[t + s * (o + (f - 1) / 2) for t, s, o in zip(said["translation"], said["scale"], lo)],
                        ),
                    ],
                )
            )
            todo, shape = {tuple(v // 2 for v in p) for p in todo}, [(v + 1) // 2 for v in shape]
    _put(os.path.join(path, ".zgroup"), dict(zarr_format=2))
    _put(
        os.path.join(path, ".zattrs"),
        {
            "multiscales": [
                dict(
                    version="0.4",
                    name=name,
                    axes=[dict(name=k, type="space", **({"unit": u} if u else {})) for k, u in zip("zyx", said["units"])],
                    datasets=sets,
                    metadata=dict(downsampling_method="commonest label that isn't 0"),
                )
            ],
            "image-label": dict(
                version="0.4",
                colors=[{"label-value": n, "rgba": [*rgb(q), 255]} for n, q in layer.names.items()],
                properties=[{"label-value": n, "name": q["name"]} for n, q in layer.names.items()],
            ),
            "scroll-annotator": dict(record, first_voxel_zyx=lo),
        },
    )
    um = scan.entry["um"]
    if max(um) - min(um) < 1e-6 * max(
        um
    ):  # the scans of the community say their voxel size here, and it has room for one number only
        _put(
            os.path.join(path, "meta.json"),
            dict(
                type="vol",
                format="zarr",
                name=name,
                uuid=name + ".zarr",
                voxelsize=um[0],
                slices=size[0],
                height=size[1],
                width=size[2],
                min=0,
                max=int(np.iinfo(layer.dtype).max),
            ),
        )
