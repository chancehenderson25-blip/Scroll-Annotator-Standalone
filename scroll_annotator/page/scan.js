// Reading the scan: which parts could be read, tiles, and the bare picture.
'use strict';

// what of a slice could be read: 0 scan, 1 couldn't be read, 4 not asked yet. Numbers that didn't come are never taken for dark scan
const maps = new Map(),
  mapStale = z => {
    const q = maps.get(z);
    if (q) q.stale = true;
  };
function mapOf(z) {
  let q = maps.get(z);
  if (!q) maps.set(z, (q = { d: null }));
  if ((!q.d || q.stale) && !q.busy) {
    q.busy = true;
    q.stale = false; // before asking: a part found unreadable while the answer is on its way is asked about once more
    q.ready = fetch(A('/pieces/' + z))
      .then(a => {
        if (!a.ok) throw 0;
        return a.json();
      })
      .then(d => {
        d.at = d.map ? Uint8Array.from(atob(d.map), c => c.charCodeAt(0)) : null;
        q.d = d;
        draw();
      })
      .catch(() => {
        q.stale = true;
        setTimeout(draw, 2000);
      })
      .finally(() => {
        q.busy = false;
      });
    if (maps.size > 300) for (const k of [...maps.keys()].slice(0, 100)) if (k !== z) maps.delete(k);
  }
  return q;
}
function stateAt(z, y, x) {
  const d = mapOf(z).d;
  if (!d) return 4;
  return d.at ? d.at[Math.floor(y / d.cell) * d.nx + Math.floor(x / d.cell)] : d.all;
}
const gone = (y, x) =>
  y < 0 || x < 0 || y >= B.h || x >= B.w
    ? ''
    : {
        1: 'This part couldn\u2019t be read: nobody can see what is there, so nothing can be marked',
        4: 'Still asking what can be read here: try again in a moment',
      }[stateAt(Z(), y, x)] || '';
let unread = false; // is any of it in sight, for the words in the corner
function cover(q, X, Y, box, z) {
  const d = mapOf(z).d,
    x1 = Math.round(X + B.w * q),
    y1 = Math.round(Y + B.h * q),
    x0 = Math.round(X),
    y0 = Math.round(Y),
    fill = (n, ...a) => {
      g.fillStyle = n === 4 ? '#15171d' : '#211f24';
      if (n === 1) unread = true;
      g.fillRect(...a);
    };
  if (!d) return fill(4, x0, y0, x1 - x0, y1 - y0);
  if (!d.at) {
    if (d.all) fill(d.all, x0, y0, x1 - x0, y1 - y0);
    return;
  }
  const n = d.cell * q;
  for (let y = clamp(Math.floor((box[1] - Y) / n), 0, d.ny); y < d.ny && Y + y * n < box[3]; y++)
    for (let x = clamp(Math.floor((box[0] - X) / n), 0, d.nx); x < d.nx && X + x * n < box[2];) {
      const v = d.at[y * d.nx + x];
      let e = x + 1;
      while (e < d.nx && d.at[y * d.nx + e] === v) e++;
      if (v) {
        const a = Math.round(X + x * n),
          b = Math.round(Y + y * n);
        fill(v, a, b, Math.min(x1, Math.round(X + e * n)) - a, Math.min(y1, Math.round(Y + (y + 1) * n)) - b);
      }
      x = e;
    }
}
function gray(t) {
  if (!t.c) {
    t.c = document.createElement('canvas');
    t.c.width = t.c.height = F;
    t.tone = -1;
  }
  if (t.tone !== tone) {
    const x = t.c.getContext('2d'),
      d = x.createImageData(F, F),
      u = new Uint32Array(d.data.buffer);
    for (let i = 0; i < 65536; i++) {
      const v = lut[t.a[i]];
      u[i] = 0xff000000 | (v << 16) | (v << 8) | v;
    }
    x.putImageData(d, 0, 0);
    t.tone = tone;
  }
  t.used = performance.now();
  return t.c;
}
function pump() {
  while (flying < (small ? 10 : 6)) {
    let q;
    while (
      (q = want.shift()) &&
      (() => {
        const t = tiles.get(q);
        return t && (t.busy || !t.stale);
      })()
    );
    if (!q) return;
    const prev = tiles.get(q),
      z = +q.split('/')[1];
    if (prev) prev.busy = true;
    else tiles.set(q, { busy: true });
    flying++;
    fetch(A('/tile/' + q))
      .then(a => {
        if (!a.ok) throw 0;
        if (a.headers.get('X-Unread')) {
          mapStale(z);
          setTimeout(() => {
            const t = tiles.get(q);
            if (t && t.a) {
              t.stale = true;
              draw();
            }
          }, 15000);
        }
        return a.arrayBuffer();
      })
      .then(b => {
        const c = document.createElement('canvas');
        c.width = c.height = F;
        tiles.set(q, { a: new Uint8Array(b), c, tone: -1, used: performance.now() });
        if (small && ++thin % 40 === 0)
          for (const [, t] of [...tiles]
            .filter(e => e[1].c)
            .sort((a, b) => a[1].used - b[1].used)
            .slice(0, -160)) {
            t.c.width = 0;
            t.c = null;
          }
        if (tiles.size > 700)
          for (const [n] of [...tiles]
            .filter(e => e[1].a)
            .sort((a, b) => a[1].used - b[1].used)
            .slice(0, 150))
            tiles.delete(n);
      })
      .catch(() => {
        prev ? (prev.busy = false) : tiles.delete(q);
      })
      .finally(() => {
        flying--;
        draw();
        pump();
      });
  }
}
function base(q, X, Y, box, zz) {
  const l = fine(q),
    n = F << l,
    y0 = clamp(Math.floor((box[1] - Y) / q / n), 0, 1e4),
    y1 = Math.min(Math.ceil(B.h / n) - 1, Math.floor((box[3] - Y) / q / n)),
    x0 = clamp(Math.floor((box[0] - X) / q / n), 0, 1e4),
    x1 = Math.min(Math.ceil(B.w / n) - 1, Math.floor((box[2] - X) / q / n)),
    cy = (y0 + y1) / 2,
    cx = (x0 + x1) / 2,
    ask = [];
  g.save();
  g.beginPath();
  g.rect(Math.round(X), Math.round(Y), Math.round(X + B.w * q) - Math.round(X), Math.round(Y + B.h * q) - Math.round(Y));
  g.clip();
  g.imageSmoothingEnabled = q * (1 << l) < 0.999;
  for (let y = y0; y <= y1; y++)
    for (let x = x0; x <= x1; x++) {
      const a = Math.round(X + x * n * q),
        b = Math.round(Y + y * n * q),
        w = Math.round(X + (x + 1) * n * q) - a,
        v = Math.round(Y + (y + 1) * n * q) - b,
        t = tiles.get(tk(l, zz, y, x));
      if (t && t.a) {
        g.drawImage(gray(t), a, b, w, v);
        if (!t.stale) continue;
      } else {
        soft = 1;
        g.fillStyle = '#15171d';
        g.fillRect(a, b, w, v);
        for (let m = l + 1; m <= 5; m++) {
          const s = 1 << (m - l),
            o = tiles.get(tk(m, zz, y >> (m - l), x >> (m - l)));
          if (o && o.a) {
            g.drawImage(gray(o), ((x % s) * F) / s, ((y % s) * F) / s, F / s, F / s, a, b, w, v);
            break;
          }
        }
      }
      ask.push([(y - cy) ** 2 + (x - cx) ** 2, tk(l, zz, y, x)]);
    }
  ask.sort((a, b) => a[0] - b[0]);
  want.push(...ask.map(a => a[1]));
  if (film.run) {
    if (zz === Z() && !ask.length) want.push(...filmAhead());
  } else if (!ask.length && !act && zz === k + B.z0) {
    const st = ST();
    for (const z of [zz + st, zz - st])
      if (z >= B.z0 && z < B.z0 + B.d)
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (!tiles.has(tk(l, z, y, x))) want.push(tk(l, z, y, x));
  }
  cover(q, X, Y, box, zz);
  g.restore();
}
