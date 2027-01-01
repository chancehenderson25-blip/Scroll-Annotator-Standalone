"""The program behind the page: it gives out the page, tiles of the scans and the marks, and takes new marks. Nothing here opens a path that
came with a request: files of the page are picked from a fixed list, scans by their name on the shelf."""

import gzip
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import time
import traceback
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from urllib.parse import parse_qs, urlsplit

import numpy as np

from . import catalog, follow, formats, gallery, look, pairing, piece, scans, settings, shelf, surface
from .formats import bring, out

HERE = os.path.dirname(os.path.abspath(__file__)) + "/page"
KINDS = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}
PAGE = {
    os.path.relpath(os.path.join(r, f), HERE).replace("\\", "/"): os.path.join(r, f)
    for r, _, l in os.walk(HERE)
    for f in l
    if os.path.splitext(f)[1] in KINDS
}
ONLY_OURS = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'self'; form-action 'none'"
LARGEST = 50_000_000  # bytes of one line
ONLY_HERE = "New scans and files are taken only on the computer that runs the app, from a page opened there at 127.0.0.1"


def changed():
    """When a file of the page was last changed: an open page loads itself anew then."""
    return max(os.path.getmtime(f) for f in PAGE.values())


class App(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let a second program take the same port without a word

    def __init__(self, s, books):
        self.settings = s
        self.books = books
        self.found = {}  # what somebody looked at last in a file, by scan, until it is brought in
        self.pairing = pairing.Pairing(self)
        self.is_lan_pairing = False
        self.names = {"127.0.0.1", "localhost", "[::1]"} | {n.lower() for n in s["names"]}
        if s["address"] not in ("0.0.0.0", "::"):
            self.names.add(f"[{s['address']}]" if ":" in s["address"] else s["address"].lower())
        if ":" in s["address"]:
            self.address_family = socket.AF_INET6
        try:
            super().__init__((s["address"], s["port"]), H)
        except OSError as e:
            raise settings.Wrong(
                f"port {s['port']} at {s['address']} can't be used ({e.strerror or e}). Is the app running already? Else give another one with --port"
            ) from None

    def handle_error(self, request, address):
        """A browser that went away in the middle of an answer is no fault."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, address)


def make(s, books):
    scans.KEPT.room = int(s["memory_mb"] * 1e6)
    return App(s, books)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "scroll-annotator"
    sys_version = ""

    # ---- answers
    def out(self, body, kind="application/json", code=200, packed=False, more=()):
        body = body.encode("utf8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if packed:
            self.send_header("Content-Encoding", "gzip")
        for k, v in more:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def say(self, j, code=200):
        self.out(json.dumps(j, ensure_ascii=False), code=code)

    def no(self, why="no", code=404, **more):
        self.say(dict(more, why=self.without_paths(why) if self.visitor() else why), code)

    def visitor(self):
        """Does the connection come from another address than this computer's own 127.0.0.1 or ::1? The connection says so itself; the Host
        header doesn't count, as whoever asks can write into it what they like."""
        if getattr(self.server, "is_lan_pairing", False):
            return True
        a = ipaddress.ip_address(self.client_address[0].split("%")[0])
        return not (getattr(a, "ipv4_mapped", None) or a).is_loopback

    def without_paths(self, why):
        """Words for a visitor: no scan and no file with the folders it lies in."""
        b = self.server.books
        with b.lock:
            l = [(q["address"], shelf.last(q["address"])) for q in b.scans.values()]
        for a, to in [*l, (b.folder + "/", ""), (b.folder + "\\", "")]:
            for t in {a, a.replace("\\", "/"), a.replace("/", "\\")}:
                why = why.replace(t.replace("\\", "\\\\"), to).replace(t, to)
        return why

    def local(self):
        return self.name() in ("127.0.0.1", "localhost", "[::1]")

    def name(self):
        """The name this computer was asked by, without the port."""
        return re.sub(r":\d+$", "", self.headers.get("Host", "").lower())

    def known(self, saving=False):
        """May whoever asks have an answer? Only under a name of this computer that the settings know, so that no other web page can lead a
        browser here under a name of its own. To save, the asking page must be this very one: its Origin is the address it asked.
        """
        if self.name() not in self.server.names:
            return False
        host = self.headers.get("Host", "").lower()
        return not saving or self.headers.get("Origin", "").lower() in ("http://" + host, "https://" + host)

    def tile(self, b, whole):
        """A tile as it is for this computer, packed without loss for any other device."""
        more = () if whole else (("X-Unread", "1"),)
        if self.local() or "gzip" not in self.headers.get("Accept-Encoding", ""):
            return self.out(b, "application/octet-stream", more=more)
        c = zlib.compressobj(1, zlib.DEFLATED, 31, 9, zlib.Z_RLE)
        self.out(c.compress(b) + c.flush(), "application/octet-stream", packed=True, more=more)

    def pair_ok(self):
        """On the on-demand LAN pairing listener, every request outside /pair* requires an approved HttpOnly cookie."""
        if not getattr(self.server, "is_lan_pairing", False):
            return True
        return self.server.pairing.check_cookie(self.headers.get("Cookie", ""))

    def pair_page(self, title, body_html, code=200):
        html = (
            "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>"
            "body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0c0d13;color:#eceef4;"
            "font:16px/1.5 system-ui,-apple-system,sans-serif;padding:24px;text-align:center}"
            ".card{max-width:360px;background:#161822;border:1px solid #2b2f3d;border-radius:14px;padding:24px}"
            ".code{font:700 32px/1.2 ui-monospace,monospace;letter-spacing:4px;color:#ffd21f;margin:16px 0}"
            "p{color:#a8afbe;margin:8px 0}</style>"
            f"<div class=card>{body_html}</div>"
        )
        self.out(html, "text/html; charset=utf-8", code=code)

    # ---- questions
    def do_GET(self):
        if not self.known():
            return self.no("This name of the computer isn't in the settings", 403)
        parsed = urlsplit(self.path)
        path = parsed.path.strip("/")
        p = path.split("/")
        try:
            if p[0] == "pair":
                pr = self.server.pairing
                if len(p) == 1:
                    qs = parse_qs(parsed.query)
                    tok = qs.get("t", [""])[0]
                    rid, code = pr.request_from_phone(tok, self.headers.get("User-Agent", ""), self.client_address[0])
                    if not rid:
                        return self.pair_page("Pairing expired", f"<h2>Pairing link expired</h2><p>{code}</p>", code=403)
                    return self.pair_page(
                        "Confirm pairing",
                        f"<h2>Confirm on your PC</h2><div class=code>{code}</div>"
                        "<p>Check that this code matches your PC screen, then click <b>Allow</b> on your PC.</p>"
                        f"<p id=st>Waiting for approval…</p><script>"
                        f"const rid={json.dumps(rid)};"
                        "async function poll(){try{const j=await(await fetch('/pair/wait/'+rid)).json();"
                        "if(j.status==='ok'){location.replace('/pair/claim/'+rid);return}"
                        "if(j.status==='no'){document.getElementById('st').textContent='Pairing was denied on the PC.';return}"
                        "if(j.status==='expired'){document.getElementById('st').textContent='Pairing request expired. Scan a new QR code.';return}"
                        "}catch{}setTimeout(poll,1000)}poll();</script>",
                    )
                if len(p) == 3 and p[1] == "wait":
                    return self.say({"status": pr.poll_phone(p[2])})
                if len(p) == 3 and p[1] == "claim":
                    tok, scan_id = pr.claim_phone(p[2])
                    if not tok:
                        return self.pair_page("Pairing expired", "<h2>Could not complete pairing</h2><p>Scan a fresh QR code on your PC.</p>", code=403)
                    dest = f"/#scan={scan_id}" if scan_id else "/"
                    cookie = f"{pairing.COOKIE}={tok}; HttpOnly; SameSite=Lax; Path=/"
                    return self.out(b"", "text/plain", code=302, more=(("Set-Cookie", cookie), ("Location", dest)))
                if len(p) == 2 and p[1] == "status":
                    if self.visitor():
                        return self.no(ONLY_HERE, 403)
                    return self.say(pr.status())
                return self.no()
            if not self.pair_ok():
                return self.no("This device is not paired. Scan the QR code on the PC and click Allow.", 403)
            if p[0] == "in" and len(p) > 2:
                return self.of_scan(p[1], p[2:])
            if path == "shelf":
                return self.say(self.shelf())
            if len(p) == 3 and p[:2] == ["gallery", "preview"]:
                if self.visitor():
                    return self.no(ONLY_HERE, 403)
                books = self.server.books
                with books.lock:
                    entry = books.scans.get(p[2])
                if not entry:
                    return self.no()
                try:
                    data, cropped = gallery.scan_preview(entry)
                except Exception:
                    # Offline, moved or unreadable volumes must not break the shelf.
                    data, cropped = None, False
                return self.out(data or b"", "application/octet-stream", more=(("X-Crop", str(int(cropped))),))
            if path == "gallery/list":
                if self.visitor():
                    return self.no(ONLY_HERE, 403)
                qs = parse_qs(parsed.query)
                return self.say(gallery.get_list(self.server.books, force=qs.get("refresh", ["0"])[0] == "1"))
            if p[0] == "gallery" and len(p) == 3 and p[1] == "shape":
                data, ctype = gallery.get_shape_file(self.server.books.folder, p[2])
                if data is None:
                    return self.no("Shape not found", 404)
                return self.out(data, ctype, more=(("Cache-Control", "max-age=86400"),))
            if path == "shelf/catalog":
                if self.visitor():
                    return self.no(ONLY_HERE, 403)
                qs = parse_qs(parsed.query)
                return self.say(catalog.list_volumes(self.server.books.folder, force=qs.get("refresh", ["0"])[0] == "1"))
            if path == "shelf/overlays":
                if self.visitor():
                    return self.no(ONLY_HERE, 403)
                qs = parse_qs(parsed.query)
                return self.say(catalog.list_overlays(self.server.books.folder, force=qs.get("refresh", ["0"])[0] == "1"))
            if p[0] == "overlay" and len(p) == 6:
                oid = p[1]
                ov = getattr(self.server, "overlays", {}).get(oid)
                if not ov:
                    return self.no("Overlay not loaded", 404)
                lv, z, ty, tx = int(p[2]), int(p[3]), int(p[4]), int(p[5])
                data = _read_overlay_tile(ov, lv, z, ty, tx)
                return self.out(data, "application/octet-stream", more=(("Cache-Control", "max-age=60"),))
            f = PAGE.get(path or "index.html")
            if not f:
                return self.no()
            with open(f, "rb") as h:
                b = h.read()
            far = not self.local() and "gzip" in self.headers.get("Accept-Encoding", "") and not f.endswith(".woff2")
            self.out(
                gzip.compress(b, 5) if far else b,
                KINDS[os.path.splitext(f)[1]],
                packed=far,
                more=(("Content-Security-Policy", ONLY_OURS),),
            )
        except ConnectionError:
            raise
        except shelf.CantOpen as e:
            self.no(str(e))
        except (ValueError, IndexError, TypeError, KeyError):
            self.no()
        except Exception as e:
            traceback.print_exc()
            self.no(f"The program ran into a fault: {type(e).__name__}", 500)

    def open_to(self):
        s = self.server.settings
        return (
            None
            if settings.this_computer_only(s)
            else [f"{n}:{s['port']}" for n in sorted(self.server.names - {"127.0.0.1", "localhost", "[::1]"})]
        )

    def shelf(self):
        b, far = self.server.books, self.visitor()
        return dict(
            scans=[dict(e, address=shelf.last(e["address"]), surfaces=[]) for e in b.listed()] if far else b.listed(),
            folder=None if far else b.folder,
            visitor=far,
            open_to=self.open_to(),
            sample=b.sample_there(),
            piece=dict(piece.ABOUT, there=b.piece_there()),
        )

    def of_scan(self, name, p):
        """A request that names its scan: in/<scan>@<level>/..."""
        v = self.server.books.view(name)
        if not v:
            return self.no("This scan isn\u2019t on the shelf any more")
        try:
            if p[0] == "tile":
                l, z, ty, tx = map(int, p[1:5])
                if (
                    0 <= l <= 5
                    and v.held(z)
                    and ty >= 0
                    and tx >= 0
                    and ty * (scans.F << l) < v.B["h"]
                    and tx * (scans.F << l) < v.B["w"]
                ):
                    return self.tile(*v.tile(l, z, ty, tx))
                return self.no()
            if p[0] == "plane" and len(p) == 7:
                return self.out(look.plane(v, *map(int, p[1:])), "application/octet-stream")
            if p[0] in ("section", "slant"):
                return self.out(look.cuts(v, *map(int, p[1:4]), self.way(p)), "application/octet-stream")
            if p[0] == "export":
                words, end, make = formats.FORMATS[p[1]]
                return self.out(
                    make(v.scan),
                    "application/octet-stream",
                    more=(
                        (
                            "Content-Disposition",
                            f'attachment; filename="marks-{v.scan.id}-{time.strftime("%Y-%m-%dT%H%M")}{end}"',
                        ),
                    ),
                )
            if p[0] == "rev":
                with v.lock:
                    return self.out(
                        f"{changed()} {sum(n for w, n in v.scan.saves.items() if w != p[1])}", "text/plain"
                    )  # how much was saved by anyone but the page that asks
            self.say(self.ask(v, p))
        except scans.NotHere as e:
            self.say(dict(why=str(e)))

    @staticmethod
    def way(p):
        if p[0] not in ("slant", "slantmarks"):
            return None
        way = float(p[4]), float(p[5])
        if not abs(np.hypot(*way) - 1) < 0.01:
            raise ValueError
        return way

    def ask(self, v, p):
        if p[0] == "about":
            s = self.server.settings
            with v.lock:
                a = v.about()
            far = self.visitor()
            if far:
                a["address"] = shelf.last(a["address"])
            return dict(
                a,
                brush_sizes=s["brush_sizes"],
                width_names=s["width_names"],
                helpers=sorted(follow.HELPERS),
                formats=[[k, f[0]] for k, f in formats.FORMATS.items()],
                forms=[[k, f[0], f[2]] for k, f in out.FORMS.items()],
                volume=v.scan.volume,
                corner=v.scan.corner,
                open_to=self.open_to(),
                folder=None if far else self.server.books.folder,
                visitor=far,
            )
        if p[0] == "marks":
            with v.lock:
                return {i: dict(t) for i, t in v.S["marks"].get(int(p[1]), {}).items()}
        if p[0] == "dots":
            with v.lock:
                return look.dots(v, int(p[1]))
        if p[0] == "far":
            with v.lock:
                return v.far(int(p[1]))
        if p[0] in ("cutmarks", "slantmarks"):
            with v.lock:
                return look.cut_marks(v, *map(int, p[1:4]), self.way(p))
        if p[0] == "sheet":
            try:
                s, z = v.scan.sheet(p[1]), int(p[2])
            except bring.CantDo as e:
                return dict(why=str(e))
            return dict(lines=s.lines((z + 0.5) * v.f - 0.5).round(2).tolist())
        if p[0] == "widths":
            return look.widths(v, p[1])
        if p[0] == "overlaps":
            return look.overlaps(v)
        if p[0] == "points":
            return look.points(v)
        if p[0] in follow.HELPERS and v.held(int(p[2])):
            return follow.HELPERS[p[0]](v, p[1], int(p[2]))
        z = int(p[1])
        if not v.held(z):
            raise ValueError
        if p[0] == "pieces":
            return v.pieces(z)
        if p[0] == "profile":
            return look.profile(v, z, *map(float, p[2:6]))
        if p[0] == "normal":
            return look.normal(v, z, *map(int, p[2:4]))
        raise ValueError

    # ---- what the page saves
    def do_POST(self):
        n = self.headers.get("Content-Length", "")
        n = int(n) if n.isdigit() else 0
        if not 0 < n <= LARGEST:
            self.close_connection = True
            return self.no("The line is empty or too long", 413)
        body = self.rfile.read(n)
        if not self.known(True):
            return self.no("Only the app's own page may save", 403)
        if not self.pair_ok():
            return self.no("This device is not paired. Scan the QR code on the PC and click Allow.", 403)
        p = self.path.strip("/").split("/")
        try:
            e = json.loads(body)
            if not isinstance(e, dict):
                raise ValueError
            if p[0] == "pair" and len(p) == 2:
                if self.visitor():
                    return self.no(ONLY_HERE, 403)
                pr = self.server.pairing
                if p[1] == "start":
                    return self.say(pr.start(str(e.get("scan") or "")))
                if p[1] == "approve":
                    ok = pr.approve(str(e.get("id") or ""), bool(e.get("allow", True)))
                    return self.say(dict(pr.status(), ok=ok))
                if p[1] == "stop":
                    pr.stop()
                    return self.say(pr.status())
                return self.no()
            new = (
                p in (["shelf", "add"], ["shelf", "browse"], ["shelf", "overlay"])
                or (p == ["shelf", "change"] and e.get("address") is not None)
                or (p[0] == "in" and p[2:] in (["look"], ["surface"]))
            )
            if new and self.visitor():
                return self.no(ONLY_HERE, 403)
            if p[0] == "shelf" and len(p) == 2:
                return self.on_shelf(p[1], e)
            if p[0] != "in" or len(p) != 3 or p[2] not in ("save", "write", "look", "take", "surface", "unsurface"):
                return self.no()
            v = self.server.books.view(p[1])
            if not v:
                return self.no("This scan isn\u2019t on the shelf any more")
            if p[2] in ("surface", "unsurface"):
                return self.say(self.over(v.scan, p[2], e))
            if p[2] != "save":
                return self.say(self.files(v.scan, p[2], e))
            e["saved"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            v.scan.save(e, v.b)
            self.say(dict(ok=True))
        except PermissionError as w:
            self.no(str(w), 409)
        except shelf.NeedsSize as w:
            self.no(str(w), 409, need="um", guess=w.guess)
        except out.IsThere as w:
            self.no(str(w), 409, need="over")
        except (shelf.CantOpen, bring.CantDo) as w:
            self.no(str(w), 409)
        except piece.NotFetched as w:
            self.no(str(w), 502)
        except (ValueError, TypeError, KeyError):
            self.no("The program doesn't understand this", 400)
        except OSError as w:
            self.no(f"The computer couldn't write it: {w}", 507)

    def over(self, scan, what, e):
        """A surface laid over the scan, to look at, or taken off again. No mark is touched by it."""
        if what == "surface":
            s, new, words = surface.told(surface.clean(e.get("path")), scan)
            l = self.server.books.surfaces(scan, new)
            with scan.reading:
                scan.sheets[new["id"]] = s
        else:
            new, words = dict(id=str(e["id"])), {}
            l = self.server.books.surfaces(scan, off=new["id"])
            with scan.reading:
                scan.sheets.pop(new["id"], None)
        return dict(words, id=new["id"], surfaces=[{k: v for k, v in q.items() if k != "address"} for q in l])

    def files(self, scan, what, e):
        """Marks out into files, and in from them: a file is first looked at, and what was seen, nothing else, is then taken."""
        found = self.server.found
        if what == "write":
            r = out.save(
                scan,
                self.server.books.folder,
                *(e.get(k) for k in ("form", "what", "name")),
                **{k: e[k] for k in ("over", "step", "nth", "absolute", "volume") if k in e},
            )
            return dict(r, path=r["path"].removeprefix(self.server.books.folder + "/")) if self.visitor() else r
        if what == "look":
            found.pop(scan.id, None)
            r = bring.look(scan, e.get("path"), *(e.get(k) for k in ("box", "at", "first", "scale")))
            r["ticket"] = os.urandom(8).hex()
            found[scan.id] = r
            return dict(bring.told(scan, r), ticket=r["ticket"])
        r = found.pop(scan.id, None)
        if not r or r["ticket"] != e.get("ticket"):
            raise bring.CantDo("Look at the file once more: something else was looked at since")
        return bring.take(scan, r)

    def on_shelf(self, what, e):
        b = self.server.books
        if what == "browse":
            return self.say(dict(path=_pick_folder(e.get("start"), b.folder)))
        if what == "overlay":
            if not hasattr(self.server, "overlays"):
                self.server.overlays = {}
            addr = str(e.get("address") or "").strip()
            if not addr:
                self.server.overlays.clear()
                return self.say(dict(ok=True, cleared=True))
            info = shelf.look_into(addr)
            oid = os.urandom(6).hex()
            self.server.overlays[oid] = info
            return self.say(dict(id=oid, shape=list(info["shape"]), sizes=sorted(info["levels"].keys()), label=str(e.get("label") or shelf.last(addr))))
        if what == "add":
            return self.say(dict(id=b.add(e["address"], e.get("name"), e.get("um"))["id"]))
        if what == "sample":
            return self.say(dict(id=b.sample()))
        if what == "piece":
            return self.say(dict(id=b.piece()))
        if what == "change":
            b.change(e["id"], *(e.get(k) for k in ("name", "um", "window", "address")))
        elif what == "remove":
            b.remove(e["id"])
        else:
            return self.no()
        self.say(self.shelf())

    def log_message(self, *a):
        pass


def _read_overlay_tile(info, lv, z, ty, tx):
    """Read a 256x256 uint8 tile from a prediction overlay Zarr at (lv, z, ty, tx)."""
    levels = info["levels"]
    if lv not in levels:
        lv = min(levels.keys(), key=lambda k: abs(k - lv))
    arr = levels[lv]
    # Handle 3D (z, y, x) or 4D (c, z, y, x) prediction volumes
    shape = arr.shape[-3:]
    D, H, W = int(shape[0]), int(shape[1]), int(shape[2])
    out = np.zeros((256, 256), np.uint8)
    y0, x0 = ty * 256, tx * 256
    if z < 0 or z >= D or y0 >= H or x0 >= W:
        return out.tobytes()
    y1, x1 = min(H, y0 + 256), min(W, x0 + 256)
    try:
        sl = arr[0, z, y0:y1, x0:x1] if arr.ndim == 4 else arr[z, y0:y1, x0:x1]
        a = np.asarray(sl)
        if a.dtype == np.uint8:
            u = a
        elif np.issubdtype(a.dtype, np.floating):
            u = np.clip(a * (255.0 if float(a.max() if a.size else 1.0) <= 1.0 else 1.0), 0, 255).astype(np.uint8)
        else:
            u = np.clip(a >> 8 if a.dtype == np.uint16 else a, 0, 255).astype(np.uint8)
        out[: u.shape[0], : u.shape[1]] = u
    except Exception:
        pass
    return out.tobytes()


def _pick_folder(start=None, data_dir=None):
    """Open a native OS folder picker in a clean subprocess (Tkinter requires main thread)."""
    memo = os.path.join(data_dir, "last-browse.txt") if data_dir else None
    init = str(start or "").strip()
    if not init and memo and os.path.isfile(memo):
        try:
            with open(memo, encoding="utf8") as f:
                init = f.read().strip()
        except OSError:
            init = ""
    if init and not os.path.isdir(init):
        parent = os.path.dirname(init)
        init = parent if os.path.isdir(parent) else ""
    code = (
        "import sys, tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); r.update(); "
        "p = filedialog.askdirectory(parent=r, title='Choose a scan folder (OME-Zarr, TIFF slices, or packed .dat/.idx.npy)', "
        "initialdir=(sys.argv[1] or None)); "
        "r.destroy(); print(p or '', end='')"
    )
    try:
        out = subprocess.run([sys.executable, "-c", code, init], capture_output=True, text=True, timeout=300)
        picked = out.stdout.strip() if out.returncode == 0 else ""
        if picked and memo:
            try:
                with open(memo, "w", encoding="utf8") as f:
                    f.write(os.path.dirname(picked) or picked)
            except OSError:
                pass
        return picked
    except (OSError, subprocess.SubprocessError):
        return ""
