// 3D All Scrolls gallery (WebGL SHP1 renderer + category sidebar + detail drawer) for Scroll-Annotator.
'use strict';

const Gallery = (() => {
  let G = null,
    box = null,
    on = false,
    st = { cat: '', order: 'makers', q: '', open: null, vol: {}, still: false },
    styled = false;

  const esc = t =>
    String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const fmtUm = n => (n == null ? '' : (n < 10 ? +n.toFixed(2) : n < 100 ? +n.toFixed(1) : Math.round(n)) + ' \u00b5m');
  const fmtBytes = n =>
    n >= 1e12 ? (n / 1e12).toFixed(1) + ' TB' : n >= 1e9 ? Math.round(n / 1e9) + ' GB' : Math.round(n / 1e6) + ' MB';

  const STEPS = ['Scanned', 'Surfaces traced', 'Ink seen', 'Text read'];
  const I = {
    cup: '<svg viewBox="0 0 24 24"><path d="M7 4h10v5a5 5 0 0 1-10 0ZM7 6H4c0 3 1 5 3.5 5M17 6h3c0 3-1 5-3.5 5M12 14v4M8.5 20h7"/></svg>',
    here: '<svg viewBox="0 0 24 24"><path d="M20 6.5 9.5 17.5 4 12"/></svg>',
    x: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  };

  // ---- WebGL SHP1 3D scroll renderer (single hidden context copied into visible cards)
  const VS = `attribute vec3 p,n;attribute vec2 t;uniform vec4 turn;uniform vec2 lens;uniform float lift;varying vec3 N,P;varying vec2 T;
void main(){vec3 q=p;q=vec3(q.x*turn.x+q.z*turn.y,q.y,-q.x*turn.y+q.z*turn.x);q=vec3(q.x,q.y*turn.z-q.z*turn.w,q.y*turn.w+q.z*turn.z);q.y+=lift;
vec3 m=n;m=vec3(m.x*turn.x+m.z*turn.y,m.y,-m.x*turn.y+m.z*turn.x);N=vec3(m.x,m.y*turn.z-m.z*turn.w,m.y*turn.w+m.z*turn.z);P=q;T=t;
float z=lens.y-q.z;gl_Position=vec4(q.x*3.07768/lens.x,q.y*3.07768,(z-1.2)/2.5-.5,z);}`;
  const FS = `precision mediump float;uniform sampler2D pic;uniform float has,eye;varying vec3 N,P;varying vec2 T;
vec3 lin(vec3 s){return mix(s/12.92,pow((s+.055)/1.055,vec3(2.4)),step(.04045,s));}
void main(){vec3 n=normalize(N),v=normalize(vec3(0.,0.,eye)-P),l=normalize(vec3(1.,1.4,1.2)),h=normalize(l+v);if(!gl_FrontFacing)n=-n;
vec3 c=has>.5?lin(texture2D(pic,vec2(T.x,1.-T.y)).rgb):vec3(.0545,.0423,.0319);float m=has>.5?0.:.18,a=has>.5?.7225:.3844;
float nl=max(dot(n,l),0.),nv=max(dot(n,v),.001),nh=max(dot(n,h),0.),vh=max(dot(v,h),0.),a2=a*a,d=nh*nh*(a2-1.)+1.;
vec3 f0=mix(vec3(.04),c,m),fr=f0+(1.-f0)*exp2((-5.55473*vh-6.98316)*vh);float g=.5/max(nl*sqrt(a2+(1.-a2)*nv*nv)+nv*sqrt(a2+(1.-a2)*nl*nl),1e-5);
vec3 sky=mix(vec3(.0144,.0144,.0212),vec3(1.,.8879,.6867),.5*n.y+.5)*1.15;
vec3 o=c*(1.-m)*(sky+1.4*nl)/3.14159+1.4*nl*fr*(a2/(3.14159*d*d))*g+(has>.5?vec3(0.):vec3(.004,.0033,.0027));
o=mix(o*12.92,1.055*pow(max(o,0.),vec3(1./2.4))-.055,step(.0031308,o));gl_FragColor=vec4(o,1.);}`;

  let gl = null,
    cv = null,
    prog = null,
    U = {},
    noGL = false,
    shapes = new Map(),
    stages = [],
    seen = null,
    sized = null,
    raf = 0,
    last = 0,
    held = null,
    turn = new Map(),
    loads = 0,
    waits = [];

  function initGL() {
    if (gl || noGL) return;
    cv = document.createElement('canvas');
    cv.width = cv.height = 16;
    gl = cv.getContext('webgl', { antialias: true, alpha: true, premultipliedAlpha: true });
    if (!gl) {
      noGL = true;
      return;
    }
    const mk = (k, t) => {
      const s = gl.createShader(k);
      gl.shaderSource(s, t);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      return s;
    };
    prog = gl.createProgram();
    gl.attachShader(prog, mk(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, mk(gl.FRAGMENT_SHADER, FS));
    ['p', 'n', 't'].forEach((a, i) => gl.bindAttribLocation(prog, i, a));
    gl.linkProgram(prog);
    gl.useProgram(prog);
    for (const u of ['turn', 'lens', 'lift', 'pic', 'has', 'eye']) U[u] = gl.getUniformLocation(prog, u);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.SCISSOR_TEST);
    gl.clearColor(0, 0, 0, 0);
  }

  function unpackSHP1(b) {
    const v = new DataView(b);
    if (v.getUint32(0, false) !== 0x53485031) throw Error('bad shape');
    const n = v.getUint32(4, true),
      t = v.getUint32(8, true),
      pic = v.getUint32(12, true);
    let at = 16;
    const p = new Int16Array(b, at, n * 4);
    at += n * 8;
    const m = new Int8Array(b, at, n * 4);
    at += n * 4;
    const uv = pic ? new Uint16Array(b, at, n * 2) : null;
    if (pic) at += n * 4;
    let tall = 0,
      wide = 0;
    for (let k = 0; k < n * 4; k += 4) {
      tall = Math.max(tall, Math.abs(p[k + 1]));
      wide = Math.max(wide, Math.hypot(p[k], p[k + 2]));
    }
    return { n, t, p, m, uv, i: new Uint16Array(b, at, t * 3), tall: tall / 32767, wide: wide / 32767 };
  }

  async function loadShape(id) {
    if (shapes.has(id) || !gl) return;
    const o = { ok: false };
    shapes.set(id, o);
    if (loads >= 3) await new Promise(r => waits.push(r));
    loads++;
    try {
      const local=id.startsWith('local:');
      const s=local ? null : G?.scrolls.find(q=>q.id===id);
      if (!local && !s?.shape?.file) throw Error('no shape');
      const path=local ? 'gallery/preview/'+encodeURIComponent(id.slice(6)) : 'gallery/shape/'+encodeURIComponent(s.shape.file);
      const r=await fetch(path);
      if (!r.ok) throw Error(r.status);
      o.cropped=r.headers.get('X-Crop')==='1';
      const a = unpackSHP1(await r.arrayBuffer()),
        buf = (d, k = gl.ARRAY_BUFFER) => {
          const q = gl.createBuffer();
          gl.bindBuffer(k, q);
          gl.bufferData(k, d, gl.STATIC_DRAW);
          return q;
        };
      let pic = null;
      if (s?.shape.texture) {
        const im = new Image();
        im.src = 'gallery/shape/' + encodeURIComponent(s.shape.texture);
        await im.decode();
        pic = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, pic);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, im);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      }
      Object.assign(o, {
        p: buf(a.p),
        m: buf(a.m),
        uv: a.uv && buf(a.uv),
        i: buf(a.i, gl.ELEMENT_ARRAY_BUFFER),
        n: a.t * 3,
        pic,
        tall: a.tall,
        wide: a.wide,
        ok: true,
      });
    } catch {
      o.bad = true;
    } finally {
      loads--;
      waits.shift()?.();
      kick();
    }
  }

  const away = (o, x, wide) =>
    Math.max(1.6, Math.max(o.tall * Math.cos(x) + o.wide * Math.abs(Math.sin(x)) + 0.035, o.wide / wide) / 0.325 + 0.55 * o.wide);

  function drawOne(q, t) {
    const o = shapes.get(q.id);
    if (!o) return loadShape(q.id);
    const say = q.e.querySelector('p');
    if (o.bad) {
      if (say) say.textContent = '3D preview unavailable';
      return;
    }
    if (!o.ok) return;
    if (say) {
      say.remove();
      if (o.cropped) q.e.insertAdjacentHTML('beforeend','<small class="crop">CT preview · cropped</small>');
    }
    const dpr = Math.min(devicePixelRatio || 1, 2),
      w = Math.round(q.w * dpr),
      h = Math.round(q.h * dpr);
    if (!w || !h) return;
    if (q.c.width !== w || q.c.height !== h) {
      q.c.width = w;
      q.c.height = h;
    }
    if (cv.width < w || cv.height < h) {
      cv.width = Math.max(cv.width, w);
      cv.height = Math.max(cv.height, h);
    }
    const a = turn.get(q.id) || { y: 0, x: 0.25 },
      far = away(o, a.x, w / h);
    gl.viewport(0, 0, w, h);
    gl.scissor(0, 0, w, h);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniform4f(U.turn, Math.cos(a.y), Math.sin(a.y), Math.cos(a.x), Math.sin(a.x));
    gl.uniform2f(U.lens, w / h, far);
    gl.uniform1f(U.eye, far);
    gl.uniform1f(U.lift, st.still ? 0 : 0.035 * Math.sin(t / 1400 + q.k));
    gl.uniform1f(U.has, o.pic ? 1 : 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, o.p);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.SHORT, true, 8, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, o.m);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 3, gl.BYTE, true, 4, 0);
    if (o.uv) {
      gl.bindBuffer(gl.ARRAY_BUFFER, o.uv);
      gl.enableVertexAttribArray(2);
      gl.vertexAttribPointer(2, 2, gl.UNSIGNED_SHORT, true, 4, 0);
      gl.bindTexture(gl.TEXTURE_2D, o.pic);
    } else gl.disableVertexAttribArray(2);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, o.i);
    gl.drawElements(gl.TRIANGLES, o.n, gl.UNSIGNED_SHORT, 0);
    const ctx = q.c.getContext('2d');
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(cv, 0, cv.height - h, w, h, 0, 0, w, h);
  }

  function frame(t) {
    raf = 0;
    if (!on || document.hidden || !gl) return;
    if (!held && t - last < 32) {
      raf = requestAnimationFrame(frame);
      return;
    }
    const d = Math.min(0.1, (t - last) / 1000);
    last = t;
    const ids = new Set();
    for (const q of stages)
      if (q.in && !ids.has(q.id)) {
        ids.add(q.id);
        const a = turn.get(q.id) || turn.set(q.id, { y: q.k * 1.7, x: 0.25 }).get(q.id);
        if (!st.still && held?.id !== q.id) a.y += 0.55 * d;
      }
    for (const q of stages) if (q.in) drawOne(q, t);
    if (held || !st.still) raf = requestAnimationFrame(frame);
  }

  const kick = () => {
    if (!raf && on) raf = requestAnimationFrame(frame);
  };

  function gather() {
    seen?.disconnect();
    sized?.disconnect();
    if (!box) return;
    initGL();
    stages = [...box.querySelectorAll('.gstage[data-shape]')].map((e, k) => ({
      e,
      k: k % 7,
      id: e.dataset.shape,
      c: e.querySelector('canvas'),
      w: e.clientWidth,
      h: e.clientHeight,
      in: false,
    }));
    if (noGL) {
      for (const q of stages) {
        const p = q.e.querySelector('p');
        if (p) p.textContent = 'WebGL unavailable';
      }
      return;
    }
    const of = e => stages.find(q => q.e === e);
    seen = new IntersectionObserver(
      l => {
        for (const v of l) {
          const q = of(v.target);
          if (q) q.in = v.isIntersecting;
        }
        kick();
      },
      { root: box, rootMargin: '80px' },
    );
    sized = new ResizeObserver(l => {
      for (const v of l) {
        const q = of(v.target);
        if (q) {
          q.w = q.e.clientWidth;
          q.h = q.e.clientHeight;
        }
      }
      kick();
    });
    for (const q of stages) {
      seen.observe(q.e);
      sized.observe(q.e);
    }
  }

  function filtered() {
    if (!G) return [];
    const norm = t => String(t || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
    const q = norm(st.q).replace(/^p ?herc ?/, '').trim();
    const l = G.scrolls.filter(
      s =>
        (!st.cat || s.categories.includes(st.cat)) &&
        (!q || norm(`${s.id} ${s.name} ${s.called || ''} ${s.makers.status} ${s.makers.about}`).includes(q)),
    );
    const cmp = {
      makers: (a, b) => a.order - b.order,
      name: (a, b) => a.name.localeCompare(b.name, 'en', { numeric: true }),
      sharp: (a, b) => (a.finest_um ?? 999) - (b.finest_um ?? 999),
    }[st.order];
    return l.sort((a, b) => cmp(a, b) || a.order - b.order);
  }

  const stepsHtml = (stage, named) =>
    `<div class="gsteps${named ? ' named' : ''}">${STEPS.map(
      (n, i) => `<i class="${i < stage ? 'f' + (i + 1) : ''}" title="${n}">${named ? `<u>${n}</u>` : ''}</i>`,
    ).join('')}</div>`;

  const stageHtml = (s, big) =>
    s.shape
      ? `<div class="gstage${big ? ' big' : ''}" data-shape="${esc(s.id)}"><canvas></canvas><p>Loading 3D…</p></div>`
      : s.photo
        ? `<div class="gstage${big ? ' big' : ''} ph"><img src="gallery/shape/${encodeURIComponent(s.photo)}" alt="${esc(s.name)}" loading="lazy" draggable="false"></div>`
        : `<div class="gstage${big ? ' big' : ''} none"><p>No 3D preview</p></div>`;

  function shelfStage(scan,big=false) {
    const remote=scan.address.includes('://');
    const key=scan.address.toLowerCase().replace(/\/$/,'');
    const catalog=G?.scrolls||[];
    const match=catalog.find(s=>s.volumes.some(v=>v.url.toLowerCase().replace(/\/$/,'')===key)) ||
      catalog.find(s=>s.on_shelf?.some(entry=>entry.id===scan.id));
    if (match?.shape || (remote && match?.photo)) return stageHtml(match,big);
    return stageHtml({id:'local:'+scan.id,shape:!remote},big);
  }

  function detailHtml(s) {
    if (!s) return '';
    const vPick = st.vol[s.id] || s.volumes[0]?.url || '';
    const curV = s.volumes.find(v => v.url === vPick) || s.volumes[0];
    const localBtns = (s.on_shelf || [])
      .map(
        o =>
          `<button class="go" data-open="${esc(o.id)}">Open local: ${esc(o.name)}</button>`,
      )
      .join('');
    const volOpts = s.volumes
      .map(
        v =>
          `<button class="gvol${v.url === curV?.url ? ' on' : ''}" data-gvol="${esc(v.url)}" data-gsid="${esc(s.id)}"><b>${fmtUm(v.um) || '? µm'}</b><small>${esc(v.id)}${v.energy_keV ? ` · ${v.energy_keV} keV` : ''}${v.prize ? ' · Prize' : ''}</small></button>`,
      )
      .join('');
    return `<aside class="gone"><div class="gone-head"><h2>${esc(s.name)}</h2>${s.called ? `<span class="dim">${esc(s.called)}</span>` : ''}<button class="q ic" data-gshut="1" aria-label="Close">${I.x}</button></div>
<div class="gone-roll">${stageHtml(s, true)}
<div class="gmeta"><h4>Makers' progress</h4>${stepsHtml(s.makers.stage, true)}${s.makers.work ? `<p>${esc(s.makers.work)}</p>` : ''}${s.makers.about ? `<p class="dim">${esc(s.makers.about)}</p>` : ''}</div>
${localBtns ? `<div class="gmeta"><h4>Already on your shelf</h4><div class="row" style="gap:6px;flex-wrap:wrap">${localBtns}</div></div>` : ''}
${
  s.volumes.length
    ? `<div class="gmeta"><h4>Stream OME-Zarr directly (${s.volumes.length} volume${s.volumes.length === 1 ? '' : 's'})</h4><div class="gvols">${volOpts}</div></div>`
    : `<p class="dim" style="margin-top:12px">No directly streamable OME-Zarr volume listed for this item yet.</p>`
}</div>
${
  curV
    ? `<div class="gone-foot"><button class="go" style="width:100%" data-gstream="${esc(curV.url)}" data-gname="${esc(s.name + (curV.um ? ` (${curV.um} µm)` : ''))}" data-gum="${curV.um ?? ''}">Open &amp; Stream ${fmtUm(curV.um)} (${esc(curV.id)})</button></div>`
    : ''
}</aside>`;
  }

  function renderHtml() {
    if (!G) return '<div class="gempty">Loading Vesuvius Challenge scroll gallery…</div>';
    const cats = [{ id: '', name: 'Everything', count: G.scrolls.length, what: 'every public scroll and fragment' }, ...G.categories];
    const curCat = cats.find(c => c.id === st.cat) || cats[0];
    const list = filtered();
    const sel = st.open ? G.scrolls.find(s => s.id === st.open) : null;
    const free = G.disk?.free || 0,
      total = G.disk?.total || 1,
      pct = Math.min(100, Math.round((100 * free) / Math.max(total, 1)));
    const cards = list
      .map(s => {
        const badges = [
          s.prize && `<b class="gsign prize">${I.cup}Prize</b>`,
          s.on_shelf?.length && `<b class="gsign here">${I.here}On this PC</b>`,
        ]
          .filter(Boolean)
          .join('');
        return `<article class="gcard${st.open === s.id ? ' on' : ''}" data-gopen="${esc(s.id)}" tabindex="0" role="button"><div class="gsigns">${badges}</div>${stageHtml(s, false)}<h3><span>${esc(s.name)}</span>${s.kind === 'fragment' ? '<em>Fragment</em>' : s.called ? `<em>${esc(s.called)}</em>` : ''}</h3>${stepsHtml(s.makers.stage, false)}<p class="gl"><b>${esc(s.makers.stage_name)}</b><span>${s.finest_um ? 'scanned at ' + fmtUm(s.finest_um) : ''}</span></p><p class="gl"><span>${s.volumes.length ? `${s.volumes.length} OME-Zarr${s.volumes.length === 1 ? '' : 's'}` : 'Metadata only'}</span><span>${s.on_shelf?.length ? 'Local ready' : s.volumes.length ? 'Streamable' : ''}</span></p></article>`;
      })
      .join('');
    return `<div class="gwrap${sel ? ' opened' : ''}">
<nav class="gcats">${cats.map(c => `<button class="q${c.id === st.cat ? ' on' : ''}" data-gcat="${esc(c.id)}"><span>${esc(c.name)}</span><i>${c.count}</i></button>`).join('')}
<div class="gunder"><p><b>${fmtBytes(free)} free</b> on this PC</p><div class="gmeter"><i style="width:${pct}%"></i></div><p class="dim">Click any scroll to stream directly or open your local copy.</p></div></nav>
<section class="ggrid"><p class="gwhat"><b>${esc(curCat.name)}</b>: ${esc(curCat.what)}. ${list.length} shown.</p>
<p class="gleg"><span>Makers' progress:</span>${STEPS.map((n, i) => `<b><i class="f${i + 1}"></i>${n}</b>`).join('')}</p>
${list.length ? `<div class="gcards">${cards}</div>` : '<p class="gempty">No scrolls match your search.</p>'}</section>
${detailHtml(sel)}</div>`;
  }

  function ensureStyle() {
    if (styled) return;
    styled = true;
    const s = document.createElement('style');
    s.textContent = `
#shelf .ghdr-mid{display:flex;align-items:center;gap:8px;margin-left:8px}
#shelf .gtabs{display:inline-flex;background:var(--g1);border-radius:var(--r);padding:2px;gap:2px}
#shelf .gtabs button{height:28px;padding:0 12px;border:0;background:transparent;font-weight:600}
#shelf .gtabs button.on{background:var(--on);color:var(--text)}
#shelf .gwrap{display:flex;flex:1;min-height:0;overflow:hidden}
#shelf .gcats{width:206px;flex:none;display:flex;flex-direction:column;gap:2px;padding:12px 8px;background:var(--sheet);border-right:1px solid var(--h1);overflow:hidden auto}
#shelf .gcats>button{display:flex;justify-content:space-between;align-items:center;height:32px;padding:0 10px;font-weight:500;flex:none}
#shelf .gcats i{font-style:normal;color:var(--muted);font-variant-numeric:tabular-nums}
#shelf .gcats button.on{background:var(--on);color:var(--text)}
#shelf .gcats button.on i{color:inherit}
#shelf .gunder{margin-top:auto;padding:14px 8px 4px;font-size:12px}
#shelf .gmeter{height:5px;border-radius:9px;background:var(--g3);overflow:hidden;margin:6px 0}
#shelf .gmeter i{display:block;height:100%;background:var(--coral);border-radius:9px}
#shelf .ggrid{flex:1;min-width:0;overflow:hidden auto;padding:14px 18px 28px}
#shelf .gwhat{color:var(--muted);margin-bottom:8px;font-size:13px}#shelf .gwhat b{color:var(--text)}
#shelf .gleg{display:flex;flex-wrap:wrap;gap:4px 16px;margin:0 0 14px;font-size:12px;color:var(--muted)}
#shelf .gleg b{display:inline-flex;align-items:center;gap:6px;font-weight:500;color:var(--text2)}
#shelf .gleg i{width:18px;height:4px;border-radius:9px;display:inline-block}
#shelf .gcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(228px,1fr));gap:14px}
#shelf .gcard{position:relative;padding:0 14px 12px;border-radius:var(--R);background:var(--sheet);cursor:pointer;transition:background .15s}
#shelf .gcard:hover{background:var(--float)}
#shelf .gcard.on{background:var(--float);box-shadow:inset 0 0 0 1.5px var(--coral)}
#shelf .gstage{position:relative;height:170px;margin:0 -14px 8px;border-radius:var(--R) var(--R) 0 0;background:radial-gradient(ellipse 42% 9% at 50% 88%,rgba(0,0,0,.5),transparent),radial-gradient(ellipse 75% 80% at 50% 42%,#2b3442,#171b24 62%,transparent);overflow:hidden}
#shelf .gstage[data-shape]{cursor:grab}
#shelf .gstage canvas{position:absolute;inset:0;width:100%;height:100%;filter:brightness(1.45)}
#shelf .gstage img{width:100%;height:100%;object-fit:contain;display:block;padding:12px}
#shelf .gstage p{position:absolute;inset:0;display:grid;place-items:center;color:var(--muted);font-size:12px;margin:0}
#shelf .gstage.big{height:240px;margin:0 0 12px;border-radius:var(--R)}
#shelf .gsigns{position:absolute;left:10px;top:10px;z-index:1;display:flex;gap:5px;flex-wrap:wrap}
#shelf .gsign{display:inline-flex;align-items:center;gap:4px;height:21px;padding:0 8px 0 6px;border-radius:var(--r);font-size:11px;font-weight:600;background:#23252f}
#shelf .gsign svg{width:13px;height:13px}
#shelf .gsign.prize{color:#f0c564}#shelf .gsign.here{color:var(--ready)}
#shelf .gcard h3{display:flex;align-items:baseline;gap:8px;font-size:15px;color:var(--text);margin:0}
#shelf .gcard em{font-style:normal;font-weight:500;color:var(--muted);font-size:12px}
#shelf .gsteps{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;margin:8px 0 6px}
#shelf .gsteps i{height:4px;border-radius:9px;background:var(--g3)}
#shelf .gsteps.named i{height:auto;background:none!important;font-style:normal;font-size:11px;color:var(--muted)}
#shelf .gsteps.named i::before{content:"";display:block;height:4px;border-radius:9px;margin-bottom:4px;background:var(--g3)}
#shelf .gsteps u{text-decoration:none}
#shelf .gsteps .f1,#shelf .gleg .f1,#shelf .gsteps.named .f1::before{background:#66788a}
#shelf .gsteps .f2,#shelf .gleg .f2,#shelf .gsteps.named .f2::before{background:#5b9bc4}
#shelf .gsteps .f3,#shelf .gleg .f3,#shelf .gsteps.named .f3::before{background:#d08a4e}
#shelf .gsteps .f4,#shelf .gleg .f4,#shelf .gsteps.named .f4::before{background:#d9ab4a}
#shelf .gl{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--text2);margin:3px 0 0}
#shelf .gl b{color:var(--text);font-weight:600}#shelf .gl span:last-child{color:var(--muted);white-space:nowrap}
#shelf .gone{width:min(420px,42vw);flex:none;border-left:1px solid var(--h1);background:var(--sheet);display:flex;flex-direction:column}
#shelf .gone-head{display:flex;align-items:center;gap:8px;padding:10px 16px;border-bottom:1px solid var(--h1)}
#shelf .gone-head h2{margin:0;font-size:17px}#shelf .gone-head button{margin-left:auto}
#shelf .gone-roll{flex:1;min-height:0;overflow:hidden auto;padding:14px 16px}
#shelf .gone-foot{flex:none;padding:12px 16px;border-top:1px solid var(--h1);background:var(--float)}
#shelf .gmeta{margin-top:12px}#shelf .gmeta h4{margin:0 0 6px;font-size:13px}
#shelf .gvols{display:grid;gap:6px}
#shelf .gvol{display:flex;justify-content:space-between;align-items:center;padding:8px 10px;background:var(--g1);border:1px solid transparent;border-radius:var(--r);text-align:left}
#shelf .gvol.on{background:var(--on);border-color:var(--onh)}
#shelf .gvol small{color:var(--muted);font-size:11px}
#shelf .gempty{margin:auto;padding:40px;color:var(--muted);text-align:center}
@media(max-width:760px){#shelf .gwrap{flex-direction:column}#shelf .gcats{width:auto;flex-direction:row;overflow:auto hidden;border-right:0;border-bottom:1px solid var(--h1)}#shelf .gunder{display:none}#shelf .gone{width:auto;border-left:0;border-top:1px solid var(--h1)}}`;
    document.head.append(s);
  }

  function wireDrag(el) {
    if (el._gdrag) return;
    el._gdrag = true;
    el.addEventListener('pointerdown', e => {
      const c = e.target.closest('.gstage[data-shape]');
      if (!c || e.button) return;
      held = { id: c.dataset.shape, e: c, x: e.clientX, y: e.clientY, go: false, n: e.pointerId };
    });
    el.addEventListener('pointermove', e => {
      if (!held || e.pointerId !== held.n) return;
      const dx = e.clientX - held.x,
        dy = e.clientY - held.y;
      if (!held.go) {
        if (Math.hypot(dx, dy) < 5) return;
        held.go = true;
        try {
          held.e.setPointerCapture(e.pointerId);
        } catch {}
      }
      const a = turn.get(held.id);
      if (a) {
        a.y += dx / 110;
        a.x = Math.max(-1.4, Math.min(1.4, a.x + dy / 110));
      }
      held.x = e.clientX;
      held.y = e.clientY;
      kick();
    });
    const up = () => {
      if (!held) return;
      const moved = held.go;
      held = null;
      if (moved) {
        el._gnoclick = true;
        setTimeout(() => (el._gnoclick = false), 0);
      }
      kick();
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }

  async function fetchList(refresh) {
    try {
      const r = await fetch('gallery/list' + (refresh ? '?refresh=1' : ''));
      if (r.ok) G = await r.json();
    } catch {}
  }

  function attach(b) {
    box = b;
    on = true;
    ensureStyle();
    wireDrag(b);
    gather();
    kick();
  }

  function detach() {
    on = false;
    held = null;
    cancelAnimationFrame(raf);
    raf = 0;
    seen?.disconnect();
    sized?.disconnect();
  }

  return {
    get state() {
      return st;
    },
    get data() {
      return G;
    },
    fetchList,
    shelfStage,
    renderHtml,
    attach,
    detach,
  };
})();
