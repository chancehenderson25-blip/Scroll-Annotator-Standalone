// Help, taking up what another page did, and the start.
'use strict';

// ---- help: the keys, and what the words mean
function help() {
  if (help.made !== 1 + small) {
    help.made = 1 + small;
    const K = small
        ? [
            [
              'Pen and finger',
              [
                ['Pen', 'Paints into the picked structure. Near the glass it shows the very voxels it would paint'],
                ['Its button, held', 'Erases, as Erase does'],
                ['One finger', 'Moves the scan'],
                ['Two fingers', 'Zoom, down to single voxels'],
                ['Finger', 'Lets one finger draw when the pen is put away; the pen switches it off'],
                ['A hand at rest', 'Does nothing while the pen draws'],
              ],
            ],
            [
              'At the foot',
              [
                ['Arrows, 10', 'One slice or ten, back and on'],
                ['Play', 'A slide show through the slices at this spot. Any touch stops it at the slice in sight'],
                ['The number', 'Type a slice, slide, or go to the next marked one'],
                ['The size', 'Brush size, and how thick wraps and plies usually are'],
                ['Undo, Redo', 'Also on another slice: it goes there'],
              ],
            ],
            [
              'The name at the top',
              [
                ['A row', 'Picks that structure'],
                ['New wrap, Other', 'Make one, ready to paint'],
                ['Pick on scan', 'Then tap its paint'],
                [
                  'Follow',
                  'Carries the nearest trace here by the scan. Check it, then Keep; Keep and the step goes on to the next slice and follows again',
                ],
                ['Suggest', 'The shape between the trace before and the one after'],
                ['Copy', 'The nearest trace as it is; the arrows shift it'],
              ],
            ],
            [
              'Three dots',
              [
                ['Fill', 'Tap inside a closed outline'],
                ['Move patch', 'Tap a patch of another structure: it goes over to the picked one'],
                ['Split', 'Tap a patch: it becomes a structure of its own'],
                ['Ruler', 'Draw a line across a strip'],

                ['Layers', 'Brightness, your marks, ghost traces: orange from a slice before, blue from one after. And surfaces, as lines over the scan'],
              ],
            ],
          ]
        : [
            [
              'Drawing',
              [
                ['Left / right button', 'Paint / erase'],
                ['W  S', 'Brush larger / smaller, also while drawing'],
                ['Shift+click', 'Straight line from where the brush last stopped'],
                ['B  X', 'Paint / eraser'],
                ['.', 'Fill a closed outline'],
                ['T  D', 'Move a patch / split a patch off'],
                ['Ctrl+Z  Ctrl+Shift+Z', 'Undo / put back'],
              ],
            ],
            [
              'Structures',
              [
                ['N', 'New wrap'],
                ['P', 'Next ply of this wrap'],
                ['Alt+click', 'Pick the structure under the cursor'],
                ['\\', 'Fold the list away'],
              ],
            ],
            [
              'Going through the scan',
              [
                ['Q  E', 'Slice before / after, by the step'],
                ['[  ]', 'Marked slice before / after'],
                ['Wheel / Shift+wheel', 'Zoom at cursor / step slices'],
                ['A', 'Hand: drag to pan without painting'],
                ['Ctrl+click', 'Move the shared focus'],
                ['Middle button, arrows', 'Move the scan'],
                ['0  1', 'Whole slice / true size'],
              ],
            ],
            [
              'Carrying a trace on',
              [
                ['F', 'Follow: carry the nearest trace here by the scan'],
                ['U', 'Suggest: the shape between two traces'],
                ['I', 'Copy the nearest trace here'],
                ['Arrows', 'Shift the green suggestion (Shift: by 10)'],
                ['Y  Esc', 'Keep it / drop it'],
                ['Shift+F', 'Next slice, and follow'],
                ['Shift+Y', 'Keep, next slice, and follow'],
              ],
            ],
            [
              'Looking',
              [
                ['Space', 'Hide the marks while held'],
                ['O', 'Marks off, until O again'],
                ['M', 'Magnifier'],
                ['V  H', 'Compare with the bare scan / link or unlink view'],
                ['C', 'Toggle one view / three planes'],
                ['Play, on the rail', 'Slide show through the slices. Any key stops it'],
                ['G', 'Ghost traces'],
                ['K', 'Brush and sizes'],
              ],
            ],
            [
              'Measuring and noting',
              [
                ['R', 'Ruler: drag a line. Esc closes it'],
                ['L', 'Keep this place'],
                ['J', 'Call this view examined, or take it back'],
                ['?', 'This page'],
              ],
            ],
          ],
      lacks = [
        ...(B.helpers.includes('follow') ? [] : ['Follow', 'F', 'Shift+F', 'Shift+Y']),
        ...(B.helpers.includes('suggest') ? [] : ['Suggest', 'U']),
      ],
      esc = t => t.replace(/</g, '&lt;'),
      keyed = t =>
        small
          ? `<b>${esc(t)}</b>`
          : t
              .split('  ')
              .map(v => `<kbd>${esc(v)}</kbd>`)
              .join(' ');
    $('helpc').innerHTML =
      `<div><h3>How it goes</h3>${small ? `<p>Tap the name at the top, New wrap, and paint along one wrap. Go on by the arrows${lacks.includes('F') ? ' and paint it there too' : ', open the name again and tap Follow to carry the trace there, check it against the scan, and keep it'}. Every stroke is saved at once, and without a link as soon as there is one.</p>` : `<p>Press <kbd>N</kbd> and paint along one wrap. Go on with <kbd>E</kbd>${lacks.includes('F') ? ' and paint it there too' : ', press <kbd>F</kbd> to carry the trace there, check it against the scan, and keep it with <kbd>Y</kbd>'}. Every stroke is saved at once.</p>`}</div>` +
      K.map(
        ([h, l]) =>
          `<div><h3>${h}</h3><table>${l
            .filter(([a]) => !lacks.includes(a))
            .map(([a, b]) => `<tr><td>${keyed(a)}</td><td>${b}</td></tr>`)
            .join('')}</table></div>`,
      ).join('') +
      `<div><h3>What the words mean</h3>${Object.keys(MEAN)
        .map(
          i =>
            `<p><b>${i === 'wrap' ? 'Wrap' : i === 'strip' ? 'Strip' : i === 'unidentified' ? 'Unidentified' : KIND[i]}.</b> ${finger(MEAN[i])}</p>`,
        )
        .join(
          '',
        )}<p><b>?</b> in the dot of a name: probable or open, not certain. Set it under More.</p></div><div><h3>About the scan</h3><p>${esc(B.scroll)}, open at ${B.sharp}. A voxel here is ${B.voxel_um
        .slice()
        .reverse()
        .map(v => +v.toFixed(3))
        .join(
          ' x ',
        )} \u00b5m: across, down, from slice to slice. Slice and voxel numbers are always those of the full size.</p>${B.level ? `<p><b>Marks made here</b> are ${B.f} full-size voxels wide and deep each, and are kept so: no finer than what you saw.</p>` : ''}${B.value ? `<p>The scan\u2019s own numbers go further than a screen can show: ${+B.value[0].toPrecision(4)} is drawn black and ${+B.value[1].toPrecision(4)} white. That can be changed on the shelf.</p>` : ''}<p><b>Unavailable scan</b> is shown in muted gray. Editing is blocked there.</p><p>A removed structure keeps its number for good, so numbers can skip.</p></div>` +
      `<div><h3>Pen and touch</h3><p>With a pen on any screen: it paints, wider the harder it is pressed (Brush and sizes switches that off), and its button held erases. Fingers then only move and zoom the scan, and a hand that rests on the glass does nothing while the pen draws. Without a pen a finger paints on a large screen. On a phone or a small tablet the layout is another one, and the pen also shows the very voxels it would paint while it hovers.</p></div><div><h3>Who can open this page</h3><p>${whoWord(B.open_to)}</p><p>${B.folder ? `Your marks are in ${esc(B.folder)}/marks` : 'The marks are kept'} on the computer that runs the app.</p></div>`;
  }
  winFlip('help');
}
// who can open the page: this computer only, unless the settings say otherwise
const whoWord = l =>
  !l
    ? 'Only this computer: the program listens to nobody else.'
    : '<b>Other devices too, and without a password.</b> Whoever reaches this computer on the network can see the scans and change the marks' +
      (l.length ? `, under ${l.map(t => t.replace(/[<&]/g, '')).join(' or ')}` : '') +
      '.';
const take = (j, t0 = Infinity) => {
    B = { ...j, z0: B ? B.z0 : j.z0, d: B ? B.d : j.d, rev: B && B.rev };
    places = B.places || [];
    regions = B.regions || [];
    S = B.structures;
    where = B.where;
    exam = new Set(B.examined);
    for (const e of pending(t0))
      if (e.event === 'region') {
        const i = regions.findIndex(q => q.id === e.r.id);
        i < 0 ? regions.push(e.r) : (regions[i] = e.r);
      } else if (e.event === 'place') {
        const i = places.findIndex(p => p.id === e.p.id);
        i < 0 ? places.push(e.p) : (places[i] = e.p);
      } else if (e.event === 'points') {
        B.points = B.points.filter(c => c.id !== e.c.id);
      } else if (e.event === 'structure') {
        const i = S.findIndex(q => q.id === e.s.id);
        if (i < 0) S.push(copy(e.s));
        else if (e.only) for (const f of e.only) f in e.s ? (S[i][f] = copy(e.s)[f]) : delete S[i][f];
        else S[i] = copy(e.s);
      } else if (e.event === 'remove' || e.event === 'restore') {
        const q = S.find(q => q.id === e.id);
        if (q) q.removed = e.event === 'remove';
      } else if (
        (e.event === 'stroke' || e.event === 'undo') &&
        e.on &&
        (e.level || 0) === (B.level || 0) &&
        !(where[e.id] || []).includes(G(e.z))
      )
        (where[e.id] || (where[e.id] = [])).push(G(e.z));
    knew.clear();
    for (const q of S) knew.set(q.id, copy(q));
  },
  umWord = () => `${+B.um[2].toFixed(2)} \u00b5m`;
// on the phone the page isn't loaded anew for what another page did: it takes it up in place, so that undo and the pictures stay. After a stroke, never under one
async function takeNew(rev) {
  if (takeNew.busy) return;
  takeNew.busy = 1;
  try {
    const t0 = performance.now(),
      j = await (await fetch(A('/about'), soon(15000))).json();
    if (act || turn.busy || queue.length) return;
    const was = sel && get(sel);
    take(j, t0);
    for (const z of [...marks.keys()]) if (z !== Z()) marks.delete(z);
    if (!(await freshen(Z()))) return;
    B.rev = rev;
    $('ex').checked = exam.has(Z());
    const q = was && get(was.id);
    if (q && q.removed && !was.removed) {
      sel = null;
      hear(`${q.name} was removed on another page. What you painted into it is kept with it`, {
        keep: true,
        bad: 1,
        act: [
          'Put it back',
          () => {
            q.removed = false;
            put({ event: 'restore', id: q.id });
            sel = q.id;
            tree();
            draw();
          },
        ],
      });
    }
    tree();
    listPlaces();
    draw();
  } catch {
  } finally {
    takeNew.busy = 0;
  }
}
function linkIs(v) {
  if (v === linked) return;
  linked = v;
  if (!small || queue.length) return;
  tell('Saved');
  if (!v)
    hear(
      'No link to the program just now. Go on: strokes are kept here and sent later. What is marked elsewhere meanwhile isn\u2019t shown yet',
      { keep: true },
    );
  else if (talk && /^No link/.test(talk.t)) hear('');
}
// which scan and sharpness is open: at the head of the list, and over the scan when the list is away
function whereWord() {
  const l = `${umWord()} scan, ${B.sharp}`;
  $('scan').textContent = '';
  for (const [c, w] of [
    ['n', B.scroll],
    ['', l],
    ['', B.unread.includes(0) ? 'its full size couldn\u2019t be read' : ''],
    ['', B.channels > 1 ? `the first of ${B.channels} channels` : ''],
  ])
    if (w) {
      const e = document.createElement('span');
      e.className = c;
      e.textContent = w;
      $('scan').append(e);
    }
  $('scan').title = B.address;
  $('where').textContent = [B.scroll, l].join(', ');
  $('openly').textContent = B.open_to ? 'Other devices can open this page, without a password' : '';
  document.title = B.scroll + ' - Scroll-Annotator';
}
// no scan is open: the shelf is all there is
function noScan(why) {
  for (const q of [SS, LS]) q.removeItem('sa-scan');
  if (location.hash) globalThis.history?.replaceState(null, '', location.pathname);
  scrOn = true;
  document.body.classList.add('scr');
  size();
  Shelf.open($('shelf'), to => openScan(to), why);
}
const toLink = () => {
  const q = new URLSearchParams((location.hash || '').slice(1)),
    l = fromLink(),
    to = q.get('scan');
  if (to && (to.split('@')[0] !== SCAN || (to.includes('@') && !to.endsWith(LV)))) return location.reload();
  if (scrOn && (to || l)) Shelf.close();
  if (l) goTo(...l);
};
(async () => {
  if (!SCAN) return noScan();
  let j, rev;
  try {
    const a = await fetch(A('/about'));
    if (!a.ok) throw Error((await a.json().catch(() => ({}))).why || 'The scan couldn\u2019t be opened');
    j = await a.json();
    LV = '@' + j.level;
    rev = await (await fetch(A('/rev/' + PAGE))).text();
  } catch (e) {
    return noScan(e.message);
  }
  take(j);
  B.rev = rev;
  for (const q of [SS, LS]) q.setItem('sa-scan', SCAN + (ASKED ? LV : ''));
  $('br').max = 200 * B.f;
  $('br').step = $('br').min = B.f;
  for (const [i, n] of [
    ['fol', 'follow'],
    ['sug', 'suggest'],
  ])
    $(i).style.display = B.helpers.includes(n) ? '' : 'none';
  for (const [i, n] of B.formats) $('expf').add(new Option(n, i));
  listPlaces();
  Files.begin();
  Sheets.begin();
  globalThis.Overlay?.begin();
  globalThis.Views?.begin();
  globalThis.PairUI?.init();
  whereWord();
  $('z').min = Views.minZ();
  $('z').max = Views.maxZ();
  document.fonts?.ready.then(draw);
  foldSet(LS.getItem('sa-fold') === '1');
  size();
  if (!small && wat[keyRoom()]) win('key', 1);
  fit();
  retone();
  tree();
  const v = JSON.parse(SS.getItem(own('sa-view-whole')) || LS.getItem(own('sa-last-place')) || 'null'),
    l = fromLink();
  if (v) {
    setBrush(v.brush);
    $('step').value = v.step;
    if (get(v.sel) && !get(v.sel).removed) sel = v.sel;
    tree();
    for (const i of v.wins || []) if (WINS[i]) win(i, 1);
  }
  if (l) await goTo(...l);
  else if (v && G(v.at[0]) >= Views.minZ() && G(v.at[0]) <= Views.maxZ()) await goTo(G(v.at[0]), v.at[1] / B.f, v.at[2] / B.f, v.zoom * B.f);
  else await go(B.default_z != null ? B.default_z : B.d >> 1);
  /* an address that names a scan means its drawing */ if (new URLSearchParams((location.hash || '').slice(1)).has('scan'))
    SS.removeItem('sa-scr');
  if (SS.getItem('sa-scr')) shelf();
  addEventListener('hashchange', toLink);
  tell('Saved');
  setMode(small ? 'paint' : 'hand');
  const beat = async () => {
    keepView();
    if (queue.length) stash();
    try {
      const a = await fetch(A('/rev/' + PAGE), soon(8000));
      if (!a.ok) throw 0;
      const t = await a.text();
      linkIs(true);
      if (t !== B.rev && !film.run && !act && !queue.length && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) {
        if (t.split(' ')[0] === B.rev.split(' ')[0]) await takeNew(t);
        else location.reload();
      }
    } catch {
      linkIs(false);
    }
  };
  setInterval(beat, 4000);
  setInterval(hearOld, 1000);
  addEventListener('focus', beat);
  addEventListener('online', () => {
    wake();
    beat();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      if (act) lift();
      stash();
      keepView();
    } else {
      wake();
      beat();
    }
  });
  keepRoom();
  if (small) globalThis.navigator?.storage?.persist?.().catch(() => {});
  send();
  leftOver();
  if (small && !talk && !(sel && get(sel))) note = 'Press N for a new wrap, then paint along it';
})();
