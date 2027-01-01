"""Marks out into files and in again: every voxel, name and place the same, and nothing that stands is written over."""

import json
import os
import shutil
import tempfile
import unittest

import numpy as np
import zarr

from scroll_annotator import piece, sample, shelf, store
from scroll_annotator.formats import bring, labels, out, points

from .common import running

SHAPE = (70, 300, 270)


def tiles(m):
    """A slice of truth values as a line of the marks file holds it."""
    m = np.pad(m, [(0, -n % 64) for n in m.shape])
    return {
        f"{y // 64},{x // 64}": store.pack(m[y : y + 64, x : x + 64])
        for y in range(0, m.shape[0], 64)
        for x in range(0, m.shape[1], 64)
        if m[y : y + 64, x : x + 64].any()
    }


def lay(scan, q, a, level=0, at=0):
    """Marks a structure where a (z, y, x) is true, in voxels of the level."""
    n = f"{q['id']}-{level}"
    q = dict(dict(type="wrap", parents=[], color="#19c8ff", opacity=45, identity="observed", notes=""), **q)
    lines = [dict(event="structure", op=f"s-{n}", s=q)]
    lines += [
        dict(event="stroke", op=f"{n}-{z}", id=q["id"], z=z + at << level, on=tiles(p), **({"level": level} if level else {}))
        for z, p in enumerate(a)
        if p.any()
    ]
    assert all(map(store.fits, lines))
    scan.write(*lines)


def spots(seed, d=12, n=400):
    """Lone voxels and a crooked patch, unlike on every side, up to the scan's last voxel."""
    a = np.zeros((d, *SHAPE[1:]), bool)
    a[tuple(np.random.default_rng(seed).integers(0, a.shape, (n, 3)).T)] = True
    a[2:7, 40 + seed : 90, 60:190] = True
    a[0, 0, 0] = a[-1, -1, -1] = True
    return a


def ground(s, i):
    return set(map(tuple, store.voxels(s, i).tolist()))


class Scans(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="scroll-annotator-test-").replace("\\", "/")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.books = shelf.Shelf(self.d + "/data")

    def scan(self, name="a", um=7.5, **more):
        """A scan of zeros; two of them of one kind are for bringing in elsewhere what was marked on the first."""
        p = f"{self.d}/{name}.zarr"
        sample.write(p, np.zeros(SHAPE, "u1"), name, um, levels=3)
        if more:
            g = zarr.open_group(p, mode="r+", zarr_format=2)
            m = dict(g.attrs)["multiscales"]
            m[0]["axes"] = [dict(name=n, type="space") for n in "zyx"]
            for l, q in enumerate(m[0]["datasets"]):
                q["coordinateTransformations"] = [
                    dict(type="scale", scale=[2**l] * 3),
                    dict(type="translation", translation=[o + (2**l - 1) / 2 for o in more["corner"]]),
                ]
            g.attrs["multiscales"] = m
        return self.books.scan(self.books.add(p, um=um if more else None)["id"])

    def marked(self, s):
        """Two wraps that overlap, a ply in one of them, and a wrap marked at a quarter of the sharpness."""
        lay(s, dict(id="w4", name="Wrap 004", color="#ff6f91", notes="first\nsecond \\ \u00b5"), spots(1), at=58)
        lay(s, dict(id="w5", name="Wrap 005"), spots(2) & ~spots(1), at=58)
        lay(s, dict(id="w9", name="Wrap 300"), spots(1)[:, ::-1], at=20)
        lay(s, dict(id="over", name="my wrap"), spots(3), at=58)
        lay(s, dict(id="p", name="Inner ply", type="ply", parents=["w4"], identity="candidate"), spots(1, n=1)[:, :60], at=58)
        c = np.zeros((18, 75, 68), bool)
        c[1, 10:30, 5:9] = c[17, 70:, 60:] = True
        lay(s, dict(id="c", name="Wrap 012"), c, level=2)

    def same(self, a, b, l):
        """The structures l stand in b as in a: voxels, names, colors, kinds and whose they are."""
        got = {q["name"]: q for q in b.S["structures"].values()}
        self.assertEqual(sorted(got), sorted(a.S["structures"][i]["name"] for i in l))
        for i in l:
            q = a.S["structures"][i]
            r = got[q["name"]]
            self.assertEqual(ground(a.S, i), ground(b.S, r["id"]), q["name"])
            self.assertEqual(
                [q[k] for k in ("type", "color", "notes", "identity")], [r[k] for k in ("type", "color", "notes", "identity")]
            )
            self.assertEqual(
                [a.S["structures"][p]["name"] for p in q["parents"]], [b.S["structures"][p]["name"] for p in r["parents"]]
            )


class Files(Scans):
    def out_and_in(self, form):
        for corner, what, l in (
            (None, "all", ["w4", "w5", "w9", "over", "p", "c"]),
            ((7168, 2944, 4736), "all", ["w4", "w5", "w9", "over", "p", "c"]),
            (None, "w4", ["w4"]),
        ):
            with self.subTest(what=what, corner=corner):
                more = {"corner": corner} if corner else {}
                a, b = self.scan(f"a{bool(corner)}{what}", **more), self.scan(f"b{bool(corner)}{what}", **more)
                self.assertEqual(a.corner, corner or (0, 0, 0))
                self.marked(a)
                r = out.save(a, self.d + "/data", form, what, "x")
                n = bring.look(b, r["path"])
                self.assertEqual((n["outside"], len(n["structures"])), (0, len(l)))
                bring.take(b, n)
                self.same(a, b, l)
                s = store.load(b.file)  # and from the file itself, read anew
                self.assertEqual({k: ground(b.S, k) for k in b.S["structures"]}, {k: ground(s, k) for k in s["structures"]})

    def test_zarr_out_and_in(self):
        self.out_and_in("zarr")

    def test_zarr_piece_out_and_in(self):
        self.out_and_in("zarr-piece")

    def test_nrrd_out_and_in(self):
        self.out_and_in("nrrd")

    def test_tiff_out_and_in(self):
        self.out_and_in("tiff")

    def test_slices_out_and_in(self):
        self.out_and_in("slices")

    def test_the_numbers_in_a_volume(self):
        a = self.scan()
        self.marked(a)
        r = out.save(a, self.d + "/data", "zarr", "all", "x")
        self.assertEqual(sorted(os.listdir(r["path"])), ["1-wraps.zarr", "2-wraps-2.zarr", "3-wraps-3.zarr", "4-others.zarr"])
        self.assertIn("my wrap", " ".join(r["words"]))
        g = zarr.open_group(r["path"] + "/1-wraps.zarr", mode="r")
        v = g["0"][:]
        self.assertEqual((v.shape, v.dtype, sorted(np.unique(v))), (SHAPE, np.uint16, [0, 4, 5, 300]))
        for n, i in ((4, "w4"), (5, "w5"), (300, "w9")):
            self.assertEqual(set(map(tuple, np.argwhere(v == n).tolist())), ground(a.S, i))
        with open(r["path"] + "/1-wraps.zarr/meta.json") as f:
            m = json.load(f)
        self.assertEqual((m["name"], m["uuid"], g.attrs["multiscales"][0]["name"]), ("1-wraps", "1-wraps.zarr", "1-wraps"))
        t = [d["coordinateTransformations"] for d in g.attrs["multiscales"][0]["datasets"]]
        self.assertEqual([q[0]["scale"][0] for q in t], [7.5, 15.0][: len(t)])
        self.assertEqual([x.get("unit") for x in g.attrs["multiscales"][0]["axes"]], ["micrometer"] * 3)
        # a smaller size holds the commonest label of each block
        h = g["1"][:]
        self.assertEqual(h.shape, (35, 150, 135))
        for z, y, x in ((30, 30, 40), (0, 0, 0), (34, 149, 134)):
            q = v[2 * z : 2 * z + 2, 2 * y : 2 * y + 2, 2 * x : 2 * x + 2]
            c = np.bincount(q[q > 0]) if q.any() else [1]
            self.assertEqual(h[z, y, x], np.argmax(c) if q.any() else 0)
        s = zarr.open_group(out.save(a, self.d + "/data", "surface", "all", "s")["path"], mode="r")["0"][:]
        everything = set.union(*(ground(a.S, i) for i in ("w4", "w5", "w9", "over", "p", "c")))
        self.assertEqual((s.dtype, sorted(np.unique(s)), int((s > 0).sum())), (np.uint8, [0, 255], len(everything)))

    def test_what_stands_is_not_written_over(self):
        a = self.scan()
        self.marked(a)
        for form in out.FORMS:
            with self.subTest(form=form):
                r = out.save(a, self.d + "/data", form, "w4", "mine")
                b = self.scan("b" + form)
                before = bring.told(b, bring.look(b, r["path"]))
                with self.assertRaises(out.IsThere):
                    out.save(a, self.d + "/data", form, "w9", "mine")
                self.assertEqual(before, bring.told(b, bring.look(b, r["path"])))
                out.save(a, self.d + "/data", form, "w9", "mine", over=True)
                self.assertNotEqual(before, bring.told(b, bring.look(b, r["path"])))
                shutil.rmtree(r["path"]) if os.path.isdir(r["path"]) else os.remove(r["path"])
        self.assertEqual(os.listdir(f"{self.d}/data/exports/{a.id}"), [])  # nothing half made is left
        # brought in where the same marks stand: new ones beside them, the old ones untouched
        was = {i: (dict(q), ground(a.S, i)) for i, q in a.S["structures"].items()}
        with open(a.file, "rb") as f:
            old = f.read()
        r = out.save(a, self.d + "/data", "nrrd", "all", "all")
        bring.take(a, bring.look(a, r["path"]))
        with open(a.file, "rb") as f:
            self.assertTrue(f.read().startswith(old))
        self.assertEqual(was, {i: (a.S["structures"][i], ground(a.S, i)) for i in was})
        new = {q["name"]: i for i, q in a.S["structures"].items() if i not in was}
        self.assertEqual(sorted(new), sorted(f"{q['name']} (2)" for q, _ in was.values()))
        self.assertEqual(a.S["structures"][new["Inner ply (2)"]]["parents"], [new["Wrap 004 (2)"]])
        self.assertEqual(labels.number_in("Wrap 004 (2)"), 4)

    def test_names_that_lead_elsewhere(self):
        a = self.scan()
        self.marked(a)
        home = os.path.realpath(f"{self.d}/data/exports/{a.id}")
        for n in ("../../x", "C:\\x", "/x", "con", "a/b", "..", " x. "):
            try:
                p = out.save(a, self.d + "/data", "nrrd", "w4", n, over=True)["path"]
            except labels.CantDo:
                continue
            self.assertEqual(os.path.dirname(os.path.realpath(p)), home, n)

    def test_the_whole_record(self):
        a, b = self.scan(), self.scan("b")
        self.marked(a)
        a.write(dict(event="place", op="pl", p=dict(id="here", z=5, y=6.5, x=7, note="a hole")))
        with open(self.d + "/all.json", "wb") as f:
            from scroll_annotator import formats

            f.write(formats.record(a))
        bring.take(b, bring.look(b, self.d + "/all.json"))
        self.same(a, b, ["w4", "w5", "w9", "over", "p", "c"])
        self.assertEqual((b.S["places"], store.made_at(b.S, "c")), (a.S["places"], store.made_at(a.S, "c")))

    def test_files_of_others(self):
        s = self.scan()
        a = np.zeros((9, 20, 30), "i4")
        a[1, 2, 3], a[8, 19, 29], a[4, 5:9, 6:20] = 7, 70000, 7
        want = {n: {(z + 50, y + 100, x + 200) for z, y, x in np.argwhere(a == n).tolist()} for n in (7, 70000)}

        def check(path, n=(7, 70000), **how):
            r = bring.look(s, path, **how)
            self.assertEqual(r["outside"], 0)
            self.assertEqual(
                {
                    q["value"]: {
                        (z, ty * 64 + y, tx * 64 + x)
                        for z, t in q["marks"][0].items()
                        for (ty, tx), b in t.items()
                        for y, x in np.argwhere(store.bits(store._b64(b))).tolist()
                    }
                    for q in r["structures"]
                },
                {k: want[k] for k in n},
            )
            return r

        # zarr 3, with shards, one axis too many, no word on units, and the shift among its transformations
        g = zarr.open_group(self.d + "/three.zarr", mode="w", zarr_format=3)
        g.create_array("full", shape=(1, *a.shape), dtype="i4", chunks=(1, 4, 8, 8), shards=(1, 8, 16, 16), fill_value=0)[:] = a[
            None
        ]
        move = [dict(type="scale", scale=[1, 1, 1, 1]), dict(type="translation", translation=[0, 50, 100, 200])]
        g.attrs["ome"] = dict(
            version="0.5",
            multiscales=[
                dict(
                    axes=[dict(name="c", type="channel"), *(dict(name=n, type="space") for n in "zyx")],
                    datasets=[dict(path="full", coordinateTransformations=move)],
                )
            ],
        )
        self.assertEqual([q["name"] for q in check(self.d + "/three.zarr")["structures"]], ["Wrap 007", "Wrap 70000"])
        # the same in micrometers, and with "." between the numbers of a piece
        g = zarr.open_group(self.d + "/dots.zarr", mode="w", zarr_format=2)
        g.create_array("0", shape=a.shape, dtype="i4", chunks=(5, 7, 11), fill_value=0)[:] = a
        self.assertTrue(os.path.exists(self.d + "/dots.zarr/0/0.0.0"))
        um = [dict(type="scale", scale=[0.0075] * 3), dict(type="translation", translation=[0.375, 0.75, 1.5])]
        g.attrs["multiscales"] = [
            dict(
                version="0.4",
                axes=[dict(name=n, type="space", unit="millimeter") for n in "zyx"],
                datasets=[dict(path="0", coordinateTransformations=um)],
            )
        ]
        check(self.d + "/dots.zarr")
        # no word on its place: it asks
        zarr.open_array(self.d + "/bare.zarr", mode="w", shape=a.shape, dtype="i4", chunks=(5, 7, 11), zarr_format=2)[:] = a
        with self.assertRaisesRegex(labels.CantDo, "where in the scan"):
            bring.look(s, self.d + "/bare.zarr")
        # as large as the scan a piece was cut from, and no word on a shift: it begins where that scan does
        p = self.scan("p", corner=(5, 10, 15))
        for shape, fits in (((80, 320, 300), True), ((74, 320, 300), False)):
            g = zarr.open_group(self.d + "/outer.zarr", mode="w", zarr_format=2)
            g.create_array("0", shape=shape, dtype="u1", chunks=(64, 64, 64), fill_value=0)[7, 20, 30] = 9
            g.attrs["multiscales"] = [
                dict(
                    axes=[dict(name=n) for n in "zyx"],
                    datasets=[dict(path="0", coordinateTransformations=[dict(type="scale", scale=[1] * 3)])],
                )
            ]
            if fits:
                bring.take(p, bring.look(p, self.d + "/outer.zarr"))
                self.assertEqual(ground(p.S, *p.S["structures"]), {(2, 10, 15)})
            else:
                with self.assertRaisesRegex(labels.CantDo, "where in the scan"):
                    bring.look(p, self.d + "/outer.zarr")
        check(self.d + "/bare.zarr", at="50 100 200")
        # NRRD, either way round, raw and the other byte order
        for first, order, name in (("z", "F", "z"), ("x", "C", "x")):
            o = "(50,100,200)" if first == "z" else "(200,100,50)"
            n = a.shape if first == "z" else a.shape[::-1]
            with open(f"{self.d}/{name}.nrrd", "wb") as f:
                f.write(
                    f"NRRD0004\n# a word\ntype: int\ndimension: 3\nspace: left-posterior-superior\nsizes: {n[0]} {n[1]} {n[2]}\nspace directions: (1,0,0) (0,1,0) (0,0,1)\nendian: big\nencoding: raw\nspace origin: {o}\nSegment0_LabelValue:=7\nSegment0_Name:=the seventh\n\n".encode()
                )
                f.write(a.astype(">i4").tobytes(order))
            self.assertEqual(check(f"{self.d}/{name}.nrrd", first=first)["structures"][0]["name"], "the seventh")
        # only a part of it, and what lies outside of the scan is told
        r = bring.look(s, self.d + "/z.nrrd", box=dict(z=[54, 55], x=[200, 210]))
        self.assertEqual(sum(bring.size_of(q["marks"]) for q in r["structures"]), 4 * 4)
        r = bring.look(s, self.d + "/bare.zarr", at="65 100 200")
        self.assertEqual(r["outside"], 1)
        self.assertIn("1", str(bring.told(s, r)["outside"]))

    def test_labels_at_half_the_size(self):
        s = self.scan()
        a = np.zeros([(n + 1) // 2 for n in SHAPE], "u1")
        a[10:12, 20:25, 30:31] = 1
        sample.write(self.d + "/half.zarr", a, "half", 15.0, levels=1)
        g = zarr.open_group(self.d + "/half.zarr", mode="r+", zarr_format=2)
        m = g.attrs["multiscales"]
        m[0]["datasets"][0]["coordinateTransformations"][1]["translation"] = [3.75] * 3
        g.attrs["multiscales"] = m
        bring.take(s, bring.look(s, self.d + "/half.zarr"))
        (i,) = s.S["structures"]
        self.assertEqual((store.made_at(s.S, i), len(ground(s.S, i))), ({1: 10}, 80))
        self.assertEqual(min(ground(s.S, i)), (20, 40, 60))

    def test_what_is_damaged_or_no_label_is_refused(self):
        s = self.scan()
        self.marked(s)
        p = out.save(s, self.d + "/data", "nrrd", "w4", "x")["path"]
        with open(p, "rb") as f:
            b = f.read()
        cases = {
            "cut.nrrd": b[: len(b) // 2],
            "head.nrrd": b"NRRD0004\ntype: float\ndimension: 3\nsizes: 1 1 1\n\n\0\0\0\0",
            "no.nrrd": b"hello",
            "no.tif": b"II*\0",
            "no.json": b"{",
            "list.json": b"[1]",
            "no.txt": b"x",
        }
        cases["points.json"] = json.dumps(
            dict(vc_pointcollections_json_version="1", coordinates=dict(scale_factor=0), collections={})
        ).encode()
        cases["deep.json"] = b"[" * 100_000
        cases["marks.json"] = json.dumps(
            dict(
                source=dict(shape=list(SHAPE)),
                structures=[dict(id="a", type="wrap", name="a", parents=[], slices={"1": {"0,0": "AAAA"}})],
            )
        ).encode()
        for n, c in cases.items():
            with open(f"{self.d}/{n}", "wb") as f:
                f.write(c)
        sample.write(
            self.d + "/gray.zarr", np.random.default_rng(1).integers(0, 60000, SHAPE).astype("u2"), "gray", 7.5, levels=1
        )
        os.remove(
            sorted(
                os.path.join(r, f) for r, _, l in os.walk(out.save(s, self.d + "/data", "slices", "w4", "gap")["path"]) for f in l
            )[3]
        )
        for n in (*cases, "gray.zarr", "nothing-here", "data/exports/" + s.id + "/gap", "data"):
            with self.subTest(n), self.assertRaises(labels.CantDo):
                bring.look(s, f"{self.d}/{n}")
        z = out.save(s, self.d + "/data", "zarr", "w4", "z")["path"]
        q = next(os.path.join(r, f) for r, _, l in os.walk(z + "/0") for f in l if f != ".zarray")
        with open(q, "wb") as f:
            f.write(b"damaged")
        with self.assertRaises(Exception):  # never taken for empty
            bring.look(s, z)


class Points(Scans):
    def rings(self, s):
        """Three wraps as arcs around a middle, 20 voxels apart, on two slices."""
        y, x = np.indices(SHAPE[1:])
        r, a = np.hypot(y - 150, x - 135), np.arctan2(y - 150, x - 135)
        for n in (3, 4, 6):
            m = (np.abs(r - 20 * n + 10) < 4) & (np.abs(a) < 2.5)
            lay(s, dict(id=f"w{n}", name=f"Wrap {n:03d}"), np.stack([m, m]), at=10)
        return r

    def test_points_out_and_in(self):
        for corner in (None, (7168, 2944, 4736)):
            a = self.scan(f"a{bool(corner)}", **({"corner": corner} if corner else {}))
            self.rings(a)
            for absolute in (False, True):
                p = out.save(a, self.d + "/data", "points", "wraps", f"p{absolute}", absolute=absolute)["path"]
                other = "abs_winding.json" if absolute else "relative_windings.json"
                self.assertEqual(sorted(os.listdir(p)), sorted(["same_windings.json", other]))
                with open(p + "/same_windings.json") as f:
                    j = json.load(f)
                self.assertEqual(len(j["collections"]), 6)
                for c in j["collections"].values():
                    n = int(c["name"][5:8])
                    v = np.array([q["p"] for q in c["points"].values()]) - (corner or (0, 0, 0))[::-1]
                    self.assertTrue(set(v[:, 2]) <= {10, 11} and len(v) > 5)
                    self.assertLess(np.abs(np.hypot(v[:, 1] - 150, v[:, 0] - 135) - (20 * n - 10)).max(), 1.5)
                    d = np.linalg.norm(np.diff(v, axis=0), axis=1)
                    self.assertTrue(12 < d.min() and d.max() < 22, d)  # strung along the sheet
                with open(f"{p}/{other}") as f:
                    j = json.load(f)
                for c in j["collections"].values():
                    self.assertEqual([q["wind_a"] for q in c["points"].values()], [3, 4, 6])
                    self.assertEqual((c["winding_is_absolute"], c["metadata"]["winding_is_absolute"]), (absolute, absolute))
                    v = np.array([q["p"][:2] for q in c["points"].values()]) - np.array((corner or (0, 0, 0))[:0:-1])
                    q = v - (135, 150)
                    self.assertLess(np.ptp(np.unwrap(np.arctan2(q[:, 1], q[:, 0]))), 0.3)  # straight outward
                self.assertEqual(j["coordinates"], dict(volume_uuid=a.volume, scale_factor=1))
                # in elsewhere and out again: the same but for the time
                b = self.scan(f"b{bool(corner)}{absolute}", **({"corner": corner} if corner else {}))
                self.assertEqual(bring.take(b, bring.look(b, p))["points"], 8)
                b.volume = a.volume
                for f in (p + "/same_windings.json", f"{p}/{other}"):
                    with (
                        open(f) as h,
                        open(
                            out.save(b, self.d + "/data", "points", "none", "again", over=True)["path"]
                            + "/"
                            + os.path.basename(f)
                        ) as k,
                    ):
                        self.assertEqual(json.load(h)["collections"], json.load(k)["collections"])
                self.assertEqual(bring.take(b, bring.look(b, p))["points"], 0)  # these very ones stand already
            l = out.save(a, self.d + "/data", "lines", "wraps", "l")["path"]
            b = self.scan(f"l{bool(corner)}", **({"corner": corner} if corner else {}))
            bring.take(b, bring.look(b, l))
            b.volume = a.volume
            m = out.save(b, self.d + "/data", "lines", "none", "l")["path"]
            self.assertEqual(len(os.listdir(l)), 6)
            for f in os.listdir(l):
                with open(f"{l}/{f}") as h, open(f"{m}/{f}") as k:
                    self.assertEqual(json.load(h), json.load(k))

    def test_what_a_file_of_others_holds_is_kept(self):
        s = self.scan()
        c = lambda **k: dict(
            dict(
                name="a",
                color=[0.1, 0.2, 0.3],
                points={"5": dict(p=[1.123456789, 2, 3], wind_a=2.5, creation_time=7, links=[5])},
                autoFillMode=2,
            ),
            **k,
        )
        j = {
            "vc_pointcollections_json_version": "1",
            "coordinates": dict(volume_uuid="x", scale_factor=0.25),
            "collections": {
                "1": c(),
                "2": c(uuid="u2", metadata=dict(winding_is_absolute=True, note=1)),
                "7": c(points={"9": dict(p=[4, 5, 6], wind_a=None)}),
            },
        }
        with open(self.d + "/f.json", "w") as f:
            json.dump(j, f)
        r = bring.look(s, self.d + "/f.json")
        self.assertIn("another scan", " ".join(r["words"]))
        bring.take(s, r)
        l = store.collections(s.S)
        self.assertEqual(
            [(q["kind"], q["points"]) for q in l],
            [
                ("relative", [[12, 8, 1.123456789 * 4, 2.5, 5]]),
                ("absolute", [[12, 8, 1.123456789 * 4, 2.5, 5]]),
                ("same", [[24, 20, 16, None, 9]]),
            ],
        )
        q = points.as_file(s, l)["collections"]
        self.assertEqual([list(v["points"]) for v in q.values()], [["5"], ["6"], ["9"]])  # a number is used once
        self.assertEqual(
            (
                q["1"]["autoFillMode"],
                q["1"]["points"]["5"]["links"],
                q["2"]["metadata"],
                q["2"]["uuid"],
                "links" in q["2"]["points"]["6"],
            ),
            (2, [5], dict(winding_is_absolute=True, note=1), "u2", False),
        )
        del j["coordinates"]
        with open(self.d + "/f.json", "w") as f:
            json.dump(j, f)
        with self.assertRaisesRegex(labels.CantDo, "which scan"):
            bring.look(s, self.d + "/f.json")
        self.assertEqual(bring.look(s, self.d + "/f.json", scale=0.25)["points"][0]["points"], l[0]["points"])

    def test_the_middle_of_marks(self):
        m = np.zeros((60, 200), bool)
        m[20:29, 10:190] = True
        (l,) = points.middle(m)
        self.assertTrue(len(l) > 170 and np.abs(l[8:-8, 0] - 24).max() <= 1)
        y, x = np.indices((200, 200))
        r = np.hypot(y - 100, x - 100)
        l = points.middle(np.abs(r - 60) < 5)  # a ring has no ends: it comes in pieces that leave nothing out
        a = np.concatenate([np.arctan2(p[:, 0] - 100, p[:, 1] - 100) for p in l])
        self.assertLess(np.diff(np.sort(a)).max(), 0.5)
        self.assertEqual(points.middle(np.ones((5, 5), bool)), [])


class ByThePage(unittest.TestCase):
    def test_look_then_take(self):
        with running() as (a, i), running() as (b, j):
            s = a.books.scan(i)
            m = np.zeros((3, 256, 256), bool)
            m[:, 100:104, 20:200] = True
            lay(s, dict(id="w", name="Wrap 003"), m, at=40)
            at = f"in/{i}@0/"
            r = a.json(at + "write", dict(form="nrrd", what="wraps", name="one"))
            c, w = a.ask(at + "write", dict(form="nrrd", what="wraps", name="one"))
            self.assertEqual((c, json.loads(w)["need"]), (409, "over"))
            a.json(at + "write", dict(form="nrrd", what="wraps", name="one", over=True))
            at = f"in/{j}@0/"
            q = b.json(at + "look", dict(path=r["path"]))
            self.assertEqual(
                (q["structures"][0]["name"], q["structures"][0]["voxels"], q["slices"], q["taken"]),
                ("Wrap 003", 3 * 4 * 180, [40, 42], 0),
            )
            self.assertEqual(b.json(at + "about")["structures"], [])  # so far nothing was changed
            self.assertEqual(b.ask(at + "take", dict(ticket="x"))[0], 409)
            q = b.json(at + "look", dict(path=r["path"]))
            rev = b.ask(at + "rev/me")[1]
            self.assertEqual(b.json(at + "take", dict(ticket=q["ticket"]))["structures"], 1)
            self.assertNotEqual(rev, b.ask(at + "rev/me")[1])  # every open page hears of it
            self.assertEqual(b.ask(at + "take", dict(ticket=q["ticket"]))[0], 409)
            self.assertEqual(b.json(at + "about")["structures"][0]["name"], "Wrap 003")
            for p in ("write", "look", "take"):
                self.assertEqual(b.ask(at + p, dict(path=r["path"]), Origin="http://evil.example")[0], 403)

    def test_dots_of_a_slice(self):
        with running() as (a, i):
            a.books.scan(i).write(
                dict(
                    event="points",
                    op="p",
                    c=dict(id="c", name="c", kind="relative", points=[[40, 5.5, 6, 3, 1], [41, 7, 8, 4, 2]]),
                )
            )
            self.assertEqual(a.json(f"in/{i}@0/dots/40"), [[0, 5.5, 6, 3]])
            self.assertEqual(a.json(f"in/{i}@1/dots/20"), [[0, 5.5, 6, 3], [0, 7, 8, 4]])
            self.assertEqual(a.json(f"in/{i}/about")["points"][0]["n"], 2)
            a.json(f"in/{i}@0/save", dict(event="points", op="q", scan=i, c=dict(id="c", removed=True)))
            self.assertEqual(a.json(f"in/{i}@0/dots/40"), [])

    def test_the_public_piece(self):
        """Without a network: what comes is held against its sum, and is kept only if it is the right one."""
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(piece.NotFetched):
                piece.fetch(d, lambda p: bytes(128**3))
            with self.assertRaises(piece.NotFetched):
                piece.fetch(d, lambda p: b"no")
            self.assertEqual(os.listdir(d), [])
            piece._write(d + "/x.zarr", np.ones(piece.SHAPE, "u1"))
            s = shelf.Shelf(d + "/data")
            s = s.scan(s.add(d + "/x.zarr")["id"])
            self.assertEqual(
                (s.corner, s.volume, s.entry["um"], s.said["scale"], s.said["units"]),
                (piece.CORNER, piece.VOLUME, [9.362] * 3, [1, 1, 1], [None] * 3),
            )
            with open(d + "/x.zarr/CREDIT.txt", encoding="utf8") as f:
                self.assertIn("Dal Pr\u00e0", f.read())


if __name__ == "__main__":
    unittest.main()
