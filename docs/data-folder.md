# The data folder and the marks file

Everything the app writes goes into one folder: the one given with `--data`, else the one in the variable `SCROLL_ANNOTATOR_DATA`, else
`scroll-annotator` in your home folder. The app says at the start which one it is. Your scans stay where they are; nothing is written into them.

| | |
|---|---|
| `settings.json` | [The settings](settings.md) |
| `shelf.json` | The scans you added: name, address, voxel size, and which surfaces lie over them |
| `marks/<scan>/marks.jsonl` | **Your marks.** This is the file to keep a copy of |
| `exports/<scan>/` | What you saved for other programs |
| `sample/` | The made-up scroll, and beside it `made-up-scroll-true-wraps.zarr` with the true number of the wrap at each voxel |
| `public/` | The piece of a real scan, if you fetched it, with its credit |

- **To make a copy,** copy the folder. `sample` and `public` can be left out: they can be made or fetched again.
- **Taking a scan off the shelf leaves its marks.** Add it again from the same address and they are back.
- **If a scan was moved,** say on the shelf, under Change, where it is now. Added as a new scan it would start with no marks.
- A saved file is only written over after you say so.

## The marks file

One line for each thing you did, as JSON, in the order it was done. A line is on the disk as soon as the stroke is finished, and **no line is ever rewritten**:
undo adds a line that takes the earlier one back. A line that is damaged or cut short is passed over; the shelf then says how many there were.

| `event` | What it is |
|---|---|
| `ground` | Which scan the file belongs to, and its size |
| `structure`, `remove`, `restore` | A wrap, ply, gap ...: name, kind, color, what it belongs to |
| `stroke`, `undo` | A brush stroke with its path and voxels; taking one back |
| `examined`, `region` | A slice, or a part of one, that you said you went over |
| `place` | A place kept, with its note |
| `points` | Points brought in from a file |

The voxels of a stroke are packed into tiles of 64 x 64 bits. The first lines of `scroll_annotator/store.py` say how, exactly.

## Read it in Python

In the app's folder, with its Python:

```python
import os
from scroll_annotator.store import load, voxels, count, made_at

folder = os.path.expanduser("~/scroll-annotator/marks")
for scan in os.listdir(folder):
    s = load(f"{folder}/{scan}/marks.jsonl")
    print(scan, "examined slices:", sorted(z for z, yes in s["examined"].items() if yes))
    for i, q in s["structures"].items():
        if not q.get("removed"):
            zyx = voxels(s, i)  # one row for each voxel: z, y, x, full-size, from 0
            print(q["name"], q["type"], q["identity"], count(s, i), "voxels, made at", made_at(s, i))
```

- **Unmarked isn't empty,** unless the slice stands among the examined ones.
- **Marks made at a smaller size** come out as all the full-size voxels they stand for. `made_at` says at which size they were made: 0 is the full size, 1 half of it.
- **Which slices began as a suggestion** stands in `s["suggested"]`: the structure, the slice, where the trace came from and how far you shifted it.
- For the same in one file without this code, use **More > Places > Save marks**.
