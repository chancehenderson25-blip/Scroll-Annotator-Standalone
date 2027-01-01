// Slices, the tree of structures.
'use strict';

// ---- slices
async function go(z) {
  filmStop();
  if (!(z >= Views.minZ() && z <= Views.maxZ())) {
    hear(`There is no slice ${N(z)}: this scan goes from ${N(Views.minZ())} to ${Nend(Views.maxZ())}`, { bad: 1 });
    $('zn').value = N(Z());
    return draw();
  }
  await show(z - B.z0);
}
async function show(i) {
  filmStop();
  if (act) lift();
  i = clamp(Math.round(i), Views.minZ(), Views.maxZ());
  k = i;
  if (film.up) filmWord();
  $('z').value = i;
  $('zn').value = N(Z());
  $('ex').checked = exam.has(Z());
  seenZ.add(Z());
  draw();
  globalThis.Views?.onSliceChange();
  try {
    await loadMarks(Z()).ready;
    await mapOf(Z()).ready;
  } catch {
    note = small ? notCome() : 'The marks of this slice did not come: move away and back';
  }
  draw();
}
const notCome = () =>
  cutOff || !linked || globalThis.navigator?.onLine === false
    ? 'No link to the program: this slice can\u2019t be painted until it is back'
    : 'This slice is still on its way: a moment';
function retone() {
  const b = +$('bri').value,
    q = +$('con').value / 100;
  for (let v = 0; v < 256; v++) lut[v] = clamp((v - 128) * q + 128 + b, 0, 255);
  tone++;
  draw();
}
const fit = () => {
    if (Views.vertical()) return Views.fit();
    const p = pane();
    s = clamp(Math.min(p.w / B.w, p.h / B.h) * 0.97, 0.02, 40);
    ox = Math.round(p.x + (p.w - B.w * s) / 2);
    oy = Math.round(p.y + (p.h - B.h * s) / 2);
    draw();
  },
  zoomMid = q => {
    const [y, x] = mid();
    zoom(q, x, y);
  };
function zoom(q, x, y) {
  const before = s;
  // In a linked workspace, magnifying a detail must not change the shared voxel.
  const fixed = Views.fixedFocus();
  if (fixed) { x = W / 2; y = H / 2; }
  q = clamp(q, Views.vertical() ? Views.minimum() : 0.015, small ? 28 * r : 40);
  const fx = (x - ox) / s,
    fy = (y - oy) / s;
  s = q;
  ox = x - fx * s;
  oy = y - fy * s;
  Views.zoomPeers(s / before);
  if (!fixed) Views.navigate();
  draw();
}
// ---- structures
// a changed structure says which of its fields changed: what another page changed in it meanwhile stays
const knew = new Map(),
  copy = q => JSON.parse(JSON.stringify(q)),
  keep = q => {
    const w = knew.get(q.id),
      n = copy(q),
      only = w && [...new Set([...Object.keys(w), ...Object.keys(n)])].filter(f => JSON.stringify(w[f]) !== JSON.stringify(n[f]));
    if (only && !only.length) return;
    knew.set(q.id, n);
    put({ event: 'structure', s: { ...q }, ...(only ? { only } : {}) });
  },
  num = l => String(l.length + 1).padStart(3, '0');
const TINT = {
  ply: ['#ffb300', '#7ee081'],
  'ply fragment': ['#ffd98a', '#b9f2ba', '#ffc46b'],
  'intra-wrap gap': ['#ff6f91'],
  delamination: ['#ff6f91'],
  'inter-wrap gap': ['#5a8dff'],
  'inter-wrap contact': ['#ff5252'],
  fracture: ['#ff8a50'],
  fold: ['#e57eff'],
  compression: ['#c0e35c'],
  boundary: ['#ffffff'],
  surface: ['#4dd0c1'],
  'fiber direction': ['#ffe14d'],
  unknown: ['#aaaaaa'],
};
function nextPly() {
  const q = sel && get(sel),
    w = q && (q.type === 'wrap' ? q.id : q.parents[0]),
    l = live().filter(f => f.type === 'ply' && f.parents[0] === w);
  if (!l.length) {
    note = 'This wrap has no plies yet: add one under Other';
    return draw();
  }
  pick(l[(l.findIndex(f => f.id === sel) + 1) % l.length].id);
}
// a color nobody has yet, the usual ones of its kind first; when all are taken, the one farthest from what lies in sight on this slice. What exists keeps its color
const MORE = [
    '#00e5a0',
    '#ff9ecb',
    '#6ec1ff',
    '#d4a24c',
    '#00a3a3',
    '#c77dff',
    '#8bc34a',
    '#ff7043',
    '#3f7bff',
    '#f06292',
    '#b0bec5',
    '#a1887f',
    '#d81b60',
    '#00c853',
    '#ffd54f',
    '#7e57c2',
    '#80deea',
    '#e0407b',
    '#9e9d24',
    '#5c9ead',
  ],
  lab = c => {
    const [R, G, U] = [1, 3, 5].map(i => {
        const v = parseInt(c.slice(i, i + 2), 16) / 255;
        return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
      }),
      f = v => (v > 0.008856 ? Math.cbrt(v) : 7.787 * v + 16 / 116),
      x = f((0.4124 * R + 0.3576 * G + 0.1805 * U) / 0.9505),
      y = f(0.2126 * R + 0.7152 * G + 0.0722 * U),
      z = f((0.0193 * R + 0.1192 * G + 0.9505 * U) / 1.089);
    return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
  },
  farOff = (a, l) =>
    Math.min(
      1e3,
      ...l.map(b => {
        const p = lab(a),
          q = lab(b);
        return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
      }),
    );
function inSight() {
  const M = marks.get(Z()),
    p = pane();
  return live().filter(
    q =>
      q.id === sel ||
      (q.visible &&
        [...(M?.by.get(q.id)?.keys() || [])].some(n => {
          const [a, b] = n.split(',').map(Number),
            y = oy + a * T * s,
            x = ox + b * T * s;
          return x + T * s > p.x && x < p.x + p.w && y + T * s > p.y && y < p.y + p.h;
        })),
  );
}
function newColor(first) {
  const l = [...new Set([...first, ...COL, ...MORE])],
    used = live().map(q => q.color),
    free = l.find(c => farOff(c, used) >= 34) || l.find(c => farOff(c, used) >= 22);
  if (free) return free;
  const near = inSight().map(q => q.color),
    by = near.length ? near : used;
  return l.reduce((a, b) => (farOff(b, by) > farOff(a, by) ? b : a));
}
let faded = ''; // a wrap is made fainter when something is marked inside it; that is said, not only done
const plyName = n => ['Inner ply', 'Outer ply'][n] || 'Ply ' + String(n + 1).padStart(3, '0');
function nextWrapNum() {
  const nums = live()
    .filter(q => q.type === 'wrap')
    .map(q => {
      const m = /^Wrap\s+(\d+)$/i.exec(q.name || '');
      return m ? +m[1] : 0;
    });
  return Math.max(0, ...nums) + 1;
}
function syncNextWrap(val) {
  const el = $('nextw');
  if (!el) return;
  const n = val != null ? val : nextWrapNum();
  el.placeholder = String(n);
  if (val != null) el.value = String(n);
}
function renumberWraps() {
  const wraps = live().filter(q => q.type === 'wrap');
  if (!wraps.length) {
    note = 'No wraps to renumber yet';
    return draw();
  }
  const ans = prompt('Start numbering wraps from:', String($('nextw')?.value || 1));
  if (ans == null) return;
  const start = parseInt(ans, 10);
  if (!Number.isFinite(start) || start < 1) {
    note = 'Enter a whole number 1 or higher';
    return draw();
  }
  wraps.forEach((w, idx) => {
    w.name = 'Wrap ' + String(start + idx).padStart(3, '0');
    keep(w);
  });
  syncNextWrap(start + wraps.length);
  tree();
  note = `Renumbered ${wraps.length} wrap${wraps.length === 1 ? '' : 's'} starting at Wrap ${String(start).padStart(3, '0')}`;
  draw();
}
function make(type, again) {
  if (!again) faded = '';
  let parents = [],
    name;
  const p = sel && get(sel),
    w = p && (p.type === 'wrap' ? p : get((p.parents || [])[0]));
  if (type === 'wrap') {
    const inp = $('nextw'),
      typed = inp && inp.value.trim() ? parseInt(inp.value, 10) : NaN,
      n = Number.isFinite(typed) && typed >= 1 ? typed : nextWrapNum();
    name = 'Wrap ' + String(n).padStart(3, '0');
    syncNextWrap(n + 1);
  } else if (type === 'unidentified' || type === 'strip')
    name = (type === 'strip' ? 'Strip ' : 'Unidentified ') + num(S.filter(q => q.type === type || q.was === type));
  else {
    if (!w || w.type !== 'wrap') {
      note = 'Pick a wrap first, then add the feature';
      return draw();
    }
    parents = [w.id];
    const l = S.filter(q => q.type === type && q.parents[0] === w.id);
    name = type === 'ply' ? plyName(l.length) : KIND[type] + ' ' + num(l);
  }
  const q = {
    id: uid(),
    type,
    name,
    parents,
    color: newColor(parents.length ? TINT[type] : COL),
    opacity: type === 'wrap' ? 45 : 60,
    visible: true,
    identity: type === 'wrap' ? 'observed' : 'candidate',
    notes: '',
    made: 'hand',
  };
  if (type === 'ply fragment' && p) {
    const y = p.type === 'ply' ? p.id : p.of;
    if (y) q.of = y;
  }
  if (type === 'strip' || type === 'unidentified') q.identity = 'unresolved';
  S.push(q);
  keep(q);
  if (w && parents.length && w.opacity > 20) {
    faded = `. ${w.name} went from ${w.opacity}% strength to 20%, so that what lies in it can be seen`;
    w.opacity = 20;
    keep(w);
  }
  if (type === 'ply' && !again && name === plyName(0)) {
    make('ply', 1);
    pick(q.id);
    note = 'Inner ply and Outer ply are ready: P goes from one to the other' + faded;
    setMode('paint');
    return;
  }
  pick(q.id);
  setMode('paint');
  if (small || faded) note = name + ' is ready: paint with the left button' + faded;
}
function pick(i) {
  sel = i;
  if (small && mode !== 'erase') setMode('paint');
  tree();
  draw();
}
// N again while the new wrap is still empty makes no second one
const newWrap = () => {
  const q = sel && get(sel);
  if (
    q &&
    q.type === 'wrap' &&
    !q.removed &&
    !q.notes &&
    !(where[q.id] || []).length &&
    !S.some(x => x.parents[0] === q.id && !x.removed)
  ) {
    setMode('paint');
    note = q.name + ' is still empty: paint it first';
    return;
  }
  make('wrap');
};
function tree() {
  const t = $('tree');
  t.textContent = '';
  let cur = null;
  const add = (q, d) => {
    const e = document.createElement('div'),
      b = document.createElement('b'),
      n = document.createElement('span'),
      v = document.createElement('button');
    e.className = 's' + (d ? ' kid' : '') + (q.id === sel ? ' sel' : '') + (q.visible ? '' : ' off');
    e.style.paddingLeft = 8 + d * 12 + 'px';
    me(e, q.color);
    const o = q.parents[1] && get(q.parents[1]);
    {
      const [, w, k] = /^(.*?)(\s\S*\d\S*|\s[A-Z])?$/s.exec(q.name),
        i = document.createElement('i'),
        u = document.createElement('u');
      i.textContent = w;
      u.textContent = (k || '').trim();
      n.append(i, u);
      if (o) {
        const t = document.createElement('i');
        t.textContent = ' / ' + o.name;
        n.append(t);
      }
      n.title = full(q) + (o ? ' / ' + o.name : '');
    }
    v.className = 'q ic';
    v.innerHTML = ic(q.visible ? 'eye' : 'shut');
    v.title = q.visible ? 'Hide' : 'Show';
    v.onclick = x => {
      x.stopPropagation();
      q.visible = !q.visible;
      keep(q);
      tree();
      draw();
    };
    e.append(b, n);
    const tip = (c, s, h) => {
      const i = document.createElement('em');
      i.className = c;
      i.innerHTML = s;
      i.title = h;
      e.append(i);
    };
    if (!(where[q.id] || []).length && !B.far?.[q.id] && !live().some(x => x.parents[0] === q.id))
      tip('xl', 'empty', 'Nothing painted yet');
    if (q.identity === 'candidate' || q.identity === 'unresolved') {
      b.className = 'un';
      b.textContent = '?';
      b.title =
        (q.identity === 'candidate' ? 'Candidate: probably, not certain' : 'Unresolved: can\u2019t tell yet') +
        '. Change it under More';
    }
    if (q.locked) tip('lk', ic('lock'), 'Locked');
    e.append(v);
    e.onclick = () => {
      const new1 = q.id !== sel;
      pick(q.id);
      if (small && new1) sheet('');
    };
    if (q.id === sel) cur = e;
    t.append(e);
  };
  for (const w of live().filter(q => !q.parents.length)) {
    add(w, 0);
    const l = live().filter(q => q.parents[0] === w.id),
      up = f => f.of && l.some(q => q.id === f.of);
    for (const f of l)
      if (!up(f)) {
        add(f, 1);
        for (const u of l) if (u.of === f.id) add(u, 2);
      }
  }
  const q = sel && get(sel);
  $('card').classList.toggle('no', !q);
  disarm();
  $('chipn').textContent = q ? q.name : 'Pick a structure';
  me($('chip'), q ? q.color : 'transparent');
  $('chip').classList.toggle('has', !!q);
  for (const i of ['card', 'sw']) me($(i), q ? q.color : 'transparent');
  if (!q) return;
  cur.scrollIntoView?.({ block: 'nearest' });
  $('name').value = q.name;
  $('op').value = q.opacity;
  $('opn').textContent = q.opacity + '%';
  $('ident').value = q.identity;
  $('notes').value = q.notes;
  $('lock').innerHTML = ic(q.locked ? 'lock' : 'open');
  $('lock').classList.toggle('on', !!q.locked);
  {
    const f = kin(),
      l = $('into');
    $('solo').classList.toggle(
      'on',
      live().length > 1 && live().some(x => !x.visible) && live().every(x => x.visible === f.has(x.id)),
    );
    l.textContent = '';
    l.add(new Option('Pick one', ''));
    for (const w of live()) if (w.id !== q.id && w.type === q.type) l.add(new Option(w.parents.length ? full(w) : w.name, w.id));
    l.value = '';
  }
  $('also').style.display = TWO.has(q.type) ? '' : 'none';
  const loose = q.type === 'strip' || q.type === 'unidentified';
  $('become').style.display = q.type === 'wrap' ? 'none' : '';
  $('becomel').textContent = loose ? 'Is a ply of' : 'Belongs to';
  if (q.type !== 'wrap') {
    const l = $('owner');
    l.textContent = '';
    if (loose) l.add(new Option('Not known yet', ''));
    for (const w of live()) if (w.type === 'wrap') l.add(new Option(w.name, w.id));
    l.value = q.parents[0] || '';
  }
  if (TWO.has(q.type)) {
    const l = $('second');
    l.textContent = '';
    l.add(new Option('Pick the other wrap', ''));
    for (const w of live()) if (w.type === 'wrap' && w.id !== q.parents[0]) l.add(new Option(w.name, w.id));
    l.value = q.parents[1] || '';
  }
}
const kin = () => new Set([sel, ...get(sel).parents, ...S.filter(x => x.parents[0] === sel).map(x => x.id)]);
const edit = f => {
  const q = get(sel);
  if (!q) return;
  f(q);
  keep(q);
  tree();
  draw();
};
$('nw').onclick = () => {
  newWrap();
  sheet('');
};
$('name').onfocus = () => {
  if (small) $('name').select();
};
$('name').onchange = e => edit(q => (q.name = e.target.value.trim() || q.name));
$('ident').onchange = e => edit(q => (q.identity = e.target.value));
$('notes').onchange = e => edit(q => (q.notes = e.target.value));
$('second').onchange = e => edit(q => (q.parents = e.target.value ? [q.parents[0], e.target.value] : [q.parents[0]]));
$('owner').onchange = e => {
  const w = e.target.value;
  if (w && get(sel).parents.length)
    edit(q => {
      const o = get(q.parents[0]);
      q.notes = (q.notes + ` Was under ${o ? o.name : '?'}.`).trim();
      q.parents = [w, ...q.parents.slice(1).filter(i => i !== w)];
      if (q.of && get(q.of)?.parents[0] !== w) delete q.of;
    });
  else if (w)
    edit(q => {
      const n = S.filter(x => x.type === 'ply' && x.parents[0] === w).length;
      q.was = q.type;
      q.notes = (q.notes + ' Was ' + q.name + '.').trim();
      q.type = 'ply';
      q.parents = [w];
      q.identity = 'candidate';
      q.name = plyName(n);
    });
};
$('op').oninput = e => {
  const q = get(sel);
  q.opacity = +e.target.value;
  $('opn').textContent = q.opacity + '%';
  draw();
};
$('op').onchange = () => edit(() => {});
$('solo').onclick = () => {
  const q = get(sel),
    f = new Set([sel, ...q.parents, ...S.filter(x => x.parents[0] === sel).map(x => x.id)]),
    only = live().every(x => x.visible === f.has(x.id));
  for (const x of live()) {
    const v = only || f.has(x.id);
    if (x.visible !== v) {
      x.visible = v;
      keep(x);
    }
  }
  tree();
  draw();
};
$('rm').onclick = () => {
  const q = get(sel);
  if (!q || !arm('rm', 'Remove', 'Again: remove ' + q.name)) return;
  const l = S.filter(x => x.id === sel || ((x.parents[0] === sel || x.of === sel) && !x.removed));
  for (const x of l) {
    x.removed = true;
    put({ event: 'remove', id: x.id });
  }
  sel = null;
  tree();
  draw();
  hear(q.name + ' is removed' + (l.length > 1 ? `, with ${l.length - 1} inside it` : ''), {
    act: [
      'Put it back',
      () => {
        for (const x of l) {
          x.removed = false;
          put({ event: 'restore', id: x.id });
        }
        sel = q.id;
        tree();
        draw();
      },
    ],
  });
};
$('moreb').onclick = () => {
  const on = $('card').classList.contains('more');
  $('card').classList.toggle('more', !on);
  $('moreb').querySelector('span').textContent = on ? 'More' : 'Less';
  tree();
};
$('sw').onclick = () => {
  if (isOpen('pal')) return win('pal', 0);
  const p = $('pal'),
    d = document.createElement('div'),
    l = document.createElement('label'),
    i = document.createElement('input'),
    t = document.createElement('span');
  p.textContent = '';
  d.style.cssText = 'display:grid;grid-template-columns:repeat(6,22px);gap:6px';
  for (const c of COL) {
    const b = document.createElement('button');
    me(b, c);
    b.className = c === get(sel).color ? 'on' : '';
    b.onclick = () => {
      edit(q => (q.color = c));
      win('pal', 0);
    };
    d.append(b);
  }
  i.type = 'color';
  i.value = get(sel).color;
  i.onchange = () => {
    edit(q => (q.color = i.value));
    win('pal', 0);
  };
  t.textContent = 'Another color';
  l.append(i, t);
  d.append(l);
  p.append(d);
  win('pal', 1, $('sw'));
};
