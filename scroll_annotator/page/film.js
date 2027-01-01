// The slide show.
'use strict';

const FPS = [
    [2, 'Slow'],
    [5, 'Medium'],
    [12, 'Fast'],
  ],
  film = {
    up: false,
    run: false,
    rough: 0,
    bare: false,
    fps: 5,
    ends: 'near',
    a: 0,
    b: 0,
    dir: 1,
    wait: false,
    mid: null,
    due: 0,
    timer: 0,
    since: 0,
    say: '',
  };
// the slices round this one, within n of it
function filmEnds(n = 1e9) {
  return [Math.max(Views.minZ(), Z() - n), Math.min(Views.maxZ(), Z() + n)];
}
const filmNext = (z, d) => (z + d > film.b || z + d < film.a ? [z - d, -d] : [z + d, d]);
function filmTiles(z, at = [ox, oy]) {
  if (!mapOf(z).d) return null;
  const [X, Y] = at,
    out = [],
    l = fine(s),
    n = (F << l) * s;
  for (const p of panes()) {
    const x1 = X + p.dx,
      y1 = Y + p.dy;
    for (
      let y = Math.max(0, Math.floor((p.y - y1) / n));
      y <= Math.min(Math.ceil(B.h / (F << l)) - 1, Math.floor((p.y + p.h - y1) / n));
      y++
    )
      for (
        let x = Math.max(0, Math.floor((p.x - x1) / n));
        x <= Math.min(Math.ceil(B.w / (F << l)) - 1, Math.floor((p.x + p.w - x1) / n));
        x++
      )
        out.push(tk(l, z, y, x));
  }
  return out;
}
const allHere = (z, at) => {
  const l = filmTiles(z, at);
  return !!l && l.every(k => tiles.get(k)?.a);
};
function filmHas(z) {
  return allHere(z) && (film.bare || hide || !!marks.get(z)?.ok);
}
function filmRow(n) {
  const l = [];
  let z = Z(),
    d = film.dir;
  for (let i = 0; i < Math.min(n, 2 * (film.b - film.a)); i++) {
    [z, d] = filmNext(z, d);
    if (!l.includes(z)) l.push(z);
  }
  return l;
}
// how many slices lie ready ahead: two seconds' worth, but never more than the page can hold at once
const filmHold = () => Math.max(3, Math.floor(500 / Math.max(1, (filmTiles(Z()) || []).length))),
  filmNeed = () => Math.min(Math.ceil(film.fps * 2), filmHold());
function filmAhead() {
  const out = [],
    calm = performance.now() - film.since > 400;
  for (const z of filmRow(Math.min(filmHold(), film.fps * 4))) {
    if (calm && !film.bare && !marks.get(z)) {
      film.since = performance.now();
      loadMarks(z);
    }
    for (const k of filmTiles(z) || []) if (!tiles.has(k)) out.push(k);
    if (out.length > 50) break;
  }
  return out;
}
function filmTick() {
  clearTimeout(film.timer);
  if (!film.run) return;
  const now = performance.now(),
    [z, d] = filmNext(Z(), film.dir);
  if (film.wait) {
    const l = filmRow(filmNeed()),
      n = l.filter(filmHas).length;
    film.say = n < l.length ? `Loading ahead, ${n} of ${l.length}` : '';
    if (n === l.length) {
      film.wait = false;
      film.due = film.fresh && (Z() === film.a || Z() === film.b) ? now + 900 : now;
      film.fresh = false;
    } else if (now - film.began > 8000)
      film.say = `Waiting for slice ${N(l.find(z => !filmHas(z)))}` + (cutOff || !linked ? ': no link' : '');
  }
  if (!film.wait) {
    if (!filmHas(z)) {
      film.wait = true;
      film.began = now;
    } else if (now >= film.due) {
      film.dir = d;
      k = z - B.z0;
      film.due = Math.max(film.due + 1000 / film.fps, now) + (z === film.a || z === film.b ? 900 : 0);
      film.say = '';
    }
  }
  filmWord();
  draw();
  film.timer = setTimeout(filmTick, film.wait ? 60 : clamp(film.due - performance.now(), 4, 500));
}
function filmWord() {
  const e = $('film');
  e.className = (film.up ? 'up' : '') + (film.run ? ' run' : '') + (film.say ? ' says' : '');
  if (film.run) {
    $('z').value = k;
    $('zn').value = N(Z());
  }
  document.body.classList.toggle('film', film.up);
  $('fz').textContent = N(Z());
  $('fsay').textContent = film.say || `${N(film.a)}${small ? '\u2013\n' : ' to '}${N(film.b)}`;
  $('fgot').textContent = film.run ? 'Stop' : 'Play';
  $('fgou').setAttribute?.('href', film.run ? '#i-pause' : '#i-play');
  $('fbare').classList.toggle('on', film.bare);
  $('play').classList.toggle('on', film.up);
  $('pplay').classList.toggle('on', film.up);
  if (!film.up) return;
  const w = [film.fps, film.ends, small].join();
  if (filmWord.was === w) return;
  filmWord.was = w;
  for (const [i, l, on, f] of [
    [
      'fsp',
      FPS.map(q => [q[0], q[1]]),
      film.fps,
      v => {
        film.fps = v;
        film.due = 0;
      },
    ],
    [
      'fen',
      [
        ['near', `${N(10)} each way`],
        ['all', 'Whole scan'],
      ],
      film.ends,
      v => {
        film.ends = v;
        filmSet();
      },
    ],
  ]) {
    $(i).textContent = '';
    if (small) {
      const e = document.createElement('select');
      e.setAttribute?.('aria-label', i === 'fsp' ? 'Speed' : 'From where to where');
      for (const [v, t] of l) e.add(new Option(t, v));
      e.value = on;
      e.onchange = () => {
        f(l.find(q => String(q[0]) === e.value)[0]);
        filmWord();
        draw();
      };
      $(i).append(e);
      continue;
    }
    for (const [v, t] of l) {
      const b = document.createElement('button');
      b.textContent = t;
      b.className = v === on ? 'on' : '';
      b.onclick = () => {
        f(v);
        filmWord();
        draw();
      };
      $(i).append(b);
    }
  }
}
// the ends. The show rests a moment at each
function filmSet() {
  [film.a, film.b] = filmEnds(film.ends === 'near' ? 10 : 1e9);
  film.mid = Z();
  filmWord();
}
function filmBare(v) {
  film.bare = v;
  filmWord();
  draw();
}
function filmOpen() {
  if (Views.vertical()) return hear("Select an XY view to play through Z slices.");
  if (act) return;
  film.up = true;
  filmWord.was = '';
  sheet('');
  filmSet();
  filmPlay();
}
function filmPlay() {
  if (film.run) return;
  if (film.ends === 'near' && film.mid !== Z() && (Z() < film.a || Z() > film.b || film.last !== Z())) filmSet();
  if (film.b <= film.a) {
    film.say = 'This scan has only one slice';
    return filmWord();
  }
  if (Z() < film.a || Z() > film.b) {
    k = clamp(Z(), film.a, film.b) - B.z0;
  }
  if (act) lift();
  film.fresh = true;
  film.rough = 0;
  if ((filmTiles(Z()) || []).length > 30) film.rough = 1;
  film.run = film.wait = true;
  film.began = performance.now();
  film.say = 'Loading ahead';
  film.dir = Z() >= film.b ? -1 : film.dir;
  filmWord();
  filmTick();
}
// it stands still at the slice in sight, which from now on is the one that is open
function filmStop() {
  if (!film.run) return;
  film.run = film.wait = false;
  clearTimeout(film.timer);
  film.say = '';
  film.last = Z();
  filmWord();
  show(k);
}
function filmShut() {
  filmStop();
  if (!film.up) return;
  film.up = film.bare = false;
  filmWord();
  draw();
}
function filmPlace(L, up, w, h) {
  {
    const t = $('talk').style;
    t.left = small ? L + 8 + 'px' : '';
    t.right = small ? innerWidth - L - w + 8 + 'px' : '';
  }
  const e = $('film').style,
    gap = small ? 16 : 24;
  e.left = L + gap + 'px';
  e.width = small ? w - 2 * gap + 'px' : 'auto';
  e.right = small ? 'auto' : gap + 'px';
  e.bottom = innerHeight - up - h + (small ? 16 : 22) + 'px';
}
const filmFlip = () => (film.run ? filmStop() : film.up ? filmPlay() : filmOpen());
$('play').onclick = $('pplay').onclick = () => (film.up && !film.run ? filmShut() : film.run ? filmStop() : filmOpen());
$('fgo').onclick = filmFlip;
$('fx').onclick = () => filmShut();
$('fbare').onclick = () => filmBare(!film.bare);
// any touch, pen or click elsewhere stops it, and does nothing else: a stroke would land on a slice that was only passing
for (const t of ['pointerdown', 'wheel'])
  document.addEventListener(
    t,
    e => {
      if (!film.run || e.target.closest?.('#film,#play,#pplay')) return;
      filmStop();
      e.stopPropagation();
      if (e.pointerType === 'pen' && e.target === c) {
        pens.down = true;
        try {
          c.setPointerCapture(e.pointerId);
        } catch {}
      }
      if (t === 'wheel') e.preventDefault();
    },
    { capture: true, passive: false },
  );
document.addEventListener('visibilitychange', () => {
  if (document.hidden) filmStop();
});
