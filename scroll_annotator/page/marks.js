// The marks: 64 x 64 tiles, the strokes laid over them, the brush, undo.
'use strict';

// ---- marks: 64 x 64 tiles, one byte a voxel here, one bit in the file; tile numbers are of the whole scan
const pack = a => {
    let o = '';
    for (let i = 0; i < 4096; i += 8) {
      let v = 0;
      for (let j = 0; j < 8; j++) v = (v << 1) | a[i + j];
      o += String.fromCharCode(v);
    }
    return btoa(o);
  },
  unpack = b => {
    const t = atob(b),
      a = new Uint8Array(4096);
    for (let i = 0; i < 512; i++) for (let j = 0, v = t.charCodeAt(i); j < 8; j++) a[i * 8 + j] = (v >> (7 - j)) & 1;
    return a;
  };
const tile = a => ({ a, c: new Map() }),
  EMPTY = pack(new Uint8Array(4096)),
  OVER = Symbol('over');
// a line laid over what stands on the page, as store.py lays it: on, off and over are only the voxels it speaks of
function layLine(by, e) {
  const t = by.get(e.id) || by.set(e.id, new Map()).get(e.id);
  const ks = new Set(['on', 'off', 'over'].flatMap(f => Object.keys(e[f] || {})));
  for (const n of ks) {
    const o = t.get(n),
      a = o ? o.a.slice() : new Uint8Array(4096);
    for (const [f, v] of [
      ['on', 1],
      ['over', 1],
      ['off', 0],
    ])
      if (e[f]?.[n]) {
        const b = unpack(e[f][n]);
        for (let i = 0; i < 4096; i++) if (b[i]) a[i] = v;
      }
    a.includes(1) ? t.set(n, tile(a)) : t.delete(n);
    const [y, x] = n.split(',').map(Number);
    for (const [u, w] of [
      [-1, 0],
      [1, 0],
      [0, -1],
      [0, 1],
    ])
      t.get(y + u + ',' + (x + w))?.c.delete('rim');
  }
}
// what a stroke did to these tiles, against how they were: turned on, turned off, and painted where paint was already
function change(t, was) {
  const d = {};
  for (const n in was) {
    const a = t.get(n)?.a,
      b = unpack(was[n]),
      o = was[OVER]?.[n],
      on = new Uint8Array(4096),
      off = new Uint8Array(4096),
      over = new Uint8Array(4096);
    let u = 0,
      v = 0,
      w = 0;
    for (let i = 0; i < 4096; i++) {
      const c = a ? a[i] : 0;
      if (c !== b[i]) c ? (u = on[i] = 1) : (v = off[i] = 1);
      else if (c && o && o[i]) w = over[i] = 1;
    }
    for (const [f, q, m] of [
      ['on', u, on],
      ['off', v, off],
      ['over', w, over],
    ])
      if (q) (d[f] || (d[f] = {}))[n] = pack(m);
  }
  return d;
}
const back = v => ({ ...(v.off ? { on: v.off } : {}), ...(v.on ? { off: v.on } : {}) });
const others = () => !/ 0$/.test(B.rev || ' 0');
function loadMarks(z) {
  let q = marks.get(z);
  if (!q) {
    q = { ready: null, by: new Map(), ok: false };
    q.ready = readMarks(z, q);
    q.ready.catch(() => marks.delete(z));
    marks.set(z, q);
  }
  return q;
}
// the marks of a slice once more, when another page has changed them. Never under a stroke
async function freshen(z) {
  const q = { ready: null, by: new Map(), ok: false };
  try {
    await (q.ready = readMarks(z, q));
  } catch {
    return false;
  }
  if (act || turn.busy) return false;
  marks.set(z, q);
  draw();
  return true;
}
async function readMarks(z, q) {
  const t0 = performance.now(),
    j = await (await fetch(A('/marks/' + z))).json();
  q.far =
    B.far && Object.values(B.far).some(l => l.includes(z))
      ? (await (await fetch(A('/far/' + z))).json()).map(o => ({
          level: o.level,
          by: new Map(
            Object.entries(o.by).map(([i, t]) => [i, new Map(Object.entries(t).map(([n, b]) => [n, tile(unpack(b))]))]),
          ),
        }))
      : [];
  for (const i in j) {
    const t = new Map();
    for (const n in j[i]) t.set(n, tile(unpack(j[i][n])));
    q.by.set(i, t);
  }
  q.dots = B.points.length ? await (await fetch(A('/dots/' + z))).json() : null;
  for (const e of pending(t0))
    if ((e.event === 'stroke' || e.event === 'undo') && (e.level || 0) === (B.level || 0) && G(e.z) === z) layLine(q.by, e);
  q.ok = true;
  draw();
}
function pic(t, col) {
  let p = t.c.get(col);
  if (!p) {
    p = document.createElement('canvas');
    p.width = p.height = T;
    const x = p.getContext('2d'),
      d = x.createImageData(T, T),
      R = parseInt(col.slice(1, 3), 16),
      G = parseInt(col.slice(3, 5), 16),
      U = parseInt(col.slice(5), 16);
    for (let i = 0; i < 4096; i++)
      if (t.a[i]) {
        d.data[i * 4] = R;
        d.data[i * 4 + 1] = G;
        d.data[i * 4 + 2] = U;
        d.data[i * 4 + 3] = 255;
      }
    x.putImageData(d, 0, 0);
    t.c.set(col, p);
  }
  return p;
}
// the edge of a mark, darker than its color, so that it shows on white papyrus too. It is a line on the very border, a point or so wide however close one looks, so that it never covers the voxels beside it
const deepen = c =>
  '#' +
  [1, 3, 5]
    .map(i =>
      Math.round(parseInt(c.slice(i, i + 2), 16) * 0.42)
        .toString(16)
        .padStart(2, '0'),
    )
    .join('');
function rim(u, n, v) {
  let p = v.c.get('rim');
  if (!p) {
    const [ty, tx] = n.split(',').map(Number),
      at = (y, x) => {
        if (y >= 0 && x >= 0 && y < T && x < T) return v.a[y * T + x];
        const o = u.get(ty + (y >> 6) + ',' + (tx + (x >> 6)));
        return o ? o.a[(y & 63) * T + (x & 63)] : 0;
      };
    p = new Path2D();
    for (const [dy, dx] of [
      [-1, 0],
      [1, 0],
      [0, -1],
      [0, 1],
    ])
      for (let i = 0; i < T; i++)
        for (let j = 0; j < T; j++) {
          const edge = k => k < T && (dy ? at(i, k) && !at(i + dy, k) : at(k, i) && !at(k, i + dx));
          if (!edge(j)) continue;
          const from = j;
          while (edge(j)) j++;
          const e = i + (dy || dx > 0 ? +((dy || dx) > 0) : 0);
          if (dy) {
            p.moveTo(from, e);
            p.lineTo(j, e);
          } else {
            p.moveTo(e, from);
            p.lineTo(e, j);
          }
        }
    v.c.set('rim', p);
  }
  return p;
}
const lay = (z, id, ...a) => {
  const M = marks.get(z);
  layBy(M && M.by.get(id), ...a);
};
function layBy(t, col, al, q, X, Y, box, edge, edgeAl) {
  if (!t) return;
  for (const [n, v] of t) {
    const [ty, tx] = n.split(',').map(Number),
      x0 = Math.round(X + (tx * T - B.x0) * q),
      x1 = Math.round(X + (tx * T + T - B.x0) * q),
      y0 = Math.round(Y + (ty * T - B.y0) * q),
      y1 = Math.round(Y + (ty * T + T - B.y0) * q);
    if (x1 < box[0] || y1 < box[1] || x0 > box[2] || y0 > box[3]) continue;
    const thin = edge && q < 0.75;
    g.globalAlpha = thin ? Math.min(1, al * 1.5 + 0.1) : al;
    g.drawImage(pic(v, col), x0, y0, x1 - x0, y1 - y0);
    if (edge && !thin) {
      g.globalAlpha = edgeAl;
      if (globalThis.Path2D) {
        g.save();
        g.translate(X + (tx * T - B.x0) * q, Y + (ty * T - B.y0) * q);
        g.scale(q, q);
        g.lineWidth = clamp(0.22 * q, r, 1.6 * r) / q;
        g.lineCap = 'square';
        g.strokeStyle = edge;
        g.stroke(rim(t, n, v));
        g.restore();
      }
    }
  }
  g.globalAlpha = 1;
}
const shown = q => q.visible && !q.removed;
function near() {
  const n = clamp(+$('gn').value || 1, 1, 5),
    l = (where[sel] || [])
      .filter(z => z !== Z() && (!small || Math.abs(z - Z()) <= 60) && z >= B.z0 && z < B.z0 + B.d)
      .sort((a, b) => a - b);
  return [
    l
      .filter(z => z < Z())
      .slice(-n)
      .reverse(),
    l.filter(z => z > Z()).slice(0, n),
  ];
}
const fine = q => clamp(Math.floor(Math.log2((small ? Math.max(1, r / 2) : 1) / q) + 1e-6) + (film.run ? film.rough : 0), 0, 5),
  tk = (l, z, y, x) => l + '/' + z + '/' + y + '/' + x;
function setv(id, was, a, b, on, z = Z()) {
  const M = marks.get(z),
    t = M.by.get(id) || M.by.set(id, new Map()).get(id),
    n = (a >> 6) + ',' + (b >> 6);
  let v = t.get(n);
  if (!v) {
    if (!on) return false;
    v = tile(new Uint8Array(4096));
    t.set(n, v);
  }
  if (!(n in was)) was[n] = pack(v.a);
  const p = (a & 63) * T + (b & 63);
  if (v.a[p] === on) {
    if (on) ((was[OVER] || (was[OVER] = {}))[n] || (was[OVER][n] = new Uint8Array(4096)))[p] = 1;
    return false;
  }
  v.a[p] = on;
  if (v.c.size) v.c.clear();
  const y = a & 63,
    x = b & 63;
  if (y === 0 || y === 63 || x === 0 || x === 63)
    for (const [u, w] of [
      [-1, 0],
      [1, 0],
      [0, -1],
      [0, 1],
    ]) {
      const o = t.get((a >> 6) + u + ',' + ((b >> 6) + w));
      if (o && o.c.size) o.c.clear();
    }
  return true;
}

const farAt = (id, a, b) => {
  for (const o of marks.get(Z())?.far || []) {
    const k = 2 ** (B.level - o.level),
      y = Math.floor(a * k),
      x = Math.floor(b * k),
      t = o.by.get(id)?.get((y >> 6) + ',' + (x >> 6));
    if (t && t.a[(y & 63) * T + (x & 63)]) return o.level;
  }
};
const has = (id, a, b) => {
  const M = marks.get(Z()),
    t = M && M.by.get(id),
    v = t && t.get((a >> 6) + ',' + (b >> 6));
  return !!(v && v.a[(a & 63) * T + (b & 63)]);
};
function stamp(y, x, on, d = brush) {
  const e = (d - 1) / 2,
    y0 = Math.round(y - e - 0.01),
    x0 = Math.round(x - e - 0.01);
  for (let i = 0; i < d; i++)
    for (let j = 0; j < d; j++)
      if (
        (i - e) ** 2 + (j - e) ** 2 <= (d * d) / 4 &&
        ground(y0 + i, x0 + j) &&
        setv(act.id, act.was, y0 + i + B.y0, x0 + j + B.x0, on)
      )
        act.did = true;
}
function dab(p) {
  const [y, x] = vox(),
    l = act.at,
    d = thick(p),
    d0 = act.d || d;
  if (l) {
    const n = Math.max(
      d > d0 ? 1 : 0,
      Math.ceil(Math.max(Math.abs(y - l[0]), Math.abs(x - l[1])) / Math.max(1, Math.min(d, d0) >> 2)),
    );
    if (!n) return;
    for (let i = 1; i <= n; i++)
      stamp(l[0] + ((y - l[0]) * i) / n, l[1] + ((x - l[1]) * i) / n, act.on, Math.round(d0 + ((d - d0) * i) / n));
  } else stamp(y, x, act.on, d);
  act.at = [y, x];
  act.d = d;
  act.path.push([y + B.y0, x + B.x0, d]);
}
function commit(id, was, more, z = Z()) {
  const t = marks.get(z).by.get(id),
    d = change(t, was);
  for (const n in was) if (!t.get(n).a.includes(1)) t.delete(n);
  const e = put({ event: 'stroke', by: 'hand', id, z, ...more, ...d });
  mark(id, z);
  return { id, z, op: e.op, ...d };
}
function lift() {
  if (act?.plane) return Views.finish(false);
  if (act && act.was && act.field && act.path.length < 2)
    dropStroke(); // the click only left a field: that was no dot
  else if (act && act.was) {
    if (act.at) lastAt = [Z(), act.id, act.at];
    if (act.did || (act.on && cutOff && act.was[OVER]))
      did({ z: Z(), parts: [commit(act.id, act.was, { how: act.on ? 'paint' : 'erase', path: act.path })] });
    else if (!act.on) {
      const f = live().find(
          f => f.id !== act.id && shown(f) && act.path.some(([y, x]) => has(f.id, Math.floor(y), Math.floor(x))),
        ),
        o = !f && act.path.map(([y, x]) => farAt(act.id, y, x)).find(v => v !== undefined);
      if (o !== undefined && o !== false)
        hear(
          `This was marked at ${SIZES[o]}. It is changed at that size, so that it stays what was marked`,
          B.sizes.includes(o) ? { act: ['Open it so', () => openScan(SCAN + '@' + o)] } : {},
        );
      if (f)
        hear(`That paint belongs to ${full(f)}. The eraser takes only from ${get(act.id).name}`, {
          act: ['Pick ' + f.name, () => pick(f.id)],
        });
    }
  }
  act = null;
  draw();
}
const movePatchFrom = f => movePatch(f);
function movePatch(given) {
  const q = sel && get(sel),
    [y, x] = vox(),
    a = y + B.y0,
    b = x + B.x0;
  if (!q) {
    note = 'First pick the structure that should get the patch';
    return;
  }
  const f =
    given ||
    live()
      .filter(f => f.id !== sel && shown(f) && has(f.id, a, b))
      .pop();
  if (!f) {
    note = `No patch of another structure there. Click one, and it goes over to ${q.name}`;
    return;
  }
  if (f.locked) {
    note = f.name + ' is locked: unlock it first';
    return;
  }
  const seen = new Set([a * 1e5 + b]),
    l = [[a, b]];
  for (let i = 0; i < l.length; i++)
    for (let u = -1; u < 2; u++)
      for (let v = -1; v < 2; v++) {
        const c = l[i][0] + u,
          d = l[i][1] + v,
          n = c * 1e5 + d;
        if (!seen.has(n) && has(f.id, c, d)) {
          seen.add(n);
          l.push([c, d]);
        }
      }
  const o = {},
    w = {};
  for (const [c, d] of l) {
    setv(f.id, o, c, d, 0);
    setv(sel, w, c, d, 1);
  }
  did({ z: Z(), parts: [commit(f.id, o, { how: 'moved out', to: sel }), commit(sel, w, { how: 'moved in', from: f.id })] });
  note = `Moved ${l.length * B.f * B.f} voxels from ${full(f)} to ${full(q)}`;
}
function mark(id, z) {
  const a = new Set(where[id] || []),
    t = marks.get(z).by.get(id);
  t && t.size ? a.add(z) : a.delete(z);
  const was = (where[id] || []).length;
  where[id] = [...a];
  if (!was !== !a.size) queueMicrotask(tree);
} // the word "empty" in the list comes and goes
const did = u => {
  undos.push(u);
  redos = [];
};
async function turn(from, to, undo) {
  if (act || turn.busy || (from.length && !room())) return;
  const u = from.pop();
  if (!u) {
    note = undo ? 'Nothing to undo' : 'Nothing to redo';
    return draw();
  }
  turn.busy = 1;
  try {
    if (u.join) {
      await apart(u);
      return;
    }
    if (u.z !== Z()) await go(u.z);
    await Promise.all(u.parts.map(v => loadMarks(v.z ?? u.z).ready));
    const now = [];
    for (const v of u.parts) {
      const { id, op, z = u.z, ...d } = v,
        M = marks.get(z),
        w = undo ? back(v) : d;
      layLine(M.by, { id, ...w });
      const e = put(
        undo ? { event: 'undo', id, z, undoes: op, ...w } : { event: 'stroke', by: 'hand', id, z, how: 'redo', ...w },
      );
      now.push({ ...d, id, z, op: e.op });
      mark(id, z);
    }
    to.push({ z: u.z, parts: now });
    note = undo ? (small ? 'Undone' : 'Undone (Ctrl+Shift+Z puts it back)') : 'Put back';
  } catch {
    from.push(u);
    note = 'The marks of that slice did not come: try again';
  } finally {
    turn.busy = 0;
  }
  draw();
}
const undo = () => turn(undos, redos, true),
  redo = () => turn(redos, undos, false);
