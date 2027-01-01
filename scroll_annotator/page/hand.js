// Pen, fingers and mouse on the scan.
'use strict';

// ---- the brush
// ---- the phone: what the pen would paint, before it touches; the spot under a finger, enlarged beside it
// the voxels a brush of d takes at voxel (y, x), row by row: [row, first, one past the last]. The same rule as stamp()
function rows(y, x, d) {
  const e = (d - 1) / 2,
    y0 = Math.round(y - e - 0.01),
    x0 = Math.round(x - e - 0.01),
    l = [];
  for (let i = 0; i < d; i++) {
    let a = 0;
    while (a < d && (i - e) ** 2 + (a - e) ** 2 > (d * d) / 4) a++;
    if (a < d - a) l.push([y0 + i, x0 + a, x0 + d - a]);
  }
  return l;
}
function aim(q, X, Y, at, d, rub, fill) {
  const f = sel && get(sel),
    col = rub ? '#ff5a5a' : f ? f.color : '#ffffff',
    l = rows(...at, d);
  g.save();
  g.beginPath();
  if (d * q < 6 * r) {
    const x = X + (at[1] + 0.5) * q,
      y = Y + (at[0] + 0.5) * q;
    g.arc(x, y, 6 * r, 0, 7);
    g.moveTo(x + r, y);
    g.arc(x, y, r, 0, 7);
  } else {
    for (const [y, a] of l) {
      g.lineTo(X + a * q, Y + y * q);
      g.lineTo(X + a * q, Y + (y + 1) * q);
    }
    for (const [y, , b] of [...l].reverse()) {
      g.lineTo(X + b * q, Y + (y + 1) * q);
      g.lineTo(X + b * q, Y + y * q);
    }
    g.closePath();
    if (fill) {
      g.globalAlpha = fill;
      g.fillStyle = col;
      g.fill();
      g.globalAlpha = 1;
    }
  }
  g.lineJoin = 'round';
  g.strokeStyle = 'rgba(0,0,0,.8)';
  g.lineWidth = 3 * r;
  g.stroke();
  g.strokeStyle = rub ? col : '#fff';
  g.lineWidth = 1.3 * r;
  g.stroke();
  g.restore();
}
const brushWord = d => `${N(d)} voxel${N(d) > 1 ? 's' : ''}, ${wide(d)} \u00b5m`;
function phoneHand() {
  const draws = mode === 'paint' || mode === 'erase',
    P = pane();
  placed = [];
  if (!m) {
    if (performance.now() - brushed < 1500 || isOpen('key')) {
      const f = document.body.classList.contains('flat'),
        x = P.w * (f && isOpen('key') ? 0.3 : 0.5),
        y = P.h * (!f && isOpen('key') ? 0.2 : 0.45),
        at = [Math.floor((y - oy) / s), Math.floor((x - ox) / s)];
      aim(s, ox, oy, at, brush, mode === 'erase', 0.35);
      g.font = `600 ${Math.round(13 * r)}px ${FONT}`;
      tag(brushWord(brush), x - g.measureText(brushWord(brush)).width / 2, Math.max(20 * r, y - (brush * s) / 2 - 16 * r));
    }
    return;
  }
  const [x, y] = m;
  if (act && act.pan) return;
  if (!draws) {
    g.strokeStyle = '#fff';
    g.lineWidth = 1.5 * r;
    g.beginPath();
    g.arc(x, y, 7 * r, 0, 7);
    g.stroke();
    return;
  }
  if (!(sel && get(sel))) return;
  const v = vox(),
    rub = act ? act.erase : mode === 'erase' || pens.held,
    d = (act && act.d) || brush,
    bad = wrongWrap(v);
  if (act && act.touch) {
    const R = 62 * r,
      Q = Math.max(3 * s, Math.min(8 * r, R / Math.max(1, d))),
      up = y - R - 52 * r > R * 0.2,
      cx = clamp(up ? x : x < W / 2 ? x + R + 60 * r : x - R - 60 * r, R + 4 * r, W - R - 4 * r),
      cy = up ? y - R - 52 * r : clamp(y, R + 4 * r, H - R - 4 * r),
      X = cx - ((x + 0.5 - ox) / s) * Q,
      Y = cy - ((y + 0.5 - oy) / s) * Q;
    g.save();
    g.beginPath();
    g.arc(cx, cy, R, 0, 7);
    g.clip();
    g.fillStyle = '#08090d';
    g.fillRect(cx - R, cy - R, 2 * R, 2 * R);
    scene(Q, X, Y, [cx - R, cy - R, cx + R, cy + R]);
    aim(Q, X, Y, v, d, rub);
    g.restore();
    g.strokeStyle = '#fff';
    g.lineWidth = 2 * r;
    g.beginPath();
    g.arc(cx, cy, R, 0, 7);
    g.stroke();
  } else aim(s, ox, oy, v, d, rub, act ? 0 : 0.4);
  if (bad || (pens.pressure && act) || (rub && !act) || performance.now() - brushed < 1500) {
    const t = bad ? `This is ${bad}!` : (rub ? 'Erases ' : '') + brushWord(d);
    g.font = `600 ${Math.round(13 * r)}px ${FONT}`;
    const w = g.measureText(t).width + 12 * r;
    tag(
      (upTo() && !bad ? 'Up to ' : '') + t,
      clamp(x - w - 14 * r - (d * s) / 2, 4 * r, W - w - 4 * r),
      clamp(y - 22 * r - (d * s) / 2, 20 * r, H - 10 * r),
      bad ? '#ff9c9c' : rub ? '#ff9c9c' : '#fff',
    );
  }
}
// a part of a wrap drawn on another wrap: its name, else nothing
function wrongWrap([a, b]) {
  const f = sel && get(sel);
  if (!f || !f.parents.length || !ground(a, b)) return '';
  const w = live().filter(w => w.type === 'wrap' && has(w.id, a, b));
  return w.length && !w.some(w => f.parents.includes(w.id)) ? w[0].name : '';
}
// Android's Back steps through the page: what is open has one entry in the history, and goes with it. With nothing open Back leaves
let trailed = !!globalThis.history?.state?.open,
  backing = false;
const openNow = () =>
  scrOn
    ? 'scr'
    : Object.keys(WINS).find(isOpen) ||
      ['tools', 'list'].find(v => document.body.classList.contains(v)) ||
      (film.up ? 'film' : '') ||
      (pickOn ? 'pick' : guess ? 'guess' : small && mode !== 'paint' && mode !== 'erase' ? 'tool' : '');
function trail() {
  if (!small || backing || !globalThis.history?.pushState) return;
  const o = !!openNow();
  if (o && !trailed) {
    trailed = true;
    history.pushState({ open: 1 }, '');
  } else if (!o && trailed) {
    trailed = false;
    backing = true;
    history.back();
  }
}
function closeTop() {
  const o = openNow();
  if (o === 'scr') Shelf.close();
  else if (o === 'rul') {
    shut();
    setMode('paint');
  } else if (o === 'tools' || o === 'list') sheet('');
  else if (o === 'film') filmShut();
  else if (o === 'pick') {
    pickOn = false;
    hear('');
  } else if (o === 'guess') $('drop').onclick();
  else if (o === 'tool') setMode('paint');
  else if (o) win(o, 0);
  draw();
}
if (globalThis.addEventListener)
  addEventListener('popstate', () => {
    if (backing) backing = false;
    else if (trailed) {
      trailed = false;
      closeTop();
    }
    draw();
  });
// ---- the hand
const raw = e => {
    const b = c.getBoundingClientRect();
    return [Math.floor((e.clientX - b.left) * r), Math.floor((e.clientY - b.top) * r)];
  },
  at = raw;
// once a pen was seen, and always on a phone, the pen draws and fingers move the scan. Whatever touches while the pen is at the glass is the palm: it does nothing, for as long as it lies there, and what it had begun just before is put back
const pens = {
    at: -1e9,
    up: -1e9,
    down: false,
    held: false,
    force: false,
    near: false,
    air: false,
    pressure: LS.getItem('sa-pressure') !== '0',
  },
  fingers = { draw: false, palms: new Set(), from: null },
  byPen = () => small || pens.at > 0,
  penHere = () => pens.down || performance.now() - pens.at < 600;
// how wide the pen paints at this pressure: a quarter of the brush at the lightest touch, all of it at four fifths of full pressure. A pen that tells no pressure (it always says one half), a mouse and a finger paint the brush as it is
const thick = p =>
  pens.pressure && pens.force && p && p.pointerType === 'pen' && p.pressure > 0
    ? clamp(Math.round(brush * (0.25 + 0.75 * Math.min(1, p.pressure * 1.25))), 1, 200)
    : brush;
// the width in hand: that of the stroke being drawn, else the brush. upTo: it is the most the pen can paint, for its pressure decides
const nib = () => (act && act.was && act.d) || brush,
  upTo = () => pens.near && pens.pressure && pens.force && !act;
// Chrome on Android gives the pen's button no number of its own: it comes as a plain touch (ui/events/android/event_flags_android.cc). But a pen that hovers has no button at all, unless its own is held. So it is read there; 2 and 5 are what the standard names
const byButton = e => e.pointerType === 'pen' && (pens.held || e.button === 2 || e.button === 5 || !!(e.buttons & 34));
function penAt(e) {
  if (e.pointerType !== 'pen') return;
  if (pens.at < 0) document.body.classList.add('pen');
  pens.at = performance.now();
  pens.near = true;
  if (e.pressure > 0 && e.pressure !== 0.5) pens.force = true;
  if (small && fingers.draw) {
    fingers.draw = false;
    fingerShow();
    hear('The pen is here: it draws, and fingers only move the scan');
  }
}
function palmOff() {
  const lies = touches.size > 0,
    v = fingers.from;
  for (const i of touches.keys()) fingers.palms.add(i);
  touches.clear();
  fingers.from = null;
  if (act && act.pan) act = null;
  if (
    lies &&
    v &&
    performance.now() - v.t < 900 &&
    Math.hypot(ox - v.ox, oy - v.oy) < 36 * r &&
    Math.abs(Math.log(s / v.s)) < 0.12
  ) {
    s = v.s;
    ox = v.ox;
    oy = v.oy;
  }
}
function fingerShow() {
  $('fingb').classList.toggle('on', fingers.draw);
}
function penDown(e, field) {
  pens.down = true;
  palmOff();
  if (pens.force && e.pressure === 0) {
    pens.air = true;
    pens.held = true;
    m = at(e);
    return;
  }
  begin(e, field);
} // a button pressed in the air is no touch yet
function begin(e, field) {
  if (film.up && film.bare) filmBare(false);
  if (small) for (const i of ['key', 'lay', 'dep', 'pls', 'help', 'addm', 'pal']) if (isOpen(i)) win(i, 0);
  down(e, field);
  if (act) {
    act.side = m[2];
    act.pid = e.pointerId;
    act.room = innerWidth;
  }
}
function bindHand(c) {
c.onpointerdown = e => {
  const field = !small && inField(document.activeElement);
  if (document.activeElement !== document.body) document.activeElement.blur();
  sheet('');
  if (e.pointerType === 'pen' || (e.pointerType === 'touch' && byPen())) {
    try {
      c.setPointerCapture(e.pointerId);
    } catch {}
    if (e.pointerType === 'pen') {
      penAt(e);
      m = at(e);
      return penDown(e, field);
    }
    if (penHere()) {
      fingers.palms.add(e.pointerId);
      return;
    }
    if (act) return;
    if (!touches.size) fingers.from = { s, ox, oy, t: performance.now() };
    const p = at(e);
    if (pickOn && small) {
      m = p;
      pickAt();
      m = null;
      return;
    }
    if (!fingers.draw) {
      act = { pan: [p[0], p[1], ox, oy], pid: e.pointerId, tap: p };
      return;
    }
    m = p;
    begin(e, field);
    if (act) {
      act.touch = true;
      act.t0 = performance.now();
    } else m = null;
    return;
  }
  m = at(e);
  c.setPointerCapture(e.pointerId);
  if (act) return;
  if (film.up && film.bare && (e.button === 0 || e.button === 2)) filmBare(false);
  try {
    down(e, field);
  } finally {
    if (act) {
      act.side = m[2];
      act.pid = e.pointerId;
    }
  }
};
}
function down(e, field) {
  acted();
  if (pickOn && e.button === 0) return pickAt();
  if (e.button === 1) {
    e.preventDefault();
    act = { pan: [m[0], m[1], ox, oy] };
    return;
  }
  if (Views.focusClick(e)) return;
  if (!small && !e.altKey && mode === 'hand') return Views.pan();
  if (Views.vertical()) return Views.down(e, field);
  if (Views.bare()) return Views.pan();
  if (e.altKey && e.button === 0) {
    const [y, x] = vox(),
      a = y + B.y0,
      b = x + B.x0,
      M = marks.get(Z()),
      f = live()
        .filter(q => {
          const t = shown(q) && M.by.get(q.id),
            v = t && t.get((a >> 6) + ',' + (b >> 6));
          return (v && v.a[(a & 63) * T + (b & 63)]) || (t !== false && farAt(q.id, a, b) !== undefined);
        })
        .pop();
    if (f) pick(f.id);
    return;
  }
  if (!small && e.pointerType === 'touch' && mode !== 'ruler' && !(sel && get(sel))) {
    act = { pan: [m[0], m[1], ox, oy] };
    return;
  }
  if (e.button !== 0 && e.button !== 2 && e.button !== 5) return;
  if (['move', 'fill', 'cut'].includes(mode) && !room()) return;
  if (mode === 'move' && e.button === 0) {
    if (sel && get(sel) && get(sel).locked) note = get(sel).name + ' is locked: unlock it first';
    else if (marks.get(Z())?.ok) movePatch();
    return draw();
  }
  if (mode === 'fill' && e.button === 0) {
    if (marks.get(Z())?.ok && !hide) fill();
    return;
  }
  if (mode === 'cut' && e.button === 0) {
    if (marks.get(Z())?.ok) detach();
    return;
  }
  if (mode === 'ruler') {
    if (e.button === 0) {
      const p = cont();
      ruler = { a: p, b: p, z: Z() };
      act = { rule: 1 };
      hear('');
      win('rul', 0);
    } else shut();
    return draw();
  }
  if (!room()) return;
  const q = sel && get(sel);
  if (!q) {
    if (small) hear('Nothing is picked to paint into', { keep: true, act: ['New wrap', newWrap] });
    else note = 'Nothing is picked: press N for a new wrap, or click one in the list';
    return draw();
  }
  if (q.locked) {
    note = q.name + ' is locked: unlock it first';
    return draw();
  }
  if (!q.visible) {
    note = q.name + ' is hidden: show it first';
    return draw();
  }
  if (small && hide) {
    hear('Your marks are off, so nothing can be painted', { keep: true, act: ['Show them', setOff] });
    return draw();
  }
  if (small && !marks.get(Z())?.ok) {
    note = notCome();
    return draw();
  }
  if (hide || !marks.get(Z())?.ok) return;
  if (gone(...vox())) {
    note = gone(...vox());
    return draw();
  }
  hear('');
  const rub = byButton(e);
  act = {
    field,
    id: sel,
    on: e.button !== 2 && mode !== 'erase' && !rub ? 1 : 0,
    erase: e.button === 2 || mode === 'erase' || rub,
    was: {},
    path: [],
    at: e.shiftKey && lastAt && lastAt[0] === Z() && lastAt[1] === sel ? lastAt[2] : null,
    did: false,
  };
  dab(e);
  draw();
}
function bindMotion(c) {
c.onpointermove = e => {
  turned();
  if (e.pointerType !== 'pen') pens.near = false;
  if (act && act.pid !== undefined && e.pointerId !== act.pid) return;
  if (byPen()) {
    if (e.pointerType === 'pen') {
      penAt(e);
      if (!pens.down) pens.held = !!e.buttons;
      else if (pens.air && !act && e.pressure > 0) {
        pens.air = false;
        m = at(e);
        begin(e, false);
        if (act) act.air = true;
        return;
      } else if (act && act.air && e.pressure === 0) {
        lift();
        pens.air = true;
      }
      if (pens.air) {
        m = at(e);
        return draw();
      }
    } else if (e.pointerType === 'touch' && !act) return;
  }
  if (act?.plane) {
    for (const p of e.getCoalescedEvents?.().length ? e.getCoalescedEvents() : [e]) { m = at(p); Views.dab(p); }
  } else if (act && act.was)
    for (const p of e.getCoalescedEvents?.().length ? e.getCoalescedEvents() : [e]) {
      m = at(p);
      dab(p);
    }
  else {
    m = at(e);
    if (act && act.rule) {
      ruler.b = cont();
    } else if (act && act.pan) {
      ox = act.pan[2] + m[0] - act.pan[0];
      oy = act.pan[3] + m[1] - act.pan[1];
      Views.navigate();
    }
  }
  draw();
};
c.onpointerup = c.onpointercancel = e => {
  if (e && e.pointerType === 'pen') {
    penAt(e);
    pens.down = pens.air = pens.held = false;
    pens.up = pens.at;
  }
  if (act && e && act.pid !== undefined && e.pointerId !== act.pid) return;
  if (byPen() && e && e.pointerType === 'touch') {
    fingers.palms.delete(e.pointerId);
    if (
      act &&
      act.tap &&
      e.type === 'pointerup' &&
      performance.now() - fingers.from?.t < 350 &&
      pens.at < 0 &&
      Math.hypot(...[0, 1].map(i => raw(e)[i] - act.tap[i])) < 9 * r
    )
      hear('The pen draws, a finger moves the scan. To draw with a finger, switch on Finger below');
  }
  if (act && act.pan) act = null;
  else if (act && act.rule) {
    act = null;
    if (vx(ruler.a, ruler.b) < 0.5) shut();
    else {
      draw();
      profile();
    }
  } else lift();
};
c.onlostpointercapture = e => {
  if (e && e.pointerType === 'pen') {
    pens.down = pens.air = pens.held = false;
  }
  if (act && e && act.pid === e.pointerId) {
    if (act.pan) act = null;
    else lift();
  }
};
c.onpointerleave = e => {
  if (e && e.pointerType === 'pen' && !pens.down) pens.held = false;
  if (!act) {
    m = null;
    draw();
  }
};
c.oncontextmenu = e => e.preventDefault();
c.onauxclick = e => e.preventDefault();

{
  const f = touches;
  let q = null;
  const two = () => {
    const [a, b] = [...f.values()],
      o = null,
      x = (a[0] + b[0]) / 2,
      y = (a[1] + b[1]) / 2,
      l = o && x < o.w && y < o.h;
    return [Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, l ? x - o.dx : x, l ? y - o.dy : y];
  };
  c.addEventListener('pointerdown', e => {
    if (e.pointerType === 'touch' && !fingers.palms.has(e.pointerId)) {
      f.set(e.pointerId, raw(e));
      if (f.size === 2) {
        if (small && act && act.was && performance.now() - act.t0 > 600) lift();
        else dropStroke();
        act = null;
        q = two();
      } /* only a stroke that has just begun is taken back */
    }
  });
  c.addEventListener('pointermove', e => {
    if (!f.has(e.pointerId)) return;
    f.set(e.pointerId, raw(e));
    if (f.size === 2 && q) {
      act = null;
      const n = two();
      ox += n[1] - q[1];
      oy += n[2] - q[2];
      zoom((s * n[0]) / q[0], n[1], n[2]);
      q = n;
    }
  });
  for (const t of ['pointerup', 'pointercancel'])
    c.addEventListener(t, e => {
      f.delete(e.pointerId);
      fingers.palms.delete(e.pointerId);
      q = null;
      if (!f.size) fingers.from = null;
      if (byPen() && f.size === 1 && !act && !penHere()) {
        const [i, p] = [...f][0];
        act = { pan: [p[0], p[1], ox, oy], pid: i };
      }
    });
} // two fingers on a phone
c.addEventListener(
  'wheel',
  e => {
    e.preventDefault();
    const p = at(e);
    if (act) return;
    // Some mice send a horizontal wheel event while Shift is held.
    if (!small && e.shiftKey) return Views.step(Math.sign(e.deltaY || e.deltaX));
    if (!e.deltaY) return;
    zoom(s * Math.exp(-clamp(e.deltaY * (e.deltaMode ? 16 : 1), -200, 200) * 0.002), p[0], p[1]);
  },
  { passive: false },
);
}
const touches = new Map();
function attachHand(canvas) {
  bindHand(canvas);
  bindMotion(canvas);
}
attachHand(c);
const setBrush = v => {
    brush = clamp(Math.round(v) || 1, 1, 200);
    $('brs').value = brush;
    $('br').value = N(brush);
    brushed = performance.now();
    if (small) setTimeout(draw, 1600);
    draw();
  },
  setLens = () => {
    lens = !lens;
    $('lens').classList.toggle('on', lens);
    draw();
  },
  setGhost = () => {
    ghost = !ghost;
    $('ghost').classList.toggle('on', ghost);
    draw();
  },
  setOff = () => {
    off = !off;
    hide = off;
    $('marksb').classList.toggle('on', !off);
    if (off) hear('Your marks are off', { keep: true, act: ['Show them', setOff] });
    else hear('');
    draw();
  };
$('br').onchange = e => setBrush(+e.target.value / B.f);
$('brs').oninput = e => setBrush(+e.target.value);

const dropStroke = () => {
  if (act?.plane) return Views.finish(true);
  if (!act || !act.was) return;
  const t = marks.get(Z()).by.get(act.id);
  for (const n in act.was) act.was[n] === EMPTY ? t.delete(n) : t.set(n, tile(unpack(act.was[n])));
}; // the first of two fingers had begun to paint: that was no stroke
