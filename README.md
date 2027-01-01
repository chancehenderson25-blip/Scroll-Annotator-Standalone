# Scroll-Annotator Standalone

**Mark the wraps of a rolled papyrus on its CT scan, slice by slice, so that unwrapping has something to start from.** You draw in the browser, with a
pen, a mouse or a finger: wraps, their inner and outer plies, the gaps between them. A trace can be carried on to the next slice as a suggestion
that you check. What you marked goes out as label volumes (OME-Zarr, NRRD, TIFF), as points with wrap numbers, and as line annotations, for
VC3D and other programs, and comes in from such files too.

**In preparation. Not released. The license is still to be chosen**, so for now nobody may copy or pass on this code. The parts that come from
others keep their own licenses: see [NOTICES.md](NOTICES.md).

Developed with assistance from Claude and Codex.

![Three linked views of the synthetic scan](docs/pictures/standalone.png)

**Try the workspace:** choose **3** for XY, XZ and YZ. Drag with **Hand (A)** to pan. Keep **Move: linked** and **Zoom: free** to follow one location at different magnifications. Before relinking, check **Last clicked** or choose a specific main view in that dropdown. Use **Layout** for presets, drag the dotted grips to reorder, and resize with the dividers. [Compare with VC3D and napari](docs/comparison.md).

![The app: one wrap of a made-up scroll painted blue, with a stretch of its inner ply yellow and its outer ply green](docs/pictures/wrap-and-plies.png)

*The made-up scroll that comes with the app, painted by a script. [More pictures](docs/in-pictures.md): pen pressure, carrying a wrap on, mending it, the
cuts, and the saved labels in VC3D.*

## Install and start

**Quick start from a ZIP:** extract the entire folder. Install [Python 3.12 or newer](https://www.python.org/downloads/). Double-click **Launch Scroll-Annotator.bat** on Windows or run **sh launch.sh** on Linux with python3-venv installed. Type **y** to create a local virtual environment and download dependencies. On an empty shelf, select **Try sample offline**. Keep the terminal open. For a local scan use **Scans > My scrolls > + Add scan > Browse**. The public gallery and streaming need internet.

**Manual setup:** use a modern browser and git (private repository access required for cloning). From an extracted ZIP skip the clone and cd lines and open a terminal in the extracted folder. The last command makes a small made-up scroll, which takes up to
a minute and no network, and opens it in your browser. If no page opens, go to http://127.0.0.1:8642/ yourself.

### Windows

In PowerShell or the command prompt:

<!-- windows -->
```bat
git clone https://github.com/chancehenderson25-blip/Scroll-Annotator-Standalone.git
cd Scroll-Annotator-Standalone
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m scroll_annotator --sample
```

`py --version` says which Python you have. If it is missing or older than 3.12, install one from https://www.python.org/downloads/.

### Linux

On Ubuntu 24.04 or newer, whose own Python is new enough:

<!-- linux -->
```sh
sudo apt update
sudo apt install git python3-venv
git clone https://github.com/chancehenderson25-blip/Scroll-Annotator-Standalone.git
cd Scroll-Annotator-Standalone
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m scroll_annotator --sample
```

**If `python3 --version` says less than 3.12,** as on Ubuntu 22.04, pip stops with "No matching distribution found". Then let
[uv](https://docs.astral.sh/uv/), a program by Astral, fetch a newer Python into your home folder. The system's own stays as it is:

<!-- linux-old-python -->
```sh
sudo apt update
sudo apt install git curl
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/chancehenderson25-blip/Scroll-Annotator-Standalone.git
cd Scroll-Annotator-Standalone
~/.local/bin/uv venv --python 3.12 .venv
~/.local/bin/uv pip install -r requirements.txt
.venv/bin/python -m scroll_annotator --sample
```

If you began with the first way already, delete the folder `.venv` and go on at the third line.

### Next time

Go into the folder and give the last line again, with or without `--sample` (or double-click `Launch Scroll-Annotator.bat` on Windows / run `./launch.sh` on Linux). **Ctrl+C** in that window stops the app. A scan of your own (including a real Paris 4 OME-Zarr volume) can be
named at the start (`... -m scroll_annotator C:\scans\roll.zarr`) or added on the page, under **Scans**.

## Pair your phone (local Wi-Fi, no account needed)

The server stays private on `127.0.0.1` by default. To draw on your phone or tablet (e.g. Samsung S Pen) over a trusted Wi-Fi network (unencrypted HTTP):

1. On your PC, click **Pair** on the left rail.
2. Scan the QR code with your phone's camera (both devices must be on the same local Wi-Fi — no internet or account required).
3. Verify the 6-character code matches on both screens, then click **Allow** on your PC.
4. Your phone opens the exact same annotation workspace with live stroke sync. Click **Disconnect all** in the Pair window at any time to revoke access and close the LAN listener.

[docs/tried.md](docs/tried.md) says on which systems this was done, and what wasn't tried.

## Real-data comparison

On a public PHerc. 814 crop (slices 20–40), a scripted comparison recorded one initial drawing stroke, 21 key presses and 7 seconds of processing wait for Scroll-Annotator, versus 21 drawing strokes and 20 key presses in napari. This is 95.2% fewer drawing strokes, not a measured reduction in total human annotation time or proof of equivalent accuracy. The sheet moves little in this crop; correction time and real-data accuracy remain unmeasured.

| Scroll-Annotator, slice 40 | napari, slice 40 |
|---|---|
| ![Followed trace](docs/comparison/pictures/real-ours-20-slices-on.png) | ![Repeated trace](docs/comparison/pictures/real-napari-20-slices-on.png) |

See [comparison methodology, scan attribution and limitations](docs/comparison.md), including VC3D comparisons and synthetic-data measurements. The scan images remain CC BY-NC 4.0.

The owner has personally confirmed phone pairing and Samsung S Pen annotation on physical hardware; independent hardware testing and community adoption have not yet been established.

## Your first wrap

1. Press **N**. "Wrap 001" stands in the list, ready to paint.
2. Hold the left mouse button, or put the pen down, and go along one gray band all the way round. Scroll to zoom, **Shift+wheel** to step through slices, **A** for Hand, **Ctrl+Z** to undo. Press **C** for linked views and **Ctrl+click** to center them on a voxel.
3. Press **E**: you are ten slices on.
4. Press **F**. A green trace appears: your wrap, carried here by looking at the scan. Compare it with the band. **Y** keeps it, **Esc** drops it.
5. Click **Export** on the left, then **Save**. The page says where the label volume lies.

Wait for **Saved** before closing. If disconnected, keep the page open until queued strokes sync. **?** shows all keys, and [docs/guide.md](docs/guide.md) every tool.

## What it can't do

- **It doesn't unwrap.** It makes no surface, no mesh and no flat picture of the text, and it doesn't look for ink. Its files go into programs that do.
- **It doesn't find wraps by itself.** You draw. Follow (**F**) and Suggest (**U**) only carry on what you drew, and **they can end up on the wrong
  wrap, so check each one**. How far Follow stayed right on the made-up scroll, and when it loses the wrap, is in [docs/follower.md](docs/follower.md).
  On a real scan nobody has measured it.
- **It shows surfaces and doesn't change or write them.** A tifxyz folder can be laid over the scan as a line. OBJ meshes and winding graphs can't be opened.
- **It has no accounts and no password.** It is made for one person on one computer.

## Files for unwrapping

[docs/formats.md](docs/formats.md) says what each file looks like, which program read it back, which public files were opened, and what isn't supported.

**Of the spiral fit,** the challenge's own program that fits a rolled sheet to such marks, this much is known: on a made-up scroll, with faultless marks
and a right start, it took the app's point files, and 95 to 97% of the places on its wraps had the true number, against 46% before the fit. From the
app's labels alone it found the sheets but numbered nearly all of them one off, so give it the points. Loose absolute numbers, those on no surface
patch, it drops. How it does on a real scroll isn't known.

## What it opens

**OME-Zarr volumes,** from a folder or an `http(s)` address, with axes z, y, x: zarr 2 and 3, with shards or without, 8 bit or more. More than
8 bits is drawn between a black and a white value that can be changed on the shelf. If the scan doesn't say how large its voxels are,
the app looks into the small files that public scroll scans carry beside it, and else asks. A smaller size is used if it is 2, 4, 8 ...
times smaller on every axis; any size can be opened by itself.

**A folder of TIFF pictures, one a slice,** gray, 8 or 16 bit, numbered in their names (`00000.tif`, `00001.tif` ...). The app asks how large the voxels are,
unless a `meta.json` beside the pictures says it. Such a folder has no smaller sizes, so a large scan is slower to look at whole than an OME-Zarr.

**Surfaces from VC3D or the spiral fit** (tifxyz), as a line over the scan: under **Layers**. [docs/formats.md](docs/formats.md) says more of both.

Volumes packed with vc-delta3d open too once that package is installed (`pip install vc-delta3d`). This was tried with a small volume
packed for the purpose, not with a published one.

**Local packed scans:** select a folder containing paired `.dat` and `.idx.npy` files. Unavailable regions are masked and cannot be painted. If a whole size
of the scan can't be read, the shelf says which.

**A piece of a real scan:** the shelf can fetch a small piece of PHerc. 814 (128 slices of 512 x 512 voxels, about 34 MB) from the Vesuvius Challenge's
public store. Its terms (CC BY-NC 4.0) and the credit it asks for stand there before anything is fetched, and are put beside it. No scan data
comes with this app; three pictures in the comparison show that piece, under the same terms.

## More

| | |
|---|---|
| [docs/in-pictures.md](docs/in-pictures.md) | The app at work, from an open scan to labels in VC3D |
| [docs/comparison.md](docs/comparison.md) | The same tasks here, in VC3D and in napari, **and where this app is worse** |
| [docs/guide.md](docs/guide.md) | Pen, touch and mouse; every tool and key; the phone's layout |
| [docs/follower.md](docs/follower.md) | Follow and Suggest: how they work and when they fail |
| [docs/formats.md](docs/formats.md) | Files out and in, for other programs |
| [docs/data-folder.md](docs/data-folder.md) | Where everything is kept, and the marks file, to read it in Python |
| [docs/settings.md](docs/settings.md) | Settings, and what can be given at the start |
| [docs/other-devices.md](docs/other-devices.md) | A tablet or another computer, **and what that opens to others** |
| [docs/tried.md](docs/tried.md) | What was tried, on what, and what wasn't |
| [NOTICES.md](NOTICES.md) | Parts by others, and their licenses |

## Tests

    .venv/bin/python -m unittest            on Windows:  .venv\Scripts\python -m unittest

The tests of the page need Playwright (`... -m pip install playwright`) and Chrome, and are skipped without them.
