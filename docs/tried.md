# What was tried, and what wasn't

## Owner-confirmed physical hardware

Chance Henderson personally confirmed successful phone pairing and Samsung S Pen annotation on physical hardware. Device model, pressure calibration, latency and extended reliability were not independently measured. Earlier scripted tests below are historical records.

## Standalone review

On Windows with Python 3.13 and Chrome 159, a clean installation passed 81 tests. The sample walkthrough painted slice 128, carried the trace to 138, and matched OME-Zarr, NRRD and TIFF voxels after export. Both slices remained marked after restart. Two consecutive VC3D bundle exports retained both pairs. A QR code decoded from the browser opened a second, mobile-sized browser on loopback; after approval it received a stroke at the same resolution. This does not test physical Wi-Fi or pen hardware.

The public catalog returned 60 entries, including 46 models. A Paris 4 mesh and a small block of its public 7.91 micrometer scan loaded. This checks connectivity, not real-scroll tracing accuracy.

## Earlier testing

As of 27 December 2026. "By script" means that a program worked the real page in a real browser, with mouse, pen and touch events of its own making. At that date, extended manual testing and external adoption had not been established.

| | Tried | Not tried |
|---|---|---|
| Browser | Chrome 159 | Firefox, Safari, Edge |
| Mouse and keys | By script: every tool at least once | |
| **Pen** | By script, in both layouts: light, middle and hard strokes, one stroke growing from light to hard, the switch, the button that erases, undo | Other physical pens and platforms; see owner confirmation above |
| Touch | By script: a finger painting, moving and zooming, a palm resting while the pen draws | A real touch screen |
| Phone's layout | By script, in a window as large as a phone's | Other phones or tablets; see owner confirmation above |
| Scans | Made-up ones; the public piece of PHerc. 814; 48 slices of the campfire scroll as TIFFs | Working through a whole real scan; a large one as TIFFs |
| Surfaces | By script: a made-up one and a public one of PHerc. 814, opened, hidden, shown, and there again after opening anew. On Windows only | A large one, of millions of points |
| Files for other programs | [formats.md](formats.md) has the list | |
| Follow and Suggest | Measured on the made-up scroll: [follower.md](follower.md) | Measured on a real scan: no true wraps are known there |

## Installing and starting

Each time by the commands in the [README](../README.md), word for word, into an empty folder.

| System | Python | What was done |
|---|---|---|
| Windows 11 | 3.13 | By a script, with an empty home folder and port 8872 in place of 8642: 81 seconds from the first command to the open page. Then a wrap painted, followed and saved in Chrome 159, as on Linux below. All tests, in another folder |
| Ubuntu 24.04 | its own, 3.12 | Installed, started, and the tests without a browser. On a second one also the page in Chrome 158, see below |
| Ubuntu 22.04 | its own, 3.10, is too old, and pip says so; 3.12 by uv | Installed, started, and the tests without a browser |

**The packages there:** on Windows and on Ubuntu 24.04 numpy 2.5.5, scipy 1.18.1, zarr 3.5.0, fsspec 2026.9.0, aiohttp 3.14.5, pillow 13.0.0, numcodecs 0.18.0;
on 22.04 the versions weren't written down. `requirements.txt` only names the lowest versions, so a later
install may take newer ones. If one of those breaks something, these are the ones to go back to.

macOS and other kinds of Linux were not tried.

**Linux was tried only on GitHub's machines,** which have no screen. The file [linux.yml](../.github/workflows/linux.yml) does it anew at every change. A script opens the
made-up scroll in Chrome, paints a wrap, carries it on ten slices with Follow, keeps it, and saves it as OME-Zarr, NRRD, TIFF and points with the page's own buttons. zarr,
pynrrd and Pillow then read the volumes back, and every one has the same voxels in the same place. Then come all tests, those with a pen's events too.

**What a run without a screen can't show of Linux:**

- **The pen:** whether a real one works there, tells its pressure to Chrome, and has its button where the app looks for it.
- How a finger or a resting hand behaves on a real touch screen.
- How the page looks and feels: colors, sharpness on a fine screen, how fast it follows the hand.

**From another device:** in the same run the page answered through ssh, didn't answer by the machine's network number as it comes, and did once started as
[other-devices.md](other-devices.md) says. All of that came from the same machine; no second device was used.
