"""Standalone public Vesuvius Challenge 3D scroll gallery metadata & on-demand SHP1 shape cache.

Fetches public catalog data from:
  - https://vesuvius-challenge-open-data.s3.amazonaws.com/metadata.min.json
  - https://scrollprize.org/data_browser (3D mesh filenames, photos, makers' progress stages)
  - https://scrollprize.org/prizes (Grand Prize eligible scrolls)

Caches metadata in <data>/gallery-cache.json and 3D SHP1 meshes/textures in <data>/shapes/.
Zero private paths or external orchestrator dependencies.
"""

import gzip
import html
import importlib.util
import json
import os
import re
import shutil
import struct
import threading
import time
import urllib.error
import urllib.request

import numpy as np

from . import catalog

BUCKET = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
SITE = "https://scrollprize.org"
HEADERS = {"User-Agent": "Scroll-Annotator/1", "Accept-Encoding": "gzip"}
TTL = 6 * 3600.0  # 6 hours

_LOCK = threading.Lock()
_MEM = {"at": 0.0, "doc": None}
_SHAPE_MAP = {}  # filename -> ("ply"|"mesh"|"url", remote_url)

STAGE_NAMES = {1: "Scanned", 2: "Surfaces traced", 3: "Ink seen", 4: "Text read"}


def _fetch(url, timeout=20):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw
    except (urllib.error.URLError, OSError, ValueError):
        return None


def _label(sid, props):
    desc = (props or {}).get("description") or ""
    if re.match(r"(PHerc\.|cass\.) ", desc):
        return desc
    m = re.fullmatch(r"PHerc(.+)", sid)
    if not m:
        return sid
    a = re.fullmatch(r"([A-Za-z]+)(.*)", m[1])
    less = lambda v: re.sub(r"^0+(?=\d)", "", v)
    if a:
        return f"PHerc. {a[1]}{'.' if a[1] == 'Paris' else ''}" + (" " + less(a[2]) if a[2] else "")
    return "PHerc. " + less(m[1])


def _extract_tables(js_text):
    out = {}
    for m in re.finditer(r"JSON\.parse\('((?:[^'\\]|\\.)*)'\)", js_text):
        t = re.sub(
            r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)",
            lambda q: {"n": "\n", "t": "\t", "r": "\r"}.get(
                q[1],
                chr(int(q[1][1:], 16)) if q[1][0] in "ux" and len(q[1]) > 1 else q[1],
            )
            if q[1] not in ('"', "\\") or q[1] == "\\"
            else q[1],
            m[1],
        )
        try:
            j = json.loads(t)
        except ValueError:
            continue
        if isinstance(j, dict):
            if "scrolls" in j and "dashboard" in j:
                out["says"] = j["scrolls"]
            elif j and all(isinstance(v, dict) and "file" in v for v in j.values()):
                out["shapes"] = j
            elif any(k.startswith("grand-prize") for k in j):
                out["prizes"] = j
    return out


def _extract_grand_prize(page_html):
    t = re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", page_html))
    t = html.unescape(t)
    a = t.find("Eligible scroll volumes")
    out = {}
    if a < 0:
        return out
    for m in re.finditer(r"(PHerc\w+)\s*\u2014((?:\s*\u00b7?\s*\d{14})+)", t[a : a + 6000]):
        out.setdefault(m[1], re.findall(r"\d{14}", m[2]))
    return out


def _stage_of(sid, sdata, says_entry):
    """Determine makers' progress stage 1..4 (Scanned, Surfaces traced, Ink seen, Text read)."""
    st = str((says_entry or {}).get("status") or "").lower()
    if any(k in st for k in ("read", "title", "text", "transcrib", "passage", "letter")):
        return 4
    if "ink" in st:
        return 3
    if any(k in st for k in ("surface", "segment", "unroll", "traced", "mesh")):
        return 2
    # Infer from volume data types if scrollprize status wasn't fetched
    has_ink = has_surf = False
    for vdata in (sdata.get("volumes") or {}).values():
        if not isinstance(vdata, dict):
            continue
        for d in vdata.get("data") or []:
            dt = str(d.get("type") or "").lower()
            if "ink" in dt:
                has_ink = True
            elif "surface" in dt or "lasagna" in dt:
                has_surf = True
    if has_ink:
        return 3
    if has_surf:
        return 2
    return 1


def _fetch_data_browser_js(db_text):
    """Resolve and fetch the scrollprize.org data_browser JS chunk containing 3D meshes & scroll stages."""
    scripts = list(dict.fromkeys(re.findall(r"/assets/js/[A-Za-z0-9_~.-]+\.js", db_text)))
    # Direct check first (works if chunk is preloaded in HTML)
    for u in scripts:
        b = _fetch(SITE + u, timeout=15) or b""
        if b"/img/data_browser/meshes/" in b:
            return b.decode("utf8", "ignore")
    # Otherwise resolve via Docusaurus runtime~main + main route table
    rt_u = next((u for u in scripts if "runtime~main" in u), None)
    mn_u = next((u for u in scripts if "/main." in u), None)
    if not rt_u or not mn_u:
        return ""
    rt = (_fetch(SITE + rt_u, timeout=15) or b"").decode("utf8", "ignore")
    mn = (_fetch(SITE + mn_u, timeout=15) or b"").decode("utf8", "ignore")
    tags = []
    m1 = re.search(r'"/data_browser-[^"]+":\{[^}]*"content":"([0-9a-f]{8})"', mn)
    if m1:
        tags.append(m1.group(1))
    m2 = re.search(r'"/data_browser/[^"]+":\{[^}]*"__comp":"([0-9a-f]{8})"', mn)
    if m2:
        tags.append(m2.group(1))
    for tag in tags:
        nm = re.search(r'\b(\d+):"' + re.escape(tag) + r'"', rt)
        if not nm:
            continue
        cid = nm.group(1)
        hm = re.search(r'\b' + re.escape(cid) + r':"([0-9a-f]{8})"', rt[nm.end() :])
        if not hm:
            continue
        b = _fetch(f"{SITE}/assets/js/{tag}.{hm.group(1)}.js", timeout=15) or b""
        if b"/img/data_browser/meshes/" in b:
            return b.decode("utf8", "ignore")
    return ""


def _build_remote():
    raw_meta = _fetch(f"{BUCKET}/metadata.min.json", timeout=20)
    if not raw_meta:
        return None
    meta = json.loads(raw_meta)
    samples = meta.get("samples", {}) if isinstance(meta, dict) else {}

    # Best-effort fetch of scrollprize.org data_browser (3D shapes, photos, stages) & prizes
    says, shapes, prize_vols = {}, {}, {}
    db_html = _fetch(f"{SITE}/data_browser", timeout=15)
    if db_html:
        js_text = _fetch_data_browser_js(db_html.decode("utf8", "ignore"))
        if js_text:
            tbl = _extract_tables(js_text)
            says = tbl.get("says") or {}
            shapes = tbl.get("shapes") or {}
    pr_html = _fetch(f"{SITE}/prizes", timeout=15)
    if pr_html:
        prize_vols = _extract_grand_prize(pr_html.decode("utf8", "ignore"))

    has_vcd3d = importlib.util.find_spec("vc_delta3d") is not None
    scrolls = []
    shape_map = {}

    for sid, sdata in samples.items():
        if not isinstance(sdata, dict):
            continue
        props = (sdata.get("sample") or {}).get("properties") or {}
        say = says.get(sid) or {}
        name = _label(sid, props)
        called = say.get("nickname") or say.get("called") or None
        is_frag = bool(re.search(r"Fr\d|fragment", sid, re.I) or str(props.get("type") or "").lower() == "fragment")
        kind = "fragment" if is_frag else "scroll"

        vols = []
        pvols = set(prize_vols.get(sid) or ())
        for vid, vdata in (sdata.get("volumes") or {}).items():
            if not isinstance(vdata, dict):
                continue
            vprops = vdata.get("properties") or {}
            um = vprops.get("pixel_size_um") or vprops.get("voxel_size_um")
            energy = vprops.get("energy_keV")
            best = None
            for d in vdata.get("data") or []:
                dtype = str(d.get("type") or "").lower()
                is_zarr = dtype == "ome-zarr"
                is_vcd = dtype == "ome-zarr-vcd3d"
                if not is_zarr and not (is_vcd and has_vcd3d):
                    continue
                for orig in d.get("origins") or []:
                    rel = str(orig.get("path") or "").lstrip("/")
                    base = catalog._http_base(orig.get("access_roots"))
                    if not rel or not base:
                        continue
                    url = f"{base}/{rel}".rstrip("/")
                    cand = {
                        "id": str(vid),
                        "um": round(float(um), 4) if um is not None else None,
                        "energy_keV": round(float(energy), 1) if energy is not None else None,
                        "format": dtype,
                        "url": url,
                        "prize": str(vid) in pvols,
                    }
                    if best is None or (best["format"] != "ome-zarr" and dtype == "ome-zarr"):
                        best = cand
            if best:
                vols.append(best)
        vols.sort(key=lambda x: (0 if x["prize"] else 1, x["um"] or 999.0, x["id"]))

        stage = _stage_of(sid, sdata, say)
        sh_rec = None
        if sid in shapes:
            sh = shapes[sid]
            ply_file = sh.get("file")
            tex_file = sh.get("texture")
            if ply_file:
                sh_name = f"{sid}.shape"
                shape_map[sh_name] = ("ply", f"{SITE}/img/data_browser/meshes/{ply_file}")
                sh_rec = {"file": sh_name, "texture": tex_file or None}
                if tex_file:
                    shape_map[tex_file] = ("mesh", f"{SITE}/img/data_browser/meshes/{tex_file}")
        photo = None
        if not sh_rec and say.get("photo"):
            p_name = f"{sid}_photo.jpg"
            shape_map[p_name] = ("url", say["photo"])
            photo = p_name

        cats = []
        if sid in prize_vols:
            cats.append("prize")
        if is_frag:
            cats.append("fragment")
        cats.append({4: "read", 3: "ink", 2: "traced", 1: "scanned"}[stage])

        ums = [v["um"] for v in vols if v["um"] is not None]
        scrolls.append({
            "id": sid,
            "name": name,
            "called": called,
            "kind": kind,
            "categories": cats,
            "prize": sid in prize_vols,
            "shape": sh_rec,
            "photo": photo,
            "makers": {
                "stage": stage,
                "stage_name": STAGE_NAMES[stage],
                "status": say.get("status") or STAGE_NAMES[stage],
                "work": say.get("work") or "",
                "about": say.get("description") or say.get("about") or "",
            },
            "finest_um": min(ums) if ums else None,
            "volumes": vols,
        })

    scrolls.sort(key=lambda r: (0 if r["id"] == "PHercParis4" else 1, -r["makers"]["stage"], 0 if r["prize"] else 1, r["name"].lower()))
    for idx, r in enumerate(scrolls):
        r["order"] = idx

    return {"made": time.strftime("%Y-%m-%d %H:%M"), "scrolls": scrolls, "shape_map": shape_map}


def _load_doc(data_dir, force=False):
    now = time.time()
    with _LOCK:
        if not force and _MEM["doc"] is not None and (now - _MEM["at"] < TTL):
            return _MEM["doc"]
    cache_file = os.path.join(data_dir, "gallery-cache.json") if data_dir else None
    if not force and cache_file and os.path.isfile(cache_file):
        try:
            if now - os.path.getmtime(cache_file) < TTL:
                with open(cache_file, encoding="utf8") as f:
                    doc = json.load(f)
                if isinstance(doc, dict) and doc.get("scrolls"):
                    with _LOCK:
                        _MEM.update(at=now, doc=doc)
                        _SHAPE_MAP.update(doc.get("shape_map") or {})
                    return doc
        except (OSError, ValueError):
            pass

    doc = _build_remote()
    if doc:
        with _LOCK:
            _MEM.update(at=now, doc=doc)
            _SHAPE_MAP.update(doc.get("shape_map") or {})
        if cache_file:
            try:
                os.makedirs(os.path.dirname(cache_file), exist_ok=True)
                with open(cache_file, "w", encoding="utf8") as f:
                    json.dump(doc, f)
            except OSError:
                pass
        return doc

    # Fallback from catalog.FALLBACK if offline
    return {
        "made": "",
        "scrolls": [
            {
                "id": v["scroll_id"],
                "name": v["scroll_name"],
                "called": None,
                "kind": "scroll",
                "categories": ["scanned"],
                "prize": False,
                "shape": None,
                "photo": None,
                "makers": {"stage": 1, "stage_name": "Scanned", "status": "Offline fallback", "work": "", "about": ""},
                "finest_um": v["um"],
                "volumes": [{"id": v["volume_id"], "um": v["um"], "energy_keV": v["energy_keV"], "format": v["format"], "url": v["url"], "prize": False}],
                "order": i,
            }
            for i, v in enumerate(catalog.FALLBACK)
        ],
        "shape_map": {},
    }


def get_list(books, force=False):
    """Return full gallery payload merged with user's local shelf scans and disk space."""
    doc = _load_doc(books.folder, force=force)
    listed = books.listed()
    shelf_addrs = {e["address"].rstrip("/").lower(): e for e in listed}

    scrolls = []
    for s in doc["scrolls"]:
        s2 = dict(s, categories=list(s["categories"]), on_shelf=[])
        for v in s["volumes"]:
            hit = shelf_addrs.get(v["url"].rstrip("/").lower())
            if hit:
                s2["on_shelf"].append({"id": hit["id"], "name": hit["name"], "um": hit["um"]})
        # Also match local scans whose name/path mentions the scroll id (e.g. paris4-depths)
        sid_low = s["id"].lower().replace("pherc", "")
        for e in listed:
            if any(x["id"] == e["id"] for x in s2["on_shelf"]):
                continue
            hay = f"{e['name']} {e['address']}".lower()
            if sid_low and len(sid_low) >= 4 and sid_low in hay:
                s2["on_shelf"].append({"id": e["id"], "name": e["name"], "um": e["um"]})
        if s2["on_shelf"] and "here" not in s2["categories"]:
            s2["categories"].append("here")
        scrolls.append(s2)

    cat_defs = [
        ("prize", "Prize scrolls", "eligible for the Vesuvius Challenge Grand Prize"),
        ("read", "Read, text found", "the makers have found text or a title in them"),
        ("ink", "Ink seen", "ink detected in predictions, no full text yet"),
        ("traced", "Surfaces traced", "sheets traced, no ink yet"),
        ("scanned", "Only scanned", "CT scanned, nothing further published"),
        ("fragment", "Fragments", "opened papyrus fragments"),
        ("here", "On this PC", "already on your shelf and ready to open"),
    ]
    categories = [
        {"id": cid, "name": cname, "what": cwhat, "count": sum(cid in r["categories"] for r in scrolls)}
        for cid, cname, cwhat in cat_defs
    ]
    try:
        du = shutil.disk_usage(books.folder)
        disk = {"free": du.free, "total": du.total}
    except OSError:
        disk = {"free": 0, "total": 0}

    return {
        "made": doc.get("made", ""),
        "categories": categories,
        "scrolls": scrolls,
        "disk": disk,
        "credit": "Shapes, photos and scans: Vesuvius Challenge (scrollprize.org) and, for the 2023 scans, EduceLab, University of Kentucky. CC BY-NC 4.0 unless a scan says otherwise.",
    }


def _pack_ply_bytes(b):
    """Pack a binary little-endian PLY mesh into compact SHP1 binary for the WebGL card renderer."""
    at = b.index(b"end_header\n") + 11
    head = b[:at].decode("ascii", "ignore").split("\n")
    if "format binary_little_endian 1.0" not in head:
        raise ValueError("Unsupported PLY format")
    types = dict(double="<f8", float="<f4", uchar="u1", uint="<u4", int="<i4")
    n, props, now = {}, [], None
    for line in head:
        w = line.split()
        if w[:1] == ["element"]:
            now = w[1]
            n[now] = int(w[2])
        elif w[:1] == ["property"] and now == "vertex":
            props.append((w[2], types[w[1]]))
    v = np.frombuffer(b, np.dtype(props), n["vertex"], at)
    at += v.nbytes
    t = np.frombuffer(b, np.dtype([("n", "u1"), ("i", "<u4", 3)]), n["face"], at)
    get = lambda *k: np.stack([v[q].astype(np.float64) for q in k], 1)
    p = get("x", "y", "z")
    nrm = get("nx", "ny", "nz")
    uv = get("s", "t") if "s" in v.dtype.names else None
    return _pack_mesh(p, nrm, t["i"], uv)


def _pack_mesh(p, nrm, triangles, uv=None):
    if len(p) > 65535:
        raise ValueError("Too many vertices for SHP1")
    lo, hi = p.min(0), p.max(0)
    span = max(float((hi - lo).max()), 1e-6)
    p = (p - (lo + hi) / 2) * (1.6 / span)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    out = (
        b"SHP1"
        + struct.pack("<3I", len(p), len(triangles), 1 if uv is not None else 0)
        + np.pad((p * 32767).round().astype("<i2"), ((0, 0), (0, 1))).tobytes()
        + np.pad((nrm * 127).round().astype(np.int8), ((0, 0), (0, 1))).tobytes()
    )
    if uv is not None:
        out += (np.clip(uv, 0, 1) * 65535).round().astype("<u2").tobytes()
    out += triangles.astype("<u2").tobytes()
    return out


def get_shape_file(data_dir, name):
    """Return (bytes, content_type) for a cached or on-demand 3D shape/texture/photo, or (None, None)."""
    if not name or "/" in name or "\\" in name or ".." in name:
        return None, None
    ext = os.path.splitext(name)[1].lower()
    ctype = {
        ".shape": "application/octet-stream",
        ".webp": "image/webp",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }.get(ext)
    if not ctype:
        return None, None

    shapes_dir = os.path.join(data_dir, "shapes")
    local_path = os.path.join(shapes_dir, name)
    if os.path.isfile(local_path):
        with open(local_path, "rb") as f:
            return f.read(), ctype

    # Ensure shape map is loaded
    if name not in _SHAPE_MAP:
        _load_doc(data_dir, force=False)
    spec = _SHAPE_MAP.get(name)
    if not spec:
        return None, None

    kind, url = spec
    raw = _fetch(url, timeout=25)
    if not raw:
        return None, None
    data = _pack_ply_bytes(raw) if kind == "ply" else raw
    try:
        os.makedirs(shapes_dir, exist_ok=True)
        tmp = f"{local_path}.{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, local_path)
    except OSError:
        pass
    return data, ctype


def scan_preview(entry):
    """A small intensity isosurface, never a segmentation. Do not open the
    annotation store, mark the scan as used, or fetch a remote volume here.
    """
    from scipy import ndimage
    from . import shelf

    address = entry["address"]
    if "://" in address:
        return None, False
    info = shelf.look_into(address)
    levels = info["levels"]
    level = next((k for k in sorted(levels) if max(levels[k].shape[-3:]) <= 256), max(levels))
    a = levels[level]
    preview = a.preview() if hasattr(a, "preview") else None
    if preview is not None:
        block, spacing = preview
        block = block.astype(np.float32)
        extent = np.array(block.shape)
        cropped = False
    else:
        spacing = 1
        shape = np.array(a.shape[-3:])
        extent = np.minimum(shape, [128, 256, 256])
        start = (shape - extent) // 2
        if getattr(a, "layers", None):
            start[0] = sorted(a.layers)[len(a.layers)//2] * 128
        region = tuple(slice(int(i), int(i+n)) for i, n in zip(start, extent))
        block = np.asarray(a[(0,) * info["lead"] + region], dtype=np.float32)
        cropped = bool(np.any(shape != extent))
    # Keep the largest dimension <= 38; even a noisy scan then fits 16-bit indices.
    stride = np.maximum(1, np.ceil(extent / 38).astype(int))
    avg = ndimage.uniform_filter(block, size=stride)
    field = avg[tuple(slice(int(d//2), None, int(d)) for d in stride)]
    lo, hi = np.percentile(field, [10, 95])
    if hi <= lo:
        lo, hi = field.min(), field.max()
    if not hi > lo:
        return None, cropped
    field = np.pad(ndimage.gaussian_filter(field, .52) - (lo + .52*(hi-lo)), 1, constant_values=lo-hi)
    # Surface nets: each threshold crossing contributes a quad between
    # neighboring cells. Average the crossing positions for smooth vertices.
    quads, hits = [], []
    eye = np.eye(3, dtype=int)
    for axis in range(3):
        edge = np.diff((field > 0).astype(np.int8), axis=axis)
        at = np.argwhere(edge)
        if not len(at):
            continue
        step, u, v = np.roll(eye, -axis, axis=0)
        corners = at[:, None, :] - np.array([step*0, u, u+v, v])
        reverse = edge[tuple(at.T)] > 0
        corners[reverse] = corners[reverse, ::-1]
        quads.append(corners)
        a0, a1 = field[tuple(at.T)], field[tuple((at+step).T)]
        hits.append(at + (a0 / (a0 - a1))[:, None]*step)
    if not quads:
        return None, cropped
    _, index = np.unique(np.concatenate(quads).reshape(-1, 3), axis=0, return_inverse=True)
    index = index.ravel()
    hit = np.repeat(np.concatenate(hits), 4, axis=0)
    points = np.stack([np.bincount(index, x) for x in hit.T], axis=1) / np.bincount(index)[:, None]
    points = (points * stride * spacing * entry["um"])[:, [2, 0, 1]]
    faces = index.reshape(-1, 4)[:, [0, 1, 2, 2, 3, 0]].reshape(-1, 3)
    p, q, r = points[faces].transpose(1, 0, 2)
    normals = np.zeros_like(points)
    np.add.at(normals, faces, np.cross(q-p, r-p)[:, None, :])
    return _pack_mesh(points, normals, faces), cropped
