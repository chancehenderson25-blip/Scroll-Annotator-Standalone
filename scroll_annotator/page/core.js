// What every other file uses: the browser's own store, which scan is open, what the page has to say, and saving.
'use strict';

// the browser's own store. It can be full, shut or thrown away: nothing here falls over it, and setItem says whether it was kept
const boxed = f => ({
    getItem: k => {
      try {
        return f().getItem(k);
      } catch {
        return null;
      }
    },
    setItem: (k, v) => {
      try {
        f().setItem(k, v);
        return true;
      } catch {
        return false;
      }
    },
    removeItem: k => {
      try {
        f().removeItem(k);
      } catch {}
    },
    key: i => {
      try {
        return f().key(i);
      } catch {
        return null;
      }
    },
    get length() {
      try {
        return f().length;
      } catch {
        return 0;
      }
    },
  }),
  LS = boxed(() => localStorage),
  SS = boxed(() => sessionStorage);
const $ = i => document.getElementById(i),

  T = 64,
  F = 256;
// which scan this page is open on. It stays so until the page is loaded anew, and every request, link and saved line names it. Empty: none yet, and the shelf opens
const [SCAN, ASKED] = (() => {
  const h = new URLSearchParams((location.hash || '').slice(1)),
    q = /^([\w-]+)(?:@(\d))?$/.exec(h.get('scan') || SS.getItem('sa-scan') || LS.getItem('sa-scan') || '');
  return q ? [q[1], q[2]] : [''];
})();
let LV = ASKED ? '@' + ASKED : ''; // the size it is open at
const A = u => `in/${SCAN}${LV}${u}`,
  own = k => k + ':' + SCAN; // an address of this scan; a name in the browser's store of this scan
// inside, slices and voxels are counted in the size that is open; whatever is shown, linked or saved is in full-size ones, B.f times as many
const N = z => z * B.f,
  G = z => Math.floor(z / B.f),
  Nend = z => Math.min(N(z + 1), B.full ? B.full[0] : 1e9) - 1,
  mids = v => (v + 0.5) * B.f - 0.5,
  ST = () => Math.max(1, Math.round((+$('step').value || 1) / B.f));
const KIND = {
  ply: 'Ply',
  'ply fragment': 'Ply fragment',
  surface: 'Surface',
  delamination: 'Delamination',
  'intra-wrap gap': 'Intra-wrap gap',
  'inter-wrap gap': 'Inter-wrap gap',
  'inter-wrap contact': 'Inter-wrap contact',
  fracture: 'Fracture',
  fold: 'Fold',
  compression: 'Compression',
  boundary: 'Boundary',
  'fiber direction': 'Fiber direction',
  unknown: 'Unknown',
};
const TWO = new Set(['inter-wrap gap', 'inter-wrap contact']),
  COL = [
    '#19c8ff',
    '#ffb300',
    '#7ee081',
    '#ff6f91',
    '#b388ff',
    '#ffe14d',
    '#4dd0c1',
    '#ff8a50',
    '#9fb8ff',
    '#e57eff',
    '#c0e35c',
    '#ff5252',
  ];
let c = $('c'), g0 = c.getContext('2d'), g = g0,
  B,
  S = [],
  where = {},
  exam = new Set(),
  sel = null,
  k = 0,
  marks = new Map(),
  tiles = new Map(),
  want = [],
  flying = 0,
  lut = new Uint8Array(256),
  tone = 0,
  ox = 0,
  oy = 0,
  s = 1,
  W = 0,
  H = 0,
  r = 1,
  m = null,
  lens = false,
  ghost = true,
  hide = false,
  act = null,
  mode = 'paint',
  undos = [],
  redos = [],
  soft = 0,
  places = [],
  ruler = null,
  guess = null,
  lastAt = null,
  off = false,
  regions = [],
  seenZ = new Set(),
  brush = 6,
  mag = 4;
const get = i => S.find(q => q.id === i),
  live = () => S.filter(q => !q.removed),
  uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
  Z = () => B.z0 + k,
  clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const PAGE = uid(); // this open page: when another one saves, this one loads itself again before anybody can draw over it
// ---- what the page has to say: one place, over the foot of the scan. A word goes when its time is up, or when the slice, the picked structure or the tool is another
const FONT = 'Inter, "Segoe UI", system-ui',
  ic = n => `<svg viewBox="0 0 24 24"><use href="#i-${n}"/></svg>`,
  me = (e, c) => e.style.setProperty?.('--me', c);
let talk = null,
  folded = false;
Object.defineProperty(globalThis, 'note', { get: () => (talk ? talk.t : ''), set: t => hear(t), configurable: true }); // whatever is put in `note` is said
// on a phone there is no N and no left button: the same words, for a finger
const FINGER = [
    [/ with the left button/, () => (fingers.draw ? ' with one finger' : ' with the pen')],
    [/Press N for a new wrap, then paint along it/, 'Tap the name at the top to pick a structure or make a new wrap'],
    [/Press N for a new wrap/, 'Make a new wrap'],
    [/press N for a new wrap/, 'make a new wrap'],
    [/or with N for a new wrap/, 'or make a new wrap'],
    [/: P goes from one to the other/, ''],
    [/; P goes from one to the other/, ''],
    [/\. (.+) went from \d+% strength to \d+%, so that what lies in it can be seen/, '. $1 is fainter now'],
    [/ with Q and E/, ' with the arrows'],
    [/Shift it with the arrow keys, then Y/, 'Shift it with the arrows, then Keep'],
    [/^Y puts/, 'Keep puts'],
    [/Ctrl\+Z takes/, 'Undo takes'],
    [/\. Esc closes it/, ''],
    [/J again takes/, 'View examined takes'],
    [/\bClick\b/g, 'Tap'],
    [/\bclick\b/g, 'tap'],
  ],
  finger = t => (small ? FINGER.reduce((t, [a, b]) => t.replace(a, b), t) : t);
function hear(t, o = {}) {
  t = t && finger(t);
  if (small && t && guess && guess.z === Z() && !o.act && !o.bad) {
    if (!/^Shifted|^Shift it/.test(t)) guess.tip = t;
    talk = null;
    $('msg').className = 'pill';
    return draw();
  }
  talk = t ? { t, until: performance.now() + clamp(2600 + 55 * t.length, 4000, 12000), ...o } : null;
  $('msg').className = 'pill' + (talk ? ' on' : '') + (o.bad ? ' bad' : '');
  if (!talk) return;
  $('msgt').textContent = t;
  $('msga').style.display = o.act ? '' : 'none';
  if (o.act) {
    $('msga').textContent = o.act[0];
    $('msga').onclick = () => {
      hear('');
      o.act[1]();
    };
  }
}
const acted = () => {
  if (talk && talk.once) hear('');
}; // a word about the last thing done goes with the next one
function hearOld() {
  if (!talk) return;
  const at = [B && Z(), sel, mode].join();
  talk.at ??= at;
  if (talk.work && talk.work !== [Z(), undos.length].join()) return hear('');
  if (!talk.keep && (performance.now() > talk.until || talk.at !== at)) hear('');
}
// a button that asks once more before it does something large
const armed = {};
function arm(i, plain, again) {
  const b = $(i),
    end = () => {
      clearTimeout(armed[i]);
      delete armed[i];
      b.textContent = plain;
      b.classList.remove('arm');
    };
  if (armed[i]) {
    end();
    return true;
  }
  b.textContent = again;
  b.classList.add('arm');
  armed[i] = setTimeout(end, 4000);
  return false;
}
const disarm = () => {
  for (const [i, t] of [
    ['join', 'Join'],
    ['rm', 'Remove'],
  ]) {
    clearTimeout(armed[i]);
    delete armed[i];
    $(i).textContent = t;
    $(i).classList.remove('arm');
  }
};
const draw = () => {
  if (!draw.q) {
    draw.q = 1;
    requestAnimationFrame(() => {
      draw.q = 0;
      paint();
    });
  }
};
// ---- saving: every finished stroke at once, in order; what couldn't be sent waits here, through a closed page too. A line carries only the voxels it changed, so one that comes late covers nothing
const waiting = () => {
  try {
    return JSON.parse(LS.getItem(own('sa-queue')) || '[]');
  } catch {
    return [];
  }
};
let queue = waiting(),
  sending = false,
  cutOff = false,
  linked = true,
  kept = true,
  tight = false;
const sent = new Set(),
  lately = []; // tight: the store is full or shut. lately: what the program has just taken, for an answer that was on its way meanwhile
const pending = t0 => [...lately.filter(v => v[0] >= t0).map(v => v[1]), ...queue];
function put(e) {
  if (e.event === 'remove' || e.event === 'restore') {
    const q = knew.get(e.id);
    if (q) q.removed = e.event === 'remove';
  }
  queue.push(line(e));
  stash();
  if (cutOff) tellDown();
  send();
  return e;
}
// a line as the marks file keeps it: with its scan, in full-size voxels, and with the size it was made at when that is a smaller one
function line(e) {
  e.op = uid();
  e.at = new Date().toISOString();
  e.scan = SCAN;
  if (B.f === 1 || !('z' in e)) return e;
  e.z = N(e.z);
  e.level = B.level;
  if (e.path) e.path = e.path.map(([y, x, b]) => [mids(y), mids(x), b * B.f]);
  if (Array.isArray(e.at_vox)) e.at_vox = e.at_vox.map(mids);
  if (Array.isArray(e.from)) e.from = e.from.map(v => (typeof v === 'number' ? N(v) : v));
  if (e.shifted) e.shifted = e.shifted.map(v => v * B.f);
  return e;
}
// what another page of this browser keeps there stays. A piece of the room is held free: when the store fills up, the stroke that found it full still goes in there, and the next one isn't begun
function stash() {
  const mine = new Set(queue.map(e => e.op)),
    k = own('sa-queue'),
    t = JSON.stringify([...waiting().filter(e => !sent.has(e.op) && !mine.has(e.op)), ...queue]),
    go = () => LS.setItem(k, t) && LS.getItem(k) === t;
  kept = go();
  if (!kept) {
    tight = true;
    LS.removeItem('sa-room');
    kept = go();
  }
  if (!queue.length && (tight || !LS.getItem('sa-room'))) keepRoom();
  return kept;
}
function keepRoom() {
  tight = ![400000, 60000].some(n => (LS.getItem('sa-room') || '').length >= n || LS.setItem('sa-room', ' '.repeat(n)));
}
// may another mark be made? Not when it could be kept neither by the program nor here
function room() {
  if (!tight || !queue.length) return true;
  hear(
    `This browser\u2019s storage is full: ${queue.length} change${queue.length > 1 ? 's wait' : ' waits'} for the link, and one more couldn\u2019t be kept. Go on once they are sent`,
    { keep: true, bad: 1 },
  );
  draw();
  return false;
}
const saveTo = e => {
    const l = ['stroke', 'undo', 'examined'].includes(e.event) ? e.level || 0 : B.level || 0;
    return `in/${SCAN}@${l}/save`;
  },
  soon = ms => (globalThis.AbortSignal?.timeout ? { signal: AbortSignal.timeout(ms) } : undefined);
let wake = () => {};
const tellDown = () =>
  tell(
    `NOT SAVED: ${queue.length} change${queue.length > 1 ? 's wait' : ' waits'} in this browser. The page keeps trying; ` +
      (kept ? 'closing it loses nothing.' : 'its storage is full, so keep this page open.'),
    1,
  );
async function send() {
  if (sending) return;
  sending = true;
  while (queue.length) {
    if (!cutOff) tell('Saving');
    try {
      const e = queue[0],
        a = await fetch(saveTo(e), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ...e, page: PAGE }),
          ...soon(20000),
        });
      if (a.status === 409) {
        await aside(a);
        continue;
      }
      if (!a.ok) throw 0;
      queue.shift();
      sent.add(e.op);
      lately.push([performance.now(), e]);
      if (lately.length > 200) lately.shift();
      cutOff = false;
      stash();
      if (small && e.event === 'undo' && others()) freshen(G(e.z));
    } catch {
      cutOff = true;
      tellDown();
      await new Promise(q => {
        wake = q;
        setTimeout(q, 2000);
      });
    }
  }
  sending = false;
  tell('Saved');
}
// a line the program refuses is laid aside and not lost
async function aside(a) {
  const l = JSON.parse(LS.getItem(own('sa-aside')) || '[]');
  l.push(queue[0]);
  if (!LS.setItem(own('sa-aside'), JSON.stringify(l))) {
    LS.removeItem('sa-room');
    LS.setItem(own('sa-aside'), JSON.stringify(l));
  }
  sent.add(queue.shift().op);
  stash();
  let w = '';
  try {
    w = (await a.json()).why;
  } catch {}
  hear(`Not saved, but kept in this browser: ${w || 'the program refused it'}`, { keep: true, bad: 1 });
}
function tell(t, bad) {
  $('saved').textContent = bad ? 'Not saved' : t;
  $('stateu').setAttribute?.('href', bad ? '#i-alert' : '#i-ok');
  $('state').className = bad ? 'bad' : t === 'Saving' ? 'busy' : '';
  $('state2').className = 'q ' + (bad ? (tight ? 'bad' : 'wait') : t === 'Saving' ? 'busy' : '');
  $('st2').textContent = bad
    ? `${linked && !cutOff ? '' : 'No link, '}${queue.length} ${queue.length > 1 ? 'wait' : 'waits'}`
    : linked
      ? t
      : 'No link';
  if (!bad && !linked) $('state2').className = 'q wait';
  $('stateu2').setAttribute?.('href', bad || !linked ? '#i-alert' : '#i-ok');
  $('alarm').className = bad && (!small || tight) ? 'on' : '';
  if (bad) $('alarm').textContent = t;
}
