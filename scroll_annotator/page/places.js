// Places, links, the strip of slices, brush sizes, words at the cursor.
'use strict';

const shut = () => {
  ruler = null;
  win('rul', 0);
  draw();
};
function keepPlace(line) {
  const c0 = line ? [(line[0][0] + line[1][0]) / 2, (line[0][1] + line[1][1]) / 2] : m && !Views.vertical() ? cont() : ctr(),
    p = {
      id: uid(),
      z: N(line ? ruler.z : Z()),
      y: +(c0[0] * B.f - 0.5).toFixed(2),
      x: +(c0[1] * B.f - 0.5).toFixed(2),
      frame: { scan: SCAN, level: 0, order: 'z, y, x', whole: 'voxel middle' },
      zoom: s / B.f,
      ...(B.level ? { level: B.level } : {}),
      note: $('pnote').value.trim() || (line ? `${um(...line).toFixed(1)} \u00b5m, ${N(vx(...line)).toFixed(1)} voxels` : ''),
      unsure: $('punsure').checked,
      on: sel,
    };
  if (line) {
    p.line = line.map(v => [v[0] * B.f - 0.5, v[1] * B.f - 0.5]);
    p.um = +um(...line).toFixed(2);
  }
  places.push(p);
  put({ event: 'place', by: 'hand', p });
  $('pnote').value = '';
  $('punsure').checked = false;
  listPlaces();
  note = 'Place kept. It stands under Places';
  draw();
}
const placeGo = p => {
    const f = p.frame ? 0.5 : 0;
    return goTo(G(p.z), (p.y + f) / B.f, (p.x + f) / B.f, p.zoom * B.f);
  },
  placeDrop = p => {
    p.removed = true;
    put({ event: 'place', by: 'hand', p: { ...p } });
    listPlaces();
    draw();
    hear(`\u201c${p.note || 'Place'}\u201d is forgotten`, {
      act: [
        'Put it back',
        () => {
          p.removed = false;
          put({ event: 'place', by: 'hand', p: { ...p } });
          listPlaces();
          draw();
        },
      ],
    });
  };
function listPlaces() {
  const l = $('places'),
    a = places.filter(p => !p.removed).reverse();
  l.textContent = '';
  if (!a.length) {
    const e = document.createElement('p');
    e.className = 'dim';
    e.textContent = small
      ? 'Nothing kept yet. Keep this place remembers the middle of the picture.'
      : 'Nothing kept yet. Press L at a spot you want to come back to.';
    l.append(e);
  }
  for (const p of a) {
    const e = document.createElement('div'),
      b = document.createElement('b'),
      t = document.createElement('span'),
      z = document.createElement('em'),
      x = document.createElement('button');
    e.className = 'pr' + (p.unsure ? ' un' : '');
    e.at = p.id;
    t.textContent = p.note || 'Place';
    z.textContent = p.z;
    x.className = 'q ic';
    x.innerHTML = ic('x');
    x.title = 'Forget this place';
    x.onclick = v => {
      v.stopPropagation();
      placeDrop(p);
    };
    e.onclick = () => placeGo(p);
    e.append(b, t, z, x);
    l.append(e);
  }
}
async function goTo(z, y, x, q) {
  Views.locate(y, x);
  const there = go(z); // the slice and the spot change together, so that nothing in between is asked for
  if (q) s = clamp(q, 0.05, small ? 28 * r : 40);
  const [a, b] = mid();
  ox = Math.round(b - x * s);
  oy = Math.round(a - y * s);
  draw();
  await there;
}
const link = () => {
    const [y, x] = ctr();
    return `${location.origin}${location.pathname}#scan=${SCAN}&z=${N(Z())}&y=${Math.round(y * B.f - 0.5)}&x=${Math.round(x * B.f - 0.5)}&zoom=${(s / B.f).toFixed(5)}`;
  },
  fromLink = () => {
    const q = new URLSearchParams((location.hash || '').slice(1));
    return q.has('z') && q.has('y') && q.has('x')
      ? [G(+q.get('z')), (+q.get('y') + 0.5) / B.f, (+q.get('x') + 0.5) / B.f, (+q.get('zoom') || 0) * B.f]
      : null;
  };
const markedZ = all => {
  const l = new Set();
  for (const f of live())
    if (all || !sel || f.id === sel)
      for (const z of [...(where[f.id] || []), ...(B.far?.[f.id] || [])]) if (z >= B.z0 && z < B.z0 + B.d) l.add(z);
  return [...l].sort((a, b) => a - b);
};
function hop(d) {
  const l = markedZ(false),
    z = d < 0 ? l.filter(z => z < Z()).pop() : l.find(z => z > Z());
  if (z === undefined) {
    note = `No marked slice further ${d < 0 ? 'back' : 'on'}`;
    return draw();
  }
  go(z);
}
function bars() {
  if (small && !isOpen('dep')) return;
  const c3 = $(small ? 'pacts' : 'acts'),
    w = (c3.width = Math.max(300, Math.round((small ? c3.clientWidth : $('strip').clientWidth || innerWidth - 320) * r))),
    h = (c3.height = Math.round((small ? 16 : 9) * r)),
    q = c3.getContext('2d'),
    put1 = (zs, col, y0, y1) => {
      q.fillStyle = col;
      for (const z of zs)
        if (z >= Views.minZ() && z <= Views.maxZ()) {
          const depth = Views.maxZ() - Views.minZ() + 1;
          q.fillRect(((z - Views.minZ()) / depth) * w, y0 * h, Math.max(2 * r, w / depth), (y1 - y0) * h);
        }
    };
  q.fillStyle = '#1d1f29';
  q.fillRect(0, 0, w, h);
  put1(seenZ, '#5b6270', 0.4, 1);
  put1(exam, '#58b368', 0.7, 1);
  put1(markedZ(true), '#ff9c40', 0, 0.7);
  if (sel && get(sel)) put1(markedZ(false), get(sel).color, 0, 0.7);
  put1([Z()], '#fff', 0, 1);
}
// the names for a width, and the usual widths beside the brush, come from the settings: [up to so many micrometers, name], and [name, micrometers]
const pitch = () => (B.voxel_um[1] + B.voxel_um[2]) / 2,
  said = () => {
    const f = sel && get(sel),
      u = nib() * pitch();
    return (B.width_names[f && f.type] || [[null, 'Region width']]).find(b => b[0] === null || u < b[0])?.[1] || 'Region width';
  };
let keyWas = '';
function keys() {
  if (!B) return;
  const u = pitch(),
    now = [brush, s, r].join();
  if (now === keyWas) return;
  keyWas = now;
  for (const i of ['bsize', 'pbn']) $(i).textContent = N(brush);
  $('pbu').textContent = wide(brush) + ' \u00b5m';
  const l = B.brush_sizes.map(([n, m]) => [n, Math.max(1, Math.round(m / u))]),
    near = l.reduce((a, b) => (Math.abs(b[1] - brush) < Math.abs(a[1] - brush) ? b : a)),
    most = l.at(-1)[1],
    f = Math.min(s / r, 30 / most),
    fits = s / r <= 30 / most;
  $('keyl').textContent = '';
  for (const [n, v] of l) {
    const d = document.createElement('div'),
      b = document.createElement('i'),
      t = document.createElement('span'),
      e = document.createElement('em');
    d.className = 'k' + (v === near[1] && (!small || v === brush) ? ' near' : '');
    b.style.height = Math.max(1, v * f) + 'px';
    t.textContent = n;
    e.textContent = `${N(v)} vx, ${wide(v)} \u00b5m`;
    d.append(b, t, e);
    d.onclick = () => setBrush(v);
    $('keyl').append(d);
  }
  $('keyp').textContent =
    `${B.level ? `At this size a voxel is ${B.f} full-size ones wide: ` : ''}${Math.abs(B.voxel_um[1] / B.voxel_um[2] - 1) > 0.001 ? `${+B.voxel_um[2].toFixed(2)} \u00b5m a voxel across, ${+B.voxel_um[1].toFixed(2)} down` : `${u.toFixed(2)} \u00b5m a voxel`}${Math.abs(B.voxel_um[0] / u - 1) > 0.001 ? `, ${+B.voxel_um[0].toFixed(2)} along the roll` : ''}. ${fits ? 'Bars as thick as on the scan' : 'On the scan they are thicker than these bars'}. ${small ? 'A tap' : 'A click'} sets the brush.`;
}
const full = q => {
  const w = q.parents.length && get(q.parents[0]);
  return (w ? w.name + ' > ' : '') + q.name;
};
function words(x, y, q) {
  const f = sel && get(sel),
    l = [`${upTo() ? 'up to ' : ''}${N(nib())} voxel${N(nib()) > 1 ? 's' : ''}  ${wide(nib())} \u00b5m`, said()],
    [a, b] = vox();
  let bad = 0;
  if (mode === 'erase' || (act && act.erase)) l[0] = 'ERASE  ' + l[0];
  if (mode === 'move') {
    l[0] = 'MOVE PATCH TO';
    l.pop();
  }
  if (mode === 'fill') {
    l[0] = 'FILL: click inside';
    l.pop();
  }
  if (mode === 'cut') {
    l[0] = 'SPLIT OFF: click a patch';
    l.pop();
  }
  if (mode === 'ruler') {
    l[0] = act && act.rule ? size2(ruler.a, ruler.b) : 'RULER: drag a line';
    l.pop();
  }
  l.push(f ? full(f) : 'nothing selected');
  if (f && f.parents.length && ground(a, b)) {
    const w = live().filter(w => w.type === 'wrap' && has(w.id, a + B.y0, b + B.x0));
    if (w.length && !w.some(w => f.parents.includes(w.id))) {
      bad = 1;
      l.push('This is ' + w[0].name + '!');
    }
  }
  g.font = `600 ${Math.round(13 * r)}px ${FONT}`;
  const h = 17 * r,
    w = Math.max(...l.map(t => g.measureText(t).width)) + 12 * r,
    d = Math.min((brush * q) / 2, 170 * r) + 14 * r;
  let X = x + d,
    Y = y + 10 * r;
  if (X + w > W) X = x - d - w;
  if (Y + h * l.length + 8 * r > H) Y = H - h * l.length - 8 * r;
  plate(X, Y, w, h * l.length + 6 * r, bad ? 'rgba(150,20,20,.95)' : 'rgba(12,13,19,.88)');
  l.forEach((t, i) => {
    g.fillStyle = i === l.length - 1 - bad && f ? f.color : '#fff';
    g.fillText(t, X + 6 * r, Y + h * (i + 0.85));
  });
}
function cross(x, y, R, q) {
  const a = Math.max((nib() * q) / 2, 2),
    f = sel && get(sel);
  g.beginPath();
  g.arc(x + 0.5, y + 0.5, a, 0, 7);
  for (const [i, j] of [
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1],
  ]) {
    g.moveTo(x + 0.5 + i * (a + 2), y + 0.5 + j * (a + 2));
    g.lineTo(x + 0.5 + i * Math.max(R, a + 6), y + 0.5 + j * Math.max(R, a + 6));
  }
  g.strokeStyle = 'rgba(0,0,0,.75)';
  g.lineWidth = 3;
  g.stroke();
  g.strokeStyle = mode === 'erase' || (act && act.erase) ? '#ff2020' : f ? f.color : '#ff3df0';
  g.lineWidth = 1;
  g.stroke();
}
const vox = () => [Math.floor((m[1] + 0.5 - oy) / s), Math.floor((m[0] + 0.5 - ox) / s)],
  ground = (y, x) => y >= 0 && x >= 0 && y < B.h && x < B.w && stateAt(Z(), y, x) === 0;
// tiles are 0 to 255. Of a scan with larger numbers its own value is told, as near as 256 steps allow
const valueWord = v => (B.value ? `about ${+(B.value[0] + (v / 255) * (B.value[1] - B.value[0])).toPrecision(4)}` : v);
function info() {
  bars();
  needs();
  if (small) {
    const z = N(Z());
    $('pz').textContent = z;
    if (isOpen('dep')) {
      if (document.activeElement !== $('pzn')) $('pzn').value = z;
      $('pzr').min = Views.minZ();
      $('pzr').max = Views.maxZ();
      $('pzr').value = k;
    }
    $('pex').classList.toggle('on', exam.has(Z()));
  }
  let t = '';
  if (m && Views.vertical()) t = Views.readout();
  else if (m && B) {
    const [y, x] = vox(),
      a = ground(y, x) && tiles.get(tk(0, Z(), y >> 8, x >> 8));
    if (ground(y, x)) {
      const v = a && a.a && a.a[(y & 255) * F + (x & 255)];
      t = (a && a.a ? `value ${valueWord(v)}   ` : '') + `y ${N(B.y0 + y)}   x ${N(B.x0 + x)}`;
    } else t = { 1: 'couldn\u2019t be read' }[y >= 0 && x >= 0 && y < B.h && x < B.w ? stateAt(Z(), y, x) : 0] || '';
  }
  $('say').textContent = t;
  $('pct').textContent = Math.round(s * 100) + '%';
  const g0 = guess
    ? guess.z === Z()
      ? guess.says +
        (guess.off ? `, shifted ${N(guess.off[0])} down, ${N(guess.off[1])} right` : '') +
        (guess.warn && !small ? '. ' + guess.warn : '') +
        (small ? '' : '. The arrow keys shift it') +
        (small && guess.tip ? '. ' + guess.tip : '')
      : `A suggested trace waits on slice ${N(guess.z)}`
    : '';
  if (info.g !== g0) {
    info.g = g0;
    $('gs').className = 'pill' + (g0 ? ' on' : '');
    $('gst').textContent = g0;
    $('gsw').textContent = (small && guess && guess.z === Z() && guess.warn) || '';
    const here = guess && guess.z === Z();
    $('gsgo').style.display = here ? 'none' : '';
    $('yes').style.display = here ? '' : 'none';
    $('yeson').style.display = here && B.helpers.includes('follow') ? '' : 'none';
    $('gs').classList.toggle('away', !here);
  }
  if (small && guess) $('yeson').textContent = `Keep, ${onward.way < 0 ? '\u2212' : '+'}${N(ST())}`;
  for (const e of sliders) {
    const f = ((e.value - e.min) / (e.max - e.min)) * 100 + '%';
    if (e.f !== f) {
      e.f = f;
      e.style.setProperty?.('--f', f);
    }
  }
  for (const [i, v, u] of [
    ['brin', 'bri', ''],
    ['conn', 'con', '%'],
    ['gnn', 'gn', ''],
    ['gon', 'go', '%'],
    ['magn', 'mag', '\u00d7'],
  ])
    $(i).textContent = $(v).value + u;
  const [cy, cx] = ctr();
  for (const i of ['reg', 'preg'])
    $(i).classList.toggle(
      'on',
      regions.some(
        q => !q.removed && G(q.z) === Z() && cy * B.f >= q.y0 && cy * B.f < q.y1 && cx * B.f >= q.x0 && cx * B.f < q.x1,
      ),
    );
}
const sliders = [...document.querySelectorAll('input[type=range]')];
// what a button still lacks: it stays pressable and says so, but looks it
function needs() {
  const q = sel && get(sel),
    o = q ? where[sel] || [] : [],
    z = Z(),
    here = q && o.includes(z) ? `${q.name} already has a trace on this slice` : '',
    pickOne = 'Pick a structure first, in the list or with N for a new wrap',
    other = o.some(v => v !== z),
    b = o.some(v => v < z),
    a = o.some(v => v > z),
    why = {
      fol:
        here ||
        (!other
          ? 'Paint it on another slice first: Follow carries that trace here'
          : o.some(v => Math.abs(v - z) <= 60)
            ? ''
            : `The nearest trace is more than ${N(60)} slices away: too far to follow`),
      sug:
        here ||
        (b && a
          ? ''
          : !other
            ? 'Paint it on a slice before and on one after this: Suggest draws the shape between'
            : `It has a trace on a slice ${b ? 'before' : 'after'} this. Paint one ${b ? 'after' : 'before'} it too`),
      cop: other ? '' : 'Paint it on another slice first: Copy brings that trace here',
      undo1: undos.length ? '' : 'Nothing to undo',
      redo1: redos.length ? '' : 'Nothing to put back',
    };
  if (!q) for (const i of ['fol', 'sug', 'cop', 'merase', 'mfill', 'mmove']) why[i] = pickOne;
  for (const i of ['fol', 'sug', 'cop', 'merase', 'mfill', 'mmove', 'undo1', 'redo1']) {
    const e = $(i);
    e.why = why[i] || '';
    e.classList.toggle('need', !!e.why);
  }
  for (const i of ['undo', 'redo']) $(i + 2).classList.toggle('need', !!why[i + 1]);
}
// ---- the slide show: through the slices at the place and zoom in sight, forth and back. It only shows: nothing of it is saved
