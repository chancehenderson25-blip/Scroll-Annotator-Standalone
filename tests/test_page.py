"""The page in a real browser, with true mouse and pen events. Needs Playwright and Chrome (or Playwright's own Chromium):
    pip install playwright
Without them these tests are skipped. No real pen is used: the events come from the browser's own test door, with the pressure given.
"""

import json
import os
import re
import time
import unittest

import numpy as np

from scroll_annotator import store

from .common import App, from_outside, marks_file, running

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def browser(p):
    for how in (dict(channel="chrome"), {}):
        try:
            return p.chromium.launch(**how)
        except Exception:
            pass
    raise unittest.SkipTest("no Chrome and no Chromium")


class Page:
    """One open page of the app, on one scan."""

    def __init__(self, b, at, scan, size=(1500, 900), **more):
        self.ctx = b.new_context(viewport=dict(width=size[0], height=size[1]), **more)
        self.pg = self.ctx.new_page()
        self.pg.set_default_timeout(8000)
        self.faults = []
        self.pg.on("pageerror", lambda e: self.faults.append(str(e)))
        self.pg.on("console", lambda m: self.faults.append(m.text) if m.type == "error" else None)
        self.pg.goto(at + (f"#scan={scan}" if scan else ""))
        self.pen = self.ctx.new_cdp_session(self.pg)
        if scan:
            self.ready()

    def js(self, t):
        return self.pg.evaluate(t)

    def until(self, t, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            try:
                v = self.js(t)
            except Exception:
                v = None  # the page is just loading anew
            if v:
                return v
            time.sleep(0.04)
        raise AssertionError("never came: " + t + " " + str(self.faults))

    def ready(self):
        self.until("!!B&&!scrOn&&!!marks.get(Z())?.ok&&!!mapOf(Z()).d")

    def saved(self):
        self.until("!queue.length&&!sending")

    def key(self, k):
        self.pg.keyboard.press(k)

    def spot(self, y, x):
        """Where a voxel lies on the screen."""
        return self.js(f"(b=>[b.left+(ox+({x}+.5)*s)/r,b.top+(oy+({y}+.5)*s)/r])(c.getBoundingClientRect())")

    def line(self, *yx, button="left"):
        """A mouse stroke through voxels."""
        l = [self.spot(*p) for p in yx]
        self.pg.mouse.move(*l[0])
        self.pg.mouse.down(button=button)
        for p in l[1:]:
            self.pg.mouse.move(*p, steps=6)
        self.pg.mouse.up(button=button)
        self.saved()

    def touch_pen(self, kind, y, x, force=0.0, down=True, button="left"):
        X, Y = self.spot(y, x)
        self.pen.send(
            "Input.dispatchMouseEvent",
            dict(
                type=kind,
                x=X,
                y=Y,
                pointerType="pen",
                force=force,
                button=button if down else "none",
                buttons={"left": 1, "right": 2}[button] if down else 0,
                clickCount=1 if kind != "mouseMoved" else 0,
            ),
        )

    def on(self, i, z=None):
        """How many voxels of a structure the page has on a slice, and a picture of them."""
        l = self.js(f"[...marks.get({'Z()' if z is None else z})?.by.get({json.dumps(i)})||[]].map(([n,t])=>[n,pack(t.a)])")
        a = np.zeros((256, 256), bool)
        for n, b in l:
            y, x = store.corner(n)
            if y < 4 and x < 4:
                a[y * 64 : y * 64 + 64, x * 64 : x * 64 + 64] = store.bits(b)
        return a

    def close(self):
        self.ctx.close()


def voxels(a, scan, i, z):
    """The same from the marks file."""
    out = np.zeros((256, 256), bool)
    p = store.voxels(store.load(marks_file(a, scan)), i)
    p = p[p[:, 0] == z]
    out[p[:, 1], p[:, 2]] = True
    return out


def last_stroke(a, scan):
    with open(marks_file(a, scan), encoding="utf8") as f:
        return json.loads([l for l in f if '"stroke"' in l][-1])


@unittest.skipUnless(sync_playwright, "Playwright isn't installed")
class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.b = browser(cls.p)
        cls.addClassCleanup(cls.b.close)

    def open(self, a, i, *size, **more):
        p = Page(self.b, a.at, i, *size, **more)
        self.addCleanup(lambda: self.assertEqual(p.faults, []))
        return p

    def test_paint_undo_close_open_again(self):
        with running() as (a, i):
            p = self.open(a, i)
            self.assertEqual(p.js("Z()"), 48)
            p.key("n")
            w = p.js("sel")
            p.line((60, 60), (60, 100), (90, 120))
            self.assertEqual(p.js("undos.length"), 1)
            # what the ring showed is what was painted: the same rule in rows() and stamp()
            path = last_stroke(a, i)["path"]
            ring = np.zeros((256, 256), bool)
            for y, x, d in path:
                for r, u, v in p.js(f"rows({y},{x},{d})"):
                    ring[r, u:v] = True
            one = p.on(w)
            self.assertTrue(one.any() and one[ring].all() and one.sum() < ring.sum() * 3)
            np.testing.assert_array_equal(voxels(a, i, w, 48), one)
            p.line((150, 60), (150, 100))
            two = p.on(w)
            p.key("Control+z")
            p.saved()
            np.testing.assert_array_equal(voxels(a, i, w, 48), one)
            p.key("Control+Shift+Z")
            p.saved()
            np.testing.assert_array_equal(voxels(a, i, w, 48), two)
            p.key("x")
            p.line((60, 50), (60, 90))
            p.key("b")
            three = p.on(w)
            self.assertLess(three.sum(), two.sum())
            p.key("e")
            p.until("Z()===58")
            p.close()
            a.stop()  # the program too ends and starts again
            c = App(a.data, a.port)
            try:
                p = self.open(c, i)
                self.assertEqual((p.js("Z()"), p.js("S.map(q=>q.name)")), (48, ["Wrap 001"]))
                np.testing.assert_array_equal(p.on(w), three)
                np.testing.assert_array_equal(voxels(a, i, w, 48), three)
                p.close()
            finally:
                c.stop()
                a.app = App(a.data).app  # for the cleaning up

    def test_the_tree_of_structures(self):
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            for what in ("Ply", "Inter-wrap gap", "Intra-wrap gap"):
                p.pg.click("#addb")
                p.pg.locator("#addm .ad", has=p.pg.locator(f"span:text-is('{what}')")).click()
            p.key("n")
            p.saved()
            rows = p.js(
                "[...document.querySelectorAll('#tree .s')].map(e=>[e.classList.contains('kid'),e.querySelector('span').textContent.replace(/\\s+/g,' ').trim()])"
            )
            self.assertEqual(
                [(k, re.sub(r"\W", "", n)) for k, n in rows],
                [
                    (False, "Wrap001"),
                    (True, "Innerply"),
                    (True, "Outerply"),
                    (True, "Interwrapgap001"),
                    (True, "Intrawrapgap001"),
                    (False, "Wrap002"),
                ],
            )
            p.pg.locator("#tree .s", has_text="Inner ply").click()
            p.key("p")
            self.assertEqual(p.js("get(sel).name"), "Outer ply")
            p.pg.locator("#tree .s", has_text="Inter-wrap").click()
            p.pg.click("#moreb")
            p.pg.select_option("#second", label="Wrap 002")
            p.saved()
            s = store.load(marks_file(a, i))["structures"].values()
            name = {q["id"]: q["name"] for q in s}
            self.assertEqual(
                [[name[k] for k in q["parents"]] for q in s if q["type"] == "inter-wrap gap"], [["Wrap 001", "Wrap 002"]]
            )
            p.close()

    def test_hand_and_linked_navigation(self):
        with running() as (a, i):
            p = self.open(a, i)
            self.assertEqual(p.js("mode"), "hand")
            p.pg.click("[data-count='3']")
            p.key("n")
            p.pg.click("#mpaint")
            self.assertEqual(p.js("mode"), "hand")
            headers = p.pg.locator(".viewport header")
            mouse = p.pg.mouse
            labels = p.pg.locator(".viewport output")
            def select(n):
                headers.nth(n).click(position={"x": 3, "y": 8})
                return p.js("s")
            def drag():
                mouse.move(*p.spot(128, 128))
                mouse.down()
                mouse.move(*p.spot(140, 149), steps=5)
                mouse.up()
            peer = select(1)
            initial = select(0)
            mouse.move(*p.spot(128, 128))
            mouse.wheel(0, -120)
            p.until(f"s > {initial}")
            self.assertEqual(p.js("Z()"), 48)
            self.assertEqual(select(1), peer)
            select(0)
            p.pg.click("#linkZoom")
            mouse.move(*p.spot(100, 90))
            mouse.wheel(0, -120)
            p.until(f"s > {initial} * 1.4")
            self.assertGreater(select(1), peer)
            p.pg.click("#linkZoom")
            select(0)
            mouse.move(*p.spot(128, 128))
            mouse.wheel(0, 120)
            p.until(f"s < {initial} * 1.4")
            select(0)
            drag()
            p.until("document.querySelectorAll('.viewport output')[1].textContent !== 'Y 128'")
            frozen = labels.nth(1).inner_text()
            headers.nth(1).get_by_text("Linked").click()
            select(0)
            drag()
            self.assertEqual(labels.nth(1).inner_text(), frozen)
            p.pg.click("#linkMotion")
            previous = labels.nth(2).inner_text()
            drag()
            self.assertEqual(labels.nth(2).inner_text(), previous)
            p.pg.click("#linkMotion")
            p.until("document.querySelectorAll('.viewport button.linked').length===3")
            self.assertNotEqual(labels.nth(2).inner_text(), previous)
            self.assertEqual(p.js("undos.length"), 0)
            mouse.move(*p.spot(128, 128))
            mouse.wheel(0, 120)
            p.until(f"s <= {initial} + .001")
            p.pg.keyboard.down("Shift")
            mouse.wheel(0, 120)
            p.pg.keyboard.up("Shift")
            p.until("Z()===49")
            p.close()

    def test_arrange_views(self):
        with running() as (a, i):
            p = self.open(a, i)
            p.pg.click("[data-count='3']")
            def drag(selector, dx, dy):
                rect = p.pg.locator(selector).first.bounding_box()
                x, y = rect["x"] + rect["width"]/2, rect["y"] + rect["height"]/2
                p.pg.mouse.move(x, y)
                p.pg.mouse.down()
                p.pg.mouse.move(x+dx, y+dy, steps=6)
                p.pg.mouse.up()
            panes = p.pg.locator(".viewport")
            before = panes.first.bounding_box()
            drag(".divider.columns", 100, 0)
            drag(".divider.rows", 0, 60)
            drag(".grip", 150, 550)
            self.assertEqual(p.pg.locator(".viewport select").first.input_value(), "yz")
            after = panes.first.bounding_box()
            self.assertGreater(after["width"], before["width"]+95)
            self.assertGreater(after["height"], before["height"]+55)
            expand = p.pg.locator(".expand").first
            expand.click()
            self.assertEqual(p.pg.locator(".viewport:visible").count(), 1)
            expand.click()
            self.assertEqual(p.pg.locator(".viewport:visible").count(), 3)
            self.assertEqual(panes.first.bounding_box(), after)
            p.close()

    def test_two_bundles_keep_both_exports(self):
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            p.line((50, 50), (120, 120))
            p.pg.click("#expb")
            for _ in range(2):
                p.pg.click("#fvc3d")
                p.until("$('fsaid').textContent.includes('bundle saved:')", 15)
            files = os.listdir(os.path.join(a.data, "exports", i))
            for kind in ("points", "labels"):
                self.assertEqual(sum(n.startswith(f"vc3d-wraps-{kind}-") for n in files), 2, files)
            p.close()

    def test_pair_same_level_and_receive_stroke(self):
        from unittest.mock import patch

        with running() as (a, i), patch("scroll_annotator.pairing.local_ipv4", return_value="127.0.0.1"):
            pc = self.open(a, i + "@1", (1280, 720))
            ctx = self.b.new_context(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
            try:
                pc.pg.click("#pairb")
                pc.pg.locator("#pairqr svg").wait_for()
                phone = ctx.new_page()
                phone.goto(pc.pg.inner_text("#pairurl"))
                self.assertEqual(phone.inner_text(".code"), pc.pg.inner_text("#paircode"))
                pc.pg.get_by_role("button", name="Allow", exact=True).click()
                for _ in range(60):
                    try:
                        if phone.evaluate("typeof B !== 'undefined' && B && B.visitor && B.level === 1"):
                            break
                    except Exception:
                        pass  # navigation from the pairing page
                    time.sleep(0.2)
                else:
                    self.fail("Phone did not open the shared resolution")
                pc.key("Escape")
                pc.key("n")
                pc.line((50, 50), (66, 60))
                wrap = json.dumps(pc.js("sel"))
                for _ in range(75):
                    if phone.evaluate(f"marks.get(Z())?.by.get({wrap})?.size > 0"):
                        break
                    time.sleep(0.2)
                else:
                    self.fail("Phone did not receive the desktop stroke")
            finally:
                ctx.close()
                a.app.pairing.stop()
                pc.close()

    def test_snap_and_sync_source(self):
        with running() as (a, i):
            p = self.open(a, i)
            pg = p.pg
            pg.click("[data-count='3']")
            def layout(name):
                pg.click("#snapButton")
                pg.click(f"[data-layout={name}]")
            layout("columns")
            panes = pg.locator(".viewport")
            self.assertEqual(len({v.bounding_box()["y"] for v in panes.all()}), 1)
            pg.click("#linkMotion")
            pg.locator(".viewport header").first.get_by_title("Next slice (E)").click()
            self.assertEqual(p.js("Z()"), 49)
            # Wheel activation must not silently change the source.
            panes.nth(1).locator("canvas").hover()
            pg.mouse.wheel(0, -120)
            p.until("Views.vertical()")
            self.assertIn("Last clicked: 1 XY", pg.locator("#syncSource option:checked").inner_text())
            pg.click("#linkMotion")
            p.until("Z()===49 && $('zn').value==='49'")
            pg.click("#linkMotion")
            pg.select_option("#syncSource", "0")
            layout("grid")
            self.assertEqual(pg.locator(".emptySlot").count(), 1)
            pg.locator(".grip").first.drag_to(pg.locator(".emptySlot"))
            self.assertEqual(pg.locator(".syncLead select").input_value(), "xy")
            self.assertIn("Main: 3 XY", pg.locator("#syncSource option:checked").inner_text())
            layout("left")
            self.assertGreater(panes.first.bounding_box()["height"], panes.last.bounding_box()["height"])
            panes.first.locator("header").get_by_title("Next slice (E)").click()
            p.until("document.querySelector('.viewport output').textContent==='Y 129'")
            pg.click("#linkMotion")
            p.until("Z()===49 && document.querySelector('.viewport output').textContent==='Y 128'")
            layout("grid")
            pg.click(".emptySlot button")
            self.assertEqual(panes.count(), 4)
            self.assertEqual(pg.locator(".emptySlot").count(), 0)
            self.assertEqual(pg.locator(".syncLead select").input_value(), "xy")
            p.close()

    def test_plane_workspace(self):
        """The rendered plane and the saved voxels agree, even across slices."""
        with running() as (a, i):
            p = self.open(a, i)
            p.pg.click("[data-count='4']")
            p.pg.click("#addView")
            self.assertEqual(p.pg.locator(".viewport").count(), 5)
            p.pg.click("[data-count='2']")
            p.pg.locator(".viewport header").nth(1).click(position={"x": 3, "y": 8})
            p.until("Views.vertical() && !document.querySelector('.active small').textContent")
            p.key("n")
            w = p.js("sel")
            p.js("setBrush(1)")
            p.line((44, 105), (52, 105))
            saved = store.voxels(store.load(marks_file(a, i)), w)
            self.assertEqual(sorted(saved.tolist()), [[z, 128, 105] for z in range(44, 53)])
            p.js("undo()")
            p.saved()
            self.assertFalse(store.count(store.load(marks_file(a, i)), w))
            p.js("redo()")
            p.saved()
            np.testing.assert_array_equal(store.voxels(store.load(marks_file(a, i)), w), saved)
            p.key("h")
            p.pg.keyboard.down("Control")
            p.pg.mouse.click(*p.spot(52, 105))
            p.pg.keyboard.up("Control")
            p.until("Z()===52 && document.querySelector('.viewport output').textContent==='Z 48'")
            p.key("h")
            self.assertEqual(p.js("Z()"), 48)
            # Change the first viewport to YZ, draw there, then use a second XY.
            p.pg.locator(".viewport select").first.select_option("yz")
            p.until("document.querySelector('.active select').value==='yz' && !document.querySelector('.active small').textContent")
            p.line((44, 110), (44, 115))
            self.assertTrue(voxels(a, i, w, 44)[110:116, 128].all())
            p.pg.locator(".viewport select").nth(1).select_option("xy")
            p.ready()
            p.line((90, 100), (90, 118))
            self.assertTrue(voxels(a, i, w, 48)[90, 100:119].all())
            p.close()

    def test_oblique_offline(self):
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            p.saved()
            w = p.js("sel")
            p.js("setBrush(1)")
            p.pg.locator(".viewport select").select_option("angle")
            angle = p.pg.locator(".viewport input")
            angle.fill("45")
            angle.press("Tab")
            p.until("document.querySelector('.active output').textContent==='45°' && !document.querySelector('.active small').textContent")
            p.ctx.set_offline(True)
            p.pg.mouse.move(*p.spot(48, -10))
            p.pg.mouse.down()
            p.pg.mouse.move(*p.spot(52, -10), steps=4)
            p.pg.mouse.up()
            p.until("queue.length===5 && /NOT SAVED/.test($('alarm').textContent)")
            p.ctx.set_offline(False)
            p.saved()
            p.faults[:] = [f for f in p.faults if "net::ERR_INTERNET_DISCONNECTED" not in f]
            saved = store.voxels(store.load(marks_file(a, i)), w)
            self.assertEqual(sorted(saved.tolist()), [[z, 121, 121] for z in range(48, 53)])
            p.close()

    def test_every_tool_once(self):
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            w = p.js("sel")
            for y in (60, 100):
                p.line((y, 60), (y, 100))
            for x in (60, 100):
                p.line((60, x), (100, x))
            n = p.on(w).sum()
            p.key(".")
            p.pg.mouse.click(*p.spot(80, 80))
            p.saved()
            self.assertGreater(p.on(w).sum(), n + 800)  # filled
            p.key("b")
            p.line((200, 60), (200, 90))
            p.key("n")
            v = p.js("sel")
            p.key("t")
            p.pg.mouse.click(*p.spot(200, 70))
            p.saved()
            self.assertGreater(p.on(v)[195:206].sum(), 100)
            self.assertEqual(p.on(w)[190:].sum(), 0)  # moved over
            p.key("d")
            p.pg.mouse.click(*p.spot(200, 70))
            p.saved()
            self.assertEqual(p.js("live().length"), 3)  # split off
            # ruler and profile
            p.key("r")
            p.line((128, 30), (128, 70))
            p.until("ruler&&ruler.values&&Math.abs(ruler.values.length-81)<2")
            self.assertRegex(
                p.js("$('rult').textContent"), r"^(399|40[01])\.\d .m  (39\.9|40\.[01]) voxels"
            )  # as near as a point of the screen allows
            p.pg.click("#ruls")
            p.until("!/Reading/.test($('ruln').textContent)&&ruler.values")
            p.pg.click("#rulk")
            p.saved()
            p.key("Escape")
            # a place with a note
            p.pg.click("#moretools")
            p.pg.click("#plb")
            p.pg.fill("#pnote", "look <here>")
            p.pg.check("#punsure")
            p.pg.click("#pkeep")
            p.saved()
            self.assertEqual(
                p.js("places.map(q=>[q.note.slice(0,11),q.unsure])"),
                [[p.js("$('rult').textContent")[:11].replace("  ", ", "), False], ["look <here>", True]],
            )
            with p.pg.expect_download() as d:
                p.pg.click("#exp")
            with open(d.value.path(), encoding="utf8") as f:
                r = json.load(f)
            self.assertEqual((len(r["structures"]), len(r["places"]), r["source"]["shape"]), (3, 2, [96, 256, 256]))
            p.pg.click("#plx")
            # widths, overlaps, 3D
            p.js(f"pick('{w}')")
            p.pg.click("#moreb")
            p.pg.click("#wide")
            p.until("$('widl').rows.length===2")
            p.pg.click("#widx")
            p.line((200, 60), (200, 90))
            p.pg.click("#clash")
            p.until("isOpen('wid')&&$('widl').rows.length===1&&/Wrap 001 and Wrap 00/.test($('widl').textContent)")
            p.pg.click("#widx")
            # Three linked cameras, then a bare comparison view.
            p.key("c")
            p.until("document.querySelectorAll('.viewport').length===3")
            p.key("c")
            p.key("v")
            p.until("document.querySelectorAll('.viewport').length===2")
            p.key("h")
            p.key("e")
            p.ready()
            p.until("document.querySelectorAll('.viewport output')[1].textContent==='Z 48'")
            self.assertEqual(p.js("Z()"), 58)
            p.key("v")
            p.key("m")
            p.pg.mouse.move(*p.spot(90, 90))
            self.assertTrue(p.js("lens"))
            p.key("m")
            p.key("o")
            self.assertTrue(p.js("hide"))
            p.key("o")
            # copy a trace, shift it, keep it
            p.key("i")
            p.until("guess")
            p.key("ArrowRight")
            p.key("y")
            p.saved()
            np.testing.assert_array_equal(p.on(w)[:, 1:], voxels(a, i, w, 48)[:, :-1])
            # examined
            p.pg.check("#ex")
            p.key("j")
            p.saved()
            q = store.load(marks_file(a, i))
            self.assertEqual((q["examined"], len(q["regions"])), ({58: True}, 1))
            # slide show
            p.pg.click("#moretools")
            p.pg.click("#play")
            z = p.js("Z()")
            p.until(f"film.run&&Z()!=={z}")
            p.key("Escape")
            self.assertFalse(p.js("film.run"))
            # what card and list carry still works after all this: undo everything
            for _ in range(p.js("undos.length")):
                p.key("Control+z")
                p.until("!turn.busy")
                p.saved()
            self.assertEqual(sum(len(b) for by in store.load(marks_file(a, i))["marks"].values() for b in by.values()), 0)
            p.key("?")
            self.assertIn("Only this computer", p.js("$('helpc').textContent"))
            p.key("Escape")
            p.close()

    def test_follow_and_suggest(self):
        """A suggestion is shifted, dropped or kept, and only what was kept is in the file."""
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            w = p.js("sel")
            p.line((60, 60), (60, 100), (90, 120))
            p.saved()
            size = os.path.getsize(marks_file(a, i))
            p.pg.fill("#step", "4")
            p.key("e")
            p.until("Z()===52&&marks.get(52)?.ok")
            p.pg.mouse.move(*p.spot(150, 150))
            p.key("f")
            p.until("guess&&guess.z===52&&$('gst').textContent")
            self.assertIn("Followed from slice 48 (match", p.js("$('gst').textContent"))
            self.assertIn("Check against the scan", p.js("$('gst').textContent"))
            p.key("Escape")  # dropped
            self.assertIsNone(p.js("guess"))
            p.key("f")
            p.until("guess")
            p.key("ArrowDown")
            self.assertEqual((os.path.getsize(marks_file(a, i)), p.on(w).sum()), (size, 0))
            p.key("y")  # kept, one voxel lower
            p.saved()
            l = last_stroke(a, i)
            self.assertEqual((l["z"], l["how"], l["from"], l["shifted"]), (52, "followed trace accepted", [48], [1, 0]))
            np.testing.assert_array_equal(voxels(a, i, w, 52), p.on(w))
            p.key("Shift+F")  # a step on, and follow
            p.until("Z()===56&&guess&&guess.z===56")
            p.key("Shift+Y")  # keep, a step on, and follow
            p.until("Z()===60&&guess&&guess.z===60")
            p.key("Escape")
            p.pg.fill("#step", "2")
            p.key("q")
            p.key("q")
            p.key("q")
            p.until("Z()===54&&marks.get(54)?.ok")
            p.key("u")
            p.until("guess&&guess.z===54&&$('gst').textContent")
            self.assertIn("Suggested from slices 52 and 56", p.js("$('gst').textContent"))
            self.assertEqual(sorted(store.load(marks_file(a, i))["marks"]), [48, 52, 56])
            p.pg.click("#yes")
            p.saved()
            self.assertEqual((last_stroke(a, i)["z"], last_stroke(a, i)["from"]), (54, [52, 56]))
            p.key("Control+z")
            p.saved()
            self.assertEqual(voxels(a, i, w, 54).sum(), 0)
            p.close()

    def test_out_and_in_again(self):
        """Saved as a file, asked before it is written over, looked at, brought in, seen, and taken out again."""
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            w = p.js("sel")
            p.line((60, 60), (60, 100), (90, 120))
            p.pg.click("#moretools")
            p.pg.click("#plb")
            p.pg.click("#filb")
            p.pg.select_option("#fform", "nrrd")
            p.pg.fill("#fname", "mine")
            p.pg.click("#fsave")
            p.pg.locator("#fsaid", has_text="Saved: ").wait_for()
            path = p.pg.locator("#fsaid p").first.inner_text().removeprefix("Saved: ")
            self.assertTrue(path.endswith("/mine.nrrd") and os.path.exists(path), path)
            self.assertFalse(p.pg.locator("#fover").is_visible())
            p.pg.click("#fsave")
            p.pg.locator("#fsaid.bad", has_text="is there already").wait_for()
            p.faults.clear()  # the browser notes the refusal as an error of its own
            p.pg.click("#fover")
            p.pg.locator("#fsaid", has_text="Saved: ").wait_for()
            p.pg.select_option("#fform", "points")
            p.pg.fill("#fnth", "1")
            p.pg.click("#fsave")
            p.pg.locator("#fsaid", has_text="same_windings.json").wait_for()
            for f, n in ((path, "1 structure"), (path.removesuffix(".nrrd"), "1 collection")):
                p.pg.fill("#bpath", f)
                p.pg.click("#blook")
                p.pg.locator("#bsaid", has_text="Nothing you made is changed").wait_for()
                p.pg.click("#btake")
                p.pg.locator("#blist .pr", has_text=n).wait_for()
                p.ready()
            self.assertEqual(p.js("live().map(q=>q.name)"), ["Wrap 001", "Wrap 001 (2)"])
            new = p.js("live()[1].id")
            np.testing.assert_array_equal(p.on(new), p.on(w))
            self.assertGreater(p.js("marks.get(Z()).dots.length"), 3)
            for _ in range(2):
                b = p.pg.locator("#blist .pr button").first
                b.click()
                b.click()
                p.saved()
            self.assertEqual((p.js("live().length"), p.js("B.points.length")), (1, 0))
            s = store.load(marks_file(a, i))
            self.assertEqual((s["structures"][new]["removed"], store.collections(s)), (True, []))
            np.testing.assert_array_equal(voxels(a, i, w, 48), p.on(w))
            p.close()

    def test_the_shelf_first(self):
        with running() as (a, i):
            p = self.open(a, "")
            p.pg.click("[data-tab=mine]")
            p.pg.locator(".what h2", has_text="Made up").wait_for()
            self.assertIn("Only this computer", p.pg.locator("#shelf footer").inner_text())
            self.assertEqual(a.ask("gallery/preview/" + i)[1][:4], b"SHP1")
            p.pg.click(".mycard button[data-mine]")
            p.pg.locator(".gone .gstage").wait_for()
            p.pg.click("[data-dismiss]")
            p.pg.click("[data-newscan]")
            p.pg.fill("[name=address]", "C:/no/such/folder")
            p.pg.click("form.add .go")
            p.pg.locator(".say", has_text="no such folder").wait_for()
            p.pg.click("[data-dismiss]")
            p.faults.clear()  # the browser notes the refusal as an error of its own
            p.pg.select_option("[data-size]", "1")
            p.pg.click("[data-open]")
            p.ready()
            self.assertEqual(p.js("[B.level,B.w,N(Z())]"), [1, 128, 48])
            p.key("n")
            w = p.js("sel")
            p.line((30, 30), (30, 50))
            s = store.load(marks_file(a, i))
            self.assertEqual(list(store.made_at(s, w)), [1])
            self.assertEqual(sorted(set(store.voxels(s, w)[:, 0].tolist())), [48, 49])
            p.pg.click("#scb")
            p.pg.click("[data-tab=mine]")
            p.pg.locator(".what", has_text="1 wrap, 1 marked slice").wait_for()
            p.pg.select_option("[data-size]", "0")
            p.pg.click("[data-open]")
            p.until("B&&B.level===0&&!scrOn")
            p.ready()
            p.until("marks.get(Z()).far.length===1")
            p.close()  # seen at the full size too

    def test_the_page_of_a_visitor(self):
        with running() as (a, i), from_outside(a):
            p = self.open(a, "")
            p.pg.locator(".add", has_text="Only on the computer that runs the app").wait_for()
            self.assertEqual(p.pg.locator("[name=address]").count(), 0)
            self.assertIn("saved on the host computer", p.pg.locator("#shelf footer").inner_text())
            p.pg.click("[data-edit]")
            p.pg.fill("[name=name]", "Another name")
            p.pg.click("form.edit .go")
            p.pg.locator(".what h2", has_text="Another name").wait_for()
            self.assertEqual(p.pg.locator("[name=address]").count(), 0)
            p.pg.click("[data-open]")
            p.ready()
            p.js("newWrap()")
            p.line((30, 30), (30, 50))
            p.js("$('filb').onclick()")
            self.assertFalse(p.pg.locator("#bpath").is_visible() or p.pg.locator("#blook").is_visible())
            self.assertIn("Only on the computer", p.pg.locator("#bsaid").inner_text())
            p.pg.click("#fsave")
            p.pg.locator("#fsaid", has_text="Saved: exports/").wait_for()
            p.close()

    def test_a_full_size_that_cannot_be_read(self):
        with running() as (a, i):
            a.books.scans[i]["unread"] = [0]
            p = self.open(a, "")
            p.pg.click("[data-tab=mine]")
            p.pg.locator(".what", has_text="Couldn\u2019t be read: full size").wait_for()
            p.close()

    def pressed(self, size, **more):
        """The same stroke, light, middle and hard, by pen; then by mouse. Gives widths and checks ring, paint and file against each other."""
        with running() as (a, i):
            p = self.open(a, i, size, **more)
            self.assertEqual(p.js("small"), size[0] < 700)
            p.js("newWrap()")
            w = p.js("sel")
            p.js("setBrush(20)")
            p.js("goTo(48,128,128,1.4)")
            p.js("sheet('')")
            p.ready()
            self.assertTrue(p.js("pens.pressure"))
            got = {}
            for y, force in ((60, 0.1), (100, 0.4), (140, 0.9)):
                p.touch_pen("mouseMoved", y, 80, 0, down=False)
                p.touch_pen("mousePressed", y, 80, force)
                for x in range(85, 141, 5):
                    p.touch_pen("mouseMoved", y, x, force)
                ring = p.js("nib()")
                p.touch_pen("mouseReleased", y, 140)
                p.saved()
                e = last_stroke(a, i)
                across = int(voxels(a, i, w, 48)[y - 15 : y + 16, 110].sum())
                self.assertEqual(
                    {ring, across, int(p.on(w)[y - 15 : y + 16, 110].sum())} | {q[2] for q in e["path"]}, {ring}, force
                )
                got[force] = across
            # the ring of a pen in the air is the widest it can paint, and says that it is
            p.touch_pen("mouseMoved", 180, 80, 0, down=False)
            self.assertEqual(p.js("[nib(),upTo()]"), [20, True])
            before = p.on(w)
            # one stroke from light to hard, and back with one undo
            p.touch_pen("mouseMoved", 180, 70, 0, down=False)
            p.touch_pen("mousePressed", 180, 70, 0.1)
            for k in range(1, 15):
                p.touch_pen("mouseMoved", 180, 70 + 5 * k, 0.1 + 0.06 * k)
            p.touch_pen("mouseReleased", 180, 140)
            p.saved()
            v = p.on(w)[165:196].sum(0)
            self.assertTrue(v[75] < v[100] < v[125] <= 20, (v[75], v[100], v[125]))
            p.js("undo()")
            p.until("!turn.busy")
            p.saved()
            np.testing.assert_array_equal(p.on(w), before)
            np.testing.assert_array_equal(voxels(a, i, w, 48), before)
            # switched off: the plain width at any pressure
            p.js("$('prs').onclick()")
            p.touch_pen("mousePressed", 200, 80, 0.1)
            for x in range(85, 141, 5):
                p.touch_pen("mouseMoved", 200, x, 0.1)
            p.touch_pen("mouseReleased", 200, 140)
            p.saved()
            self.assertEqual(p.on(w)[185:216, 110].sum(), 20)
            p.js("$('prs').onclick()")
            self.assertTrue(p.js("pens.pressure"))
            if size[0] > 700:
                p.line((30, 80), (30, 140))
                self.assertEqual(p.on(w)[15:46, 110].sum(), 20)  # a mouse paints the plain width
            # the button held erases
            n = p.on(w).sum()
            p.touch_pen("mouseMoved", 100, 80, 0, down=False)
            p.touch_pen("mousePressed", 100, 80, 0.9, button="right")
            for x in range(85, 141, 5):
                p.touch_pen("mouseMoved", 100, x, 0.9, button="right")
            p.touch_pen("mouseReleased", 100, 140, button="right")
            p.saved()
            self.assertLess(p.on(w).sum(), n)
            p.close()
            return got

    def test_pen_pressure_wide(self):
        self.assertEqual(self.pressed((1500, 900)), {0.1: 7, 0.4: 13, 0.9: 20})

    def test_pen_pressure_phone(self):
        self.assertEqual(self.pressed((412, 915), has_touch=True, is_mobile=True), {0.1: 7, 0.4: 13, 0.9: 20})

    def test_touch(self):
        """Fingers: without a pen on a wide screen a finger paints; once a pen was seen it moves the scan, and a palm does nothing."""
        with running() as (a, i):
            p = self.open(a, i, (1500, 900), has_touch=True)
            p.key("n")
            w = p.js("sel")

            def finger(kind, *pts):
                p.pen.send(
                    "Input.dispatchTouchEvent",
                    dict(type=kind, touchPoints=[dict(x=x, y=y, id=k) for k, (x, y) in enumerate(pts)]),
                )

            q, u = p.spot(60, 80), p.spot(60, 120)
            finger("touchStart", q)
            finger("touchMove", u)
            finger("touchEnd")
            p.saved()
            n = p.on(w).sum()
            self.assertGreater(n, 100)
            p.touch_pen("mousePressed", 100, 80, 0.8)  # the pen is down: a palm that lands now does nothing
            o = p.js("[ox,oy,s]")
            finger("touchStart", p.spot(180, 180))
            finger("touchMove", p.spot(190, 210))
            finger("touchEnd")
            p.touch_pen("mouseMoved", 100, 100, 0.8)
            p.touch_pen("mouseReleased", 100, 100)
            p.saved()
            self.assertEqual(p.js("[ox,oy,s]"), o)
            m = p.on(w).sum()
            self.assertGreater(m, n)
            time.sleep(0.7)
            x, y = p.spot(100, 100)
            finger("touchStart", (x, y))
            finger("touchMove", (x + 50, y))
            finger("touchEnd")
            time.sleep(0.1)
            self.assertNotEqual(p.js("[ox,oy,s]"), o)
            self.assertEqual(p.on(w).sum(), m)  # a finger moves the scan now
            z = p.js("s")
            finger("touchStart", (x, y), (x + 100, y))
            finger("touchMove", (x - 50, y), (x + 150, y))
            finger("touchEnd")
            time.sleep(0.1)
            self.assertGreater(p.js("s"), 1.5 * z)
            p.close()

    def test_two_pages(self):
        """What one page paints late covers nothing of what the other painted meanwhile."""
        with running() as (a, i):
            p = self.open(a, i)
            p.key("n")
            w = p.js("sel")
            p.line((60, 60), (60, 100))
            q = self.open(a, i)
            q.js(f"pick('{w}')")
            q.key("b")
            p.ctx.set_offline(True)
            x = [p.spot(60, 60), p.spot(100, 60)]
            p.pg.mouse.move(*x[0])
            p.pg.mouse.down()
            p.pg.mouse.move(*x[1], steps=5)
            p.pg.mouse.up()
            p.until("queue.length===1&&/NOT SAVED/.test($('alarm').textContent)")
            q.line((60, 100), (100, 100))
            other = q.on(w)
            self.assertTrue(other.any())
            p.ctx.set_offline(False)
            p.saved()
            v = voxels(a, i, w, 48)
            self.assertTrue(v[other].all() and v[90, 60])
            p.faults.clear()
            q.close()
            p.close()

    def test_unread_ground_is_not_painted(self):
        import shutil, tempfile
        from scroll_annotator import sample
        from .common import small_scroll

        with running() as (a, i), tempfile.TemporaryDirectory() as d:
            shutil.copytree(f"{small_scroll()}/{sample.SCAN}", d + "/broken.zarr")
            f = d + "/broken.zarr/0/0/0/0"
            with open(f, "rb") as h:
                b = h.read(900)
            with open(f, "wb") as h:
                h.write(b)
            broken = a.books.add(d + "/broken.zarr")["id"]
            p = self.open(a, i)

            def late(route):
                """The answer from before any part was found broken, which comes only after one was."""
                copy, end = a.books.scan(broken).copies[0], time.time() + 8
                while not copy.unread and time.time() < end:
                    time.sleep(0.05)
                time.sleep(0.5)
                route.fulfill(json=dict(all=0))

            p.pg.route(f"**/in/{broken}*/pieces/*", late, times=1)
            p.pg.goto(a.at + f"#scan={broken}")
            p.until(f"SCAN==='{broken}'&&!!B")
            p.until("unread")
            p.key("n")
            w = p.js("sel")
            p.pg.mouse.click(*p.spot(60, 60))
            self.assertIn("read", p.js("note"))
            self.assertEqual(p.on(w).sum(), 0)
            p.line((60, 100), (60, 160))
            self.assertEqual((p.on(w)[:, :128].sum(), p.on(w)[:, 128:].sum() > 0), (0, False))  # begun on it: no stroke at all
            p.line((60, 170), (60, 100))
            v = p.on(w)
            self.assertTrue(v[:, 128:].any() and not v[:, :128].any())
            p.close()  # it stops at the edge


if __name__ == "__main__":
    unittest.main()
