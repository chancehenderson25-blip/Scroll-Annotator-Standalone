// Tools that work on whole traces: carrying one on, copying, joining, splitting, filling.
'use strict';

// a trace between two that were painted: the program's, until somebody takes it
async function suggest() {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  if (!B.helpers.includes('suggest')) return;
  const i = sel,
    z = Z();
  if (!i || !get(i)) {
    note = 'Pick a structure first, or press N for a new wrap';
    return draw();
  }
  try {
    const j = await (await fetch(A(`/suggest/${i}/${z}`))).json();
    if (j.why) {
      note = j.why;
      guess = null;
    } else {
      const u = new Map();
      for (const n in j.tiles) u.set(n, tile(unpack(j.tiles[n])));
      guess = {
        id: i,
        z,
        by: u,
        from: [j.a, j.b],
        how: 'suggestion accepted',
        who: 'hand, from a suggestion',
        says: `Suggested from slices ${N(j.a)} and ${N(j.b)}`,
      };
      note = 'The green trace is only a suggestion: check it against the scan';
    }
  } catch {
    note = 'No suggestion came';
  }
  draw();
}
async function follow() {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  if (!B.helpers.includes('follow')) return;
  const i = sel,
    z = Z();
  if (!i || !get(i)) {
    note = 'Pick a structure first, or press N for a new wrap';
    return draw();
  }
  hear('Following the trace through the scan', { keep: true });
  draw();
  try {
    const j = await (await fetch(A(`/follow/${i}/${z}`))).json();
    if (j.why) {
      note = j.why;
      guess = null;
    } else {
      const u = new Map();
      for (const n in j.tiles) u.set(n, tile(unpack(j.tiles[n])));
      const driftMsg = j.drift_warn ? `\u26a0 Drift risk: ${j.drift_why} — check closely before pressing Y` : '';
      guess = {
        id: i,
        z,
        by: u,
        from: [j.a],
        how: 'followed trace accepted',
        who: 'hand, from a followed trace',
        says: `Followed from slice ${N(j.a)} (match ${j.sure}${j.shift_max != null ? `, max shift ${j.shift_max} px` : ''})`,
        warn:
          driftMsg ||
          (small
            ? 'Check against the scan before keeping'
            : 'Check against the scan every few slices before keeping'),
      };
      note = driftMsg
        ? driftMsg
        : !['wrap', 'strip', 'unidentified'].includes(get(i).type)
          ? 'Following is weak on plies and gaps: check every part of it'
          : j.sure < 0.6
            ? 'The scan changed a lot on the way: check this one closely'
            : small
              ? ''
              : 'Check it against the scan: press Y to keep or Esc to drop';
    }
  } catch {
    note = 'No trace came';
  }
  draw();
}
async function onward(take) {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  if (onward.busy || (!take && !B.helpers.includes('follow'))) return;
  if (take) {
    if (!guess || guess.z !== Z()) {
      note = 'No suggestion on this slice to keep';
      return draw();
    }
    accept();
    if (guess) return;
  }
  const z = Z() + (small ? onward.way || 1 : 1) * ST();
  if (z >= B.z0 + B.d || z < B.z0) {
    note = 'That was the last slice of this scan';
    return draw();
  }
  onward.busy = 1;
  try {
    while ((sending || queue.length) && !cutOff) await new Promise(q => setTimeout(q, 30));
    await go(z);
    await follow();
  } finally {
    onward.busy = 0;
  }
}
async function copyHere() {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  const i = sel,
    z = Z(),
    l = (where[i] || []).filter(v => v !== z).sort((a, b) => Math.abs(a - z) - Math.abs(b - z));
  if (!i || !l.length) {
    note = 'Pick a structure that has a trace on another slice';
    return draw();
  }
  const M = loadMarks(l[0]);
  await M.ready;
  const u = new Map();
  for (const [n, t] of M.by.get(i) || []) u.set(n, tile(t.a.slice()));
  if (Z() !== z) return;
  guess = {
    id: i,
    z,
    by: u,
    from: [l[0]],
    how: 'copied trace accepted',
    who: 'hand, from a copy',
    says: `Copy of slice ${N(l[0])}`,
  };
  note = 'Shift it with the arrow keys, then Y';
  draw();
}
function nudge(dy, dx) {
  const u = new Map();
  for (const [n, t] of guess.by) {
    const [ty, tx] = n.split(',').map(Number);
    for (let i = 0; i < 4096; i++)
      if (t.a[i]) {
        const y = ty * T + (i >> 6) + dy,
          x = tx * T + (i & 63) + dx;
        if (y < 0 || x < 0 || y >= B.h || x >= B.w) continue;
        const p = (y >> 6) + ',' + (x >> 6),
          v = u.get(p) || u.set(p, tile(new Uint8Array(4096))).get(p);
        v.a[(y & 63) * T + (x & 63)] = 1;
      }
  }
  guess.by = u;
  const o = guess.off || [0, 0];
  guess.off = [o[0] + dy, o[1] + dx];
  note = `Shifted ${N(guess.off[0])} down, ${N(guess.off[1])} right`;
  draw();
}
// two structures become one, on every slice, and undo takes it apart again
async function join() {
  const a = get(sel),
    b = get($('into').value);
  if (!a || !b) {
    note = 'Pick the structure it should join';
    return draw();
  }
  if (a.locked || b.locked) {
    note = 'One of the two is locked: unlock it first';
    return draw();
  }
  if (!arm('join', 'Join', 'Again: join')) return;
  if (turn.busy || act) return;
  turn.busy = 1;
  try {
    const zs = [...(where[a.id] || [])],
      Ms = [];
    for (const z of zs) {
      const M = loadMarks(z);
      await M.ready;
      Ms.push(M);
    }
    if (!room()) return;
    const parts = [];
    zs.forEach((z, i) => {
      const M = Ms[i],
        f = M.by.get(a.id),
        t = M.by.get(b.id) || M.by.set(b.id, new Map()).get(b.id),
        was = { [OVER]: {} };
      if (!f) return;
      for (const [n, v] of f) {
        const o = t.get(n);
        was[n] = o ? pack(o.a) : EMPTY;
        was[OVER][n] = v.a;
        const c5 = new Uint8Array(4096);
        for (let j = 0; j < 4096; j++) c5[j] = v.a[j] | (o ? o.a[j] : 0);
        t.set(n, tile(c5));
      }
      const d = change(t, was),
        e = put({ event: 'stroke', by: 'hand', id: b.id, z, how: 'joined in', from: a.id, ...d });
      mark(b.id, z);
      parts.push({ id: b.id, z, op: e.op, ...d });
    });
    const kids = S.filter(q => q.parents[0] === a.id && !q.removed).map(q => [q.id, [...q.parents]]);
    if (b.type === 'wrap')
      for (const [i] of kids) {
        const q = get(i);
        q.parents = [b.id, ...q.parents.slice(1).filter(v => v !== b.id)];
        keep(q);
      }
    a.removed = true;
    put({ event: 'remove', id: a.id });
    undos.push({ join: { a: a.id, parts, kids } });
    redos = [];
    sel = b.id;
    note = `${a.name} is now part of ${b.name}. Ctrl+Z takes it apart`;
  } catch {
    note = 'Some marks did not come, so nothing was joined';
  } finally {
    turn.busy = 0;
  }
  tree();
  draw();
}
async function apart(u) {
  const { a, parts, kids } = u.join;
  for (const v of parts) {
    const M = loadMarks(v.z);
    await M.ready;
    layLine(M.by, { id: v.id, ...back(v) });
    put({ event: 'undo', id: v.id, z: v.z, undoes: v.op, ...back(v) });
    mark(v.id, v.z);
  }
  const q = get(a);
  q.removed = false;
  put({ event: 'restore', id: a });
  for (const [i, p] of kids) {
    const c6 = get(i);
    c6.parents = p;
    keep(c6);
  }
  sel = a;
  tree();
  note = 'Taken apart again';
}
async function widthsOf() {
  const q = sel && get(sel);
  if (!q) return;
  const l = await (await fetch(A('/widths/' + q.id))).json(),
    t = $('widl');
  t.textContent = '';
  $('widt').textContent = 'Width of ' + q.name;
  $('wids').textContent = 'The width of the paint along its middle, not of the papyrus.';
  win('wid', 1);
  for (const row of [
    ['Slice', 'Thin parts', 'Middle', 'Thick parts'],
    ...l.map(v => [
      N(v[0]),
      ...v
        .slice(1)
        .map((w, i) => (i !== 1 && w === v[2] ? 'the same' : `${+N(w).toFixed(1)} voxels, ${Math.round(w * pitch())} \u00b5m`)),
    ]),
  ]) {
    const e = document.createElement('tr');
    if (row[0] === 'Slice') e.className = 'h';
    for (const w of row) {
      const d = document.createElement('td');
      d.textContent = w;
      e.append(d);
    }
    t.append(e);
  }
  win('wid', 1);
}
function accept() {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  if (!room()) return;
  const u = guess;
  if (!u || u.z !== Z() || !marks.get(u.z)?.ok) {
    note = 'No suggestion on this slice';
    return draw();
  }
  if (get(u.id).locked) {
    note = get(u.id).name + ' is locked: unlock it first';
    return draw();
  }
  for (const [n, t] of u.by) {
    const [ty, tx] = n.split(',').map(Number),
      i = t.a.findIndex((v, i) => v && !ground(ty * T + (i >> 6), tx * T + (i & 63)));
    if (i >= 0) {
      note = (gone(ty * T + (i >> 6), tx * T + (i & 63)) || 'It reaches past the scan') + '. Shift it, or paint by hand';
      return draw();
    }
  }
  const was = {};
  for (const [n, t] of u.by) {
    const [ty, tx] = n.split(',').map(Number);
    for (let i = 0; i < 4096; i++) if (t.a[i]) setv(u.id, was, ty * T + (i >> 6), tx * T + (i & 63), 1);
  }
  did({ z: u.z, parts: [commit(u.id, was, { by: u.who, how: u.how, from: u.from, shifted: u.off || [0, 0] })] });
  guess = null;
  note = 'Kept, and noted as a suggestion you accepted';
  draw();
}
function fill() {
  const q = sel && get(sel);
  if (!q || q.locked || !q.visible) {
    note = q ? q.name + ' is locked or hidden' : 'Pick a structure first';
    return draw();
  }
  const [y, x] = vox();
  if (gone(y, x)) {
    note = gone(y, x);
    return draw();
  }
  if (!ground(y, x) || has(sel, y, x)) {
    note = 'Click inside the outline, not on it';
    return draw();
  }
  const seen = new Set([y * B.w + x]),
    l = [y * B.w + x],
    top = 60000;
  for (let i = 0; i < l.length; i++) {
    const a = Math.floor(l[i] / B.w),
      b = l[i] % B.w;
    for (const [u, v] of [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
    ]) {
      const c = a + u,
        d = b + v,
        n = c * B.w + d;
      if (seen.has(n) || has(sel, c, d)) continue;
      if (!ground(c, d) || l.length >= top) {
        note = gone(c, d)
          ? 'It would run into ground that couldn\u2019t be read: nothing filled'
          : 'The outline is open somewhere, or too large: nothing filled';
        return draw();
      }
      seen.add(n);
      l.push(n);
    }
  }
  const was = {};
  for (const n of l) setv(sel, was, Math.floor(n / B.w), n % B.w, 1);
  did({ z: Z(), parts: [commit(sel, was, { how: 'fill', at: [y, x] })] });
  note = `Filled ${l.length * B.f * B.f} voxels`;
  draw();
}
async function clashes() {
  hear('Looking for overlaps', { keep: true });
  let l;
  try {
    l = (await (await fetch(A('/overlaps'))).json()).filter(q => get(q.a) && get(q.b));
  } catch {
    note = 'The list did not come';
    return draw();
  }
  hear('');
  const t = $('widl');
  t.textContent = '';
  $('widt').textContent = l.length ? 'Two wraps on the same voxels' : 'No two wraps overlap';
  $('wids').textContent = l.length ? 'Click a row to go there. It may be right, where wraps press together, or a slip.' : '';
  win('wid', 1);
  for (const q of l) {
    const e = document.createElement('tr');
    e.className = 'a';
    for (const w of [N(q.z), get(q.a).name + ' and ' + get(q.b).name, q.n * B.f * B.f + ' voxels']) {
      const d = document.createElement('td');
      d.textContent = w;
      e.append(d);
    }
    e.onclick = () => goTo(q.z, q.y, q.x, 3);
    t.append(e);
  }
  win('wid', 1);
}
function detach() {
  const [y, x] = vox(),
    f = live()
      .filter(f => shown(f) && has(f.id, y, x))
      .pop();
  if (!f) {
    note = 'No mark there to split off';
    return draw();
  }
  if (f.locked) {
    note = f.name + ' is locked: unlock it first';
    return draw();
  }
  sel = f.id;
  faded = '';
  make(f.type, 1);
  const n = get(sel);
  if (f.parents[1]) {
    n.parents = [...f.parents];
  }
  n.notes = `Split off from ${f.name}.`;
  keep(n);
  movePatchFrom(f);
  tree();
  setMode('paint');
  if (faded) note += faded;
}
function region() {
  if (Views.vertical() || Views.bare()) return hear("Select an XY view for this tool.");
  const [y, x] = ctr(),
    P = pane(),
    q = regions.find(q => !q.removed && G(q.z) === Z() && y * B.f >= q.y0 && y * B.f < q.y1 && x * B.f >= q.x0 && x * B.f < q.x1);
  if (q) {
    q.removed = true;
    put({ event: 'region', by: 'hand', r: { ...q } });
    hear('This part is no longer called examined', { once: 1 });
  } else {
    const n = {
      id: uid(),
      z: N(Z()),
      y0: N(Math.round(clamp((P.y - oy) / s, 0, B.h))),
      x0: N(Math.round(clamp((P.x - ox) / s, 0, B.w))),
      y1: N(Math.round(clamp((P.y + P.h - oy) / s, 0, B.h))),
      x1: N(Math.round(clamp((P.x + P.w - ox) / s, 0, B.w))),
      ...(B.level ? { level: B.level } : {}),
    };
    regions.push(n);
    put({ event: 'region', by: 'hand', r: n });
    hear('The part you see is called examined (green line). J again takes it back', { once: 1 });
  }
  draw();
}
// the marks in space
