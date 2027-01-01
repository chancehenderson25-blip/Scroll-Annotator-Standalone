"""The marks of one scan, read back from its marks.jsonl. For researchers:

    from scroll_annotator.store import load, voxels
    s = load("marks/<scan>/marks.jsonl")
    s["structures"]            id -> name, type, parents (a gap between wraps names both), identity (observed, candidate,
                               supported, unresolved), made, notes ... A 'ply fragment' names its ply in 'of' when that is
                               known; a 'strip' has no parent until somebody says whose ply it is ('was' then keeps what it had been)
    voxels(s, id)              the (z, y, x) of every voxel marked as it, full-size voxel numbers of the whole scan, from 0
    made_at(s, id)             level -> how many marks of that size. 0: made on the full-size scan. 3: made on the copy an eighth as
                               sharp, so each of these marks is 8 x 8 x 8 full-size voxels, and voxels() gives all 512: that is how
                               much ground it stands for, not that anybody saw its edge to one voxel
    patches(s, id)             the same without filling them: level, first slice, one past the last, and the y, x of the marks in
                               voxels of that level. For large coarse marks, which voxels() refuses to unfold
    count(s, id)               how many full-size voxels that is, without making them
    collections(s)             points brought in from a file, with the numbers of their wraps
    s["ground"]                which scan the file belongs to (its newest 'ground' line)
    s["examined"]              the slices somebody said they have gone over. Anything unmarked on any OTHER slice is unknown,
                               not empty and not wrong

The file is add-only: one JSON object a line, and nothing is ever rewritten. A 'stroke' holds the brush's path (y, x, diameter) and,
in tiles of 64 x 64 bits (key "ty,tx", first voxel = tile number x 64, rows first, highest bit first, base64), only the voxels it
speaks of: 'on' it turned on, 'off' it turned off, 'over' it painted where paint was already. They are laid over what stands, so a line
that comes hours late, from a device that had lost its link, wipes out nothing that was marked meanwhile. Between two pages the last
line decides, voxel by voxel.
A line 'undo' names in 'undoes' the line it takes back. What stands then is what would stand had that line never been: a voxel that
another line painted too stays.
A line 'structure' with 'only' changes just the fields named there; without it the whole structure is as in 's'.
A line with a 'level' above 0 was made on a smaller copy: z, path and diameter are still full-size voxels, but its bits are voxels of that
copy, 2^level full-size ones a side: tile corner = tile number x 64 x 2^level, and it goes 2^level slices deep from z."""

import base64
import binascii
import json
import os
import re

import numpy as np

T = 64
KINDS_OF_POINTS = ("same", "relative", "absolute", "line")


def new():
    return dict(
        structures={},
        marks={},
        examined={},
        places={},
        regions={},
        points={},
        suggested={},
        seen=set(),
        coarse={},
        ground=None,
        past={},
        skipped=0,
    )


def _coarse(s, level):
    """Marks and examined of a smaller size, by the full-size number of their first slice."""
    return s["coarse"].setdefault(level, dict(marks={}, examined={}))


def _num(b):
    return int.from_bytes(base64.b64decode(b), "big") if b else 0


def _b64(n):
    return base64.b64encode(n.to_bytes(T * T // 8, "big")).decode()


def bits(b):
    """One tile as 64 x 64 numbers, 0 or 1."""
    return np.unpackbits(np.frombuffer(base64.b64decode(b), np.uint8)).reshape(T, T)


def pack(m):
    """64 x 64 truth values as one tile."""
    return base64.b64encode(np.packbits(m).tobytes()).decode()


def corner(t):
    ty, tx = t.split(",")
    return int(ty), int(tx)


def box_of(*tiles):
    """The tiles around these ones, one to spare on each side: first row, first column, one past the last row and column."""
    k = [corner(t) for l in tiles for t in l]
    return min(t[0] for t in k) - 1, min(t[1] for t in k) - 1, max(t[0] for t in k) + 2, max(t[1] for t in k) + 2


def mask(tiles, box):
    """The marks of one slice inside a box of tiles, as one picture of truth values."""
    ty0, tx0, ty1, tx1 = box
    a = np.zeros(((ty1 - ty0) * T, (tx1 - tx0) * T), bool)
    for t, b in tiles.items():
        ty, tx = corner(t)
        a[(ty - ty0) * T : (ty - ty0) * T + T, (tx - tx0) * T : (tx - tx0) * T + T] = bits(b)
    return a


def touched(e):
    """The tiles a stroke or an undo speaks of."""
    return list(dict.fromkeys(t for k in ("on", "off", "over") for t in e.get(k) or {}))


def _lay(s, level, e, at):
    """A stroke or an undo laid over what stands. s["past"] keeps for each tile what stood under the first line, and the lines, so
    that one of them can be taken out again."""
    past = s["past"].setdefault((level, int(e["z"]), e["id"]), {})
    out = e.get("undoes")

    def put(t, n):
        if n:
            at[t] = _b64(n)
        else:
            at.pop(t, None)

    if out is not None:
        mine = [t for t, l in past.items() if any(q[0] == out for q in l[1])]
        for t in mine:
            l = past[t]
            l[1] = [q for q in l[1] if q[0] != out]
            n = l[0]
            for _, on, off in l[1]:
                n = (n | on) & ~off
            put(t, n)
        if mine:
            return  # else the line it names isn't known here: what it says itself is laid over
    for t in touched(e):
        was = _num(at.get(t))
        on = _num((e.get("on") or {}).get(t)) | _num((e.get("over") or {}).get(t))
        off = _num((e.get("off") or {}).get(t))
        past.setdefault(t, [was, []])[1].append((e.get("op"), on, off))
        put(t, (was | on) & ~off)


def _text(v):
    """A name or number of the file's own: some letters, none of them damaged."""
    return isinstance(v, str) and 0 < len(v) <= 300 and "\ufffd" not in v and _sound(v)


def _sound(v):
    """Can this text be written out again? Half of a letter pair can't."""
    try:
        v.encode("utf8")
    except UnicodeEncodeError:
        return False
    return True


def _whole(v, most=1 << 31):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v < most


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and -1e12 < v < 1e12  # neither is "not a number"


def _numbers(l, *n):
    return isinstance(l, list) and len(l) in n and all(map(_number, l))


def _tiles(d):
    try:
        return isinstance(d, dict) and all(
            re.fullmatch(r"\d{1,6},\d{1,6}", t, re.A) and len(base64.b64decode(b, validate=True)) == T * T // 8
            for t, b in d.items()
        )
    except (binascii.Error, TypeError, ValueError):
        return False


def _structure(q):
    return (
        isinstance(q, dict)
        and _text(q.get("id"))
        and _text(q.get("type"))
        and isinstance(q.get("name"), str)
        and isinstance(q.get("parents"), list)
        and all(map(_text, q["parents"]))
        and ("color" not in q or isinstance(q["color"], str) and bool(re.fullmatch("#[0-9a-fA-F]{6}", q["color"])))
        and ("opacity" not in q or _number(q["opacity"]))
        and all(isinstance(q.get(f, ""), str) for f in ("notes", "identity"))
    )


def fits(e):
    """Has a line everything its kind needs, and each thing of the right kind? One that hasn't is refused before it is written, and passed
    over when it is read, so that no line can break the reading of the others."""
    if not isinstance(e, dict) or not _text(e.get("op")):
        return False
    k = e.get("event")
    if not isinstance(k, str) or not _whole(e.get("level") or 0, 10) or isinstance(e.get("level"), bool):
        return False
    if k in ("stroke", "undo"):
        return (
            _text(e.get("id"))
            and _whole(e.get("z"))
            and all(e.get(f) is None or _tiles(e[f]) for f in ("on", "off", "over"))
            and (e.get("path") is None or isinstance(e["path"], list) and all(_numbers(q, 2, 3) for q in e["path"]))
            and (e.get("undoes") is None or _text(e["undoes"]))
            and (e.get("how") is None or _text(e["how"]))
        )
    if k in ("remove", "restore"):
        return _text(e.get("id"))
    if k == "examined":
        return _whole(e.get("z")) and isinstance(e.get("done"), bool)
    # these hold words somebody typed. A damaged letter in them is a blemish; half a letter would keep the page from being sent
    try:
        json.dumps(e, ensure_ascii=False).encode("utf8")
    except (UnicodeEncodeError, RecursionError):
        return False
    if k == "structure":
        only = e.get("only")
        return _structure(e.get("s")) and (only is None or isinstance(only, list) and all(map(_text, only)))
    if k == "place":
        p = e.get("p")
        return (
            isinstance(p, dict)
            and _text(p.get("id"))
            and all(_number(p.get(f)) for f in "zyx")
            and isinstance(p.get("note") or "", str)
            and (
                p.get("line") is None
                or isinstance(p["line"], list)
                and len(p["line"]) == 2
                and all(_numbers(q, 2) for q in p["line"])
            )
        )
    if k == "region":
        r = e.get("r")
        return (
            isinstance(r, dict)
            and _text(r.get("id"))
            and all(_number(r.get(f)) for f in ("z", "y0", "x0", "y1", "x1"))
            and (r.get("level") is None or _whole(r["level"], 10))
        )
    if k == "points":
        return _points(e.get("c"))
    if k == "ground":
        return (
            _text(e.get("scan"))
            and isinstance(e.get("shape"), list)
            and len(e["shape"]) == 3
            and all(_whole(v) and v for v in e["shape"])
        )
    return False


def _points(c):
    """A collection of points: [z, y, x, wrap number or None, the point's own number] each."""
    if not (isinstance(c, dict) and _text(c.get("id"))):
        return False
    if isinstance(c.get("removed"), bool) and "points" not in c:
        return True
    l = c.get("points")
    return (
        isinstance(c.get("name"), str)
        and c.get("kind") in KINDS_OF_POINTS
        and isinstance(l, list)
        and all(
            isinstance(p, list)
            and len(p) == 5
            and _numbers(p[:3], 3)
            and (p[3] is None or _number(p[3]))
            and _whole(p[4], 1 << 62)
            for p in l
        )
        and isinstance(c.get("more", {}), dict)
        and isinstance(c.get("more_points", {}), dict)
    )


def apply(s, e):
    if e.get("op") in s["seen"]:
        return False
    s["seen"].add(e.get("op"))
    k = e["event"]
    level = int(e.get("level") or 0)
    if k == "structure":
        q, was = e["s"], s["structures"].get(e["s"]["id"])
        if was and e.get("only"):
            q = {f: v for f, v in {**was, **{f: q[f] for f in e["only"] if f in q}}.items() if f in q or f not in e["only"]}
        s["structures"][q["id"]] = q
    elif k in ("remove", "restore"):
        if e["id"] in s["structures"]:
            s["structures"][e["id"]]["removed"] = k == "remove"
    elif k == "place":
        s["places"][e["p"]["id"]] = e["p"]  # a spot somebody kept: z, y, x, note, unsure, and a measured line if there was one
    elif k == "region":
        s["regions"][e["r"]["id"]] = e["r"]  # a part of one slice somebody says they have gone over: z, y0, x0, y1, x1
    elif k == "points":
        c = e["c"]  # points brought in from a file. A line with 'removed' alone takes them off or, false, puts them back
        s["points"][c["id"]] = {**s["points"].get(c["id"], {}), **c}
    elif k == "ground":
        s["ground"] = e
    elif k == "examined":
        (_coarse(s, level) if level else s)["examined"][int(e["z"])] = bool(e["done"])
    elif k in ("stroke", "undo"):
        at = (_coarse(s, level) if level else s)["marks"].setdefault(int(e["z"]), {}).setdefault(e["id"], {})
        _lay(s, level, e, at)
        if str(e.get("how")).endswith(" accepted"):
            s["suggested"].setdefault(e["id"], {})[int(e["z"])] = dict(
                how=e["how"], source=e.get("from"), shifted=e.get("shifted")
            )
    return True


def load(path):
    """Every line of the file, oldest first. One that can't be read, cut short by a power loss or damaged, is passed over and counted in
    s["skipped"]; the rest counts."""
    s = new()
    if not os.path.exists(path):
        return s
    with open(path, encoding="utf8", errors="replace") as h:
        for l in h:
            if not l.strip():
                continue
            try:
                e = json.loads(l)
            except (ValueError, RecursionError):
                e = None
            if fits(e):
                apply(s, e)
            else:
                s["skipped"] += 1
    return s


def export(s, about):
    """Everything a researcher needs in one record. Tiles are 64 x 64 bits, packed row by row, base64; key "ty,tx", first voxel = tile
    number x 64, in full-size voxels."""
    out = []
    for q in s["structures"].values():
        if q.get("removed"):
            continue
        sl = {str(z): by[q["id"]] for z, by in sorted(s["marks"].items()) if by.get(q["id"])}
        r = dict(q, slices=sl, from_suggestion=s["suggested"].get(q["id"], {}), voxels=count(s, q["id"]))
        far = {
            str(l): {str(z): by[q["id"]] for z, by in sorted(c["marks"].items()) if by.get(q["id"])}
            for l, c in sorted(s["coarse"].items())
        }
        if any(far.values()):
            r.update(coarse_slices={l: v for l, v in far.items() if v}, voxels_by_level=made_at(s, q["id"]))
        out.append(r)
    more = {}
    if s["coarse"]:
        more = dict(
            coarse="Marks under 'coarse_slices' (level, then first slice) were made on a smaller copy, 2^level times less sharp. Their bits are voxels of that copy: tile corner = tile number x 64 x 2^level, and each goes 2^level slices deep from the slice named. 'voxels' counts the full-size voxels they stand for; their edges are no sharper than one voxel of that copy.",
            examined_coarse={str(l): sorted(z for z, d in c["examined"].items() if d) for l, c in s["coarse"].items()},
        )
    return dict(
        source=about,
        axes="z, y, x: full-size voxel numbers of the whole scan, from 0",
        tile=T,
        structures=out,
        places=[p for p in s["places"].values() if not p.get("removed")],
        point_collections=collections(s),
        examined=sorted(z for z, d in s["examined"].items() if d),
        examined_regions=[r for r in s["regions"].values() if not r.get("removed")],
        note="Marks are a person's reading, not certain truth. Anything unmarked on a slice that is not in 'examined', nor inside 'examined_regions', is unknown: not empty, not wrong. 'from_suggestion' names slices where a trace was accepted that wasn't drawn by hand, such as a copy from another slice.",
        **more,
    )


def collections(s):
    """The collections of points that stand: id, name, kind, points [z, y, x, wrap number or None, number], in full-size voxels."""
    return [c for c in s["points"].values() if "points" in c and not c.get("removed")]


def made_at(s, sid):
    """level -> how many marked voxels of that size."""
    n = lambda marks: sum(int(bits(b).sum()) for by in marks.values() for b in by.get(sid, {}).values())
    return {l: v for l, v in ((0, n(s["marks"])), *((l, n(c["marks"])) for l, c in sorted(s["coarse"].items()))) if v}


def patches(s, sid):
    """Slice by slice as it was marked: (level, first full-size slice, one past the last, [[y, x], ...] in voxels of that level, 2^level
    full-size ones wide)."""
    full = ((s.get("ground") or {}).get("shape") or [1 << 60])[0]
    for level, marks in ((0, s["marks"]), *((l, c["marks"]) for l, c in s["coarse"].items())):
        for z, by in marks.items():
            l = [np.argwhere(bits(b)) + np.array(corner(t)) * T for t, b in by.get(sid, {}).items()]
            if l:
                yield level, z, min(z + (1 << level), full), np.concatenate(l)


def count(s, sid):
    full = (s.get("ground") or {}).get("shape")
    n = 0
    for level, a, e, yx in patches(s, sid):
        f = 1 << level
        w = (
            np.full(yx.shape, f) if not full or not level else np.clip(np.array(full[1:]) - yx * f, 0, f)
        )  # the last voxel of a smaller copy can reach past the scan's edge
        n += (e - a) * int(w.prod(1).sum())
    return int(n)


def voxels(s, sid):
    if count(s, sid) > 30_000_000:
        raise MemoryError("these marks stand for more than 30 million full-size voxels: take patches(s, id)")
    out = []
    full = (s.get("ground") or {}).get("shape")
    for level, a, e, yx in patches(s, sid):
        f = 1 << level
        if not level:
            out.append(np.insert(yx, 0, a, 1))
            continue
        g = np.stack(np.meshgrid(np.arange(a, e), np.arange(f), np.arange(f), indexing="ij"), -1).reshape(-1, 3)
        v = (np.insert(yx * f, 0, 0, 1)[:, None] + g[None]).reshape(-1, 3)
        out.append(v[(v < np.array(full)).all(1)] if full else v)
    return np.concatenate(out) if out else np.zeros((0, 3), int)
