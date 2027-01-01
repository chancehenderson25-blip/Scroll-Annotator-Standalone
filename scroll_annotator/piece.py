"""A small piece of a real scan, for whoever has none at hand. It is fetched only when a person asks for it, straight from where the
Vesuvius Challenge publishes it. No scan data comes with this app."""

import hashlib
import json
import os
import shutil
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import zarr

VOLUME = "20250804134230"
ADDRESS = f"https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0814/volumes/{VOLUME}-9.362um-1.2m-113keV-masked.zarr"
CORNER, SHAPE, C, UM = (7168, 2944, 4736), (128, 512, 512), 128, 9.362
SUM = "c762ef9a823217f831d2f9126b9cd850d58994476ac0701bb1b30023da8a1398"
NAME = "PHerc-814-piece.zarr"
ABOUT = dict(
    title="A small piece of a real scan: PHerc. 814",
    what="128 slices of 512 x 512 voxels of 9.362 \u00b5m, from the outer edge of the roll. About 34 MB, fetched from the Vesuvius Challenge\u2019s public store.",
    license="CC BY-NC 4.0",
    license_url="https://creativecommons.org/licenses/by-nc/4.0/",
    terms="You may share and change it if you name the source, link the license and say what you changed, and not for commercial purposes. That goes for pictures of it too. It isn\u2019t under this app\u2019s license.",
    credit="Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Pr\u00e0, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. Vesuvius Challenge - CT Scans of Herculaneum Papyri. Vesuvius Challenge.",
    credit_url="https://scrollprize.org/data",
    volume=f"PHerc. 814, volume {VOLUME}",
    address=ADDRESS,
)


class NotFetched(OSError):
    """The message is for the page."""


def _get(path):
    q = urllib.request.Request(f"{ADDRESS}/{path}", headers={"User-Agent": "scroll-annotator"})
    with urllib.request.urlopen(q, timeout=60) as r:
        return r.read(C**3 + 1)


def fetch(folder, get=_get):
    """Fetches it into this folder, looks whether it is the very piece that is meant, and puts it down as an OME-Zarr of its own that says
    where in the scan it was cut out."""
    to = os.path.join(folder, NAME)
    if os.path.isdir(to):
        return to
    first = [o // C for o in CORNER]
    todo = [(first[0], first[1] + y, first[2] + x) for y in range(SHAPE[1] // C) for x in range(SHAPE[2] // C)]
    try:
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(lambda p: get("0/%d/%d/%d" % p), todo))
    except (OSError, urllib.error.URLError) as e:
        raise NotFetched(
            f"The piece couldn\u2019t be fetched ({getattr(e, 'reason', None) or e}). Is there a way to the internet?"
        ) from e
    a = np.zeros(SHAPE, np.uint8)
    if any(len(b) != C**3 for b in got):
        raise NotFetched("What came isn\u2019t the piece that was meant, so it wasn\u2019t kept")
    for (_, y, x), b in zip(todo, got):
        y, x = (y - first[1]) * C, (x - first[2]) * C
        a[:, y : y + C, x : x + C] = np.frombuffer(b, np.uint8).reshape(C, C, C)
    if hashlib.sha256(a.tobytes()).hexdigest() != SUM:
        raise NotFetched("What came isn\u2019t the piece that was meant, so it wasn\u2019t kept")
    os.makedirs(folder, exist_ok=True)
    half = to + "." + os.urandom(4).hex() + ".half"
    try:
        _write(half, a)
        os.replace(half, to)
    finally:
        shutil.rmtree(half, True)
    return to


def _write(path, a):
    from .sample import smaller

    g = zarr.open_group(path, mode="w", zarr_format=2)
    sets = []
    for l in range(3):
        if l:
            a = smaller(a, False)
        g.create_array(
            str(l),
            shape=a.shape,
            dtype=a.dtype,
            chunks=(C, C, C),
            fill_value=0,
            chunk_key_encoding=dict(name="v2", separator="/"),
        )[:] = a
        f = 1 << l
        move = [o + (f - 1) / 2 for o in CORNER]
        sets.append(
            dict(
                path=str(l),
                coordinateTransformations=[dict(type="scale", scale=[f] * 3), dict(type="translation", translation=move)],
            )
        )
    # scale and units as the whole scan has them, so that this piece and what is drawn on it lie in the right place of it
    m = dict(version="0.4", name="PHerc. 814, a piece", axes=[dict(name=n, type="space") for n in "zyx"], datasets=sets)
    cut = dict(
        volume=VOLUME,
        first_voxel_zyx=list(CORNER),
        changed="cut out; smaller sizes made anew",
        **{k: ABOUT[k] for k in ("address", "license", "license_url", "credit")},
    )
    g.attrs.update({"multiscales": [m], "cut_from": cut})
    with open(os.path.join(path, "meta.json"), "w", encoding="utf8", newline="\n") as f:
        json.dump(
            dict(
                type="vol",
                format="zarr",
                name="PHerc. 814, a piece",
                uuid=NAME,
                voxelsize=UM,
                slices=SHAPE[0],
                height=SHAPE[1],
                width=SHAPE[2],
                min=0,
                max=255,
            ),
            f,
            indent=1,
        )
    with open(os.path.join(path, "CREDIT.txt"), "w", encoding="utf8", newline="\n") as f:
        f.write(
            "\n\n".join(
                (
                    ABOUT["volume"] + ", " + ADDRESS,
                    "Changed: " + cut["changed"] + ".",
                    f"License: {ABOUT['license']}, {ABOUT['license_url']}",
                    ABOUT["terms"],
                    "Credit: " + ABOUT["credit"],
                )
            )
            + "\n"
        )
