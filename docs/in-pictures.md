# The app at work, in pictures

From an open scan to labels that another program opens. **A script did all of this,** with pen, mouse and key events of its own in the real app (Chrome 159). No
person's hand is in it, and no real pen was used. The scan is the made-up scroll that comes with the app: `--sample` makes the same one for
you. It is far easier than a real scroll.

## Press the pen harder, and it paints wider

![One pen stroke, thin at the left and wide at the right](pictures/pen-pressure.png)

One stroke with a brush of 20 voxels, from light at the left to hard at the right.

## A wrap and its plies

![A painted wrap in blue, with a stretch of its inner ply in yellow and its outer ply in green](pictures/wrap-and-plies.png)

The wrap was painted once round. Its two plies stand under it in the list and are painted with a finer brush, here along one stretch. The **?** says
that they aren't certain: that is how plies begin, and More changes it.

## Carried on to the next slice

![The next slice with a green suggestion on the wrap](pictures/follow.png)

**F** looks at the scan and lays the wrap on the next slice. Green is a suggestion. Nothing is saved before **Y**.

## Check it, and mend it

![The same spot twice: left, the paint hangs over the inner edge of the sheet; right, it lies on it](pictures/mend.png)

To show what happens, twenty suggestions were kept one after the other without a look. The trace has begun to slide off the sheet (left), **and the app's
"likeness" doesn't show it.** Two strokes mend it: the eraser along one edge, the brush along the other (right). Mended early, a slip isn't
carried on. [follower.md](follower.md) says how far Follow stayed right on this scroll and when it loses a wrap. On a real scan nobody has
measured it.

## Cuts from the side

![Two cuts through the slices, with the marks on them](pictures/cuts.png)

They show whether a trace stays on its own band from slice to slice.

## In another program

![VC3D with the made-up scroll and the saved labels over it](pictures/in-vc3d.png)

The wrap, saved as an OME-Zarr label volume and opened in VC3D, the Vesuvius Challenge's own program (build `9adb258`), over the same scan.
[formats.md](formats.md) says what else was read back, and by which program.
