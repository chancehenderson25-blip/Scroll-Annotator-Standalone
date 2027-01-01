"""The forms in which marks go out and come in. docs/formats.md says what each file looks like and what it was held against.

FORMATS are those the page gives as a download: the words on the page, the end of the file's name, and a function that takes an opened
scan (scans.Scan) and gives the file's bytes. out.py writes the others into the data folder, bring.py reads all of them."""

import json

from .. import store


def record(scan):
    """Everything in one JSON record, see store.export."""
    e = scan.entry
    with scan.lock:
        r = store.export(scan.S, dict(scan=scan.id, name=e["name"], voxel_um=e["um"], shape=e["shape"]))
    return json.dumps(r).encode()


FORMATS = {"json": ("Everything as one JSON file", ".json", record)}
