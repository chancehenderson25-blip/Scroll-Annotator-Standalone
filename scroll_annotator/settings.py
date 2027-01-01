"""The one settings place: settings.json in the data folder. It is written at the first start, to be edited by hand;
an option on the command line counts for that start only."""

import json
import os

FILE = "settings.json"

DEFAULTS = {
    # Which address to listen on. 127.0.0.1 is this computer only. Anything else lets other devices in, without a password.
    "address": "127.0.0.1",
    "port": 8642,
    # The names or numbers other devices use for this computer, such as "192.168.1.20". Only requests to one of them are answered.
    "names": [],
    # Unpacked pieces of scans kept in memory, all scans together.
    "memory_mb": 1000,
    "open_browser": True,
    # The usual widths listed beside the brush: name, micrometers. 0 is one voxel. A sheet of papyrus is commonly given
    # as 100 to 200 micrometers thick, each of its two plies as 50 to 100.
    "brush_sizes": [
        ["Fine boundary", 0],
        ["Thin ply", 50],
        ["Thick ply", 100],
        ["Medium wrap", 150],
        ["Thick wrap", 200],
    ],
    # What the page calls a brush of some width while a kind of structure is picked: up to so many micrometers, name.
    # null is "any width above".
    "width_names": {
        "wrap": [[100, "Thinner than most wraps"], [135, "Thin wrap"], [170, "Medium wrap"], [None, "Thick wrap"]],
        "ply": [[50, "Thinner than most plies"], [67, "Thin ply"], [84, "Medium ply"], [None, "Thick ply"]],
        "strip": [[50, "Thin band"], [100, "Medium band"], [None, "Thick band"]],
        "ply fragment": [[None, "Fragment marking width"]],
        "delamination": [[20, "Narrow opening"], [50, "Medium opening"], [None, "Wide opening"]],
        "intra-wrap gap": [[20, "Narrow opening"], [50, "Medium opening"], [None, "Wide opening"]],
        "inter-wrap gap": [[10, "Contact"], [40, "Narrow gap"], [120, "Medium gap"], [None, "Wide gap"]],
        "inter-wrap contact": [[None, "Contact marking width"]],
        "fracture": [[None, "Fracture marking width"]],
        "surface": [[None, "Boundary marking width"]],
        "boundary": [[None, "Boundary marking width"]],
        "compression": [[None, "Region width"]],
        "fiber direction": [[None, "Fiber line width"]],
    },
}


class Wrong(ValueError):
    """Something in the settings that can't be meant so; the message is for the person who starts the program."""


def data_folder(given=None):
    """The folder everything the app writes goes to: the one named at the start, else the variable, else one in the home folder."""
    return os.path.abspath(os.path.expanduser(given or os.environ.get("SCROLL_ANNOTATOR_DATA") or "~/scroll-annotator"))


def load(folder, **given):
    """The settings of this data folder, with what was given on the command line laid over them."""
    path = os.path.join(folder, FILE)
    os.makedirs(folder, exist_ok=True)
    mine = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf8") as f:
                mine = json.load(f)
        except ValueError as e:
            raise Wrong(f"{path} can't be read: {e}. Mend it, or delete it to start with the usual settings") from None
        if not isinstance(mine, dict):
            raise Wrong(f"{path} should hold one object in braces")
    else:
        with open(path, "w", encoding="utf8", newline="\n") as f:
            json.dump(DEFAULTS, f, indent=1)
    for k in mine.keys() - DEFAULTS.keys():
        print(f"settings.json: nothing here is called {k!r}, so it is left out")
    s = {**DEFAULTS, **{k: v for k, v in mine.items() if k in DEFAULTS}, **{k: v for k, v in given.items() if v is not None}}
    if not isinstance(s["port"], int) or not 0 < s["port"] < 65536:
        raise Wrong(f"the port has to be a number from 1 to 65535, not {s['port']!r}")
    if not isinstance(s["memory_mb"], (int, float)) or s["memory_mb"] < 50:
        raise Wrong("memory_mb has to be a number, 50 or more")
    if not isinstance(s["address"], str) or not isinstance(s["names"], list) or not all(isinstance(n, str) for n in s["names"]):
        raise Wrong("address has to be a text, and names a list of texts")
    try:
        s["brush_sizes"] = [[str(n), float(u)] for n, u in s["brush_sizes"]] or DEFAULTS["brush_sizes"]
        s["width_names"] = {k: [[None if u is None else float(u), str(n)] for u, n in l] for k, l in s["width_names"].items()}
    except (TypeError, ValueError, AttributeError):
        raise Wrong(
            'brush_sizes looks like [["Thin ply", 50], ...], and width_names like {"ply": [[50, "Thin ply"], [null, "Thick ply"]]}'
        ) from None
    return s


def this_computer_only(s):
    return s["address"] in ("127.0.0.1", "localhost", "::1")
