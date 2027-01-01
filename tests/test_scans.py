"""Reading scans: every number is that of its own place, at every size; what can't be read is never taken for dark scan."""

import functools
import http.server
import importlib.util
import json
import os
import shutil
import tempfile
import threading
import unittest

import numpy as np
import zarr
from PIL import Image

from scroll_annotator import look, sample, scans, shelf

from .common import SHAPE, small_scroll


def numbers(shape):
    """Each place has a number of its own neighborhood: a shift by one voxel or a swapped axis shows."""
    z, y, x = np.ogrid[: shape[0], : shape[1], : shape[2]]
    return ((z * 7 + y * 3 + x * 5) % 251 + 1).astype(np.uint8)


def whole(v, l, z):
    """A slice put together from its tiles."""
    ny, nx = (-(-v.B[k] // (256 << l)) for k in "hw")
    a = np.block([[np.frombuffer(v.tile(l, z, y, x)[0], np.uint8).reshape(256, 256) for x in range(nx)] for y in range(ny)])
    return a[: -(-v.B["h"] >> l), : -(-v.B["w"] >> l)]


class Scans(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="scroll-annotator-test-").replace("\\", "/")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.books = shelf.Shelf(self.d + "/data")

    def view(self, path, level="", **more):
        return self.books.view(self.books.add(path, **more)["id"] + level)

    def check(self, v, a, zs):
        for z in zs:
            np.testing.assert_array_equal(whole(v, 0, z), a[z])

    def test_gap_in_packed_scan_is_not_editable(self):
        for layer in (1, 3):
            prefix = f"{self.d}/{layer}"
            for suffix in (".ok", ".dat"):
                with open(prefix + suffix, "wb") as f:
                    f.write(b"0")
            np.save(prefix + ".idx.npy", np.zeros((1, 8, 1, 1, 2), dtype=np.int64))
        v = self.view(self.d)
        self.assertEqual(v.pieces(128), {"all": scans.OK})
        self.assertEqual(v.pieces(256), {"all": scans.NOT})
        self.assertFalse(v.tile(0, 256, 0, 0)[1])
        self.assertEqual(v.pieces(383), {"all": scans.NOT})
        self.assertEqual(v.pieces(384), {"all": scans.OK})

    def test_zarr_2_with_sizes(self):
        a = numbers((70, 300, 270))
        sample.write(self.d + "/a.zarr", a, "a", 7.5, levels=3)
        v = self.view(self.d + "/a.zarr")
        self.assertEqual(
            (v.scan.entry["um"], v.scan.entry["sizes"], v.scan.entry["shape"]), ([7.5] * 3, [0, 1, 2], [70, 300, 270])
        )
        self.check(v, a, (0, 63, 69))
        b = sample.smaller(a, False)
        np.testing.assert_array_equal(whole(v, 1, 20), b[10])  # zoomed out it shows the scan's own smaller size
        p, st = v.box(-3, 5, 290, 310, 260, 275)
        self.assertTrue((p[3:, :10, :10] == a[:5, 290:, 260:]).all() and not p[:3].any() and not p[:, 10:].any() and not st.any())
        v = self.view(self.d + "/a.zarr", "@1")
        self.check(v, b, (0, 34))
        self.assertEqual(v.B["voxel_um"], [15.0] * 3)

    def test_zarr_3_with_many_pieces_in_one_file(self):
        a = numbers((40, 130, 120))
        g = zarr.open_group(self.d + "/b.zarr", mode="w", zarr_format=3)
        g.create_array("s0", shape=a.shape, dtype="u1", chunks=(16, 32, 32), shards=(32, 64, 64))[:] = a
        g.attrs["ome"] = dict(
            version="0.5",
            multiscales=[
                dict(
                    axes=[dict(name=n, type="space", unit="nanometer") for n in "zyx"],
                    datasets=[dict(path="s0", coordinateTransformations=[dict(type="scale", scale=[2000, 1000, 1000])])],
                )
            ],
        )
        v = self.view(self.d + "/b.zarr")
        self.assertEqual(v.scan.entry["um"], [2.0, 1.0, 1.0])
        self.check(v, a, (0, 31, 39))
        np.testing.assert_array_equal(
            whole(v, 1, 5), a[5].reshape(65, 2, 60, 2).mean((1, 3)).round().astype(np.uint8)
        )  # made while reading

    def test_odd_pieces_and_no_description(self):
        a = numbers((30, 100, 90))
        zarr.open_group(self.d + "/8.4um_c.zarr", mode="w", zarr_format=2).create_array(
            "0", shape=a.shape, dtype="u1", chunks=(7, 33, 41)
        )[:] = a
        with self.assertRaises(shelf.NeedsSize) as e:
            self.books.add(self.d + "/8.4um_c.zarr")
        self.assertEqual(e.exception.guess, 8.4)
        with open(self.d + "/8.4um_c.zarr/metadata.json", "w") as f:
            f.write('{"scan": {"tomo": {"acquisition": {"detector": {"samplePixelSize": 0.00936}}}}}')
        self.assertEqual(
            shelf.Shelf(self.d + "/other").add(self.d + "/8.4um_c.zarr")["um"], [9.36] * 3
        )  # beside it, in millimeters
        v = self.view(self.d + "/8.4um_c.zarr", um="8.4")
        self.check(v, a, (6, 7, 29))
        t = np.pad(a[9], ((0, 412), (0, 422))).reshape(128, 4, 128, 4).mean((1, 3)).round().astype(np.uint8)
        np.testing.assert_array_equal(whole(v, 2, 9), t[:25, :23])

    def test_16_bits_and_channels(self):
        a = numbers((20, 80, 80)).astype(np.uint16) * 200 + 1000
        g = zarr.open_group(self.d + "/d.zarr", mode="w", zarr_format=2)
        g.create_array("0", shape=(2, *a.shape), dtype="u2", chunks=(1, 20, 40, 40))[0] = a
        g.attrs["multiscales"] = [
            dict(
                version="0.4",
                axes=[dict(name="c", type="channel"), *(dict(name=n, type="space", unit="micrometer") for n in "zyx")],
                datasets=[dict(path="0", coordinateTransformations=[dict(type="scale", scale=[1, 3, 2, 2])])],
            )
        ]
        e = self.books.add(self.d + "/d.zarr")
        self.assertEqual((e["um"], e["channels"], e["shape"]), ([3.0, 2.0, 2.0], 2, [20, 80, 80]))
        self.books.change(e["id"], window=["1000", "52000"])
        self.check(self.books.view(e["id"]), ((a - 1000.0) / 200).round().astype(np.uint8), (0, 19))

    def test_a_size_that_is_not_half_is_left_out(self):
        a = numbers((30, 90, 90))
        g = zarr.open_group(self.d + "/e.zarr", mode="w", zarr_format=2)
        for n, q, f in (("0", a, 1), ("1", a[:, ::2, ::2], 2), ("2", a[::2, ::2, ::2], 2)):
            g.create_array(n, shape=q.shape, dtype="u1", chunks=(32, 32, 32))[:] = q
        g.attrs["multiscales"] = [
            dict(
                version="0.4",
                axes=[dict(name=n, type="space", unit="micrometer") for n in "zyx"],
                datasets=[
                    dict(path=p, coordinateTransformations=[dict(type="scale", scale=s)])
                    for p, s in (("0", [1, 1, 1]), ("1", [1, 2, 2]), ("2", [2, 2, 2]))
                ],
            )
        ]
        e = self.books.add(self.d + "/e.zarr")
        self.assertEqual((e["sizes"], e["left_out"]), ([0, 1], 1))
        self.check(self.books.view(e["id"] + "@1"), a[::2, ::2, ::2], (0, 14))

    def test_a_broken_piece_is_said_and_an_absent_one_is_empty(self):
        a = numbers((40, 256, 256))
        a[:, :128, :128] = 0
        sample.write(self.d + "/f.zarr", a, "f", 5, levels=1)
        self.assertFalse(os.path.exists(self.d + "/f.zarr/0/0/0/0"))
        f = self.d + "/f.zarr/0/0/1/1"
        with open(f, "rb") as h:
            b = h.read()
        with open(f, "wb") as h:
            h.write(b[: len(b) // 3])
        v = self.view(self.d + "/f.zarr")
        t, ok = v.tile(0, 3, 0, 0)
        t = np.frombuffer(t, np.uint8).reshape(256, 256)
        self.assertTrue(not ok and (t[:128] == a[3, :128]).all() and not t[128:, 128:].any())
        q = v.pieces(3)
        self.assertEqual(
            (q["cell"], np.frombuffer(__import__("base64").b64decode(q["map"]), np.uint8).tolist()), (128, [0, 0, 0, 1])
        )
        with self.assertRaises(scans.NotHere):
            v.patch(3, 100, 140, 120, 140)
        self.assertEqual(v.patch(3, 0, 10, 0, 10).shape, (10, 10))
        c = look.cuts(v, 0, 200, 100)
        self.assertEqual(len(c), 4 * 65536)  # the states come too: part of it couldn't be read
        with open(f, "wb") as h:
            h.write(b)  # mended: asked for again after a while
        v.copy.unread = {k: 0 for k in v.copy.unread}
        self.assertTrue(v.tile(0, 3, 0, 0)[1] and v.pieces(3) == dict(all=0))

    def test_a_size_that_cannot_be_read_is_said(self):
        a = numbers((40, 128, 128))
        sample.write(self.d + "/g.zarr", a, "g", 5, levels=3)
        shutil.copytree(self.d + "/g.zarr", self.d + "/h.zarr")
        os.remove(self.d + "/h.zarr/.zattrs")
        i = self.books.add(self.d + "/g.zarr")["id"]
        self.assertEqual(self.books.scans[i]["unread"], [])
        for name in ("g", "h"):
            with open(f"{self.d}/{name}.zarr/0/.zarray", "w") as f:
                f.write("{torn")
        for path, um in (("/g.zarr", None), ("/h.zarr", 5)):  # with a description and without one
            other = shelf.Shelf(self.d + "/other")
            e = other.add(self.d + path, um=um)
            self.assertEqual((e["sizes"], e["unread"], e["shape"]), ([1, 2], [0], [40, 128, 128]), path)
            self.assertEqual(other.view(e["id"]).about()["unread"], [0])
        again = shelf.Shelf(self.d + "/data")  # it was whole when it was added
        self.assertEqual((again.view(i).b, again.listed()[0]["unread"], again.listed()[0]["sizes"]), (1, [0], [1, 2]))
        shutil.rmtree(self.d + "/g.zarr/0")  # a copy without its full size is no fault
        self.assertEqual(shelf.Shelf(self.d + "/third").add(self.d + "/g.zarr")["unread"], [])

    def test_what_is_no_volume_is_refused(self):
        os.makedirs(self.d + "/empty")
        for bad in (self.d + "/empty", self.d + "/nowhere", "ftp://x/y", ""):
            with self.assertRaises(shelf.CantOpen, msg=bad):
                self.books.add(bad)
        g = zarr.open_group(self.d + "/flat.zarr", mode="w", zarr_format=2)
        g.create_array("0", shape=(9, 9), dtype="u1", chunks=(9, 9))
        g.attrs["multiscales"] = [dict(version="0.4", axes=[dict(name="y"), dict(name="x")], datasets=[dict(path="0")])]
        with self.assertRaisesRegex(shelf.CantOpen, "no z axis"):
            self.books.add(self.d + "/flat.zarr")

    def test_an_unknown_packing_is_named(self):
        for name, said in (("nobody-knows-it", "can\u2019t unpack"), ("vc-delta3d", "vc-delta3d")):
            d = f"{self.d}/{name}.zarr"
            zarr.create_array(d, shape=(8, 8, 8), chunks=(8, 8, 8), dtype="u1", zarr_format=3, compressors=None)
            with open(d + "/zarr.json", encoding="utf8") as f:
                j = json.load(f)
            j["codecs"].append(dict(name=name, configuration={}))
            with open(d + "/zarr.json", "w", encoding="utf8") as f:
                json.dump(j, f)
            if name == "vc-delta3d" and importlib.util.find_spec("vc_delta3d"):
                continue
            with self.assertRaisesRegex(shelf.CantOpen, said):
                self.books.add(d, um=1)

    def test_from_an_address(self):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=small_scroll()))
        threading.Thread(target=s.serve_forever, args=(0.05,), daemon=True).start()
        try:
            v = self.view(f"http://127.0.0.1:{s.server_port}/{sample.SCAN}/")
            self.check(v, zarr.open(f"{small_scroll()}/{sample.SCAN}/0", mode="r")[:], (0, 50))
            self.assertEqual(v.scan.entry["um"], [10.0] * 3)
        finally:
            s.shutdown()
            s.server_close()
        n = v.copy.shape[0] - 1
        scans.KEPT.d.clear()
        self.assertFalse(v.tile(0, n, 0, 0)[1])  # the address doesn't answer any more: not dark, but unread

    def test_the_sample_knows_its_wraps(self):
        a, t = (zarr.open(f"{small_scroll()}/{n}", mode="r") for n in (sample.SCAN, sample.TRUTH))
        self.assertEqual((a["0"].shape, t["0"].shape), (SHAPE, SHAPE))
        v, w = a["0"][:], t["0"][:]
        self.assertEqual(np.unique(w).tolist(), list(range(sample.wraps(SHAPE) + 1)))
        self.assertGreater(v[w > 0].mean(), 2 * v[w == 0].mean())
        np.testing.assert_array_equal(sample.maker(SHAPE)(40)[1], w[40])

    def test_a_moved_scan_keeps_its_marks(self):
        shutil.copytree(f"{small_scroll()}/{sample.SCAN}", self.d + "/here.zarr")
        i = self.books.add(self.d + "/here.zarr")["id"]
        self.books.scan(i).save(dict(event="examined", op="a", z=3, done=True, scan=i), 0)
        os.rename(self.d + "/here.zarr", self.d + "/there.zarr")
        again = shelf.Shelf(self.d + "/data")
        with self.assertRaisesRegex(shelf.CantOpen, "isn\u2019t where it was"):
            again.view(i)
        again.change(i, address=self.d + "/there.zarr")
        self.assertEqual(again.view(i).about()["examined"], [3])

    def test_a_folder_of_tiffs(self):
        """8 and 16 bit, plain and packed, both byte orders: the numbers of each slice, a part of a larger scan, and what is refused."""
        a = numbers((12, 600, 530))
        n = 0

        def stack(kind, first=0, step=1, name="{:05d}.tif", **how):
            nonlocal n
            n += 1
            d = f"{self.d}/stack{n}"
            os.mkdir(d)
            for z, s in enumerate(a):
                Image.fromarray((s.astype(kind) * (200 if kind != "u1" else 1)).astype(kind)).save(
                    f"{d}/{name.format(first + z * step)}", "TIFF", **how
                )
            return d

        for kind, how in (("u1", {}), ("<u2", {}), (">u2", {}), ("<u2", dict(compression="tiff_lzw")), ("u1", dict(compression="tiff_adobe_deflate"))):
            with self.subTest(kind=kind, **how):
                d = stack(kind, **how)
                with self.assertRaises(shelf.NeedsSize):
                    self.books.add(d)
                v = self.view(d, um="8 7.5 7.5")
                self.assertEqual((v.scan.entry["shape"], v.scan.entry["um"]), ([12, 600, 530], [8, 7.5, 7.5]))
                if kind != "u1":
                    self.books.change(v.scan.id, window=[0, 255 * 200])  # so each number is drawn as the one it was made from
                    v = self.books.view(v.scan.id)
                self.check(v, a, (0, 5, 11))
                np.testing.assert_array_equal(v.box(2, 9, 500, 560, 505, 520)[0], a[2:9, 500:560, 505:520])
                self.assertEqual(whole(v, 1, 5).shape, (300, 265))
        # numbered every fourth, and by a name before the number: slices one after another
        v = self.view(stack("u1", 168, 4, "rec_{:04d}.TIF"), um=100)
        self.check(v, a, (0, 11))
        self.assertEqual((v.scan.corner, v.scan.entry["files"]), ((0, 0, 0), ["rec_0168.TIF", "rec_0212.TIF"]))
        # numbers with a table of grays, as some scanners write them: the numbers count
        d = stack("u1")
        for z, s in enumerate(a):
            im = Image.fromarray(s)
            im.putpalette([v for i in range(256) for v in [i if i < 246 else 0] * 3])
            im.save(f"{d}/{z:05d}.tif")
        self.assertEqual(im.mode, "P")
        self.check(self.view(d, um=8), a, (0, 11))
        # a part of a larger scan: its files say which slices
        d = stack("u1", 10300)
        v = self.view(d, um=8)
        self.assertEqual((v.scan.corner, v.scan.first), ((10300, 0, 0), 10300))
        # a file cut short is a slice that couldn't be read, and no dark one
        with open(d + "/10304.tif", "r+b") as f:
            f.truncate(20_000)
        self.assertTrue(v.box(4, 5, 0, 600, 0, 530)[1].all())
        self.check(v, a, (3, 5))
        os.remove(d + "/10304.tif")
        for why, q in (("10303.tif comes 10305.tif", d), ("holds? colors", stack("u1", 0, 1, "c{:02d}.tif"))):
            if q != d:
                for z in range(12):
                    Image.new("RGB", (30, 20)).save(f"{q}/c{z:02d}.tif")
            with self.assertRaisesRegex(shelf.CantOpen, why):
                shelf.look_into(q)


if __name__ == "__main__":
    unittest.main()
