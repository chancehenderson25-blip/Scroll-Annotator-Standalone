// Surface-prediction and ink-prediction Zarr overlay renderer inside the Layers panel.
'use strict';

const Overlay = (() => {
  let active = null, // { id, label, sizes }
    list = null;
  const cache = new Map(), // key -> ImageBitmap | 'wait' | null
    TINTS = {
      cyan: [0, 225, 255],
      magenta: [255, 70, 210],
      amber: [255, 195, 45],
    };

  function say(t, bad) {
    const e = $('ovsaid');
    if (!e) return;
    e.textContent = t || '';
    e.classList.toggle('bad', !!bad);
  }

  async function loadList() {
    const sel = $('ovsel');
    if (!sel || (B && B.visitor)) {
      if ($('ovs')) $('ovs').style.display = 'none';
      return;
    }
    try {
      const r = await fetch('shelf/overlays');
      if (!r.ok) throw 0;
      const j = await r.json();
      list = j.overlays || [];
      sel.textContent = '';
      sel.add(new Option(`— Pick a prediction (${list.length} available) —`, ''));
      const curName = (B?.scroll || '').toLowerCase();
      const sorted = [...list].sort((a, b) => {
        const am = curName && a.scroll_name.toLowerCase().includes(curName.split(' ')[0]) ? 0 : 1;
        const bm = curName && b.scroll_name.toLowerCase().includes(curName.split(' ')[0]) ? 0 : 1;
        return am - bm;
      });
      for (const o of sorted) {
        const tag = o.kind === 'ink' ? '[Ink]' : '[Surface]';
        sel.add(new Option(`${tag} ${o.scroll_name} · ${o.label}`, o.url));
      }
    } catch {
      sel.textContent = '';
      sel.add(new Option('Offline — use Local… to pick a Zarr folder', ''));
    }
  }

  async function openAddress(address, label) {
    if (!address) return;
    say('Opening prediction overlay…');
    try {
      const r = await fetch('shelf/overlay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ address, label: label || '' }),
      });
      const j = await r.json();
      if (!r.ok) return say(j.why || 'Could not open overlay', true);
      active = j;
      cache.clear();
      $('ovclear').style.display = '';
      $('ovctrl').style.display = '';
      say(`Loaded: ${j.label} (${j.shape.join('×')})`);
      draw();
    } catch {
      say('Overlay request failed', true);
    }
  }

  async function clear() {
    active = null;
    cache.clear();
    $('ovclear').style.display = 'none';
    $('ovctrl').style.display = 'none';
    say('');
    try {
      await fetch('shelf/overlay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ address: '' }),
      });
    } catch {}
    draw();
  }

  function colorize(raw) {
    const [R, G, Bl] = TINTS[$('ovcol')?.value || 'cyan'] || TINTS.cyan;
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const ctx = c.getContext('2d'),
      img = ctx.createImageData(256, 256),
      d = img.data;
    for (let i = 0; i < 65536; i++) {
      const v = raw[i];
      if (v < 12) continue;
      const o = i * 4;
      d[o] = R;
      d[o + 1] = G;
      d[o + 2] = Bl;
      d[o + 3] = v;
    }
    ctx.putImageData(img, 0, 0);
    return c;
  }

  function lay(z, q, X, Y, box) {
    if (!active) return;
    const op = (+($('ovop')?.value || 45)) / 100;
    if (op <= 0) return;
    const lv = active.sizes.includes(B.level) ? B.level : active.sizes[0],
      scale = 2 ** (lv - B.level),
      oz = Math.floor(z / scale),
      tilePx = 256 * scale * q,
      tx0 = Math.max(0, Math.floor((box[0] - X) / tilePx)),
      ty0 = Math.max(0, Math.floor((box[1] - Y) / tilePx)),
      tx1 = Math.ceil((box[2] - X) / tilePx),
      ty1 = Math.ceil((box[3] - Y) / tilePx),
      col = $('ovcol')?.value || 'cyan';
    g.save();
    g.globalAlpha = op;
    for (let ty = ty0; ty < ty1; ty++) {
      for (let tx = tx0; tx < tx1; tx++) {
        const key = `${active.id}|${col}|${lv}|${oz}|${ty}|${tx}`,
          hit = cache.get(key);
        if (hit && hit !== 'wait') {
          g.drawImage(hit, X + tx * tilePx, Y + ty * tilePx, tilePx, tilePx);
        } else if (hit === undefined) {
          if (cache.size > 240) cache.clear();
          cache.set(key, 'wait');
          fetch(`overlay/${active.id}/${lv}/${oz}/${ty}/${tx}`)
            .then(r => (r.ok ? r.arrayBuffer() : null))
            .then(buf => {
              if (!active || !key.startsWith(active.id + '|')) return;
              cache.set(key, buf ? colorize(new Uint8Array(buf)) : null);
              draw();
            })
            .catch(() => cache.set(key, null));
        }
      }
    }
    g.restore();
  }

  function begin() {
    if (!$('ovload')) return;
    if (B.visitor) { $('ovs').style.display = 'none'; return; }
    $('ovload').onclick = () => {
      const sel = $('ovsel');
      if (!sel.value) return say('Pick a prediction overlay from the list first', true);
      openAddress(sel.value, sel.options[sel.selectedIndex]?.textContent || '');
    };
    $('ovbrowse').onclick = async () => {
      say('Choose a local prediction Zarr folder…');
      try {
        const r = await fetch('shelf/browse', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        });
        const j = await r.json();
        if (j?.path) openAddress(j.path);
        else say('');
      } catch {
        say('Folder picker failed', true);
      }
    };
    $('ovclear').onclick = clear;
    $('ovop').oninput = () => {
      $('ovopn').textContent = $('ovop').value + '%';
      draw();
    };
    $('ovcol').onchange = () => {
      cache.clear();
      draw();
    };
  }

  return { begin, lay, clear, onOpen() { if (!list && !B.visitor) loadList(); } };
})();
globalThis.Overlay = Overlay;
