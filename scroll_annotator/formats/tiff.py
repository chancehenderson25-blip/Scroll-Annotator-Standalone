"""Labels as TIFF: a page is a slice, rows are y, columns are x. TIFF has no word for the place in a scan. So one file says it in its
description, for us, and a folder with a file for each slice holds whole slices of the scan, each named by its number."""

import json
import os
import re
import struct
import zlib

import numpy as np
from PIL import Image

from .labels import CantDo

Image.MAX_IMAGE_PIXELS = 1 << 30  # slices of scans are large, and that is no attack


class _Pages:
    """A plain little-endian TIFF, page after page, one strip each, packed with deflate."""

    def __init__(self, path):
        self.f = open(path, "wb")
        self.f.write(b"II*\0" + struct.pack("<I", 0))
        self.link = 4

    def add(self, shape, dtype, packed, text=b"\0"):
        f = self.f
        if f.tell() + len(packed) + len(text) > (1 << 32) - 4096:
            raise CantDo("It gets larger than the 4 GB a TIFF can hold. Take OME-Zarr")
        data = f.tell()
        f.write(packed + b"\0" * (len(packed) % 2))
        t = f.tell()
        f.write(text + b"\0" * (len(text) % 2))
        if len(text) <= 4:
            t = struct.unpack("<I", text.ljust(4, b"\0"))[0]
        h, w = shape
        tags = [
            (254, 4, 1, 2),  # a page of several
            (256, 4, 1, w),
            (257, 4, 1, h),
            (258, 3, 1, 8 * dtype.itemsize),
            (259, 3, 1, 8),  # deflate
            (262, 3, 1, 1),
            (270, 2, len(text), t),
            (273, 4, 1, data),
            (277, 3, 1, 1),
            (278, 4, 1, h),
            (279, 4, 1, len(packed)),
            (339, 3, 1, 1),  # whole numbers from 0
        ]
        at = f.tell()
        f.write(struct.pack("<H", len(tags)) + b"".join(struct.pack("<HHII", *g) for g in tags) + b"\0\0\0\0")
        end = f.tell()
        f.seek(self.link)
        f.write(struct.pack("<I", at))
        f.seek(end)
        self.link = end - 4

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()


def _packed(a):
    return zlib.compress(a.astype(a.dtype.newbyteorder("<")).tobytes(), 5)


def write(path, layer, scan, record):
    """One file: the box around the marks."""
    lo, hi = layer.around()
    size = [b - a for a, b in zip(lo, hi)]
    at = [a + c for a, c in zip(lo, scan.corner)]
    text = (
        json.dumps({"shape": size, "origin_zyx": at, "scroll-annotator": dict(record, first_voxel_zyx=lo)}).encode("ascii")
        + b"\0"
    )
    with _Pages(path) as f:
        for z in range(lo[0], hi[0]):
            f.add(size[1:], layer.dtype, _packed(layer.box([z, *lo[1:]], [z + 1, *hi[1:]])), text if z == lo[0] else b"\0")


def write_stack(folder, layer, scan, record):
    """A file for each slice from the first marked one to the last, as wide and high as the scan, numbered as the scan's
    own files are if it is kept in such."""
    a, b = min(layer.at), max(layer.at) + 1
    if b - a > 20_000:
        raise CantDo("That would be more than 20,000 files. Take OME-Zarr")
    os.makedirs(folder)
    size = layer.shape[1:]
    text = json.dumps({"shape": list(size), "scroll-annotator": dict(record, first_voxel_zyx=[a, 0, 0])}).encode("ascii") + b"\0"
    none = _packed(np.zeros(size, layer.dtype))
    for z in range(a, b):
        with _Pages(os.path.join(folder, f"{z + scan.first:05d}.tif")) as f:
            f.add(size, layer.dtype, _packed(layer.box([z, 0, 0], [z + 1, *size])) if z in layer.at else none, text)


def _page(im):
    a = np.asarray(im)
    if a.ndim != 2 or a.dtype.kind not in "bui":
        raise CantDo("Labels are whole numbers, one for each voxel. This TIFF holds colors or fractions")
    return a


def _said(im):
    t = im.tag_v2.get(270) if hasattr(im, "tag_v2") else None
    try:
        j = json.loads(t)
        return j if isinstance(j, dict) else {}
    except (TypeError, ValueError):
        return {}


def read(path):
    """A file of pages, or a folder of slices named by number: shape, dtype, the place of the first voxel or None, our own record or None,
    and a function that gives one slice."""
    try:
        if os.path.isdir(path):
            files = {}
            for n in os.listdir(path):
                m = re.fullmatch(r"\D*(\d+)\.tiff?", n, re.I | re.A)
                if m and int(m[1]) in files:
                    raise CantDo(f"Two of its files have the number {int(m[1])}")
                if m:
                    files[int(m[1])] = os.path.join(path, n)
            a, b = min(files), max(files)
            if len(files) != b - a + 1:
                raise CantDo(f"Slices are missing: it goes from {a} to {b}, and has {len(files)} files")
            with Image.open(files[a]) as im:
                q, p = _said(im), _page(im)

            def slice_of(i):
                with Image.open(files[a + i]) as im:
                    v = _page(im)
                if v.shape != p.shape:
                    raise CantDo(f"Slice {a + i} has another size than the first")
                return v

            slice_of.close = lambda: None
            return (len(files), *p.shape), p.dtype, [a, None, None], q.get("scroll-annotator"), slice_of
        im = Image.open(path)
        n, q, p = getattr(im, "n_frames", 1), _said(im), _page(im)
    except CantDo:
        raise
    except Exception as e:
        raise CantDo(f"This TIFF can\u2019t be read ({type(e).__name__})") from e
    o = q.get("origin_zyx")
    at = o if isinstance(o, list) and len(o) == 3 and all(isinstance(v, int) for v in o) else None
    if at is None:
        m = re.search(r"(?<!\d)(\d{4,6})_(\d{4,6})_(\d{4,6})(?!\d)", os.path.basename(path), re.A)
        at = [int(v) for v in m.groups()] if m else None  # how the community names its cubes

    def page(i):
        im.seek(i)
        v = _page(im)
        if v.shape != p.shape:
            raise CantDo("Its pages have different sizes")
        return v

    page.close = im.close
    return (n, *p.shape), p.dtype, at, q.get("scroll-annotator"), page
