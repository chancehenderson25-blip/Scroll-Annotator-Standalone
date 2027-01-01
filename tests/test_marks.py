"""The marks file: late lines, undo, damaged lines, coarse marks."""

import json
import os
import tempfile
import unittest

import numpy as np

from scroll_annotator import store


def tile(*yx):
    a = np.zeros((64, 64), np.uint8)
    for y, x in yx:
        a[y, x] = 1
    return store.pack(a)


def stroke(op, on=(), off=(), z=5, **more):
    return dict(
        event="stroke",
        op=op,
        id="w",
        z=z,
        **({"on": {"0,0": tile(*on)}} if on else {}),
        **({"off": {"0,0": tile(*off)}} if off else {}),
        **more,
    )


WRAP = dict(event="structure", op="s", s=dict(id="w", type="wrap", name="Wrap 001", parents=[]))
where = lambda s: sorted(map(tuple, store.voxels(s, "w").tolist()))


class Marks(unittest.TestCase):
    def lay(self, *lines):
        s = store.new()
        for e in lines:
            store.apply(s, e)
        return s

    def test_undo_of_an_older_stroke_leaves_a_newer_one(self):
        a, b = stroke("a", [(1, 1), (1, 2)]), dict(stroke("b", [(1, 3)]), over={"0,0": tile((1, 2))})
        s = self.lay(WRAP, a, b, dict(event="undo", op="c", id="w", z=5, undoes="a", off=a["on"]))
        self.assertEqual(where(s), [(5, 1, 2), (5, 1, 3)])  # 1,2 was painted by both

    def test_a_late_line_wipes_out_nothing(self):
        late = stroke("late", [(1, 1)])  # drawn first, on a device without a link, and sent last
        self.assertEqual(where(self.lay(WRAP, stroke("b", [(1, 5)]), late)), [(5, 1, 1), (5, 1, 5)])

    def test_the_same_line_twice_counts_once(self):
        a = stroke("a", [(1, 1)])
        self.assertEqual(where(self.lay(WRAP, a, stroke("b", off=[(1, 1)]), a)), [])

    def test_a_damaged_file_is_survived(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "marks.jsonl")
            with open(f, "wb") as h:
                for l in (WRAP, stroke("a", [(2, 2)])):
                    h.write(json.dumps(l).encode() + b"\n")
                h.write(
                    b'{"event":"stroke","op":"x","id":"w","z":5,"on":{"0,0":"AAAA"}}\n[1,2]\n{"event":"structure","op":"y"}\n\xff\xfe\x00\n'
                )
                h.write(json.dumps(stroke("b", [(3, 3)])).encode()[:40])
            s = store.load(f)
        self.assertEqual((where(s), s["skipped"]), ([(5, 2, 2)], 5))

    def test_a_coarse_mark_keeps_its_whole_footprint(self):
        s = self.lay(
            dict(event="ground", op="g", scan="x", shape=[20, 100, 100]), WRAP, stroke("a", [(1, 2), (12, 12)], z=16, level=3)
        )
        p = store.voxels(s, "w")
        self.assertEqual((p.min(0).tolist(), p.max(0).tolist()), ([16, 8, 16], [19, 99, 99]))  # cut off where the scan ends
        self.assertEqual((len(p), store.count(s, "w"), store.made_at(s, "w")), (4 * 64 + 4 * 16, 4 * 64 + 4 * 16, {3: 2}))
        r = store.export(s, dict(name="x"))["structures"][0]
        self.assertEqual((r["voxels"], r["voxels_by_level"]), (320, {3: 2}))

    def test_a_changed_field_leaves_the_others(self):
        s = self.lay(WRAP, dict(event="structure", op="t", s=dict(WRAP["s"], name="A", notes="n"), only=["notes"]))
        self.assertEqual((s["structures"]["w"]["name"], s["structures"]["w"]["notes"]), ("Wrap 001", "n"))

    def test_a_line_of_the_wrong_kind_is_passed_over(self):
        good = stroke("a", [(2, 2)])
        ex, place = dict(event="examined", op="e", z=3, done=True), dict(event="place", op="p", p=dict(id="p", z=1, y=2, x=3.5))
        region = dict(event="region", op="r", r=dict(id="r", z=1, y0=0, x0=0, y1=5, x1=5))
        points = dict(event="points", op="c", c=dict(id="c", name="", kind="relative", points=[[1, 2.5, 3, 4, 1]]))
        ground = dict(event="ground", op="g", scan="x", shape=[20, 100, 100])
        for e in (WRAP, good, ex, place, region, points, ground, dict(good, level=2, z=4), dict(good, path=[[1.5, 2, 6]])):
            self.assertTrue(store.fits(e), e)
        nan = float("nan")
        bad = [
            *(dict(good, z=v) for v in (True, False, -1, 1.0, "5", None, nan, [5], 1 << 40)),
            *(dict(good, level=v) for v in (True, False, "x", "1", 1.5, -1, 10, [1], nan)),
            *(dict(ex, z=v) for v in (True, -1, 2.5)),
            dict(ex, level="x"),
            dict(ex, done="no"),
            *(dict(good, path=v) for v in ("x", [[1]], [[True, 2, 3]], [["1", 2, 3]], [[nan, 2, 3]], [5], {"a": 1})),
            *(dict(good, on=v) for v in ([1], "x", {"0,0": 5}, {"a,b": tile((1, 1))}, {"\u0661,1": tile((1, 1))})),
            *(dict(good, **{k: v}) for k in ("op", "id", "how", "undoes") for v in (5, "", "a\ufffd", "\ud800", ["a"])),
            *(dict(good, event=v) for v in (None, ["stroke"], {}, "x")),
            *(dict(WRAP, only=v) for v in ("name", [5], [None], {"a": 1}, 5)),
            *(
                dict(WRAP, s=dict(WRAP["s"], **v))
                for v in (
                    dict(parents=[1]),
                    dict(parents="w"),
                    dict(color="red"),
                    dict(name="\ud800"),
                    dict(name=5),
                    dict(notes=5),
                    dict(opacity=True),
                    dict(id="a\ufffd"),
                )
            ),
            *(
                dict(place, p=dict(place["p"], **v))
                for v in (dict(z=True), dict(y=nan), dict(x="3"), dict(line=[1]), dict(line=[[1, 2], [3, None]]), dict(note=5))
            ),
            *(dict(region, r=dict(region["r"], **v)) for v in (dict(z=True), dict(x1=None), dict(level="x"))),
            *(
                dict(points, c=dict(points["c"], **v))
                for v in (
                    dict(kind="x"),
                    dict(points=[[1, 2, 3, True, 1]]),
                    dict(points=[[1, 2, 3, 4]]),
                    dict(points=[[1, 2, nan, 4, 1]]),
                    dict(more=5),
                )
            ),
            *(dict(ground, shape=v) for v in (None, [1, 2], [1, 2, True], [1, 2, 0], "abc")),
        ]
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "marks.jsonl")
            with open(f, "w") as h:
                for n, e in enumerate((WRAP, good, *bad, stroke("b", [(3, 3)]))):
                    self.assertEqual(store.fits(e), e not in bad, (n, e))
                    h.write(json.dumps(e) + "\n")
                h.write("[" * 100_000 + "\n")
            s = store.load(f)
        self.assertEqual((where(s), s["skipped"]), ([(5, 2, 2), (5, 3, 3)], len(bad) + 1))

    def test_damaged_letters(self):
        """In a name they are a blemish. In what other lines go by, the line can't be trusted."""
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "marks.jsonl")
            with open(f, "wb") as h:
                h.write(json.dumps(WRAP).encode().replace(b"Wrap 001", b"Wrap \xff\xfe1") + b"\n")
                h.write(json.dumps(stroke("a", [(2, 2)])).encode() + b"\n")
                h.write(json.dumps(stroke("b", [(3, 3)])).encode().replace(b'"id": "w"', b'"id": "\xe9"') + b"\n")
            s = store.load(f)
            json.dumps(store.export(s, {}), ensure_ascii=False).encode("utf8")
        self.assertEqual((where(s), s["skipped"], s["structures"]["w"]["name"]), ([(5, 2, 2)], 1, "Wrap \ufffd\ufffd1"))


if __name__ == "__main__":
    unittest.main()
