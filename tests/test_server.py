"""Who may ask, who may save, and that nothing outside of the shelf and the page can be reached."""

import json
import os
import unittest
from unittest import mock

from scroll_annotator import sample, settings, shelf
from scroll_annotator.formats import bring, out

from .common import App, from_outside, marks_file, running, small_scroll
from .test_marks import WRAP, stroke


class Server(unittest.TestCase):
    def test_only_the_page_itself_may_save(self):
        with running() as (a, i):
            line = dict(WRAP, scan=i)
            for bad in (
                dict(Origin="http://evil.example"),
                dict(Origin="http://127.0.0.1:1"),
                dict(Origin=""),
                dict(Host="evil.example"),
            ):
                self.assertEqual(a.ask(f"in/{i}@0/save", line, **bad)[0], 403, bad)
                self.assertEqual(a.ask("shelf/remove", dict(id=i), **bad)[0], 403, bad)
            self.assertEqual(a.ask("shelf", Host="evil.example")[0], 403)  # a foreign name that leads here
            self.assertFalse(os.path.exists(marks_file(a, i)))
            self.assertEqual(a.ask(f"in/{i}@0/save", line)[0], 200)

    def test_other_devices_only_by_the_names_in_the_settings(self):
        with running(names=["10.0.0.7"]) as (a, i):
            self.assertEqual(
                [a.ask("shelf", Host=h)[0] for h in ("10.0.0.7:8642", "10.0.0.8:8642", "localhost:9")], [200, 403, 200]
            )
            self.assertIsNone(a.json("shelf")["open_to"])  # a name alone opens nothing: it still listens on this computer only

    def test_the_page_says_when_others_can_open_it(self):
        with running() as (a, i):
            self.assertIsNone(a.json("shelf")["open_to"])
        with running(address="127.0.0.2", names=["scanner.local"]) as (
            a,
            i,
        ):  # another address of this very computer, so that no test opens a door
            self.assertEqual(a.json("shelf")["open_to"], [f"127.0.0.2:{a.port}", f"scanner.local:{a.port}"])
            self.assertEqual(a.json(f"in/{i}/about")["open_to"], a.json("shelf")["open_to"])

    def test_new_paths_only_from_this_computer(self):
        with running() as (a, i):
            f = small_scroll() + "/" + sample.TRUTH
            asked = [
                ("shelf/add", dict(address=f)),
                ("shelf/add", dict(address="\\\\nobody.invalid\\share")),
                ("shelf/add", dict(address="http://127.0.0.1:1/x.zarr")),
                ("shelf/change", dict(id=i, address=f)),
                (f"in/{i}@0/look", dict(path=f)),
                (f"in/{i}/look", dict(path="C:/")),
            ]
            was = a.json("shelf")
            for address in ("10.0.0.9", "192.168.1.20", "::ffff:10.0.0.9", "fe80::1%4"):
                with from_outside(a, address), mock.patch.object(shelf, "clean") as c, mock.patch.object(bring, "clean") as d:
                    for path, body in asked:  # the Host header says 127.0.0.1 each time, and doesn't count
                        code, b = a.ask(path, body)
                        self.assertEqual((code, "only on the computer" in b.decode()), (403, True), (address, path))
                    self.assertFalse(c.called or d.called)  # nothing so much as looked at
            self.assertEqual(a.json("shelf"), was)
            with from_outside(a):  # what stands on the shelf can still be worked with
                self.assertEqual(a.json("shelf/change", dict(id=i, name="New"))["scans"][0]["name"], "New")
                self.assertEqual(a.ask(f"in/{i}@0/save", dict(WRAP, scan=i))[0], 200)
            for address in ("127.0.0.1", "127.0.0.2", "::1", "::ffff:127.0.0.1"):
                with from_outside(a, address):
                    self.assertEqual(a.ask(f"in/{i}@0/look", dict(path=f))[0], 200, address)
                    self.assertEqual(
                        a.ask("shelf/change", dict(id=i, address=small_scroll() + "/" + sample.SCAN))[0], 200, address
                    )

    def test_a_visitor_sees_no_whole_path(self):
        with running() as (a, i):
            a.json(f"in/{i}@0/save", dict(WRAP, scan=i))
            a.json(f"in/{i}@0/save", dict(stroke("a", [(1, 1)]), scan=i))
            folder, at = a.books.folder, a.books.scans[i]["address"]
            self.assertEqual((a.json("shelf")["folder"], a.json(f"in/{i}/about")["address"]), (folder, at))
            write = dict(form="nrrd", what="all", name="x")
            self.assertEqual(a.json(f"in/{i}@0/write", write)["path"], f"{folder}/exports/{i}/x.nrrd")
            with from_outside(a):
                s, b = a.json("shelf"), a.json(f"in/{i}/about")
                self.assertEqual([s["folder"], b["folder"], b["address"]], [None, None, sample.SCAN])
                self.assertEqual([q["address"] for q in s["scans"]], [sample.SCAN])
                self.assertEqual(a.json(f"in/{i}@0/write", dict(write, over=True))["path"], f"exports/{i}/x.nrrd")
                self.assertEqual(json.loads(a.ask(f"in/{i}@0/write", write)[1])["need"], "over")
                said = [json.dumps(s), json.dumps(b)]
                full = OSError(28, "No room", os.path.join(folder, "exports", i))
                with mock.patch.object(out, "save", side_effect=full):
                    said.append(a.ask(f"in/{i}@0/write", write)[1].decode())
                self.assertIn("No room", said[-1])
                a.books.scans[i]["address"] = os.path.join(folder, "gone", "away.zarr")
                a.books.open.clear()
                said.append(a.ask(f"in/{i}/about")[1].decode())
                self.assertIn("where it was: away.zarr", said[-1])
                for t in said:
                    for bad in {folder, os.path.dirname(folder), os.path.dirname(at), os.path.expanduser("~")}:
                        for q in (
                            bad,
                            bad.replace("\\", "/"),
                            bad.replace("/", "\\"),
                            bad.replace("/", "\\").replace("\\", "\\\\"),
                        ):
                            self.assertNotIn(q.lower(), t.lower())

    def test_no_way_out(self):
        with running() as (a, i):
            for p in (
                "../settings.json",
                "..%2fsettings.json",
                "/etc/passwd",
                "C:/Windows/win.ini",
                "fonts/../../server.py",
                "in/..@0/about",
                "in/%2e%2e/about",
                f"in/{i}@0/export/../../x",
                f"in/{i}@0/tile/0/0/-1/0",
                f"in/{i}@0/tile/9/0/0/0",
                f"in/{i}@7/about",
                f"in/{i}@0/marks/x",
                "in/",
                "in",
            ):
                c, b = a.ask(p)
                self.assertIn(c, (400, 404), p)
                self.assertNotIn(b"import", b)

    def test_what_makes_no_sense_isnt_written(self):
        with running() as (a, i):
            s = lambda e: a.ask(f"in/{i}@0/save", dict(e, scan=i))[0]
            self.assertEqual(s(WRAP), 200)
            for bad in (
                dict(stroke("a", [(1, 1)]), z=96),
                dict(stroke("a", [(1, 1)]), level=1),
                dict(event="stroke", op="a", id="w", z=1, on={"0,0": "AAAA"}),
                dict(event="nonsense", op="a"),
                dict(event="structure", op="a", s={}),
                dict(event="ground", op="a"),
            ):
                self.assertEqual(s(bad), 409, bad)
            self.assertEqual(a.ask(f"in/{i}@0/save", dict(WRAP, op="b", scan="other"))[0], 409)
            with open(marks_file(a, i), encoding="utf8") as f:
                self.assertEqual([json.loads(l)["event"] for l in f], ["ground", "structure"])

    def test_a_line_cut_short_takes_no_other_with_it(self):
        with running() as (a, i):
            a.json(f"in/{i}@0/save", dict(WRAP, scan=i))
            with open(marks_file(a, i), "ab") as f:
                f.write(b'{"event":"stroke","op":"cu')
            a.json(f"in/{i}@0/save", dict(stroke("a", [(1, 1)]), scan=i))
            b = App(a.data)  # started anew
            try:
                self.assertEqual(
                    (list(b.json(f"in/{i}@0/marks/5")), b.json("shelf")["scans"][0]["marked"]["skipped"]), (["w"], 1)
                )
            finally:
                b.stop()

    def test_the_shelf(self):
        with running() as (a, i):
            self.assertEqual(a.ask("shelf/change", dict(id=i, um="abc"))[0], 409)
            q = a.json("shelf/change", dict(id=i, name="Roll <b>", um="9.6"))["scans"][0]
            self.assertEqual((q["name"], q["um"], a.json(f"in/{i}/about")["um"]), ("Roll <b>", [9.6] * 3, [9.6] * 3))
            a.json(f"in/{i}@0/save", dict(WRAP, scan=i))
            self.assertEqual(a.json("shelf/remove", dict(id=i))["scans"], [])
            self.assertEqual(a.ask(f"in/{i}/about")[0], 404)
            self.assertTrue(os.path.exists(marks_file(a, i)))

    def test_settings(self):
        with running() as (a, i):
            f = os.path.join(a.data, "settings.json")
            with open(f, "w") as h:
                h.write("{broken")
            with self.assertRaises(settings.Wrong):
                settings.load(a.data)
            with open(f) as h:
                self.assertEqual(h.read(), "{broken")  # never written over
            with open(f, "w") as h:
                json.dump(dict(port=9000, brush_sizes=[["Mine", 12]]), h)
            s = settings.load(a.data, port=9001)
            self.assertEqual((s["port"], s["brush_sizes"], s["address"]), (9001, [["Mine", 12.0]], "127.0.0.1"))


if __name__ == "__main__":
    unittest.main()
