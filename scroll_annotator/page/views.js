// Each cell owns its DOM, camera and plane. Linked cells reference the same
// focus object. The brush and existing XY tools consume the active camera.
'use strict';
const Views = (() => {
  const grid = $('grid'), modes = {xy:'XY', xz:'XZ', yz:'YZ', cross:'Cross-wrap', along:'Along-wrap', angle:'Oblique'};
  let active, current, focus, cells = [], targeting = false, synced = true;
  let zoomLinked = false, expanded = null, arrangement = '', resizeFrame;
  let preset='auto', lastClick, main, vacant=3;
  const blank=document.createElement('div');
  blank.className='emptySlot';
  blank.innerHTML='<button>+ View</button>Drop a view here';
  blank.querySelector('button').onclick=()=>count(cells.length+1);
  const sizes = new Map();
  const grabbing = () => !targeting && (mode==='hand' || bare());
  const minZ = () => B.packed_z?.[0] ?? 0;
  const maxZ = () => B.packed_z?.[1] ?? B.d-1;
  const vertical = () => !!current && current.mode !== 'xy';
  const bare = () => current?.raw;
  const center = () => [current.f.y + .5, current.f.x + .5];
  const floorScale = v => Math.max(.08, v.W / 3072, v.H / 3072);
  const minimum = () => floorScale(active);
  const single = () => small || cells.length === 1;
  function save() {
    if (active) Object.assign(active, {ox, oy, s, W, H});
  }
  // Synchronous rendering only: never retain this binding across an await.
  function bind(v) {
    current = v;
    c = v.canvas;
    g = g0 = v.ctx;
    ({ox, oy, s, W, H} = v);
    k = v.f.z - B.z0;
  }
  function activate(v) {
    if (active === v) return true;
    if (act || touches.size || pens.down) return false;
    save();
    active = v;
    bind(v);
    lastAt = m = null;
    $('z').value = k;
    $('zn').value = N(Z());
    $('ex').checked = exam.has(Z());
    draw();
    return true;
  }
  function make(canvas, type) {
    if (!canvas) { canvas = document.createElement('canvas'); attachHand(canvas); }
    const el = document.createElement('section');
    el.className = 'viewport';
    el.innerHTML = `<header>
      <span class="grip" title="Drag onto another view to swap positions">⠿</span>
      <select aria-label="Orientation">${Object.entries(modes).map(([a,b])=>`<option value="${a}">${b}</option>`).join('')}</select>
      <input aria-label="Plane angle in degrees" type="number" min="-180" max="180" hidden>
      <button title="Previous slice (Q)">−</button><output></output><button title="Next slice (E)">+</button>
      <button title="Link or unlink movement (H)">Linked</button>
      <button title="Center on focus">◎</button><button class="expand" title="Maximize view">⛶</button><button title="Close view">×</button></header>
      <div class="surface"></div><small></small>`;
    el.querySelector('.surface').append(canvas);
    grid.append(el);
    const v = {el, canvas, ctx:canvas.getContext('2d'), f:focus, mode:type, W:0, H:0, ox:0, oy:0, s:1,
      select:el.querySelector('select'), angle:el.querySelector('input'), label:el.querySelector('output'), status:el.querySelector('small')};
    if (!synced) v.f={...active.f};
    cells.push(v);
    v.select.value = type;
    if (type==='xz' || type==='yz') v.dir=type==='xz'?[0,10000]:[10000,0];
    const [prev,next,lock,home,expand,close] = el.querySelectorAll('button');
    Object.assign(v,{lock,close,expand});
    for (const t of ['pointerdown','wheel']) el.addEventListener(t, e => {
      if (!activate(v)) { e.preventDefault(); e.stopPropagation(); return; }
      if (t==='pointerdown' && e.target!==lock && e.target!==close && lastClick!==v) {
        lastClick=v;
        updateSource();
      }
    }, {capture:true, passive:false});
    for (const t of ['pointermove','pointerleave','pointerup','pointercancel','lostpointercapture'])
      canvas.addEventListener(t,e=>{if (v !== active) e.stopImmediatePropagation();},true);
    v.select.onchange = () => { if (activate(v)) orient(v,v.select.value); v.select.blur(); };
    v.angle.onchange = () => { if (activate(v)) orient(v,'angle'); };
    prev.onclick = () => activate(v) && step(-1);
    next.onclick = () => activate(v) && step(1);
    lock.onclick = () => activate(v) && pin();
    home.onclick = () => { if (activate(v)) { recenter(v); bind(v); draw(); } };
    expand.onclick = () => maximize(v);
    const header=el.querySelector('header');
    header.onpointerdown=e=>startSwap(e,v);
    header.ondblclick=e=>{ if (!e.target.closest('button,input,select')) maximize(v); };
    close.onclick = () => remove(v);
    return v;
  }
  function begin() {
    focus = {x:B.w>>1,y:B.h>>1,z:Z()};
    active = make(c,'xy');
    bind(active);
    for (const e of $('layouts').querySelectorAll('[data-count]')) e.onclick = () => count(+e.dataset.count);
    $('addView').onclick = () => count(cells.length+1);
    lastClick=active;
    $('syncSource').onchange=e=>{
      main=cells[+e.target.value] || null;
      updateSource();
      e.target.blur();
    };
    $('snapButton').onclick=()=>showLayouts($('snapPanel').hidden);
    document.addEventListener('pointerdown',e=>{
      if (!$('snapPanel').hidden && !e.target.closest('#snapPanel,#snapButton')) showLayouts(false);
    },true);
    document.addEventListener('keydown',e=>{
      if (e.key==='Escape' && !$('snapPanel').hidden) {
        showLayouts(false);
        e.stopImmediatePropagation();
        $('snapButton').focus();
      }
    },true);
    $('linkMotion').onclick = toggleSync;
    $('linkZoom').onclick = () => { zoomLinked=!zoomLinked; updateSync(); };
    updateSync();
    $('focusTool').onclick = () => target(!targeting);
  }
  function target(on) {
    targeting = on;
    draw();
    $('focusTool').classList.toggle('on',on);
  }
  function phone() {
    if (!active) return;
    if (active.mode !== 'xy') orient(active,'xy');
    active.raw = false;
    if (c.parentNode!==document.body) document.body.append(c);
    c.id = 'c';
  }
  function maximize(v) {
    if (cells.length<2 || act || !activate(v)) return;
    expanded=expanded ? null : v;
    layout();
    if (!expanded) v.el.scrollIntoView({block:'nearest'});
  }
  function startSwap(e,v) {
    if (expanded || cells.length<2 || act || e.button || e.target.closest('button,input,select')) return;
    const handle=e.currentTarget;
    handle.setPointerCapture(e.pointerId);
    let dest;
    handle.onpointermove=p=>{
      dest?.el.classList.remove('dropHere');
      const el=document.elementFromPoint(p.clientX,p.clientY)?.closest('.viewport,.emptySlot');
      dest=el===blank ? {el:blank} : cells.find(other=>other!==v && other.el===el);
      dest?.el.classList.add('dropHere');
      if (Math.hypot(p.clientX-e.clientX,p.clientY-e.clientY)>5) v.el.classList.add('moving');
    };
    handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=p=>{
      handle.onpointermove=handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=null;
      dest?.el.classList.remove('dropHere');
      v.el.classList.remove('moving');
      if (!dest || p.type!=='pointerup') return;
      const slots=cells.slice();
      if (blank.isConnected) slots.splice(vacant,0,null);
      const i=slots.indexOf(v), j=slots.indexOf(dest.el===blank?null:dest);
      [slots[i],slots[j]]=[slots[j],slots[i]];
      if (slots.includes(null)) vacant=slots.indexOf(null);
      cells=slots.filter(Boolean);
      arrangement='';
      layout();
    };
  }
  // Each row has its own widths. The ratios belong to the slots, not the
  // cameras, so exchanging two views preserves the chosen geometry.
  function split(parent,items,key,horizontal) {
    const axis=horizontal?'clientX':'clientY', dim=horizontal?'offsetWidth':'offsetHeight';
    const min=horizontal?280:160;
    const apply=weights=>items.forEach((item,i)=>item.style.flex=weights[i]+' 1 0px');
    apply(sizes.get(key)||items.map(()=>1));
    items.forEach((item,i)=>{
      if (i) {
        const bar=document.createElement('div');
        bar.className='divider '+(horizontal?'columns':'rows');
        bar.title='Drag to resize · double-click to equalize';
        bar.setAttribute('role','separator');
        bar.setAttribute('aria-orientation',horizontal?'vertical':'horizontal');
        bar.ondblclick=()=>{ sizes.delete(key); apply(items.map(()=>1)); resizeCanvases(); };
        bar.onpointerdown=e=>{
          if (act || e.button) return;
          e.preventDefault();
          bar.setPointerCapture(e.pointerId);
          const initial=items.map(el=>el[dim]);
          bar.onpointermove=p=>{
            const shift=clamp(p[axis]-e[axis],min-initial[i-1],initial[i]-min);
            const weights=initial.slice();
            weights[i-1]+=shift;
            weights[i]-=shift;
            sizes.set(key,weights);
            apply(weights);
            if (!resizeFrame) resizeFrame=requestAnimationFrame(resizeCanvases);
          };
          bar.onlostpointercapture=()=>{ bar.onpointermove=null; };
        };
        parent.append(bar);
      }
      parent.append(item);
    });
  }
  // A layout is a set of horizontal bands, or the same tree transposed.
  // Use that tree for both the picker thumbnails and the live dividers.
  function plan(id,n) {
    const across=['left','right'].includes(id);
    let bands;
    if (id==='columns') bands=[n];
    else if (id==='rows') bands=Array(n).fill(1);
    else if (['top','left'].includes(id)) bands=[1,n-1];
    else if (['bottom','right'].includes(id)) bands=[n-1,1];
    else {
      const side=Math.ceil(Math.sqrt(n));
      const cols=id==='grid'?side:clamp(Math.floor(grid.clientWidth/300),1,side);
      bands=Array.from({length:Math.ceil(n/cols)},(_,i)=>id==='grid'?cols:Math.min(n-i*cols,cols));
    }
    return {bands,across};
  }
  function showLayouts(open) {
    const panel=$('snapPanel');
    panel.hidden=!open;
    $('snapButton').setAttribute('aria-expanded',String(open));
    if (!open) return;
    panel.replaceChildren();
    const n=cells.length;
    for (const [id,title] of Object.entries({auto:'Auto',columns:'Side by side',rows:'Stacked',grid:'Grid',
          left:'Tall left',right:'Tall right',top:'Wide top',bottom:'Wide bottom'})) {
      const btn=document.createElement('button'), icon=document.createElement('div');
      const minimum=['columns','rows'].includes(id)?2:id==='auto'?1:3;
      const total=Math.max(minimum,n);
      const {bands,across}=plan(id,total);
      btn.dataset.layout=id;
      btn.classList.toggle('on',preset===id);
      icon.className='snapIcon'+(across?' across':'');
      let slot=0;
      for (const length of bands) {
        const band=document.createElement('div');
        for (let j=0;j<length;j++) {
          const tile=document.createElement('i');
          if (id==='grid' && (total===3 ? slot===vacant : slot>=total)) tile.className='vacant';
          slot++;
          band.append(tile);
        }
        icon.append(band);
      }
      btn.append(icon,title);
      btn.onclick=()=>{
        if (act || pens.down || touches.size) return;
        showLayouts(false);
        preset=id;
        expanded=null;
        count(total);
      };
      panel.append(btn);
    }
    const b=$('snapButton').getBoundingClientRect();
    panel.style.left=Math.max(4,Math.min(b.left-$('workspace').getBoundingClientRect().left,grid.clientWidth-panel.offsetWidth-6))+'px';
  }
  function layout() {
    if (!active || small) return;
    const n=cells.length;
    if (n<3 && !['rows','columns','auto'].includes(preset)) preset='auto';
    const {bands,across}=plan(preset,n);
    const key=preset+':'+n+':'+bands.join(',');
    const arrangementKey=expanded?'expanded:'+cells.indexOf(expanded):key;
    if (arrangement!==arrangementKey) {
      arrangement=arrangementKey;
      grid.replaceChildren();
      grid.classList.toggle('across',across);
      const slots=cells.map(v=>v.el);
      if (preset==='grid' && n===3) slots.splice(vacant,0,blank);
      let offset=0;
      const rows=bands.map((length,i)=>{
        const row=document.createElement('div');
        row.className=across?'viewColumn':'viewRow';
        const items=slots.slice(offset,offset+length);
        offset+=length;
        while (items.length<length) {
          const extra=blank.cloneNode(true);
          extra.lastChild.remove();
          extra.querySelector('button').onclick=()=>count(n+1);
          items.push(extra);
        }
        for (const item of items) item.hidden=false;
        split(row,items,key+':'+i,!across);
        return row;
      });
      split(grid,rows,key,across);
      if (expanded) {
        for (const child of grid.children) child.hidden=!child.contains(expanded.el);
        for (const child of expanded.el.parentNode.children) child.hidden=child!==expanded.el;
        grid.scrollTop=grid.scrollLeft=0;
      }
    }
    updateSource();
    for (const v of cells) {
      v.close.hidden=v.expand.hidden=n===1;
      v.expand.title=expanded?'Restore layout':'Maximize view';
      v.expand.textContent=expanded?'❐':'⛶';
      if (v.canvas.parentNode===document.body) v.el.querySelector('.surface').append(v.canvas);
      v.canvas.removeAttribute('style');
      v.canvas.removeAttribute('id');
    }
    resizeCanvases();
  }
  function resizeCanvases() {
    cancelAnimationFrame(resizeFrame);
    resizeFrame=null;
    if (small) return;
    save();
    const n=cells.length;
    for (const v of cells) {
      const b = v.canvas.getBoundingClientRect(), w = Math.round(b.width*r), h = Math.round(b.height*r);
      if (!w || !h) continue;
      const fresh = !v.W;
      v.ox += (w-v.W)/2; v.oy += (h-v.H)/2;
      v.W = w; v.H = h;
      if (v.canvas.width !== w) v.canvas.width = w;
      if (v.canvas.height !== h) v.canvas.height = h;
      if (fresh) reset(v);
    }
    bind(active);
    const b = grid.getBoundingClientRect();
    filmPlace(b.left,b.top,b.width,b.height);
    $('cutb').classList.toggle('on',n>1);
    for (const e of $('layouts').querySelectorAll('[data-count]')) e.classList.toggle('on',+e.dataset.count===n);
    draw();
  }
  function remove(v) {
    if (act || cells.length<2) return;
    expanded=null;
    if (active===v && !activate(cells.find(o=>o!==v))) return;
    if (preset==='grid' && cells.length===4) vacant=cells.indexOf(v);
    v.el.remove();
    cells.splice(cells.indexOf(v),1);
    if (cells.length===1) active.raw=false;
    layout();
  }
  function count(n) {
    if (small || act || pens.down || touches.size) return;
    expanded=null;
    while (cells.length>n) remove(cells.findLast(v=>v!==active));
    const fill=preset==='grid' && cells.length===3 && n===4;
    while (cells.length<n) {
      const missing = ['xy','xz','yz'].find(type=>!cells.some(v=>v.mode===type));
      make(null,missing || 'xy');
    }
    if (fill) cells.splice(vacant,0,cells.pop());
    layout();
  }
  function toggle() {
    if (single()) navigate();
    count(single()?3:1);
  }
  function compare() {
    if (small || act || pens.down || touches.size) return;
    expanded=null;
    const old = cells.find(v=>v.raw);
    if (old) return remove(old);
    const v = make(null,active.mode);
    Object.assign(v,{raw:true,f:active.f===focus?focus:{...active.f},dir:active.dir,origin:active.origin,ox,oy,s,W,H});
    v.angle.value=active.angle.value;
    v.angle.hidden=active.angle.hidden;
    layout();
  }
  function updateSync() {
    for (const [id,label,on] of [['linkMotion','Move',synced],['linkZoom','Zoom',zoomLinked]]) {
      const btn=$(id);
      btn.textContent=label+(on?': linked':': free');
      btn.setAttribute('aria-pressed',String(on));
      btn.classList.toggle('on',on);
    }
  }
  function updateSource() {
    if (!cells.includes(main)) main=null;
    if (!cells.includes(lastClick)) lastClick=active;
    const source=main||lastClick;
    const label=v=>(cells.indexOf(v)+1)+' '+modes[v.mode];
    const menu=$('syncSource');
    menu.hidden=single();
    menu.replaceChildren(new Option('Last clicked: '+label(lastClick),'-1'));
    cells.forEach((v,i)=>{
      menu.add(new Option('Main: '+label(v),String(i)));
      v.el.classList.toggle('syncLead',v===source && !single());
      v.el.querySelector('.grip').textContent=single()?'':'\u283f '+(i+1);
    });
    menu.value=String(cells.indexOf(main));
    menu.title='When movement is linked again, all views follow '+label(source);
    $('linkMotion').title=synced?'Unlink movement':menu.title;
  }
  function toggleSync() {
    if (act || small || pens.down || touches.size) return;
    save();
    synced=!synced;
    const source=main||lastClick||active;
    if (synced) focus={...source.f};
    for (const v of cells) {
      v.f=synced ? focus : {...v.f};
      if (synced && v!==source) recenter(v);
    }
    updateSync();
    updateSource();
    bind(active);
    activateFields();
    draw();
  }
  function pin() {
    if (act || small) return;
    if (!synced) return toggleSync();
    save();
    active.f = active.f===focus ? {...focus} : focus;
    if (active.f===focus) recenter(active);
    bind(active);
    activateFields();
    draw();
  }
  function activateFields() {
    $('z').value=k; $('zn').value=N(Z()); $('ex').checked=exam.has(Z());
  }
  function reset(v) {
    v.s = v.mode==='xy' ? Math.min(v.W/B.w,v.H/B.h)*.97 :
      Math.max(v.W/1536,v.H/1536,Math.min(v.W/Math.min(v.mode==='yz'?B.h:B.w,512),v.H/Math.min(B.d,512))*.94);
    v.s=clamp(v.s,.02,40);
    recenter(v);
  }
  // Translate the center of the moving camera to a shared voxel. Keep its
  // fractional offset and mouse anchor; only the followers are recentered.
  function zoomPeers(ratio) {
    if (small || !zoomLinked) return;
    for (const other of cells) {
      if (other===active) continue;
      const scale=clamp(other.s*ratio,other.mode==='xy' ? .015 : floorScale(other),40);
      other.ox=other.W/2+(other.ox-other.W/2)*scale/other.s;
      other.oy=other.H/2+(other.oy-other.H/2)*scale/other.s;
      other.s=scale;
    }
  }
  const fixedFocus=()=>!single() && active.f===focus;
  function navigate() {
    if (small || !active || !B || !s) return;
    const v=active, f=v.f;
    // Keep a reachable part of the scan in the viewport, even after a long drag.
    if (!vertical() || ['xz','yz'].includes(v.mode)) {
      const width=(v.mode==='yz'?B.h:B.w)*s, edge=Math.min(width/2,W/4);
      ox=clamp(ox,edge-width,W-edge);
    }
    const low=vertical()?minZ():0, high=vertical()?maxZ()+1:B.h;
    const edge=Math.min((high-low)*s/2,H/4);
    oy=clamp(oy,edge-high*s,H-edge-low*s);
    const u=Math.floor((W/2-ox)/s), row=Math.floor((H/2-oy)/s);
    if (vertical() && !v.dir) return;
    const p=vertical()?world(basis(v),u,row):{x:u,y:row,z:f.z};
    f.x=clamp(p.x,0,B.w-1);
    f.y=clamp(p.y,0,B.h-1);
    if (vertical()) {
      f.z=clamp(p.z,minZ(),maxZ());
      k=f.z-B.z0;
      activateFields();
    }
    save();
    if (f!==focus) return;
    for (const other of cells) {
      if (other===v || other.f!==focus) continue;
      recenter(other);
    }
  }
  function recenter(v) {
    if (v.dir && active && v!==active && active.dir && v.f===active.f &&
        v.dir.every((d,i)=>d===active.dir[i]) && !['xz','yz'].includes(active.mode) && active.origin)
      v.origin=active.origin;
    else v.origin=[v.f.y,v.f.x];
    const [u,z] = projected(v);
    v.ox = v.W/2-(u+.5)*v.s;
    v.oy = v.H/2-(z+.5)*v.s;
  }
  function fitPlane() { reset(active); bind(active); draw(); }
  function projected(v) {
    const {x,y,z}=v.f;
    if (v.mode==='xy') return [x,y];
    if (v.mode==='xz' || v.mode==='yz') return [v.mode==='xz'?x:y,z];
    const [dy,dx]=v.dir||[0,0];
    return [Math.round(((y-v.origin[0])*dy+(x-v.origin[1])*dx)/10000),z];
  }
  function basis(v) {
    const {x,y}=v.f;
    if (v.mode==='xz') return [y,0,0,10000];
    if (v.mode==='yz') return [0,x,10000,0];
    return [...v.origin,...v.dir];
  }
  function world(b,u,z) {
    return {z,y:b[0]+Math.floor((u*b[2]+5000)/10000),x:b[1]+Math.floor((u*b[3]+5000)/10000)};
  }
  const inside = p => p && p.x>=0 && p.y>=0 && p.z>=minZ() && p.x<B.w && p.y<B.h && p.z<=maxZ();
  function point() {
    const [a,b]=vox();
    if (!vertical()) return {y:a,x:b,z:Z()};
    return active.dir && world(basis(active),b,a);
  }
  function readout() {
    const p=point();
    return inside(p)?coords(p):'';
  }
  const coords = f => 'X '+N(f.x)+'   Y '+N(f.y)+'   Z '+N(f.z);
  function moveTo(p) {
    if (!inside(p) || act) return;
    save();
    Object.assign(active.f,p);
    recenter(active);
    for (const v of cells) if (v!==active && v.f===active.f) recenter(v);
    bind(active);
    go(p.z);
  }
  function focusClick(e) {
    if (small || e.button!==0 || !(targeting || e.ctrlKey || e.metaKey)) return false;
    moveTo(point());
    target(false);
    return true;
  }
  function locate(y,x) {
    if (!active) return;
    if (vertical()) orient(active,'xy');
    active.f.x=clamp(Math.floor(x),0,B.w-1);
    active.f.y=clamp(Math.floor(y),0,B.h-1);
  }
  function followFocus() {
    if (!active) return;
    active.f.z=Z();
    for (const v of cells) if (v!==active && v.f===active.f) recenter(v);
  }
  function step(d) {
    if (act) return;
    if (!vertical()) return show(clamp(k+d,minZ(),maxZ()));
    const v=active, f=v.f;
    if (!v.dir) return;
    if (v.mode==='xz') f.y=clamp(f.y+d,0,B.h-1);
    else if (v.mode==='yz') f.x=clamp(f.x+d,0,B.w-1);
    else {
      const [dy,dx]=v.dir;
      const p=world([f.y,f.x,dx,-dy],d,f.z);
      if (inside(p)) {
        v.origin=[v.origin[0]+p.y-f.y,v.origin[1]+p.x-f.x];
        Object.assign(f,p);
      }
    }
    followFocus();
    draw();
  }
  async function orient(v,type) {
    if (act) return;
    const token = v.token = {};
    v.raw=false;
    v.mode=v.select.value=type;
    updateSource();
    v.angle.hidden=type!=='angle';
    v.error='';
    v.dir=null;
    if (type==='xz') v.dir=[0,10000];
    if (type==='yz') v.dir=[10000,0];
    if (type==='angle') {
      v.angle.value=clamp(Number(v.angle.value||0),-180,180);
      const a=Number(v.angle.value)*Math.PI/180;
      v.dir=[Math.round(Math.sin(a)*10000),Math.round(Math.cos(a)*10000)];
    }
    lastAt=m=null;
    reset(v);
    bind(v);
    draw();
    if (!['cross','along'].includes(type)) return;
    const {x,y,z}=v.f;
    try {
      const a=await (await fetch(A('/normal/'+[z,y,x].join('/')))).json();
      if (v.token!==token) return;
      if (!Array.isArray(a)) throw Error();
      const [dy,dx,confidence]=a;
      v.dir=(type==='cross'?[dy,dx]:[-dx,dy]).map(t=>Math.round(t*10000));
      v.angle.value=Math.round(Math.atan2(...v.dir)*180/Math.PI);
      if (confidence<.3) v.error='Weak wrap direction · check angle';
    } catch { if (v.token===token) v.error='No wrap direction · choose Oblique'; }
    draw();
  }

  // Plane tiles are identified by geometry, not a pane ID. A late response
  // can populate the cache, never overwrite a different slice.
  const cache=new Map();
  let pendingTiles, busy=0;
  function pumpPlanes() {
    while (busy<4 && pendingTiles.size) {
      const key=pendingTiles.values().next().value;
      pendingTiles.delete(key);
      if (cache.has(key)) continue;
      const tile={};
      cache.set(key,tile);
      busy++;
      fetch(A('/plane/'+key)).then(async res=>{
        const data=new Uint8Array(await res.arrayBuffer());
        if (!res.ok || data.length!==131072) throw Error();
        tile.a=data.subarray(0,65536);
        tile.state=data.subarray(65536);
        if (tile.state.includes(1)) tile.retry=Date.now()+15000;
      }).catch(()=>{tile.retry=Date.now()+5000;}).finally(()=>{busy--;draw();pumpPlanes();});
    }
    if (cache.size>280) for (const [key,t] of cache) {
      if (cache.size<=240) break;
      if ((t.a||t.retry) && !t.visible) cache.delete(key);
    }
  }
  function raster(t) {
    if (t.tone===tone) return t.c;
    const cv=gray(t);
    if (t.state.some(Boolean)) {
      const ctx=cv.getContext('2d'), im=ctx.getImageData(0,0,256,256), pixels=new Uint32Array(im.data.buffer);
      t.state.forEach((a,i)=>{
        if (a) pixels[i]=a===9?0xff0d0908:0xff241f21;
      });
      ctx.putImageData(im,0,0);
    }
    return cv;
  }
  const keyAt = (b,u,z) => [Math.floor(z/256)*256,Math.floor(u/256)*256,...b].join('/');
  const valid = (b,u,z) => cache.get(keyAt(b,u,z))?.state?.[(z&255)*256+(u&255)]===0;
  function paintPlane(v) {
    g.fillStyle='#08090d'; g.fillRect(0,0,W,H);
    if (!v.dir) { v.status.textContent=v.error||'Finding wrap direction…'; return; }
    const b=basis(v), left=Math.floor(-ox/s), right=Math.ceil((W-ox)/s),
      top=Math.max(minZ(),Math.floor(-oy/s)), bottom=Math.min(maxZ()+1,Math.ceil((H-oy)/s));
    const above=oy+minZ()*s, below=oy+(maxZ()+1)*s;
    const boundary=B.packed_z && (above>1 || below<H-1)
      ? (above>1?'Scan starts at Z '+N(minZ()):'Scan ends at Z '+N(maxZ())) : '';
    let waiting=false, failed=false;
    g.imageSmoothingEnabled=s<1;
    for (let z=top&~255;z<bottom;z+=256) for (let u=left&~255;u<right;u+=256) {
      const a=world(b,u,z), end=world(b,u+255,z);
      if (Math.max(a.x,end.x)<0 || Math.max(a.y,end.y)<0 || Math.min(a.x,end.x)>=B.w || Math.min(a.y,end.y)>=B.h) continue;
      const key=keyAt(b,u,z);
      let t=cache.get(key);
      if (t?.retry<Date.now() && !act) {cache.delete(key);t=null;}
      const x=Math.round(ox+u*s), y=Math.round(oy+z*s), w=Math.round(ox+(u+256)*s)-x,h=Math.round(oy+(z+256)*s)-y;
      if (!t) pendingTiles.add(key);
      if (t) t.visible=true;
      if (t?.a) g.drawImage(raster(t),x,y,w,h);
      else {g.fillStyle='#111923';g.fillRect(x,y,w,h);waiting=true;}
      if (t?.retry && !t.a) failed=true;
      if (t?.a && t.retry && t.state.subarray(Math.max(0,top-z)*256,(bottom-z)*256).includes(1)) failed=true;
    }
    if (!hide && !v.raw) {
      // Reuse the actual slice masks, including local changes not sent yet.
      const visible=live().filter(q=>shown(q)&&q.opacity);
      const zs=new Set(visible.flatMap(q=>where[q.id]||[]));
      if (act?.plane) for (const z of act.edits.keys()) zs.add(z);
      // The same column crosses the same XY mask tile on every slice.
      const columns=[];
      if (zs.size) for (let u=left;u<right;u++) {
        const {x,y}=world(b,u,0);
        if (x>=0 && y>=0 && x<B.w && y<B.h)
          columns.push({key:(y>>6)+','+(x>>6), index:(y&63)*64+(x&63), screen:ox+u*s});
      }
      for (const z of zs) {
        if (z<top || z>=bottom) continue;
        const M=loadMarks(z);
        if (!M.ok) {waiting=true;continue;}
        for (const q of visible) {
          const mask=M.by.get(q.id);
          if (!mask?.size) continue;
          g.fillStyle=q.color;g.globalAlpha=q.opacity/100;
          for (const col of columns)
            if (mask.get(col.key)?.a[col.index])
              g.fillRect(col.screen,oy+z*s,Math.max(1,s),Math.max(1,s));
        }
      }
      g.globalAlpha=1;
    }
    if (boundary) {
      g.fillStyle='#14151b';
      if (above>0) g.fillRect(0,0,W,Math.round(above));
      if (below<H) g.fillRect(0,Math.round(below),W,H-below+1);
    }
    v.status.textContent=failed?'Scan unavailable · editing blocked there':waiting?'Loading…':boundary||v.error||'';
    if (v===active && m && !act?.pan && !grabbing() && !targeting) aim(s,ox,oy,vox(),act?.d||brush,mode==='erase'||act?.erase);
  }
  function pan() { act={pan:[m[0],m[1],ox,oy]}; }
  function down(e,field) {
    if (active.raw) return pan();
    if (!active.dir || !inside(point())) return;
    if (!['paint','erase'].includes(mode)) return hear('Use XY for this tool, or B to paint.');
    const q=get(sel);
    if (!q || !shown(q) || q.locked || hide) return hear('Select a visible, unlocked structure to paint.');
    if (!room() || turn.busy) return;
    const erase=byButton(e)||e.button===2||mode==='erase';
    act={plane:basis(active),was:{},edits:new Map(),id:sel,on:erase?0:1,erase,field,path:[]};
    dabPlane(e);
    draw();
  }
  function dabPlane(e) {
    const [z,u]=vox(), d=thick(e), [a,b]=act.at||[z,u], n=Math.max(1,Math.abs(z-a),Math.abs(u-b));
    for (let j=1;j<=n;j++) {
      const t=j/n, width=Math.round((act.d||d)*(1-t)+d*t);
      for (const [i,l,h] of rows(a+(z-a)*t,b+(u-b)*t,width)) {
        if (i<0 || i>=B.d) continue;
        for (let x=l;x<h;x++) {
          const p=world(act.plane,x,i);
          if (!inside(p)) continue;
          if (!valid(act.plane,x,i)) {act.blocked=true;continue;}
          let row=act.edits.get(i);
          if (!row) {
            // An unmarked slice needs no request, including while offline.
            if (!marks.has(i) && !B.points.length && ![...Object.values(where),...Object.values(B.far||{})].some(zs=>zs.includes(i)))
              marks.set(i,{by:new Map(),ok:true,ready:Promise.resolve()});
            if (!loadMarks(i).ok) {act.blocked=true;continue;}
            act.edits.set(i,row={was:{},did:false});
          }
          if (setv(act.id,row.was,p.y,p.x,act.on,i)) row.did=true;
        }
      }
    }
    act.d=d;act.at=[z,u];act.path.push(act.at);
  }
  function finish(cancel) {
    const parts=[];
    cancel ||= act.field && act.path.length<2;
    for (const [z,row] of act.edits) {
      if (cancel) {
        const t=marks.get(z).by.get(act.id);
        for (const n in row.was) row.was[n]===EMPTY?t.delete(n):t.set(n,tile(unpack(row.was[n])));
      } else if (row.did || (cutOff && row.was[OVER])) {
        parts.push(commit(act.id,row.was,{how:act.on?'paint':'erase'},z));
      }
    }
    if (parts.length) did({z:Z(),parts});
    if (!cancel && act.blocked) hear('Skipped unread or still-loading voxels. Check the stroke.',{bad:true});
    act=null;
    draw();
  }
  function axes(v) {
    if (small || hide || (single() && !targeting && !vertical())) return;
    const [u,z]=projected(v),x=ox+(u+.5)*s,y=oy+(z+.5)*s;
    g.save();
    g.lineWidth=r;
    g.strokeStyle=v.f===focus?'#ff986fcc':'#7accffcc';
    g.setLineDash([6*r,4*r]);g.beginPath();
    g.moveTo(x,0);g.lineTo(x,y-8*r);g.moveTo(x,y+8*r);g.lineTo(x,H);
    g.moveTo(0,y);g.lineTo(x-8*r,y);g.moveTo(x+8*r,y);g.lineTo(W,y);
    g.stroke();g.restore();
  }
  function render() {
    if (!active) return;
    active.f.z=Z();
    save();
    if (small) return paintXY(true);
    grid.classList.toggle('hand',mode==='hand');
    grid.classList.toggle('target',targeting);
    pendingTiles=new Set();
    for (const t of cache.values()) t.visible=false;
    $('xyz').textContent=coords(active.f);
    const pointer=m;
    try {
      for (const v of [active,...cells.filter(q=>q!==active)]) {
        if (expanded && v!==expanded) continue;
        v.el.classList.toggle('active',v===active);
        v.el.classList.toggle('bare',!!v.raw);
        v.lock.classList.toggle('linked',v.f===focus);
        v.lock.classList.toggle('free',v.f!==focus);
        v.lock.setAttribute('aria-pressed',String(v.f===focus));
        v.lock.textContent=v.f===focus?'Linked':'Free';
        const axis={xy:'z',xz:'y',yz:'x'}[v.mode];
        v.label.textContent=axis?axis.toUpperCase()+' '+N(v.f[axis]):v.dir?Math.round(Math.atan2(...v.dir)*180/Math.PI)+'°':'…';
        if (v!==active && (v.el.offsetTop+v.el.offsetHeight<grid.scrollTop || v.el.offsetTop>grid.scrollTop+grid.clientHeight)) continue;
        bind(v);
        m=v===active?pointer:null;
        if (vertical()) {
          paintPlane(v);
          if (v===active) { $('over').style.display='none';info(); }
        } else {
          paintXY(v===active);
          v.status.textContent=unread?'Scan unavailable · editing blocked there':soft?'Loading…':'';
        }
        if (v.raw && !v.status.textContent) v.status.textContent='Bare scan';
        axes(v);
      }
    } finally { bind(active);m=pointer; }
    pumpPlanes();
  }
  grid.onscroll=draw;
  return {begin,layout,phone,toggle,compare,pin,step,locate,render,focusClick,vertical,center,single,bare,readout,
    zoomPeers,fixedFocus,minZ,maxZ,minimum,fit:fitPlane,down,pan,dab:dabPlane,finish,onSliceChange:followFocus,navigate,grabbing,target};
})();
globalThis.Views=Views;
