(() => {
  const grid = document.getElementById('grid');
  const paletteList = document.getElementById('paletteList');
  const connStatus = document.getElementById('connStatus');
  const shipLine = document.getElementById('shipLine');
  const dataLine = document.getElementById('dataLine');
  const layoutSelect = document.getElementById('layoutSelect');
  const editMode = document.getElementById('editMode');
  const gridSizeInput = document.getElementById('gridSize');
  const props = document.getElementById('props');

  let state = null;
  let widgets = [];
  let selectedId = null;
  let drag = null;
  const deviceId = getDeviceId();

  const WIDGET_TYPES = [
    { type: 'ship', label: 'Ship' },
    { type: 'health', label: 'Hull Health' },
    { type: 'shields', label: 'Shields' },
    { type: 'speed', label: 'Speed' },
    { type: 'gforce', label: 'G-Force' },
    { type: 'altitude', label: 'Altitude' },
    { type: 'boost', label: 'Boost' },
    { type: 'fuel', label: 'Fuel' },
    { type: 'power', label: 'Power' },
    { type: 'weapons', label: 'Weapons' },
    { type: 'context', label: 'Context' },
    { type: 'atmo', label: 'Atmosphere' },
    { type: 'annunciators', label: 'Annunciators' },
    { type: 'status', label: 'Status' },
    { type: 'static', label: 'Static Text' },
  ];

  function getDeviceId() {
    let id = localStorage.getItem('cc_device_id');
    if (!id) { id = 'dev_' + Math.random().toString(36).slice(2, 10); localStorage.setItem('cc_device_id', id); }
    return id;
  }
  function gridSize() { return Math.max(20, Math.min(200, parseInt(gridSizeInput.value || '40', 10))); }
  function snap(v) { const g = gridSize(); return Math.round(v / g) * g; }
  function uid() { return 'w_' + Math.random().toString(36).slice(2, 10); }
  function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

  function defaultWidget(type, x, y) {
    const base = { id: uid(), type, x: snap(x), y: snap(y), w: 200, h: 100, title: '', text: '' };
    const sizes = {
      ship: [280,100], health:[220,100], shields:[320,140], speed:[180,100], gforce:[160,100], altitude:[180,100],
      boost:[160,100], fuel:[260,120], power:[360,140], weapons:[360,140], context:[180,100], atmo:[160,100], annunciators:[360,120], status:[280,120], static:[220,100]
    };
    if (sizes[type]) { base.w = sizes[type][0]; base.h = sizes[type][1]; }
    if (type === 'static') { base.title = 'Note'; base.text = 'Static text'; }
    return base;
  }

  function setGridBg() { const g = gridSize(); grid.style.backgroundSize = `${g}px ${g}px`; }
  gridSizeInput.addEventListener('change', () => { setGridBg(); render(); saveLocal(); });

  function buildPalette() {
    paletteList.innerHTML = '';
    for (const wt of WIDGET_TYPES) {
      const el = document.createElement('div');
      el.className = 'palette-item';
      el.textContent = wt.label;
      el.draggable = true;
      el.addEventListener('dragstart', e => e.dataTransfer.setData('text/widget-type', wt.type));
      paletteList.appendChild(el);
    }
  }

  grid.addEventListener('dragover', e => e.preventDefault());
  grid.addEventListener('drop', e => {
    e.preventDefault();
    const type = e.dataTransfer.getData('text/widget-type');
    if (!type) return;
    const r = grid.getBoundingClientRect();
    const x = snap(e.clientX - r.left);
    const y = snap(e.clientY - r.top);
    widgets.push(defaultWidget(type, x, y));
    render(); saveLocal();
  });

  function getVal(path, fallback = null) {
    if (!state) return fallback;
    let cur = state;
    for (const p of path.split('.')) {
      if (cur == null) return fallback;
      cur = cur[p];
    }
    return cur == null ? fallback : cur;
  }
  function fmtNum(v, digits=1, suffix='') { return (typeof v === 'number' && isFinite(v)) ? v.toFixed(digits) + suffix : '-'; }
  function fmtPct(v) { return (typeof v === 'number') ? (v*100).toFixed(0) + '%' : '-'; }

  function widgetContent(w) {
    const v = state;
    const veh = getVal('vehicle', {}) || {};
    const fl = getVal('vehicle.flight', {}) || {};
    const sh = getVal('vehicle.shields', {}) || {};
    const pw = getVal('vehicle.power', {}) || {};
    const we = getVal('weapons', {}) || {};
    const bar = (pct, color='var(--accent)') => {
      const p = (typeof pct === 'number') ? Math.max(0, Math.min(100, pct)) : 0;
      return `<div class="bar"><div class="bar-fill" style="width:${p}%;background:${color}"></div></div>`;
    };
    switch (w.type) {
      case 'ship': return { title: w.title || 'Ship', value: veh.name || 'No vehicle', sub: `${veh.class_name || ''} ${veh.type || ''}`.trim() };
      case 'health': {
        const hp = veh.health; return { title: w.title || 'Hull', value: fmtPct(hp), sub: '', barPct: hp!=null?hp*100:null, barColor:'var(--good)' };
      }
      case 'shields': {
        const faces = Array.isArray(sh.faces) ? sh.faces : [];
        const faceTxt = faces.length ? faces.map((f,i)=>`F${i+1}:${fmtPct(f)}`).join('  ') : '';
        return { title: w.title || 'Shields', value: fmtPct(sh.level), sub: faceTxt, barPct: sh.level!=null?sh.level*100:null, barColor:'var(--accent)' };
      }
      case 'speed': return { title: w.title || 'Speed', value: fmtNum(veh.speed_mps, 1, ' m/s'), sub: '' };
      case 'gforce': return { title: w.title || 'G-Force', value: fmtNum(veh.g_meter, 2, ' G'), sub: veh.g_limit!=null ? `limit ${fmtNum(veh.g_limit,1)}` : '' };
      case 'altitude': return { title: w.title || 'Altitude', value: fmtNum(fl.radar_altitude, 0, ' m'), sub: `VS ${fmtNum(fl.vertical_speed_mps,1,' m/s')}` };
      case 'boost': return { title: w.title || 'Boost', value: fmtPct(fl.boost_ratio), sub: fl.boost_engaged ? 'ENGAGED' : 'idle', barPct: fl.boost_ratio!=null?fl.boost_ratio*100:null, barColor:'var(--warn)' };
      case 'fuel': return { title: w.title || 'Fuel', value: `H2 ${fmtPct(fl.hydrogen_fuel)}`, sub: `QT ${fmtPct(fl.quantum_fuel)}` };
      case 'power': {
        const onoff = x => x==null ? '-' : (x ? 'ON' : 'OFF');
        return { title: w.title || 'Power', value: `ENG ${onoff(pw.engines)}`, sub: `PWR ${onoff(pw.powerplants)}  SHLD ${onoff(pw.shield_generators)}/${onoff(pw.shield_emitters)}\nWPN ${onoff(pw.weapons)}  COOL ${onoff(pw.coolers)}  LIFE ${onoff(pw.life_support)}` };
      }
      case 'weapons': {
        const list = Array.isArray(we.weapons) ? we.weapons : [];
        const ready = list.filter(x=>x.ready_to_fire).length;
        return { title: w.title || 'Weapons', value: `${ready}/${list.length} ready`, sub: `Decoys ${we.decoy_count ?? '-'}  Noise ${we.noise_count ?? '-'}\nGimbals ${we.gimbals_locked==null?'-':(we.gimbals_locked?'LOCKED':'FREE')}` };
      }
      case 'context': return { title: w.title || 'Context', value: getVal('context','-'), sub: getVal('status','') };
      case 'atmo': return { title: w.title || 'Atmosphere', value: fmtNum(fl.atmospheric_density, 2), sub: `Heading ${fmtNum(fl.heading_deg,0,'°')}` };
      case 'annunciators': {
        const ann = getVal('vehicle.annunciators', {}) || {};
        const keys = Object.keys(ann);
        const active = keys.filter(k=>ann[k]);
        return { title: w.title || 'Annunciators', value: active.length ? active.join(' ').toUpperCase() : 'CLEAR', sub: keys.length ? keys.map(k=>`${k.toUpperCase()}:${ann[k]?'ON':'off'}`).join('  ') : 'No annunciator data' };
      }
      case 'status': return { title: w.title || 'Status', value: getVal('connected') ? (getVal('receiving') ? 'LIVE' : 'CONNECTED') : 'OFFLINE', sub: getVal('error') || getVal('status','') };
      case 'static': return { title: w.title || 'Note', value: w.text || '', sub: '' };
      default: return { title: w.type, value: '-', sub: '' };
    }
  }

  function render() {
    grid.classList.toggle('edit', !!editMode.checked);
    const existing = new Map([...grid.querySelectorAll('.widget')].map(el => [el.dataset.id, el]));
    const seen = new Set();
    for (const w of widgets) {
      seen.add(w.id);
      let el = existing.get(w.id);
      if (!el) {
        el = document.createElement('div');
        el.className = 'widget';
        el.dataset.id = w.id;
        el.innerHTML = '<button class="remove" title="Remove">x</button><div class="title"></div><div class="value"></div><div class="bar" style="display:none"><div class="bar-fill"></div></div><div class="sub"></div>';
        el.querySelector('.remove').addEventListener('click', (e) => { e.stopPropagation(); widgets = widgets.filter(x=>x.id!==w.id); if(selectedId===w.id) selectedId=null; render(); saveLocal(); renderProps(); });
        el.addEventListener('mousedown', startMove);
        el.addEventListener('click', () => { selectedId = w.id; renderSelection(); renderProps(); });
        grid.appendChild(el);
      }
      el.style.left = w.x + 'px';
      el.style.top = w.y + 'px';
      el.style.width = w.w + 'px';
      el.style.height = w.h + 'px';
      const c = widgetContent(w);
      el.querySelector('.title').textContent = c.title;
      el.querySelector('.value').textContent = c.value;
      el.querySelector('.sub').textContent = c.sub || '';
      const bar = el.querySelector('.bar');
      if (c.barPct != null) { bar.style.display='block'; bar.querySelector('.bar-fill').style.width = Math.max(0,Math.min(100,c.barPct)) + '%'; bar.querySelector('.bar-fill').style.background = c.barColor || 'var(--accent)'; }
      else { bar.style.display='none'; }
    }
    for (const [id, el] of existing) { if (!seen.has(id)) el.remove(); }
    renderSelection();
  }

  function renderSelection() {
    grid.querySelectorAll('.widget').forEach(el => el.classList.toggle('selected', el.dataset.id === selectedId));
  }

  function startMove(e) {
    if (!editMode.checked) return;
    if (e.target.classList.contains('remove')) return;
    const el = e.currentTarget;
    const w = widgets.find(x => x.id === el.dataset.id);
    if (!w) return;
    selectedId = w.id; renderSelection(); renderProps();
    const r = grid.getBoundingClientRect();
    drag = { id: w.id, ox: e.clientX - r.left - w.x, oy: e.clientY - r.top - w.y };
    e.preventDefault();
  }
  window.addEventListener('mousemove', e => {
    if (!drag) return;
    const w = widgets.find(x => x.id === drag.id);
    if (!w) return;
    const r = grid.getBoundingClientRect();
    w.x = Math.max(0, snap(e.clientX - r.left - drag.ox));
    w.y = Math.max(0, snap(e.clientY - r.top - drag.oy));
    const el = grid.querySelector(`.widget[data-id="${w.id}"]`);
    if (el) { el.style.left = w.x+'px'; el.style.top = w.y+'px'; }
  });
  window.addEventListener('mouseup', () => { if (drag) { drag = null; saveLocal(); } });

  function renderProps() {
    const w = widgets.find(x => x.id === selectedId);
    if (!w) { props.innerHTML = '<div class="hint">Select a widget to edit.</div>'; return; }
    props.innerHTML = `
      <label>Title<input id="pTitle" value="${esc(w.title)}" placeholder="(default)"></label>
      <label>Width<input id="pW" type="number" min="80" value="${w.w}"></label>
      <label>Height<input id="pH" type="number" min="60" value="${w.h}"></label>
      ${w.type==='static' ? `<label>Text<input id="pText" value="${esc(w.text||'')}"></label>` : ''}
      <button id="pApply">Apply</button>
    `;
    props.querySelector('#pApply').onclick = () => {
      w.title = props.querySelector('#pTitle').value;
      w.w = snap(Math.max(80, parseInt(props.querySelector('#pW').value||w.w,10)));
      w.h = snap(Math.max(60, parseInt(props.querySelector('#pH').value||w.h,10)));
      const t = props.querySelector('#pText'); if (t) w.text = t.value;
      render(); saveLocal();
    };
  }

  function currentLayoutName() { return localStorage.getItem('cc_layout_name_'+deviceId) || 'default'; }
  function setCurrentLayoutName(name) { localStorage.setItem('cc_layout_name_'+deviceId, name); }

  function saveLocal() {
    localStorage.setItem('cc_layout_'+deviceId, JSON.stringify({ gridSize: gridSize(), widgets }));
  }
  function loadLocal() {
    try {
      const raw = localStorage.getItem('cc_layout_'+deviceId);
      if (!raw) return false;
      const data = JSON.parse(raw);
      if (data.gridSize) gridSizeInput.value = data.gridSize;
      if (Array.isArray(data.widgets)) widgets = data.widgets;
      return true;
    } catch { return false; }
  }

  async function refreshLayoutList() {
    try {
      const r = await fetch('/api/layouts');
      const data = await r.json();
      const names = data.layouts || [];
      layoutSelect.innerHTML = '';
      for (const n of names) {
        const opt = document.createElement('option'); opt.value = n; opt.textContent = n; layoutSelect.appendChild(opt);
      }
      const cur = currentLayoutName();
      if ([...layoutSelect.options].some(o=>o.value===cur)) layoutSelect.value = cur;
    } catch {}
  }

  async function saveLayout(name) {
    const payload = { name, gridSize: gridSize(), widgets };
    await fetch('/api/layouts/' + encodeURIComponent(name), { method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
    setCurrentLayoutName(name);
    await refreshLayoutList();
    layoutSelect.value = name;
    saveLocal();
  }
  async function loadLayout(name) {
    const r = await fetch('/api/layouts/' + encodeURIComponent(name));
    if (!r.ok) return;
    const data = await r.json();
    if (data.gridSize) gridSizeInput.value = data.gridSize;
    if (Array.isArray(data.widgets)) widgets = data.widgets;
    setCurrentLayoutName(name);
    setGridBg(); render(); saveLocal();
  }
  async function deleteLayout(name) {
    await fetch('/api/layouts/' + encodeURIComponent(name), { method:'DELETE' });
    await refreshLayoutList();
  }

  document.getElementById('saveLayoutBtn').onclick = () => saveLayout(layoutSelect.value || currentLayoutName() || 'default');
  document.getElementById('saveAsBtn').onclick = () => { const name = prompt('Layout name:', currentLayoutName() || 'default'); if (name) saveLayout(name.trim()); };
  document.getElementById('loadLayoutBtn').onclick = () => { if (layoutSelect.value) loadLayout(layoutSelect.value); };
  document.getElementById('deleteLayoutBtn').onclick = () => { if (layoutSelect.value && confirm('Delete layout '+layoutSelect.value+'?')) deleteLayout(layoutSelect.value); };
  editMode.addEventListener('change', () => { grid.classList.toggle('edit', editMode.checked); render(); });

  function connectWs() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onopen = () => { connStatus.textContent = 'Connected'; connStatus.style.color = 'var(--good)'; };
    ws.onclose = () => { connStatus.textContent = 'Disconnected - retrying...'; connStatus.style.color = 'var(--warn)'; setTimeout(connectWs, 1500); };
    ws.onerror = () => { connStatus.textContent = 'Connection error'; connStatus.style.color = 'var(--bad)'; };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'pong') return;
        state = msg;
        updateHeader(); render();
      } catch {}
    };
  }

  function updateHeader() {
    if (!state) return;
    const v = state.vehicle || {};
    shipLine.textContent = v.name ? `${v.name} (${v.class_name||''})` : 'No vehicle';
    dataLine.textContent = `ctx=${state.context||'-'}  seq=${state.last_sequence??'-'}  ${state.status||''}`;
  }

  function defaultLayout() {
    return [
      defaultWidget('ship', 0, 0),
      defaultWidget('health', 320, 0),
      defaultWidget('shields', 560, 0),
      defaultWidget('speed', 0, 120),
      defaultWidget('gforce', 200, 120),
      defaultWidget('altitude', 400, 120),
      defaultWidget('boost', 600, 120),
      defaultWidget('fuel', 0, 240),
      defaultWidget('power', 280, 240),
      defaultWidget('weapons', 280, 400),
      defaultWidget('status', 0, 400),
    ];
  }

  async function init() {
    buildPalette();
    setGridBg();
    if (!loadLocal()) { widgets = defaultLayout(); saveLocal(); }
    render();
    await refreshLayoutList();
    const cur = currentLayoutName();
    if ([...layoutSelect.options].some(o=>o.value===cur)) layoutSelect.value = cur;
    connectWs();
  }

  init();
})();