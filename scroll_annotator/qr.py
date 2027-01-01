"""Pure-Python QR Code (Byte mode, ECC Level L, Versions 1-6) SVG generator.

Zero external dependencies so local phone pairing works completely offline on Windows and Linux.
"""

# GF(256) tables with primitive polynomial 0x11d
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]

# Version (1..6) tables for ECC Level L: (data_codewords, ecc_codewords, alignment_centers)
_VERSIONS = {
    1: (19, 7, ()),
    2: (34, 10, (6, 18)),
    3: (55, 15, (6, 22)),
    4: (80, 20, (6, 26)),
    5: (108, 26, (6, 30)),
    6: (136, 18, (6, 34)),  # 2 blocks of (68, 18)
}

# Format info strings for ECC Level L (01) with mask 0..7 (15-bit BCH with 0x5412 XOR)
_FORMAT_L = (
    0x77C4, 0x72F3, 0x7DAA, 0x789D, 0x662F, 0x6318, 0x6C41, 0x6976
)


def _rs_gen(degree):
    g = [1]
    for i in range(degree):
        ng = [0] * (len(g) + 1)
        f = _EXP[i]
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= _EXP[_LOG[c] + _LOG[f]] if c else 0
        g = ng
    return g


def _rs_encode(data, ecc_len):
    gen = _rs_gen(ecc_len)
    rem = list(data) + [0] * ecc_len
    for i in range(len(data)):
        coef = rem[i]
        if coef:
            lc = _LOG[coef]
            for j in range(1, len(gen)):
                rem[i + j] ^= _EXP[lc + _LOG[gen[j]]]
    return rem[len(data):]


def _pick_version(n_bytes):
    for v in range(1, 7):
        cap = _VERSIONS[v][0] - 2  # 4-bit mode + 8-bit length + 4-bit terminator
        if n_bytes <= cap:
            return v
    raise ValueError(f"QR payload too long ({n_bytes} bytes, max 134)")


def _encode_bytes(payload_bytes):
    v = _pick_version(len(payload_bytes))
    data_cw, ecc_cw, _ = _VERSIONS[v]
    bits = []

    def push(val, width):
        for k in range(width - 1, -1, -1):
            bits.append((val >> k) & 1)

    push(0b0100, 4)  # Byte mode
    push(len(payload_bytes), 8)
    for b in payload_bytes:
        push(b, 8)
    push(0, min(4, data_cw * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    cw = [sum(bits[i + k] << (7 - k) for k in range(8)) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    idx = 0
    while len(cw) < data_cw:
        cw.append(pad[idx & 1])
        idx += 1

    if v == 6:
        b1, b2 = cw[:68], cw[68:]
        e1, e2 = _rs_encode(b1, ecc_cw), _rs_encode(b2, ecc_cw)
        out = []
        for i in range(68):
            out.extend((b1[i], b2[i]))
        for i in range(ecc_cw):
            out.extend((e1[i], e2[i]))
        return v, out
    return v, cw + _rs_encode(cw, ecc_cw)


def matrix(text):
    """Return 2D list of booleans (True = dark module) for `text`."""
    v, codewords = _encode_bytes(text.encode("utf-8"))
    size = 17 + 4 * v
    grid = [[None] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def put(r, c, val):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = bool(val)
            func[r][c] = True

    def finder(r0, c0):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    dark = (0 <= dr <= 6 and 0 <= dc <= 6) and (
                        dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    put(r, c, dark)

    finder(0, 0)
    finder(0, size - 7)
    finder(size - 7, 0)

    # Alignment patterns
    centers = _VERSIONS[v][2]
    for r0 in centers:
        for c0 in centers:
            if func[r0][c0]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    put(r0 + dr, c0 + dc, max(abs(dr), abs(dc)) != 1)

    # Timing patterns
    for i in range(8, size - 8):
        if not func[6][i]:
            put(6, i, i % 2 == 0)
        if not func[i][6]:
            put(i, 6, i % 2 == 0)

    # Dark module + reserve format info
    put(size - 8, 8, True)
    for i in range(9):
        if not func[8][i]:
            func[8][i] = True
        if not func[i][8]:
            func[i][8] = True
    for i in range(8):
        func[8][size - 1 - i] = True
        func[size - 1 - i][8] = True

    # Place data bits
    bit_iter = ((cw >> k) & 1 for cw in codewords for k in range(7, -1, -1))
    col = size - 1
    up = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if up else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not func[r][c]:
                    grid[r][c] = bool(next(bit_iter, 0))
        col -= 2
        up = not up

    # Apply mask 0 ((r + c) % 2 == 0) and write format info for L + mask 0
    fmt = _FORMAT_L[0]
    for r in range(size):
        for c in range(size):
            if not func[r][c] and (r + c) % 2 == 0:
                grid[r][c] = not grid[r][c]

    f_bits = [(fmt >> i) & 1 for i in range(15)]
    coords_a = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords_b = [(size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8), (size - 5, 8), (size - 6, 8), (size - 7, 8), (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5), (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1)]
    for i in range(15):
        val = bool(f_bits[14 - i])
        grid[coords_a[i][0]][coords_a[i][1]] = val
        grid[coords_b[i][0]][coords_b[i][1]] = val

    return grid


def svg(text, border=4, size_px=260):
    """Render `text` as a crisp self-contained SVG QR code string."""
    m = matrix(text)
    n = len(m)
    dim = n + 2 * border
    rects = []
    for r, row in enumerate(m):
        c = 0
        while c < n:
            if not row[c]:
                c += 1
                continue
            c0 = c
            while c < n and row[c]:
                c += 1
            rects.append(f'<rect x="{c0 + border}" y="{r + border}" width="{c - c0}" height="1"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" '
        f'width="{size_px}" height="{size_px}" shape-rendering="crispEdges" '
        f'style="width:{size_px}px;height:{size_px}px;display:block;stroke:none;stroke-width:0">'
        f'<rect width="{dim}" height="{dim}" fill="#ffffff"/>'
        f'<g fill="#0b0c10">{"".join(rects)}</g></svg>'
    )
