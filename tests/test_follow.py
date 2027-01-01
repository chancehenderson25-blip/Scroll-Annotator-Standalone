"""Follow and Suggest: what they answer, and that nothing is saved before somebody keeps it. How far Follow stays on the right wrap is
measured by docs/measure_follower.py, not here."""

import os
import threading
import unittest

import numpy as np

from scroll_annotator import follow, sample, scans
from scroll_annotator.store import mask

from .common import SHAPE, marks_file, running
from .test_marks import WRAP

BOX = (-1, -1, SHAPE[1] // 64 + 1, SHAPE[2] // 64 + 1)


class View:
    """A scan of numbers in memory, with marks."""

    def __init__(self, vol, b=0, **marks):
        self.vol, self.b, self.lock = vol, b, threading.Lock()
        self.S = dict(marks={int(z[1:]): {"w": follow.pack_tiles(m, 0, 0)} for z, m in marks.items()})

    def patch(self, z, y0, y1, x0, x1, near=None):
        return np.pad(self.vol[z], 128)[y0 + 128 : y1 + 128, x0 + 128 : x1 + 128]


def whole(a):
    return mask(a["tiles"], BOX)[64:-64, 64:-64]


class Follower(unittest.TestCase):
    def test_a_shifted_picture_shifts_the_trace(self):
        a, true = sample.maker(SHAPE)(0)
        m = true == 3
        v = View(np.stack([a, a, a, np.roll(a, (3, -4), (0, 1))]), z0=m)
        r = follow.follow(v, "w", 3)
        want, got = np.roll(m, (3, -4), (0, 1)), whole(r)
        self.assertEqual(r["a"], 0)
        self.assertGreater(r["sure"], 0.95)
        self.assertGreater((want & got).sum() / (want | got).sum(), 0.95)

    def test_blank_ground_moves_nothing(self):
        m = np.zeros(SHAPE[1:], bool)
        m[60:180, 100:106] = True
        r = follow.follow(View(np.zeros((21, *SHAPE[1:]), np.uint8), z0=m), "w", 20)
        np.testing.assert_array_equal(whole(r), m)
        self.assertEqual(r["sure"], 0)

    def test_suggest_lies_between(self):
        a, b, c = np.zeros((3, *SHAPE[1:]), bool)
        a[60:180, 100:110] = b[60:180, 104:114] = c[60:180, 108:118] = True
        r = follow.suggest(View(None, z10=a, z20=c), "w", 15)
        self.assertEqual((r["a"], r["b"]), (10, 20))
        self.assertLess((whole(r) ^ b).sum(), 0.12 * b.sum())

    def test_what_they_refuse(self):
        m = np.zeros((512, 512), bool)
        m[60:90, 60:90] = True
        far = np.zeros((4096, 4096), bool)
        far[0, 0] = far[-1, -1] = True
        why = lambda f, z, **more: f(View(None, **more), "w", z)["why"]
        self.assertIn("already", why(follow.follow, 5, z5=m))
        self.assertIn("no trace", why(follow.follow, 5))
        self.assertIn("61 slices", why(follow.follow, 66, z5=m))
        self.assertIn("244 slices", why(follow.follow, 66, b=2, z5=m))  # told in slices of the full size
        self.assertIn("too large", why(follow.follow, 6, z5=far))
        self.assertIn("already", why(follow.suggest, 5, z5=m))
        self.assertIn("before and on one after", why(follow.suggest, 6, z5=m))
        self.assertIn("201 slices", why(follow.suggest, 6, z5=m, z206=m))
        self.assertIn("too large", why(follow.suggest, 6, z5=far, z7=far))
        self.assertIn("nothing in between", why(follow.suggest, 6, z5=m, z7=np.roll(m, 300, 1)))

    def test_it_stops_at_ground_that_could_not_be_read(self):
        class Hole(View):
            def patch(self, z, y0, y1, x0, x1, near=None):
                bad = np.zeros((y1 - y0, x1 - x0), bool)
                bad[self.hole[0] - y0, self.hole[1] - x0] = True
                if (bad & near).any():
                    raise scans.NotHere("couldn't be read")
                return super().patch(z, y0, y1, x0, x1)

        m = np.zeros(SHAPE[1:], bool)
        m[100:120, 100:120] = True
        v = Hole(np.zeros((6, *SHAPE[1:]), np.uint8), z0=m)
        v.hole = 100, 140
        self.assertRaises(scans.NotHere, follow.follow, v, "w", 5)
        v.hole = 100, 180  # in the picture, but too far off to matter
        self.assertIn("tiles", follow.follow(v, "w", 5))

    def test_asked_over_the_wire_and_nothing_is_saved(self):
        true = sample.maker(SHAPE)(20)[1] == 3
        with running() as (a, i):
            self.assertEqual(a.json(f"in/{i}@0/about")["helpers"], ["follow", "suggest"])
            self.assertEqual(a.ask(f"in/{i}@0/save", dict(WRAP, scan=i))[0], 200)
            w = WRAP["s"]["id"]
            line = dict(event="stroke", op="t1", id=w, z=20, scan=i, on=follow.pack_tiles(true, 0, 0))
            self.assertEqual(a.ask(f"in/{i}@0/save", line)[0], 200)
            before = os.path.getsize(marks_file(a, i))
            got = whole(a.json(f"in/{i}@0/follow/{w}/25"))
            now = sample.maker(SHAPE)(25)[1] == 3
            self.assertGreater((got & now).sum() / got.sum(), 0.9)
            self.assertIn("why", a.json(f"in/{i}@0/suggest/{w}/25"))
            self.assertEqual(a.ask(f"in/{i}@0/follow/{w}/{SHAPE[0]}")[0], 404)
            self.assertEqual(os.path.getsize(marks_file(a, i)), before)


if __name__ == "__main__":
    unittest.main()
