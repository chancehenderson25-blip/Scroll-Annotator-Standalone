"""Somebody's first minutes, by a script: in a running app that shows the made-up scroll it paints a wrap in the browser, follows it to another
slice, saves labels and points by the page's own buttons, and holds the files against the true wraps.

    python -m tests.first_wrap http://127.0.0.1:8642/ DATA-FOLDER

Needs Playwright, Chrome and pynrrd. The files are read by zarr, pynrrd and Pillow, not by the app's own code."""

import json
import os
import sys
import time
import urllib.request

import nrrd
import numpy as np
import zarr
from PIL import Image, ImageSequence
from playwright.sync_api import sync_playwright

from scroll_annotator import sample

from .test_page import Page, browser

WRAP = 5


def middle(truth, z):
    """Points along the middle of the true wrap, nearly all the way round: row, column."""
    y0, x0 = 256 + 5 * np.sin(z / 60), 256 + 5 * np.cos(z / 85)
    out = []
    for a in np.linspace(0.12, 2 * np.pi - 0.12, 90):
        r = np.arange(20, 250, 0.5)
        y, x = np.round(y0 + r * np.sin(a)).astype(int), np.round(x0 + r * np.cos(a)).astype(int)
        on = r[truth[z, y.clip(0, 511), x.clip(0, 511)] == WRAP]
        out.append((round(y0 + on.mean() * np.sin(a)), round(x0 + on.mean() * np.cos(a))))
    return out


def main(at, data):
    t0 = time.time()
    scan = json.load(urllib.request.urlopen(at + "shelf"))["scans"][0]["id"]
    truth = zarr.open_array(f"{data}/sample/{sample.TRUTH}/0", mode="r")[:]
    with sync_playwright() as w:
        b = browser(w)
        p = Page(b, at, scan)
        print("Browser", b.version)
        p.key("n")
        p.line(*middle(truth, p.js("Z()")))
        p.pg.fill("#name", f"Wrap {WRAP:03}")
        p.pg.press("#name", "Enter")
        p.key("e")
        p.ready()
        p.key("f")
        p.until("guess", 60)
        p.key("y")
        p.saved()
        print(f"Painted on slice 128, followed to {p.js('Z()')} and kept, after {time.time() - t0:.0f} s")
        p.pg.click("#plb")
        p.pg.click("#filb")
        saved = {}
        for form in ("zarr", "nrrd", "tiff", "points"):
            p.pg.select_option("#fform", form)
            p.pg.fill("#fnth", "1") if form == "points" else None
            p.pg.fill("#fname", "first-wrap")
            p.pg.click("#fsave")
            p.until("/^Saved: /.test($('fsaid').textContent)", 60)
            saved[form] = p.js("$('fsaid').firstChild.textContent").removeprefix("Saved: ")
        assert not p.faults, p.faults
        b.close()
    whole = zarr.open_array(saved["zarr"] + "/0", mode="r")[:]
    assert whole.shape == truth.shape and set(np.unique(whole)) == {0, WRAP}
    z = np.unique(np.nonzero(whole)[0]).tolist()
    assert z == [128, 138], z
    for i in z:
        on = whole[i] == WRAP
        print(f"Slice {i}: {on.sum()} voxels, {100 * (truth[i][on] == WRAP).mean():.1f}% of them on the true wrap {WRAP}")
        assert (truth[i][on] == WRAP).mean() > 0.9
    # the other two hold only the part around the marks, and say where that lies
    n, head = nrrd.read(saved["nrrd"])
    with Image.open(saved["tiff"]) as f:
        words = json.loads(f.tag_v2[270])  # it stands on the first page
        t = np.stack([np.array(q) for q in ImageSequence.Iterator(f)])
    for name, a, first in (("NRRD", n, head["space origin"]), ("TIFF", t, words["origin_zyx"])):
        o = [int(v) for v in first]
        back = np.zeros_like(whole)
        back[tuple(slice(k, k + m) for k, m in zip(o, a.shape))] = a
        assert (back == whole).all(), name
        print(f"{name}: the same voxels in the same place as in the OME-Zarr")
    print("Points:", sorted(os.listdir(saved["points"])))
    print(f"All of it took {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(*sys.argv[1:])
