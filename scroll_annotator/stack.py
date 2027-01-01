"""A scan kept as a folder of TIFF pictures, one a slice, read as if it were an array: shape and chunks, and a box of numbers by a[...].

The files' numbers give the order. A plain picture (not packed) is read only where it is needed; of a packed one the whole slice is
unpacked, and kept among the other unpacked pieces of scans."""

import math
import os
import re
import threading

import numpy as np
from PIL import Image

from . import scans
from .formats import tiff  # noqa: F401  (it lets Pillow open pictures as large as slices of scans)

PIECE = 512


class Wrong(ValueError):
    """These pictures are no scan; the message is for the page."""


def files(folder):
    """The numbered TIFFs of a folder in their order, the first number and the step from one to the next; None if there are none."""
    by = {}
    for n in os.listdir(folder):
        m = re.fullmatch(r"(?!\.)(.*?)(\d+)\.tiff?", n, re.I | re.A)
        if m:
            by.setdefault(m[1], []).append((int(m[2]), n))
    if not by:
        return None
    if len(by) > 1:
        a, b = sorted(by)[:2]
        raise Wrong(
            f"The TIFFs in this folder have different names, such as {by[a][0][1]} and {by[b][0][1]}. A scan is one row of them"
        )
    l = sorted(*by.values())
    steps = [b[0] - a[0] for a, b in zip(l, l[1:])]
    step = min(steps, default=1)
    if not step:
        raise Wrong(f"Two of its files have the number {l[steps.index(0)][0]}")
    if max(steps, default=1) != step:
        i = next(i for i, s in enumerate(steps) if s != step)
        raise Wrong(f"Slices are missing: after {l[i][1]} comes {l[i + 1][1]}")
    return [n for _, n in l], l[0][0], step


class Stack:
    ndim = 3

    def __init__(self, folder, names):
        self.store = folder
        self.names = names
        self.number = next(scans._number)
        self.plain = {}  # slice -> where its numbers begin in the file, or None if they can't be taken as they lie there
        self.gates = [threading.Lock() for _ in range(4)]  # so many slices are unpacked at once, and none twice
        with self._open(0) as im:
            if getattr(im, "n_frames", 1) > 1:
                raise Wrong(f"{names[0]} holds several pictures. A scan has a file for each slice")
            size, self.dtype = self._kind(im)
        self.shape = (len(names), *size)
        self.chunks = (1, PIECE, PIECE)

    def _open(self, z):
        return Image.open(os.path.join(self.store, self.names[z]), formats=["TIFF"])

    @staticmethod
    def _kind(im):
        """Height and width, and the kind of its numbers."""
        t = im.tag_v2
        bits, signed = set(t.get(258, (1,))), t.get(339, (1,))[0]
        # numbers with a table of colors: a scan if it is a table of grays that rise; the numbers themselves count
        table = t.get(320, ())
        n = len(table) // 3
        gray = (
            n == 256 and table[:n] == table[n : 2 * n] == table[2 * n :] and table[n // 4] < table[n // 2] < table[3 * n // 4]
        )
        if im.mode not in ("P" if gray else "L", "L", "I;16", "I;16B", "I") or bits not in ({8}, {16}) or signed not in (1, 2):
            raise Wrong(
                "A slice has to be a gray picture of 8 or 16 bits. These hold colors, fractions, or another number of bits"
            )
        if bits == {16} and t.get(262) == 0:
            raise Wrong("In these pictures 0 is white. This app reads those where 0 is black")
        return (im.height, im.width), np.dtype("i2" if signed == 2 else "u1" if bits == {8} else "u2")

    def _begins(self, im):
        """Where the numbers begin, if the picture lies in the file as it is: not packed, in one run, 0 as black."""
        t = im.tag_v2
        if t.get(259, 1) != 1 or t.get(262) not in (1, 3) or 273 not in t or t.get(274, 1) != 1:
            return None
        at, rows = t[273], t.get(278, im.height)
        run = rows * im.width * self.dtype.itemsize
        if any(b - a != run for a, b in zip(at, at[1:])):
            return None
        return at[0], self.dtype.newbyteorder("<" if t.prefix == b"II" else ">")

    def _slice(self, z, ys, xs):
        """A part of one slice. Whatever is wrong with its file raises: such a place couldn't be read."""
        path = os.path.join(self.store, self.names[z])
        if z not in self.plain:
            with self._open(z) as im:
                if self._kind(im) != (self.shape[1:], self.dtype):
                    raise ValueError(f"{self.names[z]} has another size or kind than {self.names[0]}")
                self.plain[z] = self._begins(im)
        if self.plain[z]:
            at, kind = self.plain[z]
            if os.path.getsize(path) < at + math.prod(self.shape[1:]) * kind.itemsize:
                raise ValueError(f"{self.names[z]} is cut short")
            return np.array(np.memmap(path, kind, "r", at, self.shape[1:])[ys, xs], self.dtype)
        k = (self.number, "slice", z)
        with self.gates[z % len(self.gates)]:
            a = scans.KEPT.get(k)
            if a is None:
                with self._open(z) as im:
                    a = np.asarray(im).astype(self.dtype)
                scans.KEPT.put(k, a)
        return a[ys, xs].copy()

    def __getitem__(self, box):
        zs, ys, xs = box
        return np.stack([self._slice(z, ys, xs) for z in range(*zs.indices(self.shape[0]))])


def look_into(folder):
    """The stack in a folder, with what is to be said of it, or None if there is none in it."""
    found = files(folder)
    if not found:
        return None
    names, first, step = found
    try:
        a = Stack(folder, names)
    except Wrong:
        raise
    except Exception as e:
        raise Wrong(f"{names[0]} can\u2019t be read as a TIFF ({type(e).__name__})") from e
    # Numbers from 0 or 1 on count this scan. A row that begins later is a part of a larger one, and says so by its numbers
    corner = first if step == 1 and first > 1 else 0
    return dict(array=a, corner=corner, first=first if step == 1 else 0, files=[names[0], names[-1]])


def middle(a, n=9):
    """Some of its middle, to find black and white by: a few slices, as each is a file of its own."""
    d, h, w = a.shape
    return a[
        slice(d // 4, max(d // 4 + 1, d - d // 4), max(1, math.ceil(d / 2 / n))),
        slice(max(0, h // 2 - 256), h // 2 + 256),
        slice(max(0, w // 2 - 256), w // 2 + 256),
    ]
