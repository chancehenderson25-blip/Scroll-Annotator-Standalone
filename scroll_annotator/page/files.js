// Labels and points out into files, and in from them. The program does the work; nothing is changed before somebody says so.
'use strict';

const Files = (() => {
  let ticket = null;
  const says = (i, l, bad) => {
      const e = $(i);
      e.textContent = '';
      e.classList.toggle('bad', !!bad);
      for (const t of [].concat(l).filter(Boolean)) {
        const p = document.createElement('p');
        p.textContent = t;
        e.append(p);
      }
    },
    many = (n, w) => `${n.toLocaleString('en-US')} ${w}${n === 1 ? '' : 's'}`,
    shows = (i, on) => ($(i).style.display = on ? '' : 'none');
  async function ask(what, body) {
    for (let i = 0; i < 50 && (sending || queue.length) && !cutOff; i++) await new Promise(q => setTimeout(q, 100)); // the last stroke goes first
    if (sending || queue.length) return {no: 1, why: 'Unsaved edits are still queued. Wait for Saved, then try again.'};
    for (const e of $('fil').querySelectorAll('section button')) e.disabled = true;
    try {
      const a = await fetch(A('/' + what), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const j = await a.json();
      return a.ok ? j : { why: 'That didn\u2019t work', ...j, no: 1 };
    } catch {
      return { why: 'The program doesn\u2019t answer. Is it still running?', no: 1 };
    } finally {
      for (const e of $('fil').querySelectorAll('section button')) e.disabled = false;
    }
  }
  // ---- out
  const form = () => B.forms.find(f => f[0] === $('fform').value);
  function choices() {
    const q = sel && get(sel),
      w = $('fwhat'),
      was = w.value;
    w.textContent = '';
    w.add(new Option('Wraps', 'wraps'));
    w.add(new Option('Everything: wraps, plies, gaps', 'all'));
    if (q && !q.removed) w.add(new Option('Only ' + full(q), q.id));
    w.value = [...w.options].some(o => o.value === was) ? was : 'wraps';
    const dots = form()[2] === 'points';
    shows('fdots', dots);
    for (const i of ['fabsl', 'fabsw']) shows(i, $('fform').value === 'points');
    shows('fover', false);
    brought();
  }
  async function save(over) {
    says('fsaid', 'Writing the file');
    shows('fover', false);
    const f = $('fform').value,
      j = await ask('write', {
        form: f,
        what: $('fwhat').value,
        name: $('fname').value,
        over: over === true,
        ...(form()[2] === 'points' ? { step: $('fstep').value, nth: $('fnth').value, absolute: $('fabs').checked, volume: $('fvol').value } : {}),
      });
    if (j.need === 'over') {
      says('fsaid', j.why + '. Write over it, or give another name?', 1);
      return shows('fover', true);
    }
    says('fsaid', j.no ? j.why : ['Saved: ' + j.path, ...j.words], j.no);
  }
  async function saveVc3dBundle() {
    says('fsaid', 'Exporting VC3D / Spiral-Fit bundle (Points + OME-Zarr)…');
    shows('fover', false);
    // Keep each pair together without silently replacing a previous export.
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    const p1 = await ask('write', {
      form: 'points',
      what: 'wraps',
      name: 'vc3d-wraps-points-' + stamp,
      over: false,
      step: $('fstep')?.value || '20',
      nth: $('fnth')?.value || '10',
      absolute: false,
      volume: '',
    });
    if (p1.no) return says('fsaid', p1.why, 1);
    const p2 = await ask('write', {
      form: 'zarr',
      what: 'wraps',
      name: 'vc3d-wraps-labels-' + stamp,
      over: false,
    });
    if (p2.no) return says('fsaid', ['Points saved: ' + p1.path, 'Zarr failed: ' + p2.why], 1);
    says('fsaid', ['VC3D / Spiral-Fit bundle saved:', 'Points: ' + p1.path, 'OME-Zarr: ' + p2.path]);
  }
  // ---- in
  function forget() {
    ticket = null;
    shows('btake', false);
    says('bsaid', '');
  }
  const kind = () => {
    shows('bfirstl', /\.nrrd["']?\s*$/i.test($('bpath').value));
    shows('bscalel', /\.json["']?\s*$/i.test($('bpath').value) || $('bscale').value);
  };
  async function look() {
    forget();
    says('bsaid', 'Reading the file. Nothing is changed by that');
    const box = {},
      [a, b] = [$('bfrom').value, $('bto').value];
    if (a !== '' || b !== '') box.z = [a === '' ? 0 : +a, b === '' ? B.full[0] : +b + 1];
    if ($('bview').checked) {
      const p = pane(),
        at = (v, o, n) => N(clamp(Math.round((v - o) / s), 0, n));
      box.y = [at(p.y, oy, B.h), at(p.y + p.h, oy, B.h)];
      box.x = [at(p.x, ox, B.w), at(p.x + p.w, ox, B.w)];
    }
    const j = await ask('look', {
      path: $('bpath').value,
      at: $('bat').value,
      first: $('bfirst').value,
      scale: $('bscale').value,
      ...(Object.keys(box).length ? { box } : {}),
    });
    if (j.no) {
      if (/units in a voxel/.test(j.why)) shows('bscalel', true);
      return says('bsaid', j.why, 1);
    }
    ticket = j.ticket;
    const l = j.structures.slice(0, 12).map(q => `${q.name} (${many(q.voxels, 'voxel')})`);
    says('bsaid', [
      `In ${j.name}: ` +
        [
          j.structures.length && many(j.structures.length, 'structure'),
          j.collections && `${many(j.points, 'point')} in ${many(j.collections, 'collection')}`,
          j.places && many(j.places, 'place'),
        ]
          .filter(Boolean)
          .join(', ') +
        (j.slices ? `, on slices ${j.slices[0]} to ${j.slices[1]}` : ''),
      l.join(', ') + (j.structures.length > 12 ? ' and more' : ''),
      j.taken && `${many(j.taken, 'name')} stand${j.taken === 1 ? 's' : ''} here already: what comes gets a number behind it`,
      j.standing && `${many(j.standing, 'collection')} stand${j.standing === 1 ? 's' : ''} here already and won\u2019t come twice`,
      j.outside && `${many(j.outside, 'voxel')} lie${j.outside === 1 ? 's' : ''} outside of this scan and won\u2019t come in. Is it the right place?`,
      ...j.words,
      'It is added beside your marks. Nothing you made is changed.',
    ]);
    shows('btake', true);
  }
  async function take() {
    const j = await ask('take', { ticket });
    if (j.no) {
      forget();
      return says('bsaid', j.why, 1);
    }
    SS.setItem(
      'sa-brought',
      `Brought in: ${[j.structures && many(j.structures, 'structure'), j.points && many(j.points, 'collection'), j.places && many(j.places, 'place')].filter(Boolean).join(', ') || 'nothing new'}`,
    );
    keepView();
    location.reload();
  }
  // what came from files, file by file, to be taken out again
  function brought() {
    const by = new Map(),
      l = $('blist');
    for (const q of [...live(), ...B.points]) if (q.batch) by.set(q.batch, [...(by.get(q.batch) || []), q]);
    l.textContent = '';
    for (const [, a] of by) {
      const e = document.createElement('div'),
        t = document.createElement('span'),
        x = document.createElement('button'),
        dots = a.filter(q => q.kind);
      e.className = 'pr';
      t.textContent = `${a[0].file}: ${[a.length > dots.length && many(a.length - dots.length, 'structure'), dots.length && many(dots.length, 'collection')].filter(Boolean).join(', ')}`;
      t.title = t.textContent;
      x.className = 'q';
      x.textContent = 'Take out';
      x.onclick = v => {
        v.stopPropagation();
        if (!x.classList.contains('arm')) {
          x.classList.add('arm', 'bad');
          x.textContent = 'Again: take out';
          return;
        }
        for (const q of a) {
          if (q.kind) put({ event: 'points', by: 'hand', c: { id: q.id, removed: true } });
          else {
            q.removed = true;
            put({ event: 'remove', id: q.id });
            if (sel === q.id) sel = null;
          }
        }
        B.points = B.points.filter(q => !a.includes(q));
        for (const M of marks.values()) M.dots = null;
        tree();
        choices();
        draw();
      };
      e.onclick = () => dots[0]?.at && goTo(G(Math.round(dots[0].at[0])), (dots[0].at[1] + 0.5) / B.f, (dots[0].at[2] + 0.5) / B.f);
      e.append(t, x);
      l.append(e);
    }
    shows('bwas', by.size);
  }
  function begin() {
    for (const [i, n] of B.forms) $('fform').add(new Option(n, i));
    $('fname').value = B.scroll.replace(/[^\w.-]+/g, '-').slice(0, 40) + '-marks';
    $('fvol').value = B.volume;
    if (B.corner.some(Boolean)) $('bat').placeholder = 'z y x, in this piece';
    $('fform').onchange = choices;
    $('fsave').onclick = () => save();
    $('fover').onclick = () => save(true);
    $('fname').oninput = () => shows('fover', false);
    for (const i of ['bpath', 'bat', 'bscale', 'bfrom', 'bto']) $(i).addEventListener('input', forget);
    $('bview').onchange = $('bfirst').onchange = forget;
    $('bpath').addEventListener('input', kind);
    $('blook').onclick = look;
    $('btake').onclick = take;
    $('filb').onclick = $('filx').onclick = () => {
      choices();
      winFlip('fil');
    };
    kind();
    if ($('fvc3d')) $('fvc3d').onclick = saveVc3dBundle;
    if (B.visitor) {
      for (const e of $('bpath').closest('section').children) if (e.tagName !== 'H3' && e !== $('bsaid')) e.style.display = 'none';
      says('bsaid', 'Only on the computer that runs the app, from a page opened there at 127.0.0.1.');
    }
    const t = SS.getItem('sa-brought');
    if (t) {
      SS.removeItem('sa-brought');
      choices();
      win('fil', 1);
      says('bsaid', t);
    }
  }
  return { begin };
})();
// points from files on the open slice: a dot, and the number of its wrap
const DOT = { same: '#7fd4ff', relative: '#ffd933', absolute: '#ff9d3c', line: '#ffffff' };
function dots() {
  const l = marks.get(Z())?.dots;
  if (hide || !l) return;
  const v = s / B.f;
  for (const [i, y, x, w] of l) {
    const X = ox + (x + 0.5) * v,
      Y = oy + (y + 0.5) * v,
      c = DOT[B.points[i]?.kind];
    if (!c || X < 0 || Y < 0 || X > W || Y > H) continue;
    g.fillStyle = c;
    g.strokeStyle = 'rgba(0,0,0,.8)';
    g.lineWidth = r;
    g.beginPath();
    g.arc(X, Y, 3.5 * r, 0, 7);
    g.fill();
    g.stroke();
    if (w !== null && l.length < 400) tag(String(+w.toFixed(2)), X + 7 * r, Y - 5 * r, c);
  }
}
