"""Saving marks out as files other programs open, into the folder `exports` in the data folder. A file that is there already is never
written over unless a person says so, and even then it stays until the new one is whole."""

import os
import re
import shutil

from . import nrrd, omezarr, points, tiff
from .labels import CantDo, chosen, layers, record, surface

# name -> the words on the page, the end of the name, and what it holds
FORMS = {
    "zarr": ("OME-Zarr, as large as the scan", ".zarr", "labels"),
    "zarr-piece": ("OME-Zarr, only the part with marks", ".zarr", "labels"),
    "surface": ("OME-Zarr, one surface of 0 and 255, for tracing tools", ".zarr", "labels"),
    "nrrd": ("NRRD", ".nrrd", "labels"),
    "tiff": ("TIFF, one file", ".tif", "labels"),
    "slices": ("TIFF, a file for each slice", "", "labels"),
    "points": ("Points with wrap numbers (VC3D, spiral fit)", "", "points"),
    "lines": ("Line annotations (VC3D)", "", "points"),
}


class IsThere(CantDo):
    """A file of this name is there already."""


def plain(name):
    """A name that is a file's name on any system, and never a way to another folder."""
    n = re.sub(r"[^\w .()+-]+", "-", str(name or "")).strip(" .-")[:80].strip(" .-")
    if not n:
        raise CantDo("Give the file a name")
    return "_" + n if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", n, re.I) else n


def _off(path):
    if os.path.isdir(path):
        shutil.rmtree(path)
    elif os.path.exists(path):
        os.remove(path)


def _one(form, path, layer, scan, name):
    lo = layer.around()[0]
    r = record(scan, layer, lo)
    if form in ("zarr", "zarr-piece", "surface"):
        omezarr.write(path, layer, scan, r, whole=form != "zarr-piece", name=name)
    else:
        dict(nrrd=nrrd.write, tiff=tiff.write, slices=tiff.write_stack)[form](path, layer, scan, r)


def save(scan, folder, form, what="wraps", name="", over=False, step=20, nth=1, absolute=False, volume=""):
    """Writes it, and gives where it lies and a few words about it."""
    if form not in FORMS:
        raise CantDo("There is no such form")
    end, holds = FORMS[form][1:]
    name = plain(re.sub(re.escape(end) + "$", "", str(name or ""), flags=re.I) if end else name)
    try:
        step, nth = float(step), int(nth)
    except (TypeError, ValueError):
        step = nth = 0
    if not 1 <= step <= 10_000 or not 1 <= nth <= 100_000:
        raise CantDo("The distances have to be numbers from 1 on")
    volume = str(volume or "").strip()[:200] or None  # the name of the scan in files of points
    l = chosen(scan, what)
    if not l and holds == "labels":
        raise CantDo("Nothing of this is marked yet")
    words, parts = [], []
    if form == "surface":
        parts = [("", surface(scan.entry["shape"], l))]
    elif holds == "labels":
        parts, odd = layers(scan.entry["shape"], l)
        if odd:
            words.append(
                f"No number of their own in the name, so they got a free one: {', '.join(odd[:8])}{' ...' * (len(odd) > 8)}"
            )
        if len(parts) > 1:
            words.append(
                f"{len(parts)} volumes, because marks overlap or aren\u2019t wraps, and a voxel holds one number. They lie in one folder and are brought in together"
            )
    here = os.path.join(folder, "exports", scan.id)
    os.makedirs(here, exist_ok=True)
    to = os.path.join(here, name + (end if len(parts) < 2 else ""))
    if os.path.exists(to) and over is not True:
        raise IsThere(f"{os.path.basename(to)} is there already")
    half = os.path.join(here, f"{name}.{os.urandom(4).hex()}.half")
    try:
        if form == "points":
            words += points.write(half, scan, l, step, nth, absolute is True, volume)
        elif form == "lines":
            words += points.write_lines(half, scan, l, step, nth, volume)
        elif len(parts) == 1:
            _one(form, half, parts[0][1], scan, name)
        else:
            os.makedirs(half)
            for i, (n, v) in enumerate(parts, 1):
                _one(form, os.path.join(half, f"{i}-{n}{end}"), v, scan, f"{i}-{n}")
        if over is not True and os.path.exists(to):  # it came while this one was being written
            raise IsThere(f"{os.path.basename(to)} is there already")
        _off(to)
        os.replace(half, to)
    finally:
        _off(half)
    return dict(path=to.replace("\\", "/"), words=words)
