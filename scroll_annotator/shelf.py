"""The shelf: which scans the user added, in shelf.json in the data folder, and how a scan is opened: an
OME-Zarr volume, or a folder of TIFF pictures, one a slice.

from scroll_annotator.shelf import Shelf
s = Shelf("my-data")
s.add("C:/scans/roll.zarr")["id"]
"""

import hashlib
import importlib.util
import json
import math
import os
import re
import threading
import time
from urllib.parse import unquote, urlparse

import aiohttp
import fsspec
import numpy as np
import zarr

from . import packed, piece, sample, scans, stack, store, surface

UNITS = {
    "angstrom": 1e-4,
    "nanometer": 1e-3,
    "micrometer": 1.0,
    "micron": 1.0,
    "um": 1.0,
    "\u00b5m": 1.0,
    "millimeter": 1e3,
    "centimeter": 1e4,
    "meter": 1e6,
}
LARGEST = 1 << 30  # bytes of one unpacked piece


class CantOpen(ValueError):
    """The scan can't be opened; the message is for the page."""


class NeedsSize(CantOpen):
    """The scan doesn't say how large its voxels are. `guess`: what its name suggests, or None."""

    def __init__(self, guess):
        super().__init__("This scan doesn\u2019t say how large its voxels are.")
        self.guess = guess


def clean(address):
    """An address as it is kept: a web address, or a folder with its whole path."""
    a = address.strip().strip("\"'").strip()
    if not a:
        raise CantOpen("Give a folder or an address")
    if a.lower().startswith("file://"):
        a = unquote(urlparse(a).path)
        if re.match(r"/[A-Za-z]:", a):
            a = a[1:]
    if re.match(r"[A-Za-z][A-Za-z0-9+.-]+://", a):
        return a.split("#")[0].rstrip("/")
    a = os.path.abspath(os.path.expanduser(a))
    if not os.path.exists(a):
        raise CantOpen("There is no such folder on the computer that runs the app")
    if not os.path.isdir(a):
        raise CantOpen("That is a file. A scan is a folder: an OME-Zarr volume, or TIFF pictures, one a slice")
    return a


def last(address):
    """The last name of an address: all that other devices are told of where a scan lies."""
    return address.replace("\\", "/").rstrip("/").split("/")[-1]


def _how(address):
    """What fsspec has to be told for an address. Everything is read as anybody may read it, without a key."""
    kind = address.split("://")[0].lower() if "://" in address else ""
    if kind in ("http", "https"):
        return dict(client_kwargs=dict(timeout=aiohttp.ClientTimeout(total=60, connect=15)))
    return dict(anon=True) if kind == "s3" else dict(token="anon") if kind in ("gs", "gcs") else {}


def _store(address):
    if "://" not in address:
        return zarr.storage.LocalStore(address, read_only=True)
    kind = address.split("://")[0].lower()
    need = {"http": "aiohttp", "https": "aiohttp", "s3": "s3fs", "gs": "gcsfs", "gcs": "gcsfs"}.get(kind)
    if need is None:
        raise CantOpen(f"Addresses beginning with {kind}:// aren\u2019t supported")
    if importlib.util.find_spec(need) is None:
        raise CantOpen(f"To read {kind}:// addresses, install the Python package {need}: pip install {need}")
    return zarr.storage.FsspecStore.from_url(address, storage_options=_how(address), read_only=True)


def _why(e):
    t = f"{type(e).__name__}: {e}"
    if "vc-delta3d" in t or "vc_delta3d" in t:
        return "It is packed with vc-delta3d. Install the Python package vc-delta3d and start the app again"
    if "codec" in t.lower():
        return f"It is packed in a way this Python can\u2019t unpack ({e})"
    return f"It couldn\u2019t be read ({t[:200]})"


def look_into(address):
    """What lies at an address: its arrays by level, the number of axes before z, the voxel size in micrometers (z, y, x) or None, and
    where the corner of the scan lies in micrometers, if it says so."""
    try:
        if "://" not in address and not any(
            os.path.exists(f"{address}/{n}") for n in (".zgroup", ".zarray", ".zattrs", "zarr.json")
        ):
            pk = packed.look_into(address)
            if pk:
                said = _said(address)
                said.update(translation=[float(pk["corner"]), 0.0, 0.0])
                return dict(_levels([(pk["array"], None, None)], pk["um"]), said=said)
            q = stack.look_into(address)
            if q:
                said = _said(address)
                said.update(translation=[float(q["corner"]), 0.0, 0.0], first=q["first"])
                return dict(_levels([(q["array"], None, None)], None), said=said, files=q["files"])
        at, no = _store(address), None
        try:
            node = zarr.open(at, mode="r")
        except (FileNotFoundError, zarr.errors.NodeNotFoundError, zarr.errors.ContainsArrayError):
            node = None
        except ValueError as e:
            node, no = None, e
        if isinstance(node, zarr.Array):
            return dict(_levels([(node, None, None)], None), said=_said(address))
        attrs = dict(node.attrs) if node is not None else {}
        attrs = attrs.get("ome", attrs) if isinstance(attrs.get("ome", attrs), dict) else attrs
        if "bioformats2raw.layout" in attrs and "multiscales" not in attrs:
            return look_into(address + "/0")
        many = attrs.get("multiscales")
        if many:
            return dict(_multiscales(at, many[0]), said=_said(address, many[0], attrs))
        # no description: sizes that lie there as 0, 1, 2 ...
        found, broken = [], []
        for i in range(10):
            try:
                found.append((zarr.open_array(at, path=str(i), mode="r"), None, i))
            except (FileNotFoundError, zarr.errors.NodeNotFoundError, ValueError) as e:
                if isinstance(e, ValueError):
                    no = no or e
                if not isinstance(e, (FileNotFoundError, zarr.errors.NodeNotFoundError)):  # it is there, but damaged
                    broken.append(i)
                    found.append((None, None, i))
                elif i > 5 or found:
                    break
        if len(found) == len(broken):
            raise CantOpen(
                _why(no)
                if no and "codec" in f"{type(no).__name__} {no}".lower()
                else "There is no OME-Zarr volume at this address, and no folder of numbered TIFFs"
            )
        return dict(_levels(found, None), said=_said(address), unread=broken)
    except CantOpen:
        raise
    except stack.Wrong as e:
        raise CantOpen(str(e)) from e
    except Exception as e:
        raise CantOpen(_why(e)) from e


def _numbers(l, kind, n):
    """The scale or shift among an OME-Zarr's transformations, or None."""
    q = next((t.get(kind) for t in l or [] if t.get("type") == kind and t.get(kind)), None)
    return [float(v) for v in q] if q and len(q) == n else None


def _said(address, m=None, attrs=None):
    """Scale, units and shift of the full size, word for word as the scan has them, and the name that files about it call it by: the
    uuid in its meta.json, else its number if its folder begins with one, as the community's scans do, else the folder's name."""
    axes = (m or {}).get("axes") or "zyx"
    d = m["datasets"][0].get("coordinateTransformations") if m else None
    n = len(axes)
    scale = _numbers(d, "scale", n) or [1.0] * n
    over = _numbers((m or {}).get("coordinateTransformations"), "scale", n) or [1.0] * n
    cut = (attrs or {}).get("cut_from")
    name = unquote(address.replace("\\", "/").rstrip("/").split("/")[-1])
    number = re.match(r"\d{14}(?!\d)", name)
    own = _beside(address, "meta.json").get("uuid")
    return dict(
        scale=[a * b for a, b in zip(scale, over)][-3:],
        translation=(_numbers(d, "translation", n) or [0.0] * n)[-3:],
        units=[a.get("unit") if isinstance(a, dict) and isinstance(a.get("unit"), str) else None for a in axes][-3:],
        volume=str(cut["volume"])
        if isinstance(cut, dict) and cut.get("volume")
        else own
        if isinstance(own, str) and own
        else number[0]
        if number
        else name,
    )


def _multiscales(at, m):
    axes = m.get("axes") or ["z", "y", "x"]
    names = [str(a.get("name") if isinstance(a, dict) else a).lower() for a in axes]
    n = len(names)
    if "z" not in names:
        raise CantOpen("This is a flat picture, not a volume: it has no z axis")
    if names[-3:] != ["z", "y", "x"]:
        raise CantOpen(f"Its axes are in the order {', '.join(names)}. This app reads z, y, x")
    units = [UNITS.get(str(a.get("unit")).lower()) if isinstance(a, dict) else None for a in axes][-3:]
    over = _numbers(m.get("coordinateTransformations"), "scale", n) or [1.0] * n
    found, broken, no = [], [], None
    for i, d in enumerate(m["datasets"]):
        scale = _numbers(d.get("coordinateTransformations"), "scale", n)
        try:
            a = zarr.open_array(at, path=str(d["path"]), mode="r")
        except (FileNotFoundError, zarr.errors.NodeNotFoundError):
            a = None  # a copy with only some of its sizes
        except Exception as e:
            a, no = None, e
            broken.append(i)
        found.append((a, scale and scale[-3:], int(d["path"]) if str(d["path"]).isdigit() else None))
    if not any(a is not None for a, _, _ in found):
        raise CantOpen(_why(no) if no else "It has a description, but none of the volumes it names")
    um = shift = None
    first = found[0][1]
    if all(units) and first:
        um = [s * o * u for s, o, u in zip(first, over[-3:], units)]
    move = _numbers(m["datasets"][0].get("coordinateTransformations"), "translation", n)
    if um and move:
        shift = [s * u for s, u in zip(move[-3:], units)]
    unread = []
    for i in broken:  # which size it would have been, by its scale, else by its name
        _, s, n = found[i]
        k = [math.log2(a / b) for a, b in zip(s, first)] if s and first else None
        unread.append(round(k[0]) if k and max(abs(v - round(k[0])) for v in k) < 0.02 else n if n is not None else i)
    return dict(_levels(found, um, shift), unread=unread)


def _levels(found, um, shift=None):
    """Which of the arrays are 2, 4, 8 ... times smaller than the first on every axis. The others are left out: the page counts sizes in
    halves."""
    a0, s0, n0 = next((q for q in found if q[0] is not None))
    first = found[0][1]
    out, odd = {}, 0
    level0 = 0
    if a0 is not found[0][0]:  # the full size itself isn't there: how much smaller is the first that is
        r = [math.log2(a / b) for a, b in zip(s0, first)] if s0 and first else [n0] * 3 if n0 is not None else None
        if not r or max(abs(v - round(r[0])) for v in r) > 0.01:
            raise CantOpen("Its full size isn\u2019t there, and it doesn\u2019t say how much smaller the others are")
        level0 = round(r[0])
    lead = a0.ndim - 3
    if lead < 0:
        raise CantOpen("This is a flat picture, not a volume")
    for a, s, _ in found:
        if a is None:
            continue
        if a.ndim != a0.ndim or a.dtype.kind not in "buif":
            raise CantOpen(f"Its numbers are of a kind this app can\u2019t show ({a.dtype})")
        n, n00 = a.shape[lead:], a0.shape[lead:]
        k = next(
            (
                k
                for k in range(10)
                if all(abs(p - q / 2**k) <= 1 for p, q in zip(n, n00))
                and (not s or not s0 or all(abs(math.log2(u / v) - k) < 0.02 for u, v in zip(s, s0)))
            ),
            None,
        )
        if k is None or level0 + k in out or level0 + k > 9:
            odd += 1
        else:
            out[level0 + k] = a
    if math.prod(a0.chunks[lead:]) * a0.dtype.itemsize > LARGEST:
        raise CantOpen("Its pieces are too large to read one at a time (over 1 GB each)")
    if min(a0.shape[lead:]) < 1:
        raise CantOpen("It is empty")
    shape = [int(v) << level0 for v in a0.shape[lead:]]
    return dict(
        levels=out, lead=lead, um=um, shape=shape, shift=shift, left_out=odd, unread=[], channels=math.prod(a0.shape[:lead])
    )


def _beside(address, name):
    """One of the small files that lie in a scan beside its description, or {}."""
    try:
        with fsspec.open(f"{address}/{name}", "rb", **_how(address)) as f:
            j = json.loads(f.read(1_000_000))
        return j if isinstance(j, dict) else {}
    except Exception:
        return {}  # no such file, or something else in it


def size_beside(address):
    """The voxel size from the small files that lie in public scans of scrolls beside a description without units: metadata.json
    (scan.tomo.acquisition.detector.samplePixelSize, millimeters) or meta.json (voxelsize, micrometers); else None."""
    for name, where, to in (
        ("metadata.json", ("scan", "tomo", "acquisition", "detector", "samplePixelSize"), 1000),
        ("meta.json", ("voxelsize",), 1),
    ):
        try:
            j = _beside(address, name)
            for k in where:
                j = j[k]
            if 0 < float(j) * to < 1e5:
                return [round(float(j) * to, 6)] * 3
        except Exception:
            continue  # no such file, or something else in it: then somebody is asked
    return None


def guess_size(address):
    """A voxel size in an address, such as 9.6um: a suggestion, for a person to look at."""
    m = re.findall(r"(\d+(?:\.\d+)?) ?(?:um|\u00b5m)(?![a-z])", address.lower())
    return float(m[-1]) if m else None


def window_of(found):
    """Black and white for numbers that don't fit 8 bits, from the middle of the smallest size: where nearly all of them lie."""
    a = found["levels"][max(found["levels"])]
    if a.dtype == np.uint8:
        return None
    if a.dtype.kind == "b":
        return [0, 1]
    n = a.shape[found["lead"] :]
    box = (0,) * found["lead"] + tuple(slice(max(0, v // 2 - 48), v // 2 + 48) for v in n)
    q = np.asarray(stack.middle(a) if isinstance(a, stack.Stack) else a[box]).astype(np.float64)
    q = q[np.isfinite(q) & (q != 0)]
    if not q.size:
        return [0, 255]
    lo, hi = np.percentile(q, (0.5, 99.8))
    return [float(f"{lo:.4g}"), float(f"{hi:.4g}") if hi > lo else float(lo) + 1]


def sizes(um):
    """A voxel size as somebody typed it: one number, or z, y, x."""
    if um in (None, "", []):
        return None
    try:
        l = [float(v) for v in (um if isinstance(um, (list, tuple)) else re.split(r"[ ,;x]+", str(um).strip()))]
    except (TypeError, ValueError):
        l = []
    if len(l) == 1:
        l *= 3
    if len(l) != 3 or not all(0 < v < 1e5 for v in l):
        raise CantOpen("The voxel size has to be one number in micrometers, or three for z, y and x")
    return l


class Shelf:
    def __init__(self, folder):
        self.folder = folder.replace("\\", "/")
        self.marks = self.folder + "/marks"
        self.file = self.folder + "/shelf.json"
        self.lock = threading.RLock()
        self.open = {}
        self.opening = {}
        self.counted = {}
        self.scans = {}
        os.makedirs(self.folder, exist_ok=True)
        if os.path.exists(self.file):
            try:
                with open(self.file, encoding="utf8") as f:
                    self.scans = {q["id"]: q for q in json.load(f)["scans"]}
            except (ValueError, KeyError, TypeError) as e:
                raise CantOpen(
                    f"{self.file} can\u2019t be read ({e}). Mend it, or move it away to start with an empty shelf"
                ) from None

    def _keep(self):
        with open(self.file + ".new", "w", encoding="utf8", newline="\n") as f:
            json.dump(dict(scans=list(self.scans.values())), f, indent=1, ensure_ascii=False)
        os.replace(self.file + ".new", self.file)

    def add(self, address, name=None, um=None):
        """Looks at a scan and puts it on the shelf. The same address again is the same scan, with the marks it had."""
        address, um = clean(address), sizes(um)
        with self.lock:
            old = next((q for q in self.scans.values() if q["address"] == address), None)
        if old:
            return old
        found = look_into(address)
        if not (um or found["um"]):
            found["um"] = size_beside(address)
        if not (um or found["um"]):
            raise NeedsSize(guess_size(address))
        plain = re.sub(r"(\.ome)?\.zarr$", "", unquote(address.replace("\\", "/").rstrip("/").split("/")[-1]), flags=re.I)
        name = (name or "").strip()[:80] or plain or "Scan"
        i = (
            (re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")[:40] or "scan")
            + "-"
            + hashlib.sha256(address.encode()).hexdigest()[:8]
        )
        said = os.path.join(self.marks, i, "marks.jsonl")
        try:
            window = window_of(found)
        except Exception as e:
            raise CantOpen(_why(e)) from e
        e = dict(
            id=i,
            name=name,
            address=address,
            um=um or found["um"],
            um_from="you" if um else "the scan",
            shape=found["shape"],
            sizes=sorted(found["levels"]),
            window=window,
            channels=found["channels"],
            left_out=found["left_out"],
            unread=found["unread"],
            shift_um=found["shift"],
            files=found.get("files"),
            added=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            opened=None,
        )
        self._fits(said, e)
        with self.lock:
            self.scans[i] = e
            self._keep()
        return e

    def _fits(self, file, e):
        """Marks count voxels: they can only stand on a scan of the same size."""
        g = store.load(file)["ground"]
        if g and g["shape"] != e["shape"]:
            raise CantOpen(
                f"There are marks for this scan already, made on one of {' x '.join(map(str, g['shape']))} voxels, and this one has {' x '.join(map(str, e['shape']))}"
            )

    def change(self, i, name=None, um=None, window=None, address=None):
        """What a person set right: the name, the voxel size, black and white, or where the scan lies now."""
        with self.lock:
            e = dict(self.scans[i])
        if name is not None and name.strip():
            e["name"] = name.strip()[:80]
        if um is not None and sizes(um) != e["um"]:
            e.update(um=sizes(um) or e["um"], um_from="you")
        if window is not None:
            try:
                lo, hi = map(float, window)
            except (TypeError, ValueError):
                raise CantOpen("Black and white have to be numbers") from None
            if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
                raise CantOpen("White has to be larger than black")
            e["window"] = [lo, hi]
        if address is not None and clean(address) != e["address"]:
            found = look_into(clean(address))
            if found["shape"] != e["shape"]:
                raise CantOpen("That is another scan: its size is " + " x ".join(map(str, found["shape"])))
            e.update(address=clean(address), sizes=sorted(found["levels"]), unread=found["unread"], files=found.get("files"))
        with self.lock:
            self.scans[i] = e
            self._keep()
            s = self.open.pop(i, None)
        if s:
            with s.lock:
                pass  # a line that is just being written goes first

    def remove(self, i):
        """Takes a scan off the shelf. Its marks stay in the data folder, and are there again when it is added again."""
        with self.lock:
            self.scans.pop(i, None)
            self.open.pop(i, None)
            self._keep()

    def surfaces(self, s, new=None, off=None):
        """The surfaces that lie over an opened scan, after one was laid there or taken off. Only where they are is kept."""
        with self.lock:
            e = self.scans.get(s.id)
            if e is None:
                raise CantOpen("This scan isn\u2019t on the shelf any more")
            l = [q for q in e.get("surfaces") or [] if q["id"] != off]
            if new:
                old = next((q for q in l if q["id"] == new["id"]), None)
                used = [q["color"] for q in l]
                free = [c for c in surface.COLORS if c not in used] or [surface.COLORS[len(l) % len(surface.COLORS)]]
                new = dict(new, color=old["color"] if old else free[0])
                l = [new if q is old else q for q in l] if old else [*l, new]
            e["surfaces"] = s.entry["surfaces"] = l
            self._keep()
            return l

    def scan(self, i):
        """The opened scan of an id, or None when the shelf has none of that name. It is only ever looked up, never made into a path."""
        with self.lock:
            if i not in self.scans:
                return None
            if i in self.open:
                return self.open[i]
            gate = self.opening.setdefault(i, threading.Lock())
        with gate:
            with self.lock:
                if i in self.open:
                    return self.open[i]
                e = self.scans.get(i)
            if e is None:
                return None
            if "://" not in e["address"] and not os.path.isdir(e["address"]):
                raise CantOpen(f"{e['name']} isn\u2019t where it was: {e['address']}. If it was moved, say where it is now")
            found = look_into(e["address"])
            if found["shape"] != e["shape"]:
                raise CantOpen(
                    f"{e['name']} has another size than when it was added"
                    + (". Its full size couldn\u2019t be read" if 0 in found["unread"] else "")
                )
            e = dict(e, sizes=sorted(found["levels"]), unread=found["unread"], files=found.get("files"))
            self._fits(f"{self.marks}/{i}/marks.jsonl", e)
            s = scans.Scan(
                e, {l: scans.Copy(a, e["window"], found["lead"]) for l, a in found["levels"].items()}, self.marks, found["said"]
            )
            with self.lock:
                self.open[i] = s
                self.scans[i] = e = dict(e, opened=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
                s.entry = e
                self._keep()
            return s

    def view(self, name):
        """What an address of the page names, <id>[@level]; None if there is none."""
        m = re.fullmatch(r"([\w-]+)(?:@(\d))?", name)
        s = m and self.scan(m[1])
        if not s:
            return None
        level = s.base if m[2] is None else int(m[2])
        return scans.View(s, level) if level in s.copies else None

    def listed(self):
        """The shelf for the page, the last opened first, with how much is marked. Reads marks files only, never a scan."""
        with self.lock:
            l = list(self.scans.values())
        return [dict(e, marked=self.count(e["id"])) for e in sorted(l, key=lambda e: e["opened"] or e["added"], reverse=True)]

    def count(self, i):
        f = f"{self.marks}/{i}/marks.jsonl"
        if not os.path.exists(f):
            return None
        k = (os.path.getmtime(f), os.path.getsize(f))
        if self.counted.get(i, (None,))[0] != k:
            s = store.load(f)
            on = {z for z, by in s["marks"].items() if any(by.values())} | {
                z for c in s["coarse"].values() for z, by in c["marks"].items() if any(by.values())
            }
            live = [q for q in s["structures"].values() if not q.get("removed")]
            self.counted[i] = (
                k,
                dict(
                    wraps=sum(q["type"] == "wrap" for q in live),
                    others=sum(q["type"] != "wrap" for q in live),
                    slices=len(on),
                    places=sum(not p.get("removed") for p in s["places"].values()),
                    skipped=s["skipped"],
                ),
            )
        return self.counted[i][1]

    # ---- the made-up scroll
    def sample_there(self):
        return os.path.isdir(f"{self.folder}/sample/{sample.SCAN}")

    def sample(self):
        """Makes the made-up scroll if it isn't there yet, and puts it on the shelf: its id."""
        with self.lock:
            gate = self.opening.setdefault("", threading.Lock())
        with gate:
            if not self.sample_there():
                sample.make(f"{self.folder}/sample")
            return self.add(f"{self.folder}/sample/{sample.SCAN}", "Made-up scroll")["id"]

    # ---- the piece of a real scan
    def piece_there(self):
        return os.path.isdir(f"{self.folder}/public/{piece.NAME}")

    def piece(self):
        """Fetches the public piece if it isn't there yet, and puts it on the shelf: its id."""
        with self.lock:
            gate = self.opening.setdefault("", threading.Lock())
        with gate:
            return self.add(piece.fetch(f"{self.folder}/public"), "PHerc. 814, a piece")["id"]
