"""Public Vesuvius Challenge scroll catalog loader with lightweight disk/memory cache.

Reads https://vesuvius-challenge-open-data.s3.amazonaws.com/metadata.min.json (gzip-aware)
and filters to volumes Scroll-Annotator can open (OME-Zarr, plus vc-delta3d when installed).
"""

import gzip
import importlib.util
import json
import os
import re
import time
import urllib.request

URL = "https://vesuvius-challenge-open-data.s3.amazonaws.com/metadata.min.json"
TTL = 3600.0  # 1 hour cache
_MEM = {"at": 0.0, "items": None, "overlays": None}

# Minimal offline fallback so the selector still works if S3 is temporarily unreachable
FALLBACK = [
    {
        "scroll_id": "PHercParis4",
        "scroll_name": "PHerc. Paris 4",
        "volume_id": "20230205180739",
        "um": 7.91,
        "energy_keV": 54.0,
        "format": "ome-zarr",
        "url": "https://data.aws.ash2txt.org/samples/PHercParis4/volumes/20230205180739-7.910um-54keV-masked.zarr",
    },
    {
        "scroll_id": "PHerc0814",
        "scroll_name": "PHerc. 0814",
        "volume_id": "20250804134230",
        "um": 9.362,
        "energy_keV": 113.0,
        "format": "ome-zarr",
        "url": "https://data.aws.ash2txt.org/samples/PHerc0814/volumes/20250804134230-9.362um-1.2m-113keV-masked.zarr",
    },
]


def _pretty_scroll(sid):
    s = re.sub(r"^PHerc", "PHerc. ", sid)
    s = re.sub(r"(Paris|MAN|Cr|Fr)", r" \1 ", s)
    return re.sub(r"\s+", " ", s).strip()


def _http_base(roots):
    """Return an https:// base URL from access_roots, preferring explicit HTTP(S) and mapping public s3:// buckets."""
    s3_fallback = None
    for r in roots or []:
        u = str((r or {}).get("url") or "").rstrip("/")
        if u.startswith(("http://", "https://")):
            return u
        if u.startswith("s3://") and s3_fallback is None:
            bucket_and_prefix = u[5:]
            parts = bucket_and_prefix.split("/", 1)
            bucket = parts[0]
            if bucket:
                prefix = ("/" + parts[1]) if len(parts) > 1 and parts[1] else ""
                s3_fallback = f"https://{bucket}.s3.amazonaws.com{prefix}"
    return s3_fallback


def _parse(doc):
    has_vcd3d = importlib.util.find_spec("vc_delta3d") is not None
    samples = doc.get("samples", {}) if isinstance(doc, dict) else {}
    out = []
    for sid, sdata in samples.items():
        if not isinstance(sdata, dict):
            continue
        props = (sdata.get("sample") or {}).get("properties") or {}
        sname = props.get("name") or _pretty_scroll(sid)
        vols = sdata.get("volumes") or {}
        for vid, vdata in vols.items():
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
                if not is_zarr and not is_vcd:
                    continue
                if is_vcd and not has_vcd3d:
                    continue
                for orig in d.get("origins") or []:
                    rel = str(orig.get("path") or "").lstrip("/")
                    base = _http_base(orig.get("access_roots"))
                    if not rel or not base:
                        continue
                    url = f"{base}/{rel}".rstrip("/")
                    cand = {
                        "scroll_id": sid,
                        "scroll_name": sname,
                        "volume_id": str(vid),
                        "um": round(float(um), 4) if um is not None else None,
                        "energy_keV": round(float(energy), 1) if energy is not None else None,
                        "format": dtype,
                        "url": url,
                    }
                    # Prefer plain ome-zarr over vcd3d
                    if best is None or (best["format"] != "ome-zarr" and dtype == "ome-zarr"):
                        best = cand
            if best:
                out.append(best)
    # Put PHercParis4 first, then sort by scroll_name and um
    out.sort(key=lambda x: (0 if x["scroll_id"] == "PHercParis4" else 1, x["scroll_name"].lower(), x["um"] or 999.0, x["volume_id"]))
    return out


def _parse_overlays(doc):
    has_vcd3d = importlib.util.find_spec("vc_delta3d") is not None
    samples = doc.get("samples", {}) if isinstance(doc, dict) else {}
    out = []
    for sid, sdata in samples.items():
        if not isinstance(sdata, dict):
            continue
        props = (sdata.get("sample") or {}).get("properties") or {}
        sname = props.get("name") or _pretty_scroll(sid)
        for vid, vdata in (sdata.get("volumes") or {}).items():
            if not isinstance(vdata, dict):
                continue
            for d in vdata.get("data") or []:
                dtype = str(d.get("type") or "").lower()
                if dtype in ("surface-prediction-zarr", "ink-detection-3d-zarr"):
                    pass
                elif dtype in ("surface-prediction-zarr-vcd3d", "ink-detection-3d-zarr-vcd3d") and has_vcd3d:
                    pass
                else:
                    continue
                kind = "ink" if "ink" in dtype else "surface"
                for orig in d.get("origins") or []:
                    rel = str(orig.get("path") or "").lstrip("/")
                    base = _http_base(orig.get("access_roots"))
                    if not rel or not base:
                        continue
                    url = f"{base}/{rel}".rstrip("/")
                    label = os.path.basename(rel.rstrip("/"))
                    out.append({
                        "scroll_id": sid,
                        "scroll_name": sname,
                        "volume_id": str(vid),
                        "kind": kind,
                        "label": label,
                        "url": url,
                    })
                    break
    out.sort(key=lambda x: (0 if x["scroll_id"] == "PHercParis4" else 1, x["scroll_name"].lower(), x["kind"], x["label"]))
    return out


def list_overlays(cache_dir=None, force=False):
    """Return dict(overlays=[...], source='live'|'cache'|'fallback', count=N)."""
    now = time.time()
    if not force and _MEM["overlays"] is not None and (now - _MEM["at"] < TTL):
        return {"overlays": _MEM["overlays"], "source": "cache", "count": len(_MEM["overlays"])}
    cache_file = os.path.join(cache_dir, "vesuvius-overlays.json") if cache_dir else None
    if not force and cache_file and os.path.exists(cache_file):
        try:
            if now - os.path.getmtime(cache_file) < TTL:
                with open(cache_file, encoding="utf8") as f:
                    items = json.load(f)
                if isinstance(items, list):
                    _MEM["overlays"] = items
                    return {"overlays": items, "source": "cache", "count": len(items)}
        except (OSError, ValueError):
            pass
    try:
        req = urllib.request.Request(URL, headers={"Accept-Encoding": "gzip", "User-Agent": "Scroll-Annotator"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        doc = json.loads(raw)
        items = _parse_overlays(doc)
        _MEM["overlays"] = items
        if cache_file:
            try:
                os.makedirs(os.path.dirname(cache_file), exist_ok=True)
                with open(cache_file, "w", encoding="utf8") as f:
                    json.dump(items, f)
            except OSError:
                pass
        return {"overlays": items, "source": "live", "count": len(items)}
    except Exception:
        return {"overlays": [], "source": "fallback", "count": 0}


def list_volumes(cache_dir=None, force=False):
    """Return dict(volumes=[...], source='live'|'cache'|'fallback', count=N)."""
    now = time.time()
    if not force and _MEM["items"] is not None and (now - _MEM["at"] < TTL):
        return {"volumes": _MEM["items"], "source": "cache", "count": len(_MEM["items"])}

    cache_file = os.path.join(cache_dir, "vesuvius-catalog.json") if cache_dir else None
    if not force and cache_file and os.path.exists(cache_file):
        try:
            if now - os.path.getmtime(cache_file) < TTL:
                with open(cache_file, encoding="utf8") as f:
                    items = json.load(f)
                if isinstance(items, list) and items:
                    _MEM.update(at=now, items=items)
                    return {"volumes": items, "source": "cache", "count": len(items)}
        except (OSError, ValueError):
            pass

    try:
        req = urllib.request.Request(URL, headers={"Accept-Encoding": "gzip", "User-Agent": "Scroll-Annotator"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        items = _parse(json.loads(raw))
        if items:
            _MEM.update(at=now, items=items)
            if cache_file:
                try:
                    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
                    with open(cache_file, "w", encoding="utf8") as f:
                        json.dump(items, f)
                except OSError:
                    pass
            return {"volumes": items, "source": "live", "count": len(items)}
    except Exception:
        pass

    return {"volumes": list(FALLBACK), "source": "fallback", "count": len(FALLBACK)}
