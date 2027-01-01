# Files: marks out and in, TIFF scans, surfaces

**Export** on the left toolbar. What is saved goes into `exports/<scan>/` in the data folder. A file that is there already is
written over only after you say so.

Bringing in has two steps. **Look into it** reads the file and says what is in it: names, voxels, slices, and what lies outside of the scan.
Nothing is changed by that. **Bring it in** adds it as new structures and points beside yours. Nothing that stands is changed; a name that is
taken gets a number behind it, such as "Wrap 004 (2)". What came from a file can be taken out again in one step.

## What was held against what

On 27 December 2026. "VC3D" is the Vesuvius Challenge's own program, Windows build `9adb258` of that day, run as a separate program; none of its code
is in this app.

| Format | Out: read back by | In: a real public file | Supported |
|---|---|---|---|
| Labels, OME-Zarr, as large as the scan | tensorstore 0.1.87, zarr 3.5.0, ome-zarr 0.21.0: every voxel, number and name. VC3D: over the scan in the right place | The surface labels of PHerc. 814 (`20250804134230-surface-20260413222639-surface-m7-L0-th0.2.zarr`, 19,390 x 5,784 x 5,784, blosc), the 128 x 512 x 512 voxels that lie on the public piece: the same as tensorstore reads | yes |
| ... only the part with marks | The same three, and VC3D, also when marked on a piece cut out of the scan | the same | yes |
| ... one surface, 0 and 255 | The same, and `vc_gen_normalgrids` of the VC3D build took it in and made its grids | the same, in and out again | yes |
| Labels, NRRD | pynrrd 1.1.4, SimpleITK 2.6.0 (its x is our z): every voxel, place and name | A cube of the instance labels of PHerc. Paris 4 (`instance-labels-harmonized.zip`, 256 x 256 x 256, 15 labels): the same as pynrrd reads, in and out again | yes |
| Labels, TIFF, both forms | tifffile 2026.12.12, SimpleITK 2.6.0, Pillow 13.0.0 (one file): every voxel | **None.** No public label volume in TIFF was found that names its scroll. Files written by tifffile (LZW) and SimpleITK came in the same, and a public flat picture in TIFF is unpacked as tifffile does | out yes; in, only tried so |
| Points with wrap numbers | VC3D: every point, number, name, and what is absolute, in its list and its store | A part of the three files of the spiral dataset of PHerc. Paris 4 (`20260411134726-spiral-dataset-20261019084150`), 357 collections with 6,225 points: in and out again with the same places, order, wrap numbers, names and colors | yes |
| Line annotations | VC3D, in and out again: every point and control point | `anon_20260815T022931352_000026.json` of the same scroll, version 3, 960 points: in and out again the same | yes |
| A scan as a folder of TIFFs | not written | 48 slices of the challenge's campfire scroll, a carbonized roll made for trials (`campfire/rec/1000.tif` to `1188.tif` of https://dl.ash2txt.org/other/campfire.zip, 560 x 560, 8 bit with a table of grays): every voxel the same as tifffile reads. **16 bit only with files made here,** by Pillow | yes |
| Surfaces, tifxyz | not written | Two of PHerc. 814 (`20250928235954` and `20250925161630`, each `-on-20250804134230-9.362um.tifxyz`): the points the same as tifffile reads. On five slices of each, the line lies within 3 voxels of the sheet between its points, mostly within one | to look at |

These trials were made on Windows. 3D Slicer itself and a training run on these labels were not tried. What was saved and read back on Linux stands in
[tried.md](tried.md).

## Labels

**Which number a wrap gets.** The one in its name: "Wrap 012" is 12. A wrap without a number, or with one that is taken, gets a free number
above all others, and the app says which. Plies, gaps and the rest get free numbers too. The numbers and names stand in each file (except in
the surface, which is one structure).

**A voxel holds one number.** Where marks overlap, as a ply does with its wrap, they go into several volumes in one folder: wraps first, then
the others. Bring in the folder, and all come together, each ply with its wrap.

**Unmarked isn't empty.** 0 says that nobody marked a voxel, not that there is no papyrus. Which slices were gone over stands only in the
JSON record.

**Marks made at a smaller size** go out as all the full-size voxels they stand for, and come back as full-size marks. The JSON record
keeps the size they were made at.

| | |
|---|---|
| OME-Zarr | zarr 2, NGFF 0.4, axes z, y, x, chunks of 128, zlib, 16 bit. Scale, units and shift are the scan's own, word for word: programs that lay one over the other go by them. The voxel size stands in `meta.json` too, if it is the same on all axes. Smaller sizes hold the commonest label that isn't 0. Names and colors are in `image-label` |
| ... as large as the scan | Only the pieces with marks are on the disk. The safe choice: every program finds the right place |
| ... only the part with marks | The place is in `translation`. A program that reads only the array doesn't see it |
| ... one surface, 0 and 255 | 8 bit, as large as the scan. Tracing tools of the community take 8 bits only |
| NRRD | 16 bit, gzip. Axes z, y, x with z the fastest, `space origin` the first voxel, in voxels: as in the community's cubes of labels. **A program that expects x first shows z and x changed round.** Names and colors under 3D Slicer's keys |
| TIFF, one file | A page is a slice, 16 bit, deflate. TIFF has no word for a place: it stands in the description as `origin_zyx`, which is our own habit |
| TIFF, a file for each slice | Whole slices, as wide and high as the scan, named by their number. So the place is right beside a scan in the same form |

**A scan that was cut out of a larger one,** and says where, like the public piece on the shelf: NRRD, single TIFF, points and lines count the
voxels of the larger one, and OME-Zarr says the same by its shift. The TIFFs by slice count the slices of the piece.

### Bringing in labels of others

- OME-Zarr from a folder or an `http(s)` address; zarr 2 and 3, with shards or without. Its voxels have to be as large as the scan's, or 2, 4,
  8 ... times. Of a large file at an address take a part: some slices, or what is in view.
- NRRD, raw or gzip, whole numbers, everything in one file. If another program wrote it, say which axis comes first.
- TIFF of whole numbers: one file, or a folder with a file for each slice.
- If a file doesn't say where it lies and isn't as large as the scan, the app asks for the place of its first voxel.
- Labels without a name are called by their number: "Wrap 012". A lone 1 or 255 is a mask, and becomes "unidentified".

## Points with wrap numbers

A folder with up to three files, by the names the community's spiral fit looks for. They are made from the middle lines of your traces, on
every tenth marked slice unless you change that, and hold what you brought in from such files too.

| | |
|---|---|
| `same_windings.json` | Points along one trace on one slice: all on one wrap, no number |
| `relative_windings.json` | A row outward across the wraps of one slice, one point on each, with the number in the wrap's name. Only the differences count |
| `abs_winding.json` | The same rows, if you say that the numbers in the names count from the core |

- **The numbers are only as good as the names.** A wrap's number has to go up by one from each wrap to the next one outward, also over wraps you
  didn't mark. Wraps without a number in the name are left out of the rows, and the app says which.
- Name wraps so that a number changes at the same side of the roll on every wrap. Near the spot where one turn becomes the next, the row
  can't know which of the two you meant.
- Places are x, y, z in voxels of the full size, and the file names the scan. "Absolute" is written in the two places where it is looked for.
- **Same wrap and relative are the safe kinds.** Absolute is for those who also have surface patches from VC3D: the spiral fit drops absolute
  points that lie on no patch. It also counts a wrap's number up by one on the ray toward +x from the core. A count that steps elsewhere, on
  the other side of the roll for example, is one off in part of every slice, and the fit goes along with it.
- **The spiral fit was run on files saved by this app, on a made-up scroll only,** 256 slices, twice for each kind of file. Share of places on
  its wraps that had the true number:

  | From the app | Before the fit | After it |
  |---|---|---|
  | Same wrap and relative points | 46% | 97% and 95%; the misses were at the outer edge |
  | Labels as one surface, through the fit's own `extract_surface_tracks.py` | 46% | 2.2% and 2.5%: the sheets came out, but 98% of the places were numbered one too low |

  It dropped nothing of either. One surface holds no wrap numbers, so labels alone can leave the count off: give the fit the points. The trial was an easy
  one: faultless marks on every slice, the true middle line of the roll (the umbilicus) and the right distance between wraps to start from. Points
  and labels together weren't tried. **How it does on a real scroll isn't known.**
- **VC3D shows points only if the file names the scan as VC3D does.** That is the `uuid` in the scan's `meta.json`, and the app takes it from
  there. A scan without that file, as the public ones are, gets a name of VC3D's own making: the points go in and aren't shown. "The
  scan's name in the file" can be changed before saving; for such scans even the right name showed them only in one of three tries.
- Files that don't name their scan, as the public ones, need the number of their units in a voxel: 0.25 for those.

## Lines

Each trace as a line annotation (VC3D calls them fibers), version 4, a file for each. Versions 3 and 4 come in. They are kept, shown as white dots
and go out again; they can't be changed in the app.

## A scan as a folder of TIFFs

- **One picture a slice,** all of the same size, gray, whole numbers of 8 or 16 bit, plain or packed as Pillow can unpack it (LZW, deflate and more).
- **The numbers in the names give the order.** They may begin anywhere and go up evenly, by 1 or by 4 for example. A gap is refused, with the names of
  the two files around it. The shelf says which file is slice 0.
- **If they go up by 1 from a number above 1,** the folder counts as a part of a larger scan. NRRD, single TIFFs, points, lines and surfaces then
  count that scan's slices, and TIFFs by slice get the numbers of the scan's own files.
- **If they go up by more,** the app only counts the files. Give the voxel size as z, y, x if the slices lie further apart than the pixels.
- A file that is damaged, or of another size than the first, is marked unavailable as a slice that couldn't be read.
- Packed pictures are slower, above all in the cuts from the side: for each slice the whole picture has to be unpacked.
- Not from an address, and not one TIFF with many pages.

## Surfaces over the scan

**Layers > Surfaces:** give the folder of a tifxyz surface, the form VC3D and the spiral fit keep a sheet in, and press **Open**. On every slice it crosses
it is a thin line in a color of its own, also in the magnifier and beside a held slice. Its switch shows and hides it; the cross takes it off the list. **No mark is changed by it, and
its files aren't either.** O and Space hide it with your marks.

- The folder holds `x.tif`, `y.tif`, `z.tif` and `meta.json`. The form was read in the open code of VC3D and the spiral fit, commit `9adb258` of
  https://github.com/ScrollPrize/villa. A point with a number below 0, or with 0 in `mask.tif`, is none, and no line is drawn across such a hole.
- **It has to be made on this very scan.** The file doesn't name its scan. The app refuses a surface that lies wholly outside and says how many points do;
  it can't tell a surface of another scan of the same roll.
- The list is kept with the scan on the shelf, so the surfaces are there again next time. Taken off the shelf, a scan loses the list.
- Not in the cuts from the side, and not from an address. A sheet that lies flat in a slice has no line there.

## The JSON record

**More > Places > Save marks** gives everything in one JSON file: marks at the size they were made, places with notes, points, and which slices were gone
over. It comes in again too, except for the slices that were gone over: that is for whoever looks at them to say.

## Not supported

- Winding graphs: there is no file to draw one in; the three point files are what it is made from.
- Meshes as OBJ, neither in nor out. Surfaces as tifxyz can be looked at, and not written.
- NRRD with its voxels in a second file, or packed otherwise than raw or gzip.
- Labels in scans packed with vc-delta3d were not tried.
- Labels as fractions or colors.
