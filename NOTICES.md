# Parts by others

The [MIT License](LICENSE) covers the original application code. The third-party materials below remain subject to their own terms.

## In this repository

### Inter, the font

`scroll_annotator/page/fonts/inter-latin.woff2`: the Latin letters of Inter 4.001, https://github.com/rsms/inter. Copyright (c) 2016 The Inter Project
Authors. SIL Open Font License 1.1; its text stands beside the font, in `Inter-LICENSE.txt`. The font may not be sold by itself.

### Signs

The signs on the buttons were drawn for this app. Some have the same lines as signs of Lucide (https://lucide.dev), which come in part from Feather
(https://feathericons.com): the small arrow down, minus, plus, the cross, and parts of undo, put back, move, compare and pick. To be safe, here are
their notices.

Lucide:

```text
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
```

Feather:

```text
The MIT License (MIT)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Pictures of a real scan

These three show the Vesuvius Challenge's scan of PHerc. 814, volume 20250804134230, cut out and coloured. **They stay under
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/),** independently of the application license: not for commercial purposes, and with credit.

- `docs/comparison/pictures/real-ours-first-slice.png`
- `docs/comparison/pictures/real-ours-20-slices-on.png`
- `docs/comparison/pictures/real-napari-20-slices-on.png`

Credit: Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson,
Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. Vesuvius Challenge - CT Scans of Herculaneum Papyri.
Vesuvius Challenge.

### Pictures of other programs

Some pictures under `docs/` show VC3D (GPL-3.0) and napari (BSD-3-Clause) at work, each named beside the picture. They show a made-up scroll,
except the one of napari named above.

## Installed beside the app, not in this repository

`pip install -r requirements.txt` fetches these from the Python Package Index. No copy lies here. The licenses are those named in the packages, in the
versions of 27 December 2026.

| Package | License |
|---|---|
| Python itself | PSF-2.0 |
| numpy 2.5.5 | BSD-3-Clause; parts 0BSD, MIT, Zlib, CC0-1.0 |
| scipy 1.18.1 | BSD-3-Clause |
| zarr 3.5.0 | MIT |
| fsspec 2026.9.0 | BSD-3-Clause |
| aiohttp 3.14.5 | Apache-2.0 and MIT |
| pillow 13.0.0 | MIT-CMU |
| numcodecs 0.18.0, donfig 0.8.1, PyYAML 6.0.5, attrs 26.1.0 | MIT |
| msgspec 0.23.0, idna 3.22 | BSD-3-Clause |
| google-crc32c 1.9.1, aiosignal 1.4.0, frozenlist 1.8.0, multidict 7.3.0, propcache 0.5.4, yarl 1.25.1 | Apache-2.0 |
| packaging 26.4 | Apache-2.0 or BSD-2-Clause |
| typing-extensions 4.16.0, aiohappyeyeballs 2.7.1 | PSF-2.0 |

Only if you install them yourself: vc-delta3d (MIT), for scans packed with it; Playwright (Apache-2.0), for the tests of the page.

## Fetched only when you ask for it

The piece of PHerc. 814 that the shelf offers is scan data of the Vesuvius Challenge under
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): not for commercial purposes, and with credit, for pictures of it too. The credit stands on the shelf and in
`CREDIT.txt` beside the piece. No scan data lies in this repository, only the three pictures named above.

## Only spoken to, not contained

The layouts of the file formats were read in the open source code of the Vesuvius Challenge's repository villa, that of VC3D (GPL-3.0) included, and tried on public
files. No code was copied or translated from there. VC3D was also run as a program of its own to read the app's files back; none of its code is in here.
