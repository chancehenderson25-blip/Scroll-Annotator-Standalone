// The shelf of scans.
'use strict';

// ---- the shelf: the scans the user added. Open one, go on where one left off, add one, set one right
const Shelf = (() => {
  let box = null,
    leave = null,
    on = false,
    D = null,
    catalogFailed = false,
    adding = false,
    editing = '',
    say = '',
    busy = '',
    first = {},
    tab = 'all',
    mine = {q:'', order:'recent', cat:'', selected:'', levels:{}};
  const esc = t =>
      String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]),
    count = (n, w) => `${n.toLocaleString('en-US')} ${w}${n === 1 ? '' : 's'}`,
    um = l =>
      l.every(v => Math.abs(v / l[0] - 1) < 0.001)
        ? `${+l[0].toFixed(3)} \u00b5m`
        : `${l.map(v => +v.toFixed(3)).join(' x ')} \u00b5m (z, y, x)`;
  const sizeWord = l => ['Full size', 'Half size', 'A quarter', 'An eighth', 'A 16th', 'A 32nd'][l] || `1 / ${2 ** l}`,
    unread = l => (l?.length ? `. <b>Couldn\u2019t be read: ${l.map(v => sizeWord(v).toLowerCase()).join(', ')}</b>` : ''),
    marked = q =>
      !q
        ? 'Nothing marked yet'
        : [
            q.wraps && count(q.wraps, 'wrap'),
            q.others && count(q.others, 'other structure'),
            count(q.slices, 'marked slice'),
            q.places && count(q.places, 'place'),
          ]
            .filter(Boolean)
            .join(', ') + (q.skipped ? `. ${count(q.skipped, 'damaged line')} in the marks file passed over` : '');
  const field = (n, w, v = '', more = '') =>
    `<label><span>${w}</span><input name="${n}" type="text" value="${esc(v)}" autocomplete="off" spellcheck="false" ${more}></label>`;
  const edit = q =>
    `<form class="edit" data-for="${q.id}"><div class="three">${field('name', 'Name', q.name)}${field('um', `Voxel size in \u00b5m${q.um_from === 'you' ? ' (custom)' : ' (from scan)'}`, q.um.join(' '))}${q.window ? field('window', 'Display range (black, white)', q.window.join(' ')) : ''}${D.visitor ? '' : field('address', 'Folder path or URL', q.address)}</div><div class="row"><button class="go">Save</button><button type="button" class="q" data-edit="">Cancel</button><span class="grow"></span><button type="button" class="bad" data-off="${q.id}">Remove</button></div><p class="dim">Annotations stay in the data folder and reappear if you re-add this scan.</p></form>`;
  const one = q =>
    `<article class="${q.id === SCAN && B ? 'open' : ''}"><div class="row"><div class="what"><h2>${esc(q.name)}</h2><p>${um(q.um)} a voxel, ${q.shape[2]} x ${q.shape[1]}, ${count(q.shape[0], 'slice')}${q.channels > 1 ? `, channel 1 of ${q.channels}` : ''}${q.left_out ? `. ${count(q.left_out, 'size')} skipped` : ''}${unread(q.unread)}${q.files ? `. TIFF stack: ${esc(q.files[0])} \u2013 ${esc(q.files[1])}` : ''}</p><p>${marked(q.marked)}</p></div>${q.sizes.length > 1 ? `<select class="how" data-size="${q.id}" aria-label="Resolution">${q.sizes.map(l => `<option value="${l}"${B && q.id === SCAN && l === B.level ? ' selected' : ''}>${sizeWord(l)}, ${um([q.um[2] * 2 ** l])}</option>`).join('')}</select>` : ''}<button class="go" data-open="${q.id}">${q.marked || q.id === SCAN ? 'Resume' : 'Open'}</button><button class="q" data-edit="${q.id}">Edit</button></div>${editing === q.id ? edit(q) : ''}</article>`;
  const add = () =>
    D.visitor
      ? `<section class="add"><h2>Add a scan</h2><p class="dim">Only on the computer that runs the app, from a page opened there at 127.0.0.1.</p>${D.sample ? '' : '<div class="row"><button type="button" data-sample="1">Make a small made-up scroll to try it on</button></div>'}</section>`
      : `<form class="add"><h2>Add a scan</h2><div class="three">${field('address', 'A local folder (OME-Zarr, TIFF slices, or packed .dat/.idx.npy) or an OME-Zarr URL', first.address, 'required placeholder="C:\\scans\\roll.zarr or https://..."')}${field('name', 'Name, if you like', first.name)}</div>${first.need ? `<div class="three">${field('um', 'Voxel size in \u00b5m: this scan doesn\u2019t say it. One number, or three for z, y and x', first.um, 'required inputmode="decimal"')}</div>` : ''}<div class="row"><button class="go">Add</button><button type="button" class="q" data-browse="1">Browse\u2026</button>${D.sample ? '' : '<button type="button" data-sample="1">Make a small made-up scroll to try it on</button>'}</div></form>`;
  // the small piece of a real scan: whose it is and on what terms stands there before anything is fetched
  const real = () => {
    const p = D.piece,
      there = D.scans.some(q => /(^|[\\/]public[\\/])PHerc-814-piece\.zarr$/.test(q.address)),
      a = (u, t) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`,
      words = `<p>${esc(p.what)}</p><p><b>Terms:</b> ${a(p.license_url, p.license)}. ${esc(p.terms)}</p><p><b>Credit:</b> ${esc(p.credit)} ${a(p.credit_url, 'How to cite')}. ${esc(p.volume)}.</p>`;
    return there
      ? `<details class="real"><summary>${esc(p.title)}: terms and credit</summary>${words}</details>`
      : `<section class="real"><h2>${esc(p.title)}</h2>${words}<div class="row"><button type="button" data-piece="1">${p.there ? 'Put it on the shelf again' : 'Fetch this piece'}</button></div></section>`;
  };
  const remote = q=>q.address.includes('://');
  function card(q) {
    const active=q.id===SCAN && B;
    const selected=mine.levels[q.id] ?? (active ? B.level : q.sizes[0]);
    const level=q.sizes.length>1
      ? `<select class="how" data-size="${q.id}" aria-label="Resolution">${q.sizes.map(l=>`<option value="${l}"${l===selected?' selected':''}>${sizeWord(l)}, ${um([q.um[2]*2**l])}</option>`).join('')}</select>`
      : '';
    return `<article class="gcard mycard${active?' open':''}${mine.selected===q.id?' on':''}" data-mine="${q.id}">
      <div class="gsigns"><b class="gsign here">${active?'Drawing':remote(q)?'Streaming':'Local'}</b></div>
      ${Gallery.shelfStage(q)}
      <div class="what"><h2>${esc(q.name)}</h2>
        <p>${um(q.um)} · ${count(q.shape[0],'slice')}${unread(q.unread)}</p>
        <p>${marked(q.marked)}</p></div>
      ${level}
      <div class="row"><button class="go" data-open="${q.id}">${q.marked||active?'Resume':'Open'}</button>
        <button class="q" data-edit="${q.id}">Edit</button>
        <button class="q" data-mine="${q.id}">Details</button></div></article>`;
  }
  function library() {
    const categories=[['','Everything',()=>true],['work','Annotated',q=>q.marked?.slices>0],
      ['local','Local scans',q=>!remote(q)],['stream','Streaming',remote]];
    const filters=categories.map(([id,label,test])=>`<button class="q${mine.cat===id?' on':''}" data-filter="${id}"><span>${label}</span><i>${D.scans.filter(test).length}</i></button>`).join('');
    const [,label,test]=categories.find(([id])=>id===mine.cat);
    const list=D.scans.filter(q=>test(q)&&q.name.toLowerCase().includes(mine.q.trim().toLowerCase()));
    if (mine.order==='name') list.sort((a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true}));
    if (mine.order==='sharp') list.sort((a,b)=>a.um[2]-b.um[2]);
    const q=D.scans.find(s=>s.id===(editing||mine.selected));
    const drawer=adding ? `<aside class="gone"><div class="gone-head"><h2>Add scan</h2><button class="q" data-dismiss="1" aria-label="Close">&times;</button></div>
      <div class="gone-roll">${add()}${real()}</div></aside>` : q ? `<aside class="gone"><div class="gone-head"><h2>${esc(q.name)}</h2><button class="q" data-dismiss="1" aria-label="Close details">×</button></div>
      <div class="gone-roll">${Gallery.shelfStage(q,true)}
      <p>${q.shape[2]} × ${q.shape[1]} × ${q.shape[0]} voxels · ${um(q.um)}</p>
      <p>${marked(q.marked)}${q.channels>1?`, channel 1 of ${q.channels}`:''}${q.left_out?`. ${count(q.left_out,'size')} skipped`:''}</p>
      <p class="dim">${esc(q.address)}</p>
      ${editing?edit(q):`<div class="row"><button class="go" data-open="${q.id}">${q.marked||q.id===SCAN?'Resume':'Open'}</button><button class="q" data-edit="${q.id}">Edit</button></div>`}</div></aside>` : '';
    return `<div class="gwrap library"><nav class="gcats">${filters}<div class="gunder"><p class="dim">Drag a preview to rotate it. Click a card for scan details.</p></div></nav>
      <section class="ggrid"><p class="gwhat"><b>${label}</b> · ${count(list.length,'scan')}</p>
      <div class="gcards">${list.map(card).join('')||'<p class="dim">No scans here yet.</p>'}</div>
      </section>${drawer}</div>`;
  }
  function render() {
    if (!on) return;
    const back = B ? `<button class="q" data-back="1">${ic('back')}Drawing</button>` : '';
    if (!D) {
      box.innerHTML = `<header>${back}<h1>Scans</h1></header><main><p class="dim">${say ? esc(say) : 'Loading…'}</p></main>`;
      return;
    }
    const showAll = !D.visitor && typeof Gallery !== 'undefined' && tab === 'all';
    const gs = typeof Gallery !== 'undefined' ? Gallery.state : null;
    const tabs = D.visitor
      ? '<h1>Scans</h1>'
      : `<div class="gtabs"><button class="${showAll ? 'on' : ''}" data-tab="all">All scrolls</button><button class="${!showAll ? 'on' : ''}" data-tab="mine">My scrolls</button></div>`;
    const tools = showAll
      ? `<span class="grow"></span><input id="gq" type="text" value="${esc(gs.q)}" placeholder="Search scrolls…" style="width:190px" autocomplete="off"><select id="gorder" style="width:136px"><option value="makers"${gs.order === 'makers' ? ' selected' : ''}>Furthest first</option><option value="name"${gs.order === 'name' ? ' selected' : ''}>Name</option><option value="sharp"${gs.order === 'sharp' ? ' selected' : ''}>Sharpest</option></select><button class="q" data-gstill="1">${gs.still ? 'Spin' : 'Hold still'}</button>`
      : '';
    const myTools = `<span class="grow"></span><input id="mySearch" type="text" value="${esc(mine.q)}" placeholder="Search my scrolls…" autocomplete="off">
      <select id="myOrder" aria-label="Sort scans">${[['recent','Recent first'],['name','Name'],['sharp','Sharpest']].map(([k,v])=>`<option value="${k}"${mine.order===k?' selected':''}>${v}</option>`).join('')}</select>
      <button class="q" data-gstill="1">${gs?.still?'Spin':'Hold still'}</button><button class="go" data-newscan="1">+ Add scan</button>`;
    const notice = busy
      ? `<p class="say busy" role="status" style="margin:8px 14px">${esc(busy)}</p>`
      : say
        ? `<p class="say" role="alert" style="margin:8px 14px">${esc(say)}</p>`
        : '';
    if (showAll) {
      const contents = catalogFailed ? '<div class="gempty">Gallery unavailable. Open My scrolls to use local scans. <button data-retry="1">Retry</button></div>' : Gallery.renderHtml();
      const start = !D.scans.length ? '<div class="firstScan"><button class="go" data-sample="1">Try sample offline</button><button data-newscan="1">+ Add scan</button></div>' : '';
      box.innerHTML = `<header>${back}${tabs}${tools}</header>${notice}${start}${contents}<footer>${esc(Gallery.data?.credit || '')}</footer>`;
      Gallery.attach(box);
    } else if (!D.visitor && gs) {
      box.innerHTML=`<header>${back}${tabs}${myTools}</header>${notice}${library()}<footer>${whoWord(D.open_to)} Annotations saved in ${esc(D.folder)}/marks.</footer>`;
      Gallery.attach(box);
    } else {
      if (typeof Gallery !== 'undefined') Gallery.detach();
      box.innerHTML = `<header>${back}${tabs}</header><main>${notice}${D.scans.map(one).join('') || '<p class="dim">No scans added yet. Pick a scroll under All scrolls or click Browse\u2026 to open a local folder.</p>'}${add()}${real()}</main><footer>${whoWord(D.open_to)} ${D.folder ? `Annotations saved in ${esc(D.folder)}/marks.` : 'Annotations are saved on the host computer.'}</footer>`;
    }
    if (busy) for (const e of box.querySelectorAll('button,input,select')) e.disabled = true;
  }
  async function ask(what, body, words) {
    busy = words;
    say = '';
    render();
    let j = null;
    try {
      const a = await fetch('shelf/' + what, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      j = await a.json();
      if (!a.ok) {
        say = j.why || 'That didn\u2019t work';
        if (j.need !== 'um') j = null;
      }
    } catch {
      say = 'The program doesn\u2019t answer. Is it still running?';
    }
    busy = '';
    return j;
  }
  async function load() {
    try {
      const a = await fetch('shelf');
      if (!a.ok) throw 0;
      D = await a.json();
    } catch {
      if (!D) say = 'The program doesn\u2019t answer. Is it still running?';
    }
    render();
    if (D && !D.visitor) {
      if (typeof Gallery !== 'undefined' && !Gallery.data) Gallery.fetchList(false).then(()=>{
        catalogFailed=!Gallery.data;
        if (!on) return;
        if (catalogFailed && tab !== 'all') return;
        if (tab==='all') return render();
        // Upgrade CT previews to catalog meshes without resetting open forms.
        for (const el of box.querySelectorAll('.mycard')) {
          const scan=D.scans.find(q=>q.id===el.dataset.mine);
          if (scan) el.querySelector('.gstage').outerHTML=Gallery.shelfStage(scan);
        }
        Gallery.attach(box);
      });
    }
  }
  const go = i => {
    const sharpest = D.scans.find(q => q.id === i).sizes[0],
      l = +(box.querySelector(`[data-size="${CSS.escape(i)}"]`)?.value ?? sharpest);
    if (B && i === SCAN && l === B.level) return close();
    close(l === sharpest ? i : `${i}@${l}`);
  };
  async function press(e) {
    if (box._gnoclick) return;
    if (e.target.closest('input,select')) return;
    const t = e.target.closest('button,[data-gopen],[data-mine]');
    if (!t || busy) return;
    const v = t.dataset;
    if (v.mine || v.dismiss || v.tab || 'edit' in v || 'filter' in v) adding=false;
    if (v.dismiss) say="";
    if (v.retry) {
      catalogFailed=false;
      return load();
    }
    if (v.newscan) {
      tab='mine';
      adding=true;
      mine.selected=editing=say='';
      render();
      const f=box.querySelector('form.add');
      f.scrollIntoView({block:'center'});
      f.elements.address.focus();
    } else if (v.mine || v.dismiss || 'filter' in v) {
      editing='';
      mine.selected=v.mine||'';
      if ('filter' in v) mine.cat=v.filter;
      render();
    } else if (v.tab) {
      editing=mine.selected='';
      tab = v.tab;
      render();
    } else if (v.gstill) {
      Gallery.state.still = !Gallery.state.still;
      render();
    } else if ('gcat' in v) {
      Gallery.state.cat = v.gcat;
      Gallery.state.open = null;
      render();
    } else if (v.gshut) {
      Gallery.state.open = null;
      render();
    } else if (v.gvol && v.gsid) {
      Gallery.state.vol[v.gsid] = v.gvol;
      render();
    } else if (v.gstream) {
      const body = { address: v.gstream, name: v.gname || '' };
      if (v.gum) body.um = v.gum;
      const j = await ask('add', body, `Opening ${v.gname || 'scroll'}…`);
      if (j) close(j.id);
      else render();
    } else if (v.gopen) {
      Gallery.state.open = v.gopen;
      render();
    } else if (v.back) close();
    else if (v.open) go(v.open);
    else if ('edit' in v) {
      mine.selected='';
      editing = v.edit === editing ? '' : v.edit;
      say = '';
      render();
    } else if (v.browse) {
      const inp = box.querySelector('form.add input[name="address"]');
      const nameInp = box.querySelector('form.add input[name="name"]');
      first = { ...first, address: inp?.value ?? first.address ?? '', name: nameInp?.value ?? first.name ?? '' };
      const j = await ask('browse', { start: first.address }, 'Choose a scan folder in the window that opened\u2026');
      if (j?.path) first = { ...first, address: j.path };
      render();
    } else if (v.sample) {
      const j = await ask('sample', { ok: 1 }, 'Making the made-up scroll. That takes some seconds');
      if (j) close(j.id);
      else render();
    } else if (v.piece) {
      const j = await ask('piece', { ok: 1 }, 'Fetching the piece, about 34 MB. That takes some seconds');
      if (j) close(j.id);
      else render();
    } else if (v.off) {
      if (t.classList.contains('arm')) {
        const j = await ask('remove', { id: v.off }, 'Taking it off');
        if (j) {
          D = j;
          editing = '';
          if (v.off === SCAN && B) {
            for (const q of [SS, LS]) q.removeItem('sa-scan');
            return location.reload();
          }
        }
        render();
      } else {
        t.classList.add('arm');
        t.textContent = 'Again: take it off';
      }
    }
  }
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    const f = Object.fromEntries(new FormData(e.target)),
      i = e.target.dataset.for;
    if (i) {
      const j = await ask(
        'change',
        {
          id: i,
          name: f.name,
          um: f.um,
          address: f.address,
          ...(f.window !== undefined ? { window: f.window.trim().split(/[ ,;]+/) } : {}),
        },
        'Looking at the scan',
      );
      if (j) {
        D = j;
        editing = '';
        if (i === SCAN && B) return location.reload();
      }
      return render();
    }
    first = { ...first, ...f };
    const j = await ask('add', f, 'Looking at the scan');
    if (j?.need) {
      first.need = true;
      first.um = f.um || j.guess || '';
      say += j.guess ? ` Its name suggests ${j.guess} \u00b5m: is that right?` : ' Give it in micrometers.';
    } else if (j) {
      first = {};
      return close(j.id);
    }
    render();
  }
  async function open(b, back, why) {
    leave = back;
    if (!box) {
      box = b;
      box.addEventListener('click', press);
      box.addEventListener('submit', submit);
      box.addEventListener('input', e => {
        if (e.target.closest('form.add') && e.target.name) first[e.target.name]=e.target.value;
        if (e.target.id === 'gq' || e.target.id==='mySearch') {
          const id=e.target.id;
          if (id==='mySearch') { mine.q=e.target.value; mine.selected=editing=''; }
          else Gallery.state.q = e.target.value;
          const pos = e.target.selectionStart;
          render();
          const inp = box.querySelector('#'+id);
          if (inp) {
            inp.focus();
            inp.setSelectionRange(pos, pos);
          }
        }
      });
      box.addEventListener('change', e => {
        if (e.target.dataset.size) mine.levels[e.target.dataset.size]=+e.target.value;
        else if (e.target.id==='myOrder') { mine.order=e.target.value; render(); }
        else if (e.target.id === 'gorder') {
          Gallery.state.order = e.target.value;
          render();
        }
      });
    }
    adding=false;
    on = true;
    say = why || '';
    editing = '';
    render();
    await load();
  }
  function close(to) {
    if (!on) return;
    if (!to && !B) return;
    if (typeof Gallery !== 'undefined') Gallery.detach();
    on = false;
    leave?.(to);
  }
  // Esc: out of a field, then out of what is being changed, then back to the drawing. The page's own keys are silent meanwhile
  function key(e) {
    if (e.key !== 'Escape') return;
    const f = document.activeElement;
    if (f && /^(INPUT|SELECT)$/.test(f.tagName)) f.blur();
    else if (adding || editing || mine.selected) {
      adding=false;
      editing = mine.selected = '';
      render();
    } else close();
  }
  return { open, close, key };
})();
