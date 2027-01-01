# Guide

- [Drawing: pen, mouse, finger](#drawing-pen-mouse-finger)
- [A day's work, in short](#a-days-work-in-short)
- [The tools](#the-tools)
- [Structures](#structures)
- [Going through the scan](#going-through-the-scan)
- [Looking closer](#looking-closer)
- [Notes, places, what you went over](#notes-places-what-you-went-over)
- [Phone and small tablet](#phone-and-small-tablet)
- [All keys](#all-keys)

Slice and voxel numbers are always those of the full size, counted from 0, whichever size of the scan is open.

## Drawing: pen, mouse, finger

**Press the pen harder and it paints wider.** The lightest touch paints a quarter of the brush, and from four fifths of full pressure on it is the
whole brush; so the brush is the widest the pen can paint. With a brush of 20 voxels a light, a middle and a hard stroke came out 7, 13 and 20
voxels wide (pressure 0.1, 0.4 and 0.9 of 1).

- **Switch it off:** **K** opens Brush and sizes; **Pen pressure** there turns it off and on. Then every stroke is as wide as the brush. The browser remembers it.
- **A pen that tells no pressure** paints the whole brush, like a mouse.
- **The pen's button, held, erases.**
- **Once the app has seen a pen,** the pen draws and fingers only move (one) and zoom (two) the scan. A hand resting on the glass does nothing while the pen draws.

**Hand (A)** is the default on desktop. Drag to pan without painting. Press **B** for Paint; click Paint again to return to Hand. In Paint, a mouse paints with the left button and erases with the right one, always as wide as the brush. Scroll to zoom at the pointer, Shift+wheel to step through slices, and drag with the middle button to pan.

**A finger** paints on a large screen as long as no pen was used. Two fingers zoom.

**What this was tried with:** pen and touch events made by a script, in Chrome. **No real pen and no real tablet has been used yet, on any system.** How
it feels, and whether your pen tells its pressure to the browser, you will have to see. [tried.md](tried.md) has the details.

**Change the size of the brush** with **W** and **S**, also in the middle of a stroke, or in Brush and sizes, where usual widths of wraps and plies stand
in micrometers and voxels. The ring at the cursor shows the size on the scan. Largest: 200 voxels.

## A day's work, in short

1. **N** makes a wrap. Paint along it on one slice.
2. **E** goes on by the step, ten slices unless you change it.
3. **F** carries the trace here. Look along all of it; hold **Space** to see the bare scan.
4. **Y** keeps it, or shift it first with the arrow keys. Mend it with brush and eraser.
5. **Shift+Y** keeps it, goes a step on and follows again.

To save work, paint every 20 to 60 slices and fill in between with **U**. On the made-up scroll that stayed closer to the true wrap than following a
long way; see [follower.md](follower.md).

**Give wraps numbers that count outward,** "Wrap 001" the innermost, one more for each turn, also over turns you don't mark. Points with wrap numbers are
made from these names. [formats.md](formats.md) says more.

## The tools

All of them work on the picked structure, on the slice you are on.

| | Key | |
|---|---|---|
| Paint | B | Left button or pen. **Shift+click** draws a straight line from where the brush last stopped |
| Erase | X | Takes paint away from the picked structure only |
| Fill | . | Click inside a closed outline. If it is open somewhere, or holds more than 60,000 voxels, nothing is filled |
| Move patch | T | Click a patch of another structure: it goes over to the picked one |
| Split off | D | Click a patch: it becomes a structure of its own |
| Ruler | R | Drag a line across a strip: its length in micrometers and voxels, and the brightness along it. **Square to the strip** turns the line; **Keep this measure** puts it among the places. **Esc** closes it |
| Brush and sizes | K | Size, pen pressure, usual widths |
| Undo, put back | Ctrl+Z, Ctrl+Shift+Z | Also on another slice: it goes there. As far back as this page has been open |

**Carrying a trace on.** Each gives a green suggestion; nothing is saved before you keep it.

| | Key | |
|---|---|---|
| Follow | F | Carries the nearest trace here by looking at the scan, from at most 60 slices away |
| Suggest | U | The shape between the trace before and the one after. It doesn't look at the scan |
| Copy | I | The nearest trace as it is |
| Shift it | Arrows | By one voxel, with Shift by ten |
| Keep, drop | Y, Esc | |
| Go on and follow | Shift+F | One step on, and follow. **Shift+Y** keeps first |

## Structures

**New wrap** (N) and **Other** make them. A wrap is one turn of the roll. Everything that is part of a wrap stands under it in the list.

| | |
|---|---|
| Ply | One of the two layers of the sheet. The first time you get Inner ply and Outer ply together; **P** goes from one to the other |
| Strip, Unidentified | Something you see, but don't know yet where it belongs. **Is a ply of**, under More, gives it to a wrap later |
| Inter-wrap gap, inter-wrap contact | Between two wraps, or where they touch. **Also borders** names the second wrap |
| Intra-wrap gap, delamination | An opening inside one wrap; its plies coming apart |
| Ply fragment, surface, fracture, fold, compression, boundary, fiber direction, unknown | What each means stands beside it under **Other**, and in the help (**?**) |

**In the list,** a click picks, the eye hides and shows. **Alt+click** on the scan picks what is painted there. A **?** before a name says that it isn't certain.

**In the card below the list:** color, name, a lock against painting and erasing, and how strong the color lies on the scan. **More** has:

- **How sure are you:** observed, candidate, supported or unresolved. It goes along into the JSON record.
- **Is the same as > Join:** two structures become one on every slice. Ctrl+Z takes them apart.
- **Notes; Only this one,** which hides all others; **Widths,** how wide you painted it on each slice.
- **Remove.** What lies under it goes too. "Put it back" stands there for a moment. The strokes stay in the marks file for good, and the number isn't given out again.

**Find overlapping wraps,** below the list, shows where two wraps are painted on the same voxels.

## Going through the scan

- **Q** and **E** go back and on by the step; the step stands at the foot of the page. **[** and **]** go to the next slice with marks.
- The strip at the foot shows slices with marks (orange, and the picked structure in its color), examined ones (green), and those you were on (gray).
- **0** shows the whole slice, **1** shows one voxel as one point of the screen. The arrow keys and the middle button move the scan.
- **Play** runs through the slices at the place and zoom you see, ten each way or the whole scan, slow, medium or fast. Any key or click stops it. It marks nothing.

## Looking closer

- **Views (C):** toggle between one view and three. Choose 1–4 or **+ View** to build a larger grid. Reducing to one keeps the active view.
- Pick **XY**, **XZ**, **YZ**, **Cross-wrap**, **Along-wrap** or **Oblique** in any header. The wrap directions are estimated at the current focus when selected. Oblique accepts a manual angle in degrees from +X toward +Y.
- **Ctrl+click** a voxel (or choose **Focus** and click) to center the linked views there. **Move: linked** keeps the same XYZ spot in all linked views. **Zoom: free** lets you zoom each view separately around that spot. Toggle **Zoom** for relative zoom across views or **Move** for independent movement. Use **Linked** in one header (H) to detach just that view from movement.
- **Layout** offers side-by-side, stacked, grid and asymmetric splits. With three views, Grid leaves one slot empty. Drop a view there or click **+ View**.
- Before relinking movement, check **Last clicked**. The number and orientation identify the source. Wheel navigation alone does not change it. Choose **Main** from this menu to keep using a specific view even after moving it. Click **Move: free** to bring the others to its XYZ without changing zoom.
- Drag a header grip onto another view to swap them. Drag a divider to resize or double-click it to reset. Expand a view and restore it to return to your split.
- Under **My scrolls**, drag a 3D card to rotate it. Local CT previews are approximate, not annotations. Use **+ Add scan** for Browse.
- Shift+scroll or press **Q/E** to step perpendicular to the active plane. The bottom slider always changes Z. Paint and erase in any plane. One undo reverses the whole stroke, even across slices. Use XY for Follow, Fill, measuring and patch tools.
- **Compare (V):** open or close a bare, pan-only copy of the active scan view.
- **Magnifier (M):** its strength stands under Layers.
- **Layers:** brightness, contrast, your marks, and **ghost traces (G)**, the picked structure on the marked slices next to this one: orange before, blue after.
  **Surfaces** from VC3D or the spiral fit are opened there too and lie over the scan as a line, to look at: [formats.md](formats.md).
- **Space** hides the marks as long as you hold it; **O** hides them until you press it again.

**Scan unavailable** indicates missing or unreadable data. These areas cannot be painted. A labeled margin marks the ends of a partial packed scan.

## Notes, places, what you went over

- **Keep this place (L)** remembers the spot, the zoom and a note. **Copy a link to this spot** gives an address that opens it on this app.
- **Examined:** tick **this slice**, or **this view (J)** for the part you see. Unmarked ground counts as empty only where you said so; everywhere else it is
  unknown. Being on a slice doesn't count.
- **Save marks** gives everything as one JSON file. **Labels and points, out and in** has the forms for other programs: [formats.md](formats.md).

## Phone and small tablet

On a narrow screen, or a low one that is touched, the page has another layout: slices, brush and undo at the foot, the list behind the name at the
top, the other tools behind the three dots.

- The pen shows the very voxels it would paint while it hovers.
- **Finger** lets one finger draw when there is no pen at hand. A round glass beside it shows the spot under the finger. The pen switches it off.
- Saving and bringing in files isn't there: do it on a larger screen.

To get the page onto such a device at all, read [other-devices.md](other-devices.md) first.

## All keys

| | |
|---|---|
| **Drawing** | |
| Left / right button | Paint / erase |
| W, S | Brush larger / smaller, also while drawing |
| Shift+click | Straight line from where the brush last stopped |
| B, X | Paint, eraser |
| . | Fill |
| T, D | Move patch, split off |
| Ctrl+Z; Ctrl+Shift+Z or Ctrl+Y | Undo; put back |
| **Structures** | |
| N | New wrap |
| P | Next ply of this wrap |
| Alt+click | Pick what is painted under the cursor |
| \\ | Fold the list away |
| **Slices and zoom** | |
| Q, E | Back, on by the step |
| [, ] | Marked slice before, after |
| Wheel; Shift+wheel | Zoom at the cursor; step through planes |
| Middle button, arrows | Move the scan |
| 0, 1 | Whole slice, true size |
| **Carrying a trace on** | |
| F, U, I | Follow, Suggest, Copy |
| Arrows; with Shift | Shift the suggestion by 1; by 10 |
| Y, Esc | Keep, drop |
| Shift+F, Shift+Y | Step on and follow; keep, step on and follow |
| **Looking** | |
| Space, O | Hide the marks while held; until pressed again |
| M | Magnifier |
| V, H | Compare; unlink or rejoin view |
| C; Ctrl+click | Toggle linked views; center on a voxel |
| G | Ghost traces |
| K | Brush and sizes |
| **Measuring and noting** | |
| R | Ruler |
| L | Keep this place |
| J | Call this view examined, or take that back |
| ? | Help |
| Esc | Drops a suggestion, else closes what is open, else goes back to Paint |
