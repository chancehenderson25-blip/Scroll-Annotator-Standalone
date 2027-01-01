"""A surface over a scan: the line lies where the sheet is, it comes back when the scan is opened again, and no mark is touched by it."""

import json
import os
import unittest

import numpy as np
from PIL import Image

from scroll_annotator import shelf

from .common import from_outside, marks_file, running

MID, R = (120.3, 131.6), 70.0


def roll(folder, z0=-20.0, z1=60.0):
    """A sheet once round, a point every 4 voxels or so, that leans by a tenth from slice to slice; a hole in it, and a part masked."""
    z, t = np.meshgrid(np.arange(z0, z1, 4.1), np.linspace(0, 2 * np.pi, 111), indexing="ij")
    p = dict(z=z, y=MID[0] + 0.1 * z + R * np.sin(t), x=MID[1] + R * np.cos(t))
    for a in p.values():
        a[:, 20:24] = -1
    os.makedirs(folder)
    for k, a in p.items():
        Image.fromarray(a.astype(np.float32)).save(f"{folder}/{k}.tif")
    m = np.full((2 * z.shape[0], 2 * z.shape[1]), 255, np.uint8)
    m[:, 80:84] = 0
    Image.fromarray(m).save(folder + "/mask.tif")
    with open(folder + "/meta.json", "w") as f:
        json.dump(dict(format="tifxyz", type="seg", uuid="u", scale=[0.25, 0.25]), f)
    return folder


class Surfaces(unittest.TestCase):
    def test_a_surface_over_a_scan(self):
        with running() as (a, i):
            at = roll(a.data + "/roll.tifxyz")
            j = a.json(f"in/{i}/surface", dict(path=at))
            q = j["surfaces"][0]
            self.assertEqual((q["name"], q["slices"], j["outside"]), ("roll", [1, 57], 0))
            for level, z in ((0, 1), (0, 30), (0, 57), (1, 15)):
                plane = (z + 0.5) * 2**level - 0.5
                l = np.array(a.json(f"in/{i}@{level}/sheet/{q['id']}/{z}")["lines"])
                ends = l.reshape(-1, 2) - [MID[0] + 0.1 * plane, MID[1]]
                far = np.hypot(*ends.T)
                self.assertTrue((abs(far - R) < 0.06).all(), (z, far.min(), far.max()))
                # all of the way round but the hole (5 of 110 steps) and what the mask takes (points 40 and 41: 3 steps)
                self.assertAlmostEqual(np.hypot(*(l[:, :2] - l[:, 2:]).T).sum() / (2 * np.pi * R), 102 / 110, delta=0.002)
            for z in (0, 58):
                self.assertEqual(a.json(f"in/{i}/sheet/{q['id']}/{z}")["lines"], [])
            self.assertFalse(os.path.exists(marks_file(a, i)))
            # it is there again after the app was closed, and a visitor isn't told where it lies
            again = shelf.Shelf(a.data).view(i)
            self.assertEqual(again.about()["surfaces"], [{k: q[k] for k in ("id", "name", "color", "slices")}])
            self.assertEqual(len(again.scan.sheet(q["id"]).lines(30)), 102)
            with from_outside(a):
                self.assertEqual(a.ask(f"in/{i}/surface", dict(path=at))[0], 403)
                for t in ("shelf", f"in/{i}/about"):
                    self.assertNotIn("roll.tifxyz", a.ask(t)[1].decode())
            for why, path in (
                ("No point of it lies in this scan", roll(a.data + "/far.tifxyz", 5000.0, 5040.0)),
                ("isn\u2019t one", a.data),
            ):
                code, said = a.ask(f"in/{i}/surface", dict(path=path))
                self.assertEqual(code, 409)
                self.assertIn(why, json.loads(said)["why"])
            os.remove(at + "/y.tif")
            a.books.open.clear()
            self.assertIn("isn\u2019t one", a.json(f"in/{i}/sheet/{q['id']}/30")["why"])
            self.assertEqual(a.json(f"in/{i}/unsurface", dict(id=q["id"]))["surfaces"], [])
            self.assertTrue(os.path.exists(at + "/x.tif"))


if __name__ == "__main__":
    unittest.main()
