# Follow and Suggest: carrying a trace to another slice

Two helpers save you painting every slice by hand. Each draws a **suggestion** in green. Neither knows what a wrap is, and both can be wrong.
**A person has to check every suggestion against the scan before keeping it.** Nothing is saved before you keep it.

| | Follow (F) | Suggest (U) |
|---|---|---|
| What it needs | a trace on one other slice, at most 60 slices away | a trace on a slice before and on one after, at most 200 apart |
| Does it look at the scan? | yes | **no**, only at your two traces |
| Largest trace | 1,500 tiles of 64 x 64 voxels, counted as the box around it: about 2,300 x 2,300 voxels | 4,000 tiles: about 3,900 x 3,900 voxels |

If you opened a smaller size of the scan, its slices and voxels count.

## How to use them

1. Paint a wrap on one slice, or pick one that has a trace.
2. Go to another slice and press **F**, or **U** if there is a trace on both sides.
3. Look along the whole green trace. **Space**, held, hides the marks.
4. Shift it with the arrow keys (with Shift by 10), then keep it with **Y** or drop it with **Esc**.
5. **Shift+Y** keeps it, goes a step on and follows again. Every step then starts from what you just kept, so a small slip that you let pass
   is carried on and grows. Mend the trace with brush and eraser as you go.

The marks file notes for every kept suggestion that it was one, the slice it came from and how far you shifted it.

## How Follow works

1. It goes from the slice with the trace to yours in looks of at most five slices.
2. For each look it lays small squares, 41 voxels a side, along the trace, at most 300 of them.
3. It searches the next picture for each square, up to 9 voxels away in each direction, and takes the place that looks most alike.
4. A square that goes another way than its neighbors within 90 voxels goes with them instead.
5. The shifts are smoothed, and the trace is bent by them.

A square on ground that is one even number, such as air masked to 0, has nothing to look for: it gives no shift.

The **likeness** beside the suggestion says how alike the squares were, from 0 to 1: the middle one of the squares, at the worst look on the
way. It says that the pictures resemble each other, **not that the trace is on the right wrap**.

## How Suggest works

For every voxel it takes the distance to the edge of each of your two traces, mixes the two by how near each slice is, and fills what comes
out as inside. If the wrap moves sideways by more than about its own thickness between the two, there is little or nothing in between.

## How far Follow stayed on the right wrap

Measured on the made-up scroll that comes with the app (256 slices, 10 wraps, 20 voxels from one wrap to the next), where the true wrap of
every voxel is known. **It is far easier than a real scroll:** its wraps are smooth and evenly spaced, nothing is torn or crumpled, and it
shifts little from slice to slice. These numbers say nothing about how far Follow gets on a real scan; no real scan with known wraps was tried.

**Left entirely alone.** Each whole wrap was traced perfectly once, on slice 5, and carried on five slices at a time to slice 255. Every
suggestion was kept as it came and nobody corrected anything. A wrap counted as lost once more than 10 in 100 of the trace's voxels lay on
another wrap.

- **No wrap was lost in 250 slices.** At most 1.7 in 100 voxels lay on another wrap at the end. That includes wraps 6 and 7, which touch along a
  stretch of slices 60 to 149.
- **But the trace slid off its papyrus, a little with every step.** The rest of what is missing below lay in the gaps between the wraps:

| Voxels on the right wrap, percent | slice 30 | 55 | 105 | 155 | 205 | 255 |
|---|---|---|---|---|---|---|
| Mean of the 10 wraps | 96.3 | 93.4 | 89.4 | 86.3 | 83.2 | 80.9 |
| Worst wrap | 95.6 | 88.0 | 81.8 | 79.3 | 75.0 | 69.9 |

- **The likeness didn't show it.** It never fell below 0.84, though at the end up to 30 in 100 voxels were wrong.

**One slice at a time is worse.** Three of the wraps (1, 6 and 10) were carried on from slice 5 to 85 in single slices. None was lost, but
only 70 to 75 in 100 voxels were still right after 80 slices, with a likeness of 0.98 or more. The reason is below, at "papyrus that drifts
slowly".

**Starting from a thin line.** The same as the first trial, but the trace on slice 5 was a line of up to 5 voxels along the middle, a quarter of
the wrap. It has room on both sides, so it stays on the papyrus longer: none was lost, on slice 155 97.8 to 100 in 100 voxels were right, on
slice 255 80.4 to 99.2 (mean 94.6). If you mean to carry a wrap far, paint its middle rather than its full width.

**How far to the side it can see.** Slice 5 was held against the same slice moved sideways, one look, mean of the 10 wraps:

| Moved by, voxels | 3 | 6 | 9 | 10 | 12 | 15 | 20 |
|---|---|---|---|---|---|---|---|
| On the right wrap, percent | 100 | 100 | 100 | 97.5 | 92.0 | 64.8 | 39.1 |
| On another wrap, percent | 0 | 0 | 0 | 0 | 0.6 | 16.0 | 36.6 |
| Likeness | 1.00 | 1.00 | 1.00 | 0.99 | 0.95 | 0.89 | 0.82 |

**Suggest,** in the middle between two perfect traces, mean of the 10 wraps:

| Slices between the two traces | 10 | 20 | 40 | 60 | 100 | 200 |
|---|---|---|---|---|---|---|
| On the right wrap, percent | 100.0 | 100.0 | 99.3 | 98.1 | 93.2 | 73.6 |
| On another wrap, percent | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 2.1 |
| Of the true wrap covered, percent | 96.5 | 96.9 | 96.9 | 95.9 | 88.3 | 64.9 |

On this scroll, then, tracing every 20 to 60 slices and filling in between did better than following a long way alone.

## When it loses the wrap

- **Papyrus that moves more than 9 voxels sideways between two looks.** The right place is then outside of what is searched, and the next
  wrap, which looks much the same, can take its place. The likeness can stay high all the same: see the table above.
- **Papyrus that drifts slowly.** Shifts are found in whole voxels. What moves less than about half a voxel in one look counts as standing
  still, and the trace stays behind while the papyrus slides away under it. Over 20 single slices the trace of wrap 1 didn't change by one
  voxel. Steps of five slices or more help; mending the trace helps more.
- **Wraps that touch, or lie very close.** A square sees 41 voxels, often several wraps at once, and shifts them all alike.
- **Parts of the trace that move apart:** the smoothing bends neighbors alike, so tears, folds and crumpled places come out wrong.
- **Papyrus that begins or ends.** Follow bends the trace you gave it. It neither adds a new piece nor takes one away.
- **Plies and gaps.** They are thin, and the squares see the whole wrap. The app says so when you follow one.
- **A trace that runs out into blank ground.** There is nothing to look at there, and that part is pulled along by the rest.
- **Near the edge of the scan** part of a square sees black instead of scan, which can pull the trace.

Follow stops, and says so, where part of the scan around the trace couldn't be read.

**So check most closely** where wraps touch, at tears and at the ends of the trace, and compare with the bare scan every few slices.

## Measure it again

    python docs/measure_follower.py fives

The other trials are called `ones`, `line`, `between` and `jump`. Each takes from half a minute to some minutes and needs no network.

One look at a whole wrap took about one second on the computer this was written on, so a trace 60 slices away takes some twelve seconds.
