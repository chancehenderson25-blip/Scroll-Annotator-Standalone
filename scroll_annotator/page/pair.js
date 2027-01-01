// Local-network QR phone pairing UI (desktop loopback only).
'use strict';
(() => {
  let timer = 0;
  const stopPoll = () => {
    clearTimeout(timer);
    timer = 0;
  };
  function render(j) {
    const qrBox = $('pairqr'),
      codeEl = $('paircode'),
      urlEl = $('pairurl'),
      pendEl = $('pairpend'),
      devEl = $('pairdevs'),
      stopBtn = $('pairstop');
    if (j.qr_svg) {
      qrBox.innerHTML = j.qr_svg;
      codeEl.textContent = j.code || '';
      urlEl.textContent = j.url || '';
      $('pairqrwrap').style.display = '';
    } else {
      qrBox.textContent = '';
      codeEl.textContent = '';
      urlEl.textContent = j.active ? 'Paired. Click New QR to pair another device.' : 'Pairing is off.';
      $('pairqrwrap').style.display = 'none';
    }
    stopBtn.style.display = j.active ? '' : 'none';
    pendEl.textContent = '';
    for (const p of j.pending || []) {
      const row = document.createElement('div');
      row.className = 'row';
      row.style.cssText = 'justify-content:space-between;align-items:center;padding:8px;border:1px solid var(--coral);border-radius:8px;margin-bottom:6px;background:var(--g1)';
      const info = document.createElement('div');
      info.innerHTML = `<b>${p.device}</b> <span class="dim">(${p.ip})</span><br>Code: <b style="color:#ffd21f;letter-spacing:2px">${p.code}</b>`;
      const acts = document.createElement('div');
      acts.className = 'row';
      acts.style.gap = '6px';
      const ok = document.createElement('button');
      ok.className = 'go';
      ok.textContent = 'Allow';
      ok.onclick = () => decide(p.id, true);
      const no = document.createElement('button');
      no.className = 'q';
      no.textContent = 'Deny';
      no.onclick = () => decide(p.id, false);
      acts.append(ok, no);
      row.append(info, acts);
      pendEl.append(row);
    }
    devEl.textContent = '';
    if ((j.devices || []).length) {
      const h = document.createElement('div');
      h.className = 'dim';
      h.style.marginBottom = '4px';
      h.textContent = `Connected devices (${j.devices.length}) — synced live with this workspace:`;
      devEl.append(h);
      for (const d of j.devices) {
        const line = document.createElement('div');
        line.style.cssText = 'font-size:12px;padding:4px 6px;border-radius:6px;background:var(--g1);margin-bottom:4px';
        line.textContent = `${d.device} (${d.ip}) · paired at ${d.paired_at}`;
        devEl.append(line);
      }
    }
  }
  async function post(path, body) {
    const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.why || 'Pairing request failed');
    return j;
  }
  async function poll() {
    if (!isOpen('pair')) return stopPoll();
    try {
      const r = await fetch('/pair/status');
      if (r.ok) render(await r.json());
    } catch {}
    if (isOpen('pair')) timer = setTimeout(poll, 1200);
  }
  async function startPair() {
    $('pairerr').textContent = '';
    try {
      const j = await post('/pair/start', { scan: typeof SCAN === 'string' ? SCAN + LV : '' });
      render(j);
      stopPoll();
      timer = setTimeout(poll, 1200);
    } catch (e) {
      $('pairerr').textContent = e.message;
    }
  }
  async function decide(id, allow) {
    $('pairerr').textContent = '';
    try {
      render(await post('/pair/approve', { id, allow }));
    } catch (e) {
      $('pairerr').textContent = e.message;
    }
  }
  async function stopPair() {
    $('pairerr').textContent = '';
    try {
      render(await post('/pair/stop', {}));
    } catch (e) {
      $('pairerr').textContent = e.message;
    }
  }
  $('pairb').onclick = () => {
    if (isOpen('pair')) {
      stopPoll();
      return win('pair', 0);
    }
    win('pair', 1);
    startPair();
  };
  $('pairx').onclick = () => {
    stopPoll();
    win('pair', 0);
  };
  $('pairnew').onclick = startPair;
  $('pairstop').onclick = stopPair;
  globalThis.PairUI = {
    init() {
      if (B && B.visitor) $('pairb').style.display = 'none';
    },
  };
})();
