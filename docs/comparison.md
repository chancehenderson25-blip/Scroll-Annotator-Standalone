# Compared with VC3D and napari

What came out when the same tasks were done in this app, in VC3D (the contest's own program for unwrapping) and in napari (a general viewer with a brush for labels). Measured on 27 December 2026.

**Who did it:** scripts, written and run by an AI chat (Claude) that works for this app's author. Nobody independent has repeated it, and no person's hand is in any number here. We made the app and the made-up scroll.

**In short**
- **Carrying a painted wrap on is where this app saves work.** After one stroke, 20 more slices took 21 keys. napari needs a stroke on every slice.
- **Its trace slides off the sheet as it goes.** After 20 slices 64 to 72 in 100 painted voxels still lay on the sheet, down from 83. It has to be checked and mended.
- **VC3D does something this app can't:** one seed grows a surface through the whole depth of the scroll. It also writes straight into what the spiral fit reads.
- **The three make different things:** painted voxels here and in napari, sparse points and surfaces in VC3D. So there is no overall score.

## What was run

| | This app | VC3D | napari |
|---|---|---|---|
| Version | commit `35238c4`, Chrome 159 | build `9adb258`, 27 December 2026 | 0.10.1, PyQt6 6.12.2 |
| License | [MIT](../LICENSE) (standalone release) | GPL-3.0 | BSD-3-Clause |
| Driven by | real mouse and key events | its own control channel for scripts | real mouse and key events |

Windows 11, Intel i7-11700K, 32 GB, **busy with other work all the time**. No program showed a window.

*The app has moved on since `35238c4`: ground found unreadable while the page was still asking is now striped at once, and some messages had wrong apostrophes. Drawing, Follow and what is saved are the same code. Nothing was measured again.*

**The ground**
- **Three made-up scrolls** whose true wraps are known: 256 slices of 640 x 640 voxels, 9 wraps 24 voxels apart. *Clean*; *worn* (little contrast, uneven brightness); and *worn, another shape*. **All are much easier than a real scroll.** The numbers show whether a tool keeps to a wrap on easy ground and say nothing about papyrus.
- **One real piece:** PHerc. 814, 128 slices of 512 x 512 voxels. Nobody's truth is known there, so nothing is called right or wrong.

**Everything was taken as it came.** Nobody corrected a suggestion in any tool. A person would.

## Carrying one wrap on through 20 slices

Wrap 5, marked on slice 128 and carried on to 148.

| | Scroll | On the right wrap | Past its end, same sheet | On another wrap or beside | Share of the wrap marked |
|---|---|---|---|---|---|
| **This app,** Follow | clean | 98.5% | 1.5% | 0% | 99.7% |
| | worn | 98.9% | 1.1% | 0% | 99.8% |
| | worn, other shape | 99.8% | 0.2% | 0% | 100% |
| **VC3D, same-wrap tool,** close view | clean | 92.7% | 7.3% | 0% | 99.6% |
| | worn | 94.4% | 5.6% | 0% | 69.7% |
| | worn, other shape | 92.4% | 7.6% | 0% | 78.7% |
| **VC3D, same-wrap tool,** wider view | clean | 98.5% | 1.5% | 0% | 99.9% |
| | worn | 99.1% | 0.9% | 0% | 71.4% |
| | worn, other shape | 69.0% | 12.0% | 19.0% | 63.9% |
| **VC3D, growing,** one seed | clean | 61.8% | 20.6% | 17.6% | 29.4% |
| | worn | 70.5% | 27.0% | 2.5% | 26.9% |
| | worn, other shape | 65.8% | 32.3% | 1.9% | 25.2% |
| **VC3D, growing,** five seeds | clean | 83.7% | 11.3% | 5.0% | 99.4% |
| | worn | 83.6% | 11.7% | 4.7% | 98.9% |
| | worn, other shape | 68.4% | 13.2% | 18.4% | 97.0% |

How to read it:
- **"Past its end" is no mistake.** A rolled sheet has no end at a wrap; its number changes at a line we drew. These marks lie on the same sheet.
- **A mark counts for the nearest sheet within 7.5 voxels,** half the distance between two. That is kind to a trace that lies half beside its sheet, so the next table is needed too.
- **Follow began with a good line,** drawn by the script from the known truth with a wobble of 1.5 voxels. VC3D's clicks were set along the same kind of line on every slice.
- **VC3D's tools are meant for surface predictions.** The made-up scrolls have none, so it worked on the bare picture. With predictions it may do better or worse.
- VC3D's rows for the same-wrap tool include slice 128; the others begin at 129.
- **napari isn't in the table:** it follows nothing. A script drew its lines from the truth, so their accuracy would prove nothing.

**How much of this app's paint lies on the sheet itself**

| Slice | 128, drawn | 133 | 138 | 143 | 148 |
|---|---|---|---|---|---|
| clean | 82.5% | 80.1% | 77.2% | 73.7% | 71.6% |
| worn | 82.5% | 79.0% | 75.1% | 68.9% | 64.0% |
| worn, other shape | 82.7% | 82.9% | 81.0% | 76.6% | 70.0% |

The rest lies in the gap beside it. The "likeness" the app shows never fell below 0.97 meanwhile: it is no measure of being right.

![This app, slice 148](comparison/pictures/made-up-ours.png)
*This app, clean scroll, slice 148, after 20 slices without a correction. The trace has begun to slide off the sheet at the left and at the foot.*

![VC3D's same-wrap tool, slice 148](comparison/pictures/made-up-vc3d-same-wrap.png)
*VC3D, same-wrap tool, the same slice. The points at the left lie past the wrap's end.*

![VC3D's grown surfaces, slice 148](comparison/pictures/made-up-vc3d-grown.png)
*VC3D, five grown surfaces where they meet the same slice; every third point is shown.*

![napari, slice 148](comparison/pictures/made-up-napari.png)
*napari, the same slice, painted by hand movements a script made from the known truth.*

### The work for these 20 slices (clean scroll)

| | Presses and strokes | Keys | Pointer way with the button down, screen pixels | Seconds waited |
|---|---|---|---|---|
| This app, Follow | 0 | 21 | 0 | 12 |
| napari, painting | 20 | 20 | 23,400 | not measured |
| VC3D, same-wrap tool, close view | 198 | 105, and 21 notches of the wheel | 49,400 | 30 |
| VC3D, same-wrap tool, wider view | 64 | 42, and 21 notches of the wheel | 10,700 | 6 |
| VC3D, growing | about 5 clicks a seed | the number of steps | 0 | 15 for one seed, 45 for five |

- The time and care of checking and mending aren't in it, and for this app that is a real part of the work.
- VC3D's row covers 21 slices, the first one too. Moving its picture and changing its slice were counted by its guide, not performed.
- Growing needs its ground prepared once; how long that took wasn't kept. It was run with the command-line program that comes with VC3D; its clicks are read from the guide. **For those few clicks it gives not 20 slices but all 256.**

## The other tasks

**One wrap on one slice.** This app and napari: one stroke, 1,170 pixels long. VC3D by hand: 41 presses for 40 points. VC3D's same-wrap tool: 5 stretches in the close view, 2 in the wider one.

**Past a hard place** (slice 128; wrap 6 is pressed against its neighbor in one stretch, wrap 8 has a hole). Given as: on the right sheet, its continuation included / share of the wrap marked. The pressed stretch and the hole aren't scored.

| | Wrap 6: clean | worn | other shape | Wrap 8: clean | worn | other shape |
|---|---|---|---|---|---|---|
| This app, followed from slice 118 | 100 / 98% | 100 / 99% | 100 / 98% | 100 / 99% | 100 / 100% | 100 / 100% |
| VC3D, same-wrap tool, close view | 100 / 92% | 90 / 46% | 93 / 73% | 100 / 95% | 100 / 74% | 100 / 78% |
| VC3D, same-wrap tool, wider view | 95 / 64% | 86 / 35% | 83 / 50% | 100 / 87% | 100 / 20% | 100 / 24% |
| VC3D, growing, 6 to 9 seeds | 77 / 73% | 100 / 98% | 97 / 96% | 89 / 99% | 98 / 98% | 89 / 92% |

This app began with a correct trace on slice 118, drawn past the same hard place. VC3D had to find its way there from the picture alone.

**Mending 60 voxels that ran onto the next wrap.** This app: 2 strokes. napari: 2 strokes, 2 keys. VC3D: 6 clicks, 3 keys, for three points.

**Giving seven wraps their numbers, 3 to 9.** This app: **14 clicks and 63 keys**, because it numbers new wraps from 1 and each has to be renamed. napari: 8 and 8. VC3D: 10 and 2.

**Handing over**

| | This app | VC3D | napari |
|---|---|---|---|
| The same after closing and opening again | yes, voxel for voxel | yes, 65 of 65 points | yes, voxel for voxel |
| Comes out as | OME-Zarr, NRRD, TIFF, points with wrap numbers, lines | its own store, points, lines, surfaces | TIFF was tried |
| VC3D takes it in | points: all 2,250 listed; surface as OME-Zarr: yes; label volume with numbers: *not tried in this comparison* | | its TIFF: no, VC3D opens Zarr only |

**Opening,** from starting the program to the scan on the screen, five starts one after another:

| | First start | Middle of the other four | Slowest of them |
|---|---|---|---|
| This app | 8.2 s | 5.9 s | 6.7 s |
| VC3D | 12.5 s | 10.6 s | 13.9 s |
| napari | 25.9 s | 10.8 s | 14.9 s |

**The computer was busy with other work, and not equally at each start.** These times compare the three roughly with each other; they don't say how fast any of them is on a quiet computer.

## The real piece

The outer sheet of PHerc. 814, from slice 20 of the piece to slice 40.

| | Work | What came out |
|---|---|---|
| This app, Follow | 1 stroke, 21 keys, 7 s waited | a trace on all 21 slices |
| napari | 21 strokes, 20 keys | what is drawn on each slice; the script only repeated its first line |
| VC3D, growing on the public surface prediction | one seed at each of three places | three small surfaces, through 90, 48 and 26 slices |
| VC3D, same-wrap tool | *open: our script clicked beside the sheet, so that run says nothing about the tool* | |

**It proves little for Follow:** over these 20 slices the sheet hardly moves, and the line that napari's script simply repeated looks much the same.

![This app on the real piece, first slice](comparison/pictures/real-ours-first-slice.png)
![This app on the real piece, 20 slices on](comparison/pictures/real-ours-20-slices-on.png)
*This app, the line drawn on slice 20 and the trace followed to slice 40.*

![napari on the real piece](comparison/pictures/real-napari-20-slices-on.png)
*napari, slice 40: the first line repeated by script.*

*The three pictures of the real piece: PHerc. 814, volume 20250804134230, cut out and coloured. Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. Vesuvius Challenge - CT Scans of Herculaneum Papyri. Vesuvius Challenge. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/); they stay under that license, not under this app's.*

## Pen pressure

| | What was found | How |
|---|---|---|
| This app | A brush of 20 voxels drew 7 wide at a light touch, 15 in the middle, 20 pressed hard. A mouse: 20 throughout | pen events made by a script in Chrome |
| napari | The same width from light to hard. It took none of 172 pen events; a pen then works as a mouse does | pen events made by a script; its source mentions no pressure |
| VC3D | Nothing in its source reads a pen or its pressure | **only its source was read,** at the version above; it wasn't tried |

No real pen was used in any of the three.

![Pen and mouse in this app](comparison/pictures/pen-ours.png)
*Above a pen stroke, light to hard; below the mouse. Both by script.*

## Where this app is worse

1. **It makes no surface.** VC3D grows one through hundreds of slices from a single seed and can show it flattened. This app only shows one that was made elsewhere, as a line over the slices.
2. **Its trace drifts** when nobody mends it, and its own likeness doesn't show that.
3. **Numbering many wraps takes far more keys** than in the other two.
4. **What the spiral fit reads, VC3D writes by itself.** From here it has to be saved out first.
5. **Sparse marks are enough for the fit.** Painting whole wraps is more than it asks for, and useful mainly where labels are wanted, such as for training.
6. **It uses no surface predictions, normals or fibers.** VC3D does.
7. **It is new.** VC3D and napari are used and mended by many people; napari has add-ons and many more file formats.

## Not run, or still open

- **A person's time and accuracy.** Planned: one person, who knows this app well and the other two not, a minute and a half in each. *Not done yet, so there is no number.* It would be an example and no measurement.
- **Whether a person notices a slip,** and how much time checking takes: not measured.
- **VC3D's same-wrap tool on the real piece,** and **our numbered label volume in VC3D:** open, as said above.
- **VC3D's "shortest path" and hand-drawn path, its fiber lines and its spiral workspace:** they exist and weren't run. The first two couldn't be chosen by script, the others need data or a graphics card we didn't use.
- **napari's add-ons,** and **WebKnossos,** which the community uses too: not tried.

## How it was counted

The rules were written down before the first count. Changed after it, with the first runs kept:
- The table of paint on the sheet was added, because the first picture showed a slide that the agreed score hid. It makes this app look worse.
- VC3D's same-wrap tool takes its threshold from what is on the screen, and black beyond the scan's edge spoils that on worn ground. It was run again with the edge out of view, as a careful person would. What stands under "worn" and "other shape" for the wider view, in both tables, and wrap 8 of the other shape in the close view are from that second run. Without it the tool did worse: for the other shape it marked 23.0% of wrap 5 in the wider view instead of 63.9%, and 64.8% of wrap 8 in the close view instead of 77.5%; past the hard places the wider view marked 0 to 33% instead of 20 to 50%.
- Two steps broke off on a time limit in our own script and were run again from the start.
