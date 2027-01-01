// The picture: layers over the scan, compare, the corner with the scale, the ruler.
'use strict';

function layers(z, q, X, Y, box) {
  g.imageSmoothingEnabled = false;
  if (hide || (film.up && film.bare)) return;
  loadMarks(z);
  if (z === Z() && ghost && !film.run && sel && get(sel) && shown(get(sel))) {
    const l = near(),
      al = +$('go').value / 100;
    l.forEach((zs, i) =>
      zs.forEach((gz, j) => {
        loadMarks(gz);
        lay(gz, sel, i ? '#5aa0ff' : '#ff9c40', al / (j + 1), q, X, Y, box);
      }),
    );
  }
  for (const f of live())
    if (shown(f) && f.opacity) {
      lay(z, f.id, f.color, f.opacity / 100, q, X, Y, box, deepen(f.color), Math.min(0.95, f.opacity / 100 + 0.35));
      for (const o of marks.get(z)?.far || [])
        layBy(
          o.by.get(f.id),
          f.color,
          f.opacity / 100,
          q * 2 ** (o.level - B.level),
          X,
          Y,
          box,
          deepen(f.color),
          Math.min(0.95, f.opacity / 100 + 0.35),
        );
    }
  globalThis.Overlay?.lay(z, q, X, Y, box);
  Sheets.lay(z, q, X, Y, box);
  if (guess && guess.z === z) layBy(guess.by, '#b9f73e', 0.5, q, X, Y, box, '#1c2b00', 0.95);
}
const panes = () => [{ x: 0, y: 0, w: W, h: H, dx: 0, dy: 0 }],
  pane = () => panes().at(-1),
  mid = () => {
    const p = pane();
    return [p.y + p.h / 2, p.x + p.w / 2];
  },
  ctr = () => {
    if (Views.vertical()) return Views.center();
    const [y, x] = mid();
    return [(y - oy) / s, (x - ox) / s];
  };
function scene(q, X, Y, box) {
  base(q, X, Y, box, Z());
  if (!Views.bare()) layers(Z(), q, X, Y, box);
}
let placed = [],
  ruled = [],
  thin = 0;
function paint() {
  if (!B) return;
  hearOld();
  trail();
  want = [];
  queueMicrotask(pump);
  keys();
  Views.render();
}
function paintXY(active) {
  g.fillStyle = '#08090d';
  g.fillRect(0, 0, W, H);
  soft = 0;
  unread = false;
  placed = [];
  ruled = [];
  const l = panes();
  scene(s, ox, oy, [0, 0, W, H]);
  if (!Views.bare()) {
    flags();
    dots();
    measure();
  }
  if (!active) return;
  if (Views.single()) corner();
  if (small) {
    phoneHand();
    info();
    return;
  }
  if (!m || Views.grabbing() || act?.pan) {
    over();
    info();
    return;
  }
  const p = m[2] ? l[0] : l.at(-1),
    x = m[0] + p.dx,
    y = m[1] + p.dy;
  let q = s;
  g.save();
  g.beginPath();
  g.rect(p.x, p.y, p.w, p.h);
  g.clip();
  if (lens) {
    const R = Math.round(Math.min(150 * r, 0.24 * Math.min(W, H))),
      fx = (m[0] + 0.5 - ox) / s,
      fy = (m[1] + 0.5 - oy) / s;
    q = s * mag;
    g.save();
    g.beginPath();
    g.arc(x, y, R, 0, 7);
    g.clip();
    g.fillStyle = '#08090d';
    g.fillRect(x - R, y - R, 2 * R, 2 * R);
    scene(q, x + 0.5 - fx * q, y + 0.5 - fy * q, [x - R, y - R, x + R, y + R], p.other);
    cross(x, y, R, q);
    g.restore();
    g.strokeStyle = 'rgba(255,255,255,.75)';
    g.lineWidth = 1.5 * r;
    g.beginPath();
    g.arc(x, y, R, 0, 7);
    g.stroke();
  } else cross(x, y, Math.max(16 * r, (brush * s) / 2 + 9 * r), q);
  g.restore();
  words(x, y, q);
  over([x, y, q]);
  info();
}
// the open list of sizes hides nothing of the hand: what stands at the cursor, the second cursor and the ruler's length are drawn once more, over it
function over(at) {
  const e = $('over'),
    on = isOpen('key') && !small && !isOpen('help');
  e.style.display = on ? 'block' : 'none';
  if (!on) return;
  const b = $('key').getBoundingClientRect(),
    a = c.getBoundingClientRect(),
    w = Math.round(b.width * r),
    h = Math.round(b.height * r);
  if (e.width !== w || e.height !== h) {
    e.width = w;
    e.height = h;
    e.style.width = b.width + 'px';
    e.style.height = b.height + 'px';
  }
  e.style.left = b.left + 'px';
  e.style.top = b.top + 'px';
  g = e.getContext('2d');
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.clearRect(0, 0, w, h);
  g.translate(-Math.round((b.left - a.left) * r), -Math.round((b.top - a.top) * r));
  try {
    if (!hide)
      for (const t of ruled) {
        placed = [];
        tag(...t);
      }
    if (at) {
      const [x, y, q, o] = at;
      if (o) cross(...o, Math.max(16 * r, (brush * s) / 2 + 9 * r), s);
      cross(x, y, Math.max(16 * r, (brush * q) / 2 + 9 * r), q);
      words(x, y, q);
    }
  } finally {
    g = g0;
  }
}
const plate = (x, y, w, h, col) => {
  g.fillStyle = col;
  g.beginPath();
  if (g.roundRect) g.roundRect(x, y, w, h, 6 * r);
  else g.rect(x, y, w, h);
  g.fill();
};
function corner() {
  const u = B.voxel_um[2],
    l = fine(s),
    t = [
      [
        l
          ? `Preview: each point is the mean of ${N(1 << l)} x ${N(1 << l)} voxels`
          : B.level
            ? `Open at a smaller size: a voxel here is ${B.f} full-size ones wide`
            : 'Native voxels',
        '#c3c7d2',
      ],
    ];
  if (soft) t[0][0] += ', still loading';
  if (Math.abs(B.voxel_um[1] / u - 1) > 0.01)
    t.push([`Voxels are ${+u.toFixed(2)} \u00b5m across and ${+B.voxel_um[1].toFixed(2)} down, drawn square`, '#c3c7d2']);
  if (unread && small) t.unshift(['Scan unavailable · editing blocked', '#edc395']);
  if (!hide && marks.get(Z())?.far?.length)
    t.unshift([
      `Some marks here were made at ${marks
        .get(Z())
        .far.map(o => SIZES[o.level])
        .join(' and ')}`,
      '#c3c7d2',
    ]);
  if (ghost && !hide && sel && get(sel) && shown(get(sel))) {
    const [a, b] = near();
    for (const z of a) t.unshift([`Ghost of slice ${N(z)} (${N(Z() - z)} before)`, '#ff9c40']);
    for (const z of b) t.unshift([`Ghost of slice ${N(z)} (${N(z - Z())} after)`, '#7fb4ff']);
  }
  if (small) t.splice(0, 1e3, ...t.filter(q => /unavailable/.test(q[0])));
  let n = 1,
    p = s / u;
  for (const v of [1, 2, 5, 10, 20, 50, 100, 200, 500, 1e3, 2e3, 5e3, 1e4, 2e4]) if (v * p <= (small ? 90 : 130) * r) n = v;
  const w = n * p,
    h = 17 * r,
    x = 20 * r,
    y = H - 20 * r - (film.up ? ($('film').offsetHeight + (small ? 10 : 18)) * r : 0);
  g.font = `500 ${Math.round(12 * r)}px ${FONT}`;
  const wide = Math.max(w, ...t.map(q => g.measureText(q[0]).width)) + 20 * r,
    tall = h * (t.length + 1) + 20 * r;
  plate(x - 10 * r, y - tall + 10 * r, wide, tall, 'rgba(12,13,19,.84)');
  t.forEach(([q, c], i) => {
    g.fillStyle = c;
    g.fillText(q, x, y - tall + 13 * r + h * (i + 0.95));
  });
  g.fillStyle = '#fff';
  g.fillText(n < 1e3 ? n + ' \u00b5m' : n / 1e3 + ' mm', x, y - 9 * r);
  g.fillRect(x, y - 3 * r, w, 2 * r);
  g.fillRect(x, y - 7 * r, Math.max(1, r), 6 * r);
  g.fillRect(x + w - Math.max(1, r), y - 7 * r, Math.max(1, r), 6 * r);
}
const SIZES = [
    'full sharpness',
    'half its sharpness',
    'a quarter of its sharpness',
    'an eighth of its sharpness',
    'a 16th of its sharpness',
    'a 32nd of its sharpness',
    'a 64th of its sharpness',
    'a 128th of its sharpness',
  ],
  wide = n => {
    const a = Math.round(n * B.voxel_um[2]),
      b = Math.round(n * B.voxel_um[1]);
    return a === b ? a : `${a} x ${b}`;
  };
const cont = () => [clamp((m[1] + 0.5 - oy) / s, 0, B.h), clamp((m[0] + 0.5 - ox) / s, 0, B.w)],
  um = (a, b) => Math.hypot((b[0] - a[0]) * B.voxel_um[1], (b[1] - a[1]) * B.voxel_um[2]),
  vx = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]),
  size2 = (a, b) => `${um(a, b).toFixed(1)} \u00b5m  ${N(vx(a, b)).toFixed(1)} voxels`;
function tag(t, x, y, col) {
  g.font = `600 ${Math.round(13 * r)}px ${FONT}`;
  const w = g.measureText(t).width + 12 * r,
    h = 20 * r;
  for (let i = 0; i < 12 && placed.some(q => x < q[0] + q[2] && x + w > q[0] && y < q[1] + h && y + h > q[1]); i++)
    y += h + 2 * r;
  placed.push([x, y, w]);
  plate(x, y - 15 * r, w, h, 'rgba(12,13,19,.88)');
  g.fillStyle = col || '#fff';
  g.fillText(t, x + 5 * r, y);
  return y;
}
function rod(a, b, col) {
  const x0 = ox + a[1] * s,
    y0 = oy + a[0] * s,
    x1 = ox + b[1] * s,
    y1 = oy + b[0] * s,
    l = Math.hypot(x1 - x0, y1 - y0) || 1,
    u = (-(y1 - y0) / l) * 7 * r,
    v = ((x1 - x0) / l) * 7 * r;
  for (const [c, w] of [
    ['rgba(0,0,0,.8)', 4 * r],
    [col, 1.6 * r],
  ]) {
    g.strokeStyle = c;
    g.lineWidth = w;
    g.beginPath();
    g.moveTo(x0, y0);
    g.lineTo(x1, y1);
    g.moveTo(x0 - u, y0 - v);
    g.lineTo(x0 + u, y0 + v);
    g.moveTo(x1 - u, y1 - v);
    g.lineTo(x1 + u, y1 + v);
    g.stroke();
  }
}
function measure() {
  if (!ruler || ruler.z !== Z()) return;
  rod(ruler.a, ruler.b, '#fff35c');
  const t = [size2(ruler.a, ruler.b), ox + ruler.b[1] * s + 12 * r, oy + ruler.b[0] * s - 8 * r, '#fff35c'];
  t[2] = tag(...t);
  ruled.push(t);
}
function flags() {
  if (hide) return;
  g.strokeStyle = '#34d399';
  g.lineWidth = 1.5 * r;
  const v = s / B.f;
  for (const q of regions)
    if (!q.removed && G(q.z) === Z()) g.strokeRect(ox + q.x0 * v, oy + q.y0 * v, (q.x1 - q.x0) * v, (q.y1 - q.y0) * v);
  for (const p of places)
    if (!p.removed && G(p.z) === Z()) {
      const f = p.frame ? 0.5 : 0,
        x = ox + (p.x + f) * v,
        y = oy + (p.y + f) * v,
        col = p.unsure ? '#f5b83d' : '#8fe3c0';
      if (p.line) rod(...p.line.map(v => [(v[0] + f) / B.f, (v[1] + f) / B.f]), col);
      g.fillStyle = col;
      g.beginPath();
      g.arc(x, y, 4 * r, 0, 7);
      g.fill();
      tag((p.unsure ? '? ' : '') + (p.note || 'Place').slice(0, 60), x + 8 * r, y - 6 * r, col);
    }
}
async function profile() {
  const q = ruler;
  win('rul', 1);
  $('rult').textContent = size2(q.a, q.b);
  $('ruln').textContent = 'Reading the scan';
  let l;
  try {
    const a = await fetch(A(`/profile/${q.z}/${q.a.map(v => v.toFixed(3)).join('/')}/${q.b.map(v => v.toFixed(3)).join('/')}`));
    if (!a.ok) throw 0;
    l = await a.json();
    if (l.why) {
      $('ruln').textContent = l.why + '. The length holds, the brightness can\u2019t be told';
      $('rulc').getContext('2d').clearRect(0, 0, 804, 300);
      return;
    }
  } catch {
    $('ruln').textContent = 'No values came for this line';
    return;
  }
  if (ruler !== q) return;
  q.values = l;
  const c2 = $('rulc').getContext('2d'),
    w = 804,
    h = 300,
    L = 60,
    T0 = 12,
    b = h - 40,
    lo = Math.min(...l),
    hi = Math.max(...l),
    d = Math.max(1, hi - lo),
    px = i => L + ((w - L - 12) * i) / (l.length - 1),
    py = v => b - ((b - T0) * (v - lo)) / d;
  c2.fillStyle = '#0c0d13';
  c2.fillRect(0, 0, w, h);
  c2.fillStyle = '#9aa0ae';
  c2.font = '22px ' + FONT;
  c2.fillText(Math.round(hi), 4, T0 + 16);
  c2.fillText(Math.round(lo), 4, b);
  c2.fillText('0', L, h - 10);
  const e = um(q.a, q.b).toFixed(1) + ' \u00b5m';
  c2.fillText(e, w - c2.measureText(e).width - 10, h - 10);
  c2.strokeStyle = '#3a3f4a';
  c2.lineWidth = 2;
  c2.beginPath();
  c2.moveTo(L, T0);
  c2.lineTo(L, b);
  c2.lineTo(w - 12, b);
  c2.stroke();
  c2.strokeStyle = '#fff35c';
  c2.lineWidth = 3;
  c2.beginPath();
  l.forEach((v, i) => (i ? c2.lineTo(px(i), py(v)) : c2.moveTo(px(i), py(v))));
  c2.stroke();
  $('ruln').textContent =
    `Brightness along the line, start to end. Darkest ${Math.round(lo)}, brightest ${Math.round(hi)}. A sample every ${B.f === 1 ? 'half voxel' : B.f / 2 + ' voxels'}, taken between voxels.` +
    (vx(q.a, q.b) < 3 ? ` Under ${N(3)} voxels: too short to trust.` : '');
  win('rul', 1);
}
async function squareRuler() {
  if (!ruler) return;
  const q = ruler,
    y = (q.a[0] + q.b[0]) / 2,
    x = (q.a[1] + q.b[1]) / 2,
    l = vx(q.a, q.b) / 2;
  try {
    const j = await (await fetch(A(`/normal/${q.z}/${Math.floor(y)}/${Math.floor(x)}`))).json();
    if (ruler !== q) return;
    if (j.why) {
      note = j.why;
      return draw();
    }
    const [a, b, sure] = j;
    const f = (q.b[0] - q.a[0]) * a + (q.b[1] - q.a[1]) * b < 0 ? -1 : 1;
    ruler = { z: q.z, a: [y - a * l * f, x - b * l * f], b: [y + a * l * f, x + b * l * f] };
    note = sure < 0.3 ? 'The strips here have no clear direction: judge it yourself' : 'The ruler is square to the strip here';
    draw();
    profile();
  } catch {
    note = 'No direction came for this spot';
    draw();
  }
}
