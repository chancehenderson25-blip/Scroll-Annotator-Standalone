// Surfaces over the scan: a line where each one crosses the open slice. They are looked at and never drawn into; no mark is changed by them.
'use strict';

const Sheets = (() => {
  const got = new Map(), // surface/slice -> its lines, or that they are being asked for
    failed = new Set(); // surfaces whose files couldn't be read, said once
  let off = new Set();
  const says = (t, bad) => {
      $('shsaid').textContent = t;
      $('shsaid').classList.toggle('bad', !!bad);
    },
    key = (q, z) => q.id + '/' + z,
    on = q => !off.has(q.id);
  function linesOf(q, z) {
    if (N(z + 1) <= q.slices[0] || N(z) > q.slices[1]) return null;
    const k = key(q, z),
      a = got.get(k);
    if (a) return a.l;
    const e = { l: null };
    got.set(k, e);
    if (got.size > 500) for (const o of [...got.keys()].slice(0, 200)) got.delete(o);
    fetch(A('/sheet/' + k))
      .then(a => {
        if (!a.ok) throw 0;
        return a.json();
      })
      .then(j => {
        if (j.why) {
          if (!failed.has(q.id)) says(`${q.name}: ${j.why}`, 1);
          failed.add(q.id);
        }
        e.l = j.lines || [];
        draw();
      })
      .catch(() =>
        setTimeout(() => {
          if (got.get(k) === e) got.delete(k);
          draw();
        }, 2000),
      );
    return null;
  }
  // the numbers of a line are full-size voxels, a whole one the middle of a voxel
  function lay(z, q, X, Y, box) {
    const v = q / B.f;
    for (const f of B.surfaces) {
      const l = on(f) && linesOf(f, z);
      if (!l || !l.length) continue;
      g.save();
      g.globalAlpha = 1;
      g.lineCap = 'round';
      g.beginPath();
      for (const [y0, x0, y1, x1] of l) {
        const a = X + (x0 + 0.5) * v,
          b = Y + (y0 + 0.5) * v,
          c = X + (x1 + 0.5) * v,
          d = Y + (y1 + 0.5) * v;
        if (Math.max(a, c) < box[0] || Math.min(a, c) > box[2] || Math.max(b, d) < box[1] || Math.min(b, d) > box[3]) continue;
        g.moveTo(a, b);
        g.lineTo(c, d);
      }
      for (const [c, w] of [
        ['rgba(0,0,0,.7)', 3.6 * r],
        [f.color, 1.6 * r],
      ]) {
        g.strokeStyle = c;
        g.lineWidth = w;
        g.stroke();
      }
      g.restore();
    }
  }
  async function ask(what, body) {
    $('shgo').disabled = true;
    try {
      const a = await fetch(A('/' + what), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }),
        j = await a.json();
      if (a.ok) return j;
      says(j.why || 'That didn\u2019t work', 1);
    } catch {
      says('The program doesn\u2019t answer. Is it still running?', 1);
    } finally {
      $('shgo').disabled = false;
    }
    return null;
  }
  const keep = () => LS.setItem(own('sa-surfaces-off'), JSON.stringify([...off]));
  function forget(id) {
    failed.delete(id);
    off.delete(id);
    keep();
    for (const k of [...got.keys()]) if (k.startsWith(id + '/')) got.delete(k);
  }
  async function open() {
    says('Reading the surface');
    const j = await ask('surface', { path: $('shp').value });
    if (!j) return;
    forget(j.id);
    B.surfaces = j.surfaces;
    $('shp').value = '';
    list();
    draw();
    const q = j.surfaces.find(q => q.id === j.id),
      n = v => v.toLocaleString('en-US');
    says(
      `${n(j.points)} points, on slices ${q.slices[0]} to ${q.slices[1]}.` +
        (j.outside ? ` ${n(j.outside)} of them lie outside of this scan. Was it made on this one?` : ''),
      j.outside > j.points / 2,
    );
    if (hide) hear('Your marks are hidden just now, and surfaces with them. O shows both');
    else if (N(Z() + 1) <= q.slices[0] || N(Z()) > q.slices[1])
      hear(`${q.name} doesn\u2019t reach this slice. It goes through ${q.slices[0]} to ${q.slices[1]}`, {
        keep: true,
        act: ['Go there', () => goTo(G(j.at[0]), (j.at[1] + 0.5) / B.f, (j.at[2] + 0.5) / B.f)],
      });
  }
  function list() {
    $('shl').textContent = '';
    for (const q of B.surfaces) {
      const e = document.createElement('div'),
        c = document.createElement('i'),
        b = document.createElement('button'),
        t = document.createElement('span'),
        x = document.createElement('button');
      e.className = 'sh';
      c.style.background = q.color;
      b.className = 'sw' + (on(q) ? ' on' : '');
      b.setAttribute('aria-pressed', on(q));
      t.textContent = q.name;
      b.title = `${q.name}, slices ${q.slices[0]} to ${q.slices[1]}`;
      b.append(t);
      b.onclick = () => {
        on(q) ? off.add(q.id) : off.delete(q.id);
        keep();
        list();
        draw();
      };
      x.className = 'q ic';
      x.setAttribute('aria-label', `Take ${q.name} off`);
      x.title = 'Take it off this list. Its files stay';
      x.innerHTML = ic('x');
      x.onclick = async () => {
        const j = await ask('unsurface', { id: q.id });
        if (!j) return;
        forget(q.id);
        B.surfaces = j.surfaces;
        says('');
        list();
        draw();
      };
      e.append(c, b, x);
      $('shl').append(e);
    }
  }
  function begin() {
    try {
      off = new Set(JSON.parse(LS.getItem(own('sa-surfaces-off')) || '[]'));
    } catch {}
    if (B.visitor) $('shadd').style.display = 'none';
    if (B.visitor && !B.surfaces.length) $('shs').style.display = 'none';
    $('shgo').onclick = open;
    $('shp').onkeydown = e => {
      if (e.key === 'Enter') open();
    };
    list();
  }
  return { begin, lay };
})();
