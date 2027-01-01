// Windows, buttons, keys, and the page's layout.
'use strict';

// ---- windows: one kind. The head moves them, and each opens again where it was left
let brushed = -1e9;
const WINS = {
    dep: ['m'],
    key: ['k', 'keyb'],
    lay: ['l', 'layb'],
    pls: ['l', 'plb'],
    fil: ['l', 'expb'],
    addm: ['l', 'addb'],
    pal: ['l'],
    help: ['m', 'keys'],
    pair: ['m', 'pairb'],
    rul: ['f'],
    wid: ['f'],
  },
  wat = JSON.parse(LS.getItem('sa-windows') || '{}'),
  isOpen = i => $(i).style.display === 'block';
const toFront = i => {
  for (const o in WINS) $(o).classList.toggle('front', o === i);
};
function win(i, on, by) {
  const e = $(i),
    [k, b] = WINS[i];
  e.style.display = on ? 'block' : 'none';
  if (on && i === 'lay') globalThis.Overlay?.onOpen();
  if (on) toFront(i);
  if (b) $(b).classList.toggle('on', !!on);
  draw();
  if (!on) return;
  if (small && k !== 'f') e.scrollTop = 0;
  if (small && !['pal', 'addm', 'wid'].includes(i)) for (const v of ['tools', 'list']) document.body.classList.remove(v);
  if (on)
    for (const o in WINS)
      if (o !== i && isOpen(o) && (small || k !== 'f' || WINS[o][0] === 'f')) {
        win(o, 0);
      }
  if (k === 'm' || small) return;
  const w = e.offsetWidth,
    h = e.offsetHeight,
    L = $('workspace').getBoundingClientRect().left,
    low = innerHeight - $('bar').offsetHeight,
    p = wat[i],
    a = by && by.getBoundingClientRect();
  let x = L + 10,
    y = 10;
  if (k === 'k' && !p) {
    x = innerWidth - w - 10;
  } else if (k === 'f') {
    x = innerWidth - w - 10;
    y = low - h - 10;
  } else if (a) {
    x = a.left;
    y = a.top > innerHeight / 2 ? a.top - h - 8 : a.bottom + 6;
  } else if (p) [x, y] = p;
  put2(e, x, y);
}
const put2 = (e, x, y) => {
  e.style.left = clamp(x, 4, Math.max(4, innerWidth - e.offsetWidth - 4)) + 'px';
  e.style.top = clamp(y, 4, Math.max(4, innerHeight - Math.min(e.offsetHeight, innerHeight - 8) - 4)) + 'px';
};
for (const i in WINS) {
  const e = $(i),
    t = e.querySelector('h2');
  e.addEventListener('pointerdown', () => toFront(i), true);
  if (!t || i === 'pal' || i === 'addm') continue;
  let d = null;
  t.onpointerdown = v => {
    if (small || v.target.closest('button')) return;
    const b = e.getBoundingClientRect();
    e.style.transform = 'none';
    put2(e, b.left, b.top);
    d = [v.clientX - b.left, v.clientY - b.top];
    t.setPointerCapture(v.pointerId);
  };
  t.onpointermove = v => {
    if (d) put2(e, v.clientX - d[0], v.clientY - d[1]);
  };
  t.onpointerup = t.onpointercancel = () => {
    if (!d) return;
    d = null;
    if ('lk'.includes(WINS[i][0])) {
      const b = e.getBoundingClientRect();
      wat[i] = [b.left, b.top];
      LS.setItem('sa-windows', JSON.stringify(wat));
    }
  };
}
const winFlip = (i, by) => win(i, !isOpen(i), by),
  keyRoom = () => (innerWidth >= 1400 ? 'wide' : 'narrow'),
  keyFlip = () => {
    winFlip('key');
    if (small) return;
    wat[keyRoom()] = isOpen('key');
    LS.setItem('sa-windows', JSON.stringify(wat));
  },
  escape1 = () => {
    if (ruler || mode === 'ruler') {
      shut();
      setMode('paint');
    } else {
      const o = ['pal', 'addm', 'help', 'pair', 'wid', 'lay', 'pls', 'fil'].find(isOpen);
      if (o) win(o, 0);
      else if (small) sheet('');
      else setMode('paint');
    }
  }; // Esc closes the measure and goes back to painting: the next drag paints
$('keyb').onclick = $('keyx').onclick = keyFlip;
$('layb').onclick = $('layx').onclick = () => winFlip('lay');
$('plb').onclick = $('plx').onclick = () => winFlip('pls');
$('marksb').onclick = setOff;
$('tone0').onclick = () => {
  $('bri').value = 0;
  $('con').value = 130;
  retone();
};
const sheet = n => {
    for (const v of ['tools', 'list']) document.body.classList.toggle(v, v === n);
    if (small) {
      $('card').classList.remove('more');
      $('moreb').querySelector('span').textContent = 'More';
      if (n === 'list') tree();
      if (n) for (const i in WINS) if (isOpen(i) && i !== 'rul') win(i, 0);
      draw();
    }
  },
  foldSet = (v, once) => {
    folded = v;
    document.body.classList.toggle('fold', v);
    $('rlist').classList.toggle('on', !v);
    if (!once) LS.setItem('sa-fold', v ? '1' : '0');
    size();
  },
  foldFlip = () => {
    if (!small) foldSet(!folded);
  };
$('foldb').onclick = () => (small ? sheet('') : foldSet(true));
$('rlist').onclick = foldFlip;
$('undo1').onclick = $('undo2').onclick = () => undo();
$('redo1').onclick = $('redo2').onclick = () => redo();
$('hop1').onclick = () => hop(-1);
$('hop2').onclick = () => hop(1);
const stepBy = d => show(k + d * ST());
$('pq').onclick = () => stepBy(-1);
$('pe').onclick = () => stepBy(1);
$('msgx').onclick = () => hear('');
$('gsgo').onclick = () => {
  if (guess) go(guess.z);
};
$('drop').onclick = () => {
  guess = null;
  note = 'Suggestion dropped';
  draw();
};
for (const [i, y, x] of [
  ['gl', 0, -1],
  ['gr', 0, 1],
  ['gu', -1, 0],
  ['gd', 1, 0],
])
  $(i).onclick = () => {
    if (guess && guess.z === Z()) nudge(y, x);
  };
$('fingb').onclick = () => {
  fingers.draw = !fingers.draw;
  fingerShow();
  note = fingers.draw ? 'One finger draws now, two move and zoom' : 'Fingers only move and zoom. The pen draws';
};
$('ppaint').onclick = () => {
  sheet('');
  setMode('paint');
  if (!(sel && get(sel))) hear('Pick a structure to paint, or make a new wrap', { act: ['Show the list', () => sheet('list')] });
};
$('perase').onclick = () => {
  sheet('');
  setMode('erase');
};
$('pbr').onclick = () => {
  sheet('');
  winFlip('key');
};
$('pz').onclick = () => {
  sheet('');
  depShow();
};
$('depx').onclick = () => win('dep', 0);
$('pzn').onchange = e => go(G(Math.round(+e.target.value)));
$('pzr').oninput = e => show(+e.target.value);
$('phop1').onclick = () => hop(-1);
$('phop2').onclick = () => hop(1);
$('pex').onclick = () => {
  $('ex').checked = !exam.has(Z());
  $('ex').onchange({ target: $('ex') });
  note = exam.has(Z()) ? 'This slice is called examined' : 'This slice is no longer called examined';
};
$('preg').onclick = () => {
  sheet('');
  region();
};
$('ppick').onclick = () => {
  sheet('');
  pickOn = true;
  hear('Tap the paint of the structure you want to pick', { keep: true });
};
$('prs').onclick = () => {
  pens.pressure = !pens.pressure;
  LS.setItem('sa-pressure', pens.pressure ? '1' : '0');
  $('prs').classList.toggle('on', pens.pressure);
  draw();
};
$('prs').classList.toggle('on', pens.pressure);
for (const [i, d] of [
  ['pm10', -10],
  ['pm1', -1],
  ['pp1', 1],
  ['pp10', 10],
])
  $(i).onclick = () => {
    $('step').value = Math.abs(d);
    onward.way = Math.sign(d);
    stepBy(onward.way);
  };
// the slice: typed in, on a slider, or the next marked one
function depShow() {
  win('dep', !isOpen('dep'));
}
// a tap on paint picks what it belongs to; a little beside it counts too
let pickOn = false;
function pickAt() {
  pickOn = false;
  const [y, x] = vox(),
    far = Math.min(40, Math.ceil((10 * r) / s));
  for (let d = 0; d <= far; d++)
    for (let i = -d; i <= d; i++)
      for (let j = -d; j <= d; j += Math.abs(i) === d ? 1 : 2 * d || 1) {
        const f = live()
          .filter(f => shown(f) && has(f.id, y + i, x + j))
          .pop();
        if (f) {
          pick(f.id);
          return hear(f.name + ' is picked');
        }
      }
  hear('There is no paint at that spot, so nothing was picked');
}
$('toolb').onclick = () => sheet(document.body.classList.contains('tools') ? '' : 'tools');
$('chip').onclick = () => sheet(document.body.classList.contains('list') ? '' : 'list');
$('state2').onclick = () => {
  note = queue.length
    ? `${queue.length} change${queue.length > 1 ? 's wait' : ' waits'} in this browser for the link to the program. ${kept ? 'They stay here if you close the page, and go out by themselves' : 'The storage is full: keep this page open'}`
    : linked
      ? 'Everything is saved on the computer that runs the app'
      : 'Everything is saved. There is no link to the computer that runs the app just now';
};
// what can be made, each with what it means
const MEAN = {
  wrap: 'One turn of the roll, seen from its end: both layers of the sheet.',
  strip: 'A band you can see, but not yet what it belongs to.',
  unidentified: 'Something is there; you can\u2019t name it yet.',
  ply: 'One of the two layers of a sheet. The first makes the inner and the outer ply at once; P goes from one to the other.',
  'ply fragment': 'A broken or loose piece of a ply.',
  surface: 'The outer face of the sheet, as a fine line.',
  delamination: 'The two plies of one wrap coming apart.',
  'intra-wrap gap': 'A dark opening inside one wrap.',
  'inter-wrap gap': 'The space between two wraps.',
  'inter-wrap contact': 'Where two wraps touch.',
  fracture: 'A crack or tear through the material.',
  fold: 'Where the sheet bends over on itself.',
  compression: 'Where layers are pressed tight together.',
  boundary: 'The edge of the material, as a fine line.',
  'fiber direction': 'A short line along the fibers.',
  unknown: 'Something in this wrap you can\u2019t name yet.',
};
$('addb').onclick = () => {
  if (isOpen('addm')) return win('addm', 0);
  const p = $('addm'),
    q = sel && get(sel),
    w = q && (q.type === 'wrap' ? q : get(q.parents[0])),
    head = t => {
      const h = document.createElement('h3');
      h.textContent = t;
      p.append(h);
    };
  p.textContent = '';
  const row = (type, name, col) => {
    const e = document.createElement('div'),
      b = document.createElement('b'),
      n = document.createElement('span'),
      s0 = document.createElement('small');
    e.className = 'ad' + (type in KIND && !w ? ' need' : '');
    me(e, col);
    n.textContent = name;
    s0.textContent = finger(MEAN[type]);
    e.append(b, n, s0);
    e.onclick = () => {
      win('addm', 0);
      sheet('');
      make(type);
    };
    p.append(e);
  };
  head('On its own');
  row('strip', 'Strip', '#9aa0ae');
  row('unidentified', 'Unidentified', '#9aa0ae');
  head(w ? 'Part of ' + w.name : 'Part of a wrap: pick the wrap first');
  for (const i in KIND) row(i, KIND[i], TINT[i][0]);
  win('addm', 1, $('addb'));
};
const HINT = {
  erase: n => `Eraser: takes away only from ${n}`,
  move: n => `Move patch: click a patch of another structure, and it goes over to ${n}`,
  fill: n => `Fill: click inside a closed outline of ${n}`,
  cut: () => 'Split off: click a patch, and it becomes a structure of its own',
  ruler: () => 'Ruler: drag a line across a strip. Esc closes it',
};
const setMode = v => {
    mode = v;
    globalThis.Views?.target(false);
    for (const [i, n] of [
      ['mhand', 'hand'],
      ['mpaint', 'paint'],
      ['merase', 'erase'],
      ['mmove', 'move'],
      ['mrule', 'ruler'],
      ['mcut', 'cut'],
      ['mfill', 'fill'],
      ['ppaint', 'paint'],
      ['perase', 'erase'],
    ])
      $(i).classList.toggle('on', n === v);
    draw();
  },
  flipMode = v => {
    setMode(v === mode ? 'paint' : v);
    if (mode !== 'paint' && HINT[mode]) {
      const q = sel && get(sel);
      note =
        q || mode === 'cut' || mode === 'ruler'
          ? HINT[mode](q ? q.name : '')
          : 'First pick a structure in the list, or press N for a new wrap';
    }
  };
for (const [i, v] of [
  ['merase', 'erase'],
  ['mmove', 'move'],
  ['mrule', 'ruler'],
  ['mcut', 'cut'],
  ['mfill', 'fill'],
])
  $(i).onclick = () => {
    flipMode(v);
    sheet('');
  };
$('mhand').onclick = () => { setMode('hand'); sheet(''); };
$('mpaint').onclick = () => {
  setMode(mode === 'paint' ? 'hand' : 'paint');
  sheet('');
};
$('split').onclick = () => Views.compare();
$('rulx').onclick = () => {
  shut();
  setMode('paint');
};
$('keys').onclick = $('helpx').onclick = () => help();
$('ruls').onclick = squareRuler;
$('yes').onclick = accept;
$('yeson').onclick = () => onward(true);
for (const [i, f] of [
  ['fol', follow],
  ['sug', suggest],
  ['cop', copyHere],
])
  $(i).onclick = () => {
    sheet('');
    return $(i).why ? hear($(i).why) : f();
  };
$('join').onclick = join;
$('into').onchange = disarm;
$('wide').onclick = widthsOf;
if ($('expb')) $('expb').onclick = () => $('filb')?.click();
if ($('cutb')) $('cutb').onclick = () => (Views.toggle());
if ($('moretools') && $('moremenu')) {
  const mm = $('moremenu'),
    mb = $('moretools');
  const closeMore = () => {
    mm.classList.remove('on');
    mb.classList.remove('on');
  };
  mb.onclick = e => {
    e.stopPropagation();
    const on = !mm.classList.contains('on');
    if (on) {
      const b = mb.getBoundingClientRect();
      mm.style.left = b.right + 6 + 'px';
      mm.style.top = Math.max(8, Math.min(innerHeight - 310, b.top - 180)) + 'px';
      mm.classList.add('on');
      mb.classList.add('on');
    } else closeMore();
  };
  mm.addEventListener('click', () => setTimeout(closeMore, 0));
  document.addEventListener('pointerdown', e => {
    if (mm.classList.contains('on') && !mm.contains(e.target) && !mb.contains(e.target)) closeMore();
  });
}
$('clash').onclick = clashes;
$('renum').onclick = renumberWraps;
$('widx').onclick = () => win('wid', 0);
$('reg').onclick = region;
$('rulk').onclick = () => {
  if (ruler) keepPlace([ruler.a, ruler.b]);
};
$('gn').oninput = $('go').oninput = () => draw();
$('pkeep').onclick = () => keepPlace();
$('plink').onclick = async () => {
  const t = link();
  try {
    await navigator.clipboard.writeText(t);
    note = 'Link copied';
  } catch {
    $('pnote').value = t;
    $('pnote').select?.();
    note = 'The link stands in the note box: copy it from there';
  }
  draw();
};
$('exp').onclick = () => {
  const a = document.createElement('a');
  a.href = A('/export/' + $('expf').value);
  a.download = '';
  a.click();
  note = 'Your marks are being saved as a file in Downloads';
  draw();
};
$('acts').onclick = e => {
  const b = $('acts').getBoundingClientRect(),
    z = Views.minZ() + ((e.clientX - b.left) / b.width) * (Views.maxZ() - Views.minZ() + 1),
    l = markedZ(true);
  if (l.length) go(l.reduce((a, b) => (Math.abs(b - z) < Math.abs(a - z) ? b : a)));
};
$('lock').onclick = () => edit(q => (q.locked = !q.locked));
$('lens').onclick = setLens;
$('ghost').onclick = setGhost;
$('mag').oninput = e => {
  mag = +e.target.value;
  draw();
};
$('bri').oninput = $('con').oninput = retone;
$('z').oninput = e => show(+e.target.value);
$('zn').onchange = e => go(G(Math.round(+e.target.value)));
$('ex').onchange = e => {
  e.target.checked ? exam.add(Z()) : exam.delete(Z());
  put({ event: 'examined', z: Z(), done: e.target.checked });
};
$('one').onclick = () => zoomMid(1);
$('all').onclick = fit;
$('all2').onclick = () => {
  sheet('');
  fit();
};
$('zi').onclick = () => zoomMid(s * 1.2);
$('zo').onclick = () => zoomMid(s / 1.2);
// a pressed button gives the keys back at once; a number field does as soon as a letter is typed
const inField = f => !!f && /^(INPUT|TEXTAREA|SELECT|OPTION)$/.test(f.tagName) && f.type !== 'range' && f.type !== 'checkbox';
document.addEventListener('pointerup', e => {
  const b = e.target.closest?.('button,input[type=range],input[type=checkbox]');
  if (b) setTimeout(() => b.blur());
});
document.addEventListener('change', e => {
  if (e.target.tagName === 'SELECT') setTimeout(() => e.target.blur(), 60);
});
document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && e.target.tagName === 'INPUT') e.target.blur();
});
document.addEventListener(
  'pointerdown',
  e => {
    for (const i of ['pal', 'addm']) if (isOpen(i) && !e.target.closest?.('#' + i + ',#sw,#addb')) win(i, 0);
  },
  true,
);
// what a button does, in words: after a moment under the pointer
{
  const t = $('tip');
  let w = 0,
    on = null;
  const off = () => {
      clearTimeout(w);
      t.style.display = 'none';
    },
    show1 = b => {
      const [n, k, s0, need] = b.dataset.t.split('|'),
        why = (b.why || need || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
      t.innerHTML = `<b>${n}${k ? ` <kbd>${k}</kbd>` : ''}</b>${s0}${b.why || (b.id === 'mpaint' && !(sel && get(sel))) ? `<em>${why}</em>` : ''}`;
      t.style.display = 'block';
      const q = b.getBoundingClientRect(),
        w = t.offsetWidth,
        h = t.offsetHeight,
        rail = b.closest('#rail'),
        x = rail ? q.right + 8 : clamp(q.left + q.width / 2 - w / 2, 6, innerWidth - w - 6),
        y = rail ? q.top : q.top > innerHeight / 2 ? q.top - h - 8 : q.bottom + 8;
      t.style.left = x + 'px';
      t.style.top = clamp(y, 6, innerHeight - h - 6) + 'px';
    };
  document.addEventListener('pointerover', e => {
    const b = e.target.closest?.('[data-t]');
    if (b === on) return;
    on = b;
    off();
    if (b && e.pointerType === 'mouse') w = setTimeout(() => show1(b), 450);
  });
  document.addEventListener('pointerdown', off, true);
  document.addEventListener('keydown', off, true);
}
// ---- the shelf lies over the page and leaves the drawing as it is. It is open again after the page loaded itself anew
// another scan, or another size of this one: what isn't saved goes first, the place is kept, then the page is loaded anew with it
async function openScan(to) {
  for (let i = 0; i < 30 && (sending || queue.length); i++) await new Promise(q => setTimeout(q, 100));
  keepView();
  SS.setItem('sa-scan', to);
  LS.setItem('sa-scan', to);
  SS.removeItem('sa-scr');
  globalThis.history?.replaceState(null, '', location.pathname);
  location.reload();
}
// where one left off, for each scan its own, in full-size voxels, so that it holds at any size
function keepView() {
  if (!B) return;
  const w = { brush, step: $('step').value, sel, wins: ['lay', 'pls'].filter(isOpen) },
    [y, x] = ctr(),
    v = JSON.stringify({ at: [N(Z()), y * B.f, x * B.f], zoom: s / B.f, ...w });
  SS.setItem(own('sa-view-whole'), v);
  LS.setItem(own('sa-last-place'), v);
}
// what waited unsaved for another scan when it was left goes out from here, each line to its own scan's address; a line sent twice is kept once
async function leftOver() {
  for (let i = 0; i < (LS.length || 0); i++) {
    const k = LS.key?.(i) || '',
      to = k.startsWith('sa-queue:') ? k.slice(12) : '';
    if (!to || to === SCAN) continue;
    let l = [];
    try {
      l = JSON.parse(LS.getItem(k));
    } catch {}
    for (const e of l) {
      const a = await fetch(`in/${to}@${e.level || 0}/save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...e, page: PAGE }),
      }).catch(() => null);
      if (!a || !a.ok) break;
      LS.setItem(k, JSON.stringify(JSON.parse(LS.getItem(k) || '[]').filter(q => q.op !== e.op)));
    }
  }
}
let scrOn = false;
const shelf = async () => {
  if (scrOn || act) return;
  scrOn = true;
  hide = false;
  sheet('');
  document.body.classList.add('scr');
  keepView();
  SS.setItem('sa-scr', '1');
  if (location.hash) globalThis.history?.replaceState(null, '', location.pathname);
  /* else a reload here would follow the old address back to the drawing */ await Shelf.open($('shelf'), to => {
    if (to) return openScan(to);
    scrOn = false;
    document.body.classList.remove('scr');
    SS.removeItem('sa-scr');
    draw();
  });
};
$('scb').onclick = () => shelf();
onkeydown = e => {
  if (scrOn) return Shelf.key(e);
  if (!B) return;
  if (film.run) {
    filmStop();
    e.preventDefault();
    return;
  }
  if (film.up && e.key === 'Escape') return filmShut();
  acted();
  const f = document.activeElement;
  if (inField(f)) {
    if (f.tagName === 'OPTION') return;
    if (e.key === 'Escape') f.blur();
    else if ((f.type === 'number' || f.tagName === 'SELECT') && !e.ctrlKey && /^[a-z?[\]\\ ]$/i.test(e.key)) f.blur();
    else return;
  }
  const q = e.key.toLowerCase(),
    st = ST();
  if (e.ctrlKey || e.metaKey) {
    if (q === 'z') {
      e.preventDefault();
      e.shiftKey ? redo() : undo();
    } else if (q === 'y') {
      e.preventDefault();
      redo();
    }
    return;
  }
  if (guess && guess.z === Z() && q.startsWith('arrow')) {
    const d = e.shiftKey ? 10 : 1;
    nudge(q === 'arrowup' ? -d : q === 'arrowdown' ? d : 0, q === 'arrowleft' ? -d : q === 'arrowright' ? d : 0);
  } else if (q === ' ') {
    hide = true;
    draw();
  } else if (q === 'w') setBrush(brush + 1);
  else if (q === 's') setBrush(brush - 1);
  else if (act) return;
  else if (q === 'q') Views.step(-st);
  else if (q === 'e') Views.step(st);
  else if (q === 'arrowleft') {
    ox += 90;
    Views.navigate();
    draw();
  } else if (q === 'arrowright') {
    ox -= 90;
    Views.navigate();
    draw();
  } else if (q === 'arrowup') {
    oy += 90;
    Views.navigate();
    draw();
  } else if (q === 'arrowdown') {
    oy -= 90;
    Views.navigate();
    draw();
  } else if (e.repeat) return;
  else if (q === 'm') setLens();
  else if (q === '?') help();
  else if (q === 'escape' && guess) {
    guess = null;
    note = 'Suggestion dropped';
    draw();
  } else if (q === 'escape' && !guess) escape1();
  else if (q === '\\') foldFlip();
  else if (q === 'u') suggest();
  else if (q === 'f') e.shiftKey ? onward(false) : follow();
  else if (q === '.') flipMode(mode === 'fill' ? 'paint' : 'fill');
  else if (q === 'i') copyHere();
  else if (q === 'o') setOff();
  else if (q === 'y') e.shiftKey ? onward(true) : accept();
  else if (q === 'd') flipMode(mode === 'cut' ? 'paint' : 'cut');
  else if (q === 'j') region();
  else if (q === 'a' && !small) setMode('hand');
  else if (q === 'b') setMode('paint');
  else if (q === 'r') flipMode(mode === 'ruler' ? 'paint' : 'ruler');
  else if (q === 'v') Views.compare();
  else if (q === 'h') Views.pin();
  else if (q === 'l') keepPlace();
  else if (q === '[') hop(-1);
  else if (q === ']') hop(1);
  else if (q === 'x') flipMode(mode === 'erase' ? 'paint' : 'erase');
  else if (q === 't') flipMode(mode === 'move' ? 'paint' : 'move');
  else if (q === 'p') nextPly();
  else if (q === 'k') keyFlip();
  else if (q === 'g') setGhost();
  else if (q === 'n') newWrap();
  else if (q === 'c') Views.toggle();
  else if (q === '0') fit();
  else if (q === '1') m ? zoom(1, m[0], m[1]) : zoomMid(1);
  else return;
  e.preventDefault();
};
onkeyup = e => {
  if (e.key === ' ') {
    hide = off;
    draw();
  }
};
onblur = () => {
  hide = off;
  filmStop();
  pens.down = pens.air = pens.held = false;
  if (act) lift();
  draw();
};
let small = false;
const coarse = () => !!globalThis.matchMedia?.('(pointer:coarse)').matches; // the phone's layout goes by the screen and the pointer alone: narrow, or low and touched
// the phone turned while something was drawn: that ends where it was
function turned() {
  if (small && act && act.room && act.room !== innerWidth) lift();
}
function size() {
  r = devicePixelRatio || 1;
  const was = small;
  small = innerWidth <= 700 || (coarse() && Math.min(innerWidth, innerHeight) <= 600);
  const flat = small && innerWidth > innerHeight;
  document.body.classList.toggle('small', small);
  document.body.classList.toggle('flat', flat);
  if (was !== small && B) {
    setMode('paint');
  }
  if (small) { Views.phone(); return sizePhone(flat); }
  Views.layout();
} // the middle of the picture stays the middle
function fitCanvas(L, up, w, h) {
  filmPlace(L, up, w, h);
  const w0 = W,
    h0 = H;
  c.style.top = up + 'px';
  c.style.left = small ? L + 'px' : '';
  W = Math.round(w * r);
  H = Math.round(h * r);
  if (W !== w0 || H !== h0) {
    c.width = W;
    c.height = H;
    c.style.width = w + 'px';
    c.style.height = h + 'px';
    if (w0) {
      ox += Math.round((W - w0) / 2);
      oy += Math.round((H - h0) / 2);
    }
  }
  draw();
}
function sizePhone(flat) {
  const typing = document.body.classList.contains('typing');
  if (flat) {
    const L = typing ? 0 : $('pt').offsetWidth,
      R = typing ? 0 : $('pd').offsetWidth;
    return fitCanvas(L, 0, Math.max(60, innerWidth - L - R), innerHeight);
  }
  const up = $('top').offsetHeight,
    low = typing ? 0 : $('pb').offsetHeight;
  fitCanvas(0, up, innerWidth, Math.max(60, innerHeight - up - low));
}
onresize = () => {
  turned();
  size();
  for (const i in WINS)
    if (isOpen(i) && WINS[i][0] !== 'm' && !small) put2($(i), parseFloat($(i).style.left) || 0, parseFloat($(i).style.top) || 0);
};
if (globalThis.ResizeObserver) {
  const o = new ResizeObserver(() => {
    if (B) size();
  });
  o.observe($('bar'));
  o.observe($('side'));
  o.observe($('pb'));
}
document.addEventListener('focusin', e => {
  if (small && inField(e.target) && e.target.tagName !== 'SELECT') {
    document.body.classList.add('typing');
    size();
  }
});
document.addEventListener('focusout', () =>
  setTimeout(() => {
    if (!inField(document.activeElement) && document.body.classList.contains('typing')) {
      document.body.classList.remove('typing');
      size();
    }
  }, 350),
);
// nothing takes a stroke away: no menu by a long press, no marking of text
// after a quick flick over the scan Chrome takes the next tap, wherever it comes, for the one that stops the gliding, and gives it to nobody. Nothing glides here, so the scan's touches never become a gesture of Chrome's
c.addEventListener(
  'touchstart',
  e => {
    if (small && e.cancelable) e.preventDefault();
  },
  { passive: false },
);
{
  const hands = new Set(),
    lie = new Set(),
    end = e => lie.delete(e.pointerId);
  for (const t of ['pointerdown', 'click'])
    document.addEventListener(
      t,
      e => {
        if (!small) return;
        if (t === 'pointerdown' && e.pointerType === 'pen' && e.target === c) for (const i of lie) hands.add(i);
        if (e.pointerType !== 'touch' || e.target === c) return;
        if (t === 'pointerdown') {
          lie.add(e.pointerId);
          if (pens.down) hands.add(e.pointerId);
        } else if (hands.delete(e.pointerId)) {
          e.stopPropagation();
          e.preventDefault();
        }
      },
      true,
    );
  for (const t of ['pointerup', 'pointercancel']) document.addEventListener(t, end, true);
} // a hand that lies on the buttons while the pen draws presses none, also when it lifts later. A touch that begins once the pen has lifted is a finger: it counts at once
document.addEventListener('contextmenu', e => {
  if (small && !inField(e.target)) e.preventDefault();
});
