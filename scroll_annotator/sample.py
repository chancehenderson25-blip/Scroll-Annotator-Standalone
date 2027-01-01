"""A small made-up scroll, for a first try and for tests: no network, no scan data.

    python -m scroll_annotator.sample FOLDER

It writes two OME-Zarr volumes of the same size beside each other:
    made-up-scroll.zarr               what a scanner might see: a rolled sheet of two plies, uneven and slowly shifting from slice to slice,
                                      with gaps, one stretch where two wraps touch, and nothing at all outside of the roll
    made-up-scroll-true-wraps.zarr    the truth: for each voxel the number of its wrap, 1 the innermost, 0 where there is no papyrus
The same shape and seed always give the same numbers."""

import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import zarr
from scipy import ndimage

SCAN, TRUTH = "made-up-scroll.zarr", "made-up-scroll-true-wraps.zarr"
SHAPE, UM = (256, 512, 512), 10.0
PITCH = 20.0  # voxels from one wrap to the next
TOUCH = dict(wrap=6, angle=2.2, half=0.3, slices=(60, 150))  # there the gap between this wrap and the next is closed


def wraps(shape):
    """How many whole wraps the roll has."""
    return int(min(shape[1:]) / 2 * 0.93 / PITCH) - 1


def maker(shape, seed=1):
    """A function that gives one slice: what the scanner sees, and the true wrap numbers."""
    d, h, w = shape
    last = wraps(shape)
    r0 = (last + 1) * PITCH
    rows, cols = np.ogrid[:h, :w]
    rows, cols = rows.astype(np.float32), cols.astype(np.float32)
    rng = np.random.default_rng(seed)
    grain = lambda size: (ndimage.gaussian_filter1d(rng.normal(size=size), 1.5, axis=0, mode="wrap") * 38).astype(np.float32)
    up, around = grain((4096, 64)), grain((max(d, 64), 64))
    noise = rng.normal(size=(h + 97, w + 89)).astype(np.float32)  # another part of it for each slice

    def slice_of(z):
        y = rows - np.float32(h / 2 + 5 * np.sin(z / 60))  # the roll leans and drifts along its length
        x = cols - np.float32(w / 2 + 5 * np.cos(z / 85))
        a = np.arctan2(y, x)
        a[a < 0] += np.float32(2 * np.pi)
        r = np.sqrt((y * np.float32(1.03)) ** 2 + (x * np.float32(0.98)) ** 2)
        r *= 1 + (4 * np.sin(3 * a + np.float32(z / 50)) + 3 * np.sin(5 * a - np.float32(z / 70))) / np.float32(
            r0
        )  # and isn't round
        turn = r / np.float32(PITCH) - a / np.float32(2 * np.pi)
        n = np.floor(turn)
        t = turn - n
        along = n + a / np.float32(2 * np.pi)  # the way along the sheet, in turns, without a jump from one wrap to the next
        thick = (
            0.70 + 0.09 * np.sin(5.3 * along + np.float32(z / 90)) + 0.04 * np.sin(23 * along)
        )  # of the pitch: 114 to 166 micrometers
        q = TOUCH
        if q["slices"][0] <= z < q["slices"][1]:
            near = np.clip(1.5 - np.abs(a - q["angle"]) / q["half"], 0, 1) * (n == q["wrap"])
            thick += near * (1 - thick)
        on = (t < thick) & (n >= 1) & (n <= last)
        label = np.where(on, n, 0).astype(np.uint8)
        # two plies: the fibers of the inner one run around the roll, those of the outer one along it
        u = np.minimum(t / thick, 1)
        layer = (u * 5 + n * 7).astype(np.int32) % 64
        fiber = np.where(u < 0.5, around[z][layer], up[(along * 700).astype(np.int32) % 4096, layer])
        apart = (
            30 * np.exp(-(((u - np.float32(0.5)) / np.float32(0.06)) ** 2)) * (0.5 + 0.5 * np.sin(9 * along + np.float32(z / 40)))
        )  # here and there a dark line between the plies
        i, j = z * 31 % 97, z * 53 % 89
        speck = noise[i : i + h, j : j + w]
        v = ndimage.gaussian_filter(np.where(on, 128 + fiber - apart + 8 * speck, 42 + 5 * speck), 0.8, truncate=3)
        v[r > r0 + 1.6 * PITCH] = 0  # masked, as published scans are
        return np.clip(v, 0, 255).round().astype(np.uint8), label

    return slice_of


def smaller(a, truth):
    """The next size: means of 2 x 2 x 2; of wrap numbers every second one."""
    if truth:
        return a[::2, ::2, ::2]
    a = np.pad(a, [(0, n % 2) for n in a.shape], mode="edge")
    return (
        a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, a.shape[2] // 2, 2)
        .mean((1, 3, 5), dtype=np.float32)
        .round()
        .astype(np.uint8)
    )


def write(path, a, name, um, truth=False, levels=4, **more):
    """An OME-Zarr 0.4 volume (zarr 2) with some smaller sizes."""
    g = zarr.open_group(path, mode="w", zarr_format=2)
    for l in range(levels):
        if l:
            a = smaller(a, truth)
        g.create_array(
            str(l),
            shape=a.shape,
            dtype=a.dtype,
            chunks=(128, 128, 128),
            fill_value=0,
            chunk_key_encoding=dict(name="v2", separator="/"),
        )[:] = a
    g.attrs.update(
        dict(
            multiscales=[
                dict(
                    version="0.4",
                    name=name,
                    axes=[dict(name=n, type="space", unit="micrometer") for n in "zyx"],
                    datasets=[
                        dict(
                            path=str(l),
                            coordinateTransformations=[
                                dict(type="scale", scale=[um * 2**l] * 3),
                                dict(type="translation", translation=[0 if truth else um * (2**l - 1) / 2] * 3),
                            ],
                        )
                        for l in range(levels)
                    ],
                )
            ],
            **more,
        )
    )


def make(folder, shape=SHAPE, um=UM, seed=1):
    """Writes both volumes into a folder. Each is made beside its place and moved there when it is whole."""
    os.makedirs(folder, exist_ok=True)
    with ThreadPoolExecutor() as pool:
        l = list(pool.map(maker(shape, seed), range(shape[0])))
    about = dict(made_up=dict(what="A made-up scroll: no scan data", seed=seed, wraps=wraps(shape), touch=TOUCH))
    for name, k, more in ((TRUTH, 1, {"image-label": dict(version="0.4", source=dict(image="../" + SCAN))}), (SCAN, 0, {})):
        half = f"{folder}/{name}.half"
        for old in (half, f"{folder}/{name}"):
            if os.path.isdir(old):
                shutil.rmtree(old)
        write(half, np.stack([q[k] for q in l]), name.removesuffix(".zarr"), um, truth=bool(k), **more, **about)
        os.replace(half, f"{folder}/{name}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python -m scroll_annotator.sample FOLDER")
    make(sys.argv[1])
    print(f"Made {SCAN} and {TRUTH} in {sys.argv[1]}")
