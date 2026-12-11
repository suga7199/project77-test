/* Project 77 — Milestone 02 / Thailand Foundation v0.2
   Static app: all data is local (data/). No routing, GPS, accounts or POIs. */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const DATA = 'data/';
const THAI_SANITY = [97, 5, 106, 21];            // lon/lat sanity box only
const LABEL_ZOOM_PROV = 7, LABEL_ZOOM_DIST = 8;   // automatic label thresholds
const COLORS = ['#8da88b','#e4b987','#a6b9d2','#d4a4a4','#b8b18a','#a3c9bd','#c1a9d4','#d9ca8b','#9eb8a0','#d7b0ca','#a9c6d5'];

const S = {                                       // application state
  prov: [], byId: new Map(), provFeat: new Map(), provLayer: new Map(), provInfo: new Map(),
  selProv: null, selDist: null, origin: null, dest: null,
  distLayer: null, distByCode: new Map(), distInfo: new Map(), distList: [], distState: 'idle', distError: '',
  view: 'map', token: 0, ctrl: null, lastFit: null, pendingFit: false, userMoved: false, fitting: false,
  tiles: { ok: 0, bad: 0, loading: false }, dataReady: false, lastAction: null
};
let map, provGroup, labelLayer, tileLayer, labelRaf = 0, measureCtx = null;

/* ---------- helpers ---------- */
const distWord = pid => pid === '10' ? 'เขต' : 'อำเภอ';
const thaiSort = (a, b) => a.name_th.localeCompare(b.name_th, 'th');
function announce(msg) { const a = $('announce'); a.textContent = ''; setTimeout(() => { a.textContent = msg; }, 30); }
function setMsg(id, kind, text) { const e = $(id); e.className = 'msg ' + kind; e.textContent = text; }
function norm(s) { return String(s).toLowerCase().normalize('NFC').replace(/\s+/g, ''); }
function ringBBox(r) { let w = 1e9, s = 1e9, e = -1e9, n = -1e9; for (const [x, y] of r) { if (x < w) w = x; if (x > e) e = x; if (y < s) s = y; if (y > n) n = y; } return [w, s, e, n]; }
function inRing(x, y, r) { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const xi = r[i][0], yi = r[i][1], xj = r[j][0], yj = r[j][1]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; }
function inPoly(x, y, poly) { if (!inRing(x, y, poly[0])) return false; for (let k = 1; k < poly.length; k++) if (inRing(x, y, poly[k])) return false; return true; }
/* label anchor: centre of the largest part's bbox, moved inside the polygon if the centre falls outside */
function labelInfo(g) {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates; let best = null, ba = -1;
  for (const p of polys) { const b = ringBBox(p[0]); const a = (b[2] - b[0]) * (b[3] - b[1]); if (a > ba) { ba = a; best = { p, b }; } }
  const [w, s, e, n] = best.b; let x = (w + e) / 2, y = (s + n) / 2;
  if (!inPoly(x, y, best.p)) { let bd = 1e9; for (let i = 1; i < 12; i++) for (let j = 1; j < 12; j++) { const px = w + (e - w) * i / 12, py = s + (n - s) * j / 12; if (inPoly(px, py, best.p)) { const d = (px - x) ** 2 + (py - y) ** 2; if (d < bd) { bd = d; var fx = px, fy = py; } } } if (bd < 1e9) { x = fx; y = fy; } }
  return { lat: y, lng: x, w: e - w, h: n - s, area: ba };
}
function validGeom(f) {
  const g = f && f.geometry; if (!g || (g.type !== 'Polygon' && g.type !== 'MultiPolygon')) return false;
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates; if (!polys.length) return false;
  for (const p of polys) { if (!p.length) return false; for (const r of p) { if (r.length < 4) return false; for (const [x, y] of r) if (!(Number.isFinite(x) && Number.isFinite(y)) || x < THAI_SANITY[0] || x > THAI_SANITY[2] || y < THAI_SANITY[1] || y > THAI_SANITY[3]) return false; } }
  return true;
}
const hex = buf => Array.from(new Uint8Array(buf), b => b.toString(16).padStart(2, '0')).join('');

/* ---------- map fitting ---------- */
function fit(bounds) {
  S.lastFit = bounds; S.userMoved = false;
  if (S.view !== 'map') { S.pendingFit = true; return; }
  map.invalidateSize({ animate: false }); S.fitting = true;
  map.fitBounds(bounds, { padding: [14, 14], animate: false });
  setTimeout(() => { S.fitting = false; }, 50);
}
function nationBounds() { return S.provGroup ? S.provGroup.getBounds() : L.latLngBounds([5.5, 97.3], [20.6, 105.7]); }
function bboxBounds(b) { return L.latLngBounds([b[1], b[0]], [b[3], b[2]]); }

/* ---------- styles ---------- */
function provStyle(id) {
  const sel = S.selProv === id, o = S.origin === id, d = S.dest === id;
  const st = { color: '#4a6a5d', weight: 1, fillColor: '#bcd0b2', fillOpacity: sel ? 0.03 : 0.28, dashArray: null };
  if (sel) { st.weight = 2.5; st.color = '#28483e'; }
  if (o) { st.weight = 3.5; st.color = '#1d6b45'; st.dashArray = '2 6'; if (!sel) st.fillOpacity = 0.4; }
  if (d) { st.weight = 4; st.color = '#a8321f'; st.dashArray = '10 5'; if (!sel) st.fillOpacity = 0.4; }
  return st;
}
function distStyle(code, idx) {
  const sel = S.selDist === code;
  return { color: '#28483e', weight: sel ? 3.5 : 1.5, fillColor: COLORS[idx % COLORS.length], fillOpacity: sel ? 0.6 : 0.35 };
}
function restyleProvinces() { S.provLayer.forEach((l, id) => l.setStyle(provStyle(id))); S.provLayer.forEach((l, id) => { if (id === S.origin || id === S.dest) l.bringToFront(); }); if (S.distLayer) S.distLayer.bringToFront(); }
function restyleDistricts() { if (S.distLayer) S.distByCode.forEach((l, c) => l.setStyle(distStyle(c, S.distInfo.get(c).idx))); }

/* ---------- labels (collision-managed; never permanent overlapping) ---------- */
function textW(t) { if (!measureCtx) { measureCtx = document.createElement('canvas').getContext('2d'); measureCtx.font = '600 12px system-ui,"Noto Sans Thai",sans-serif'; } return measureCtx.measureText(t).width + 8; }
function scheduleLabels() { if (labelRaf) return; labelRaf = requestAnimationFrame(() => { labelRaf = 0; updateLabels(); }); }
function updateLabels() {
  if (!map || S.view !== 'map') return;
  labelLayer.clearLayers();
  const z = map.getZoom(), size = map.getSize(), placed = [], out = [];
  const pxw = (info) => { const a = map.project([info.lat, info.lng - info.w / 2], z), b = map.project([info.lat, info.lng + info.w / 2], z); return Math.abs(b.x - a.x); };
  const pxh = (info) => { const a = map.project([info.lat - info.h / 2, info.lng], z), b = map.project([info.lat + info.h / 2, info.lng], z); return Math.abs(b.y - a.y); };
  const cand = [];
  const prov = id => ({ id, text: S.byId.get(id).name_th, info: S.provInfo.get(id) });
  const forced = [];
  if (S.origin) forced.push({ ...prov(S.origin), cls: 'od', text: 'ต้นทาง: ' + S.byId.get(S.origin).name_th });
  if (S.dest) forced.push({ ...prov(S.dest), cls: 'od dest', text: 'ปลายทาง: ' + S.byId.get(S.dest).name_th });
  if (S.selDist && S.distInfo.has(S.selDist)) { const di = S.distInfo.get(S.selDist); forced.push({ id: S.selDist, text: di.name, info: di.label, cls: 'sel' }); }
  else if (S.selProv && S.distState !== 'ready') forced.push({ ...prov(S.selProv), cls: 'sel' });
  if (S.selProv && S.distState === 'ready' && z >= LABEL_ZOOM_DIST) {
    const arr = [...S.distInfo.entries()].filter(([c]) => c !== S.selDist).sort((a, b) => b[1].label.area - a[1].label.area);
    for (const [c, di] of arr) cand.push({ id: c, text: di.name, info: di.label, cls: 'dist', fit: true });
  }
  if (z >= LABEL_ZOOM_PROV || $('showProvLabels').checked) {
    const skip = new Set([S.selProv, S.origin, S.dest]);
    const arr = [...S.provInfo.entries()].filter(([id]) => !skip.has(id)).sort((a, b) => b[1].area - a[1].area);
    for (const [id, info] of arr) cand.push({ id, text: S.byId.get(id).name_th, info, cls: 'prov', fit: false });
  }
  const tryPlace = (c, force) => {
    const p = map.latLngToContainerPoint([c.info.lat, c.info.lng]); const w = textW(c.text), h = 18;
    if (!force && (p.x < w / 2 || p.y < h / 2 || p.x > size.x - w / 2 || p.y > size.y - h / 2)) return false;
    if (!force && c.fit && (w > pxw(c.info) * 1.15 || h > pxh(c.info) * 1.5)) return false;
    const box = [p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2];
    if (!force && placed.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) return false;
    placed.push(box); out.push({ c, p }); return true;
  };
  forced.forEach(c => tryPlace(c, true));
  cand.forEach(c => tryPlace(c, false));
  for (const { c } of out) {
    const span = document.createElement('span'); span.textContent = c.text;
    L.marker([c.info.lat, c.info.lng], { icon: L.divIcon({ className: 'plabel ' + c.cls, html: span, iconSize: [0, 0] }), interactive: false, keyboard: false, pane: 'labelPane' }).addTo(labelLayer);
  }
}

/* ---------- boundary status ---------- */
function boundaryStatus(kind, text, retry) { setMsg('statusBoundary', kind, 'ขอบเขต: ' + text); $('retryBoundary').hidden = !retry; }

/* ---------- loading ---------- */
async function fetchJson(url, signal, bypass) {
  let res; try { res = await fetch(url, { signal, cache: bypass ? 'reload' : 'default' }); } catch (e) { if (e.name === 'AbortError') throw e; const er = new Error('เชื่อมต่อไม่ได้ (' + url + ')'); er.kind = 'network'; throw er; }
  if (res.status === 404) { const er = new Error('ไม่พบไฟล์ข้อมูล (' + url + ')'); er.kind = 'missing'; throw er; }
  if (!res.ok) { const er = new Error('HTTP ' + res.status + ' (' + url + ')'); er.kind = 'http'; throw er; }
  const buf = await res.arrayBuffer(); return buf;
}
async function loadNational(bypass) {
  S.lastAction = () => loadNational(true);
  boundaryStatus('info', 'กำลังโหลดข้อมูลจังหวัด…', false);
  try {
    const [ib, pb] = await Promise.all([fetchJson(DATA + 'province-index.json', null, bypass), fetchJson(DATA + 'provinces.geojson', null, bypass)]);
    const idx = JSON.parse(new TextDecoder().decode(ib)), fc = JSON.parse(new TextDecoder().decode(pb));
    if (!idx.provinces || idx.provinces.length !== 77) throw new Error('ดัชนีจังหวัดไม่ครบ 77 (' + (idx.provinces ? idx.provinces.length : 0) + ')');
    const ids = idx.provinces.map(p => p.id);
    if (new Set(ids).size !== 77) throw new Error('รหัสจังหวัดซ้ำ');
    if (!fc.features || fc.features.length !== 77) throw new Error('ขอบเขตจังหวัดไม่ครบ 77');
    for (const f of fc.features) { if (!ids.includes(String(f.properties.code))) throw new Error('จังหวัดไม่อยู่ในดัชนี: ' + f.properties.code); if (!validGeom(f)) throw new Error('รูปร่างจังหวัดไม่ถูกต้อง: ' + f.properties.code); }
    S.prov = idx.provinces.slice().sort(thaiSort); S.byId = new Map(idx.provinces.map(p => [p.id, p]));
    buildNational(fc);
  } catch (e) { boundaryStatus('error', 'โหลดข้อมูลจังหวัดไม่สำเร็จ: ' + e.message, true); announce('โหลดข้อมูลจังหวัดไม่สำเร็จ'); }
}
function buildNational(fc) {
  if (S.provGroup) { map.removeLayer(S.provGroup); S.provLayer.clear(); }
  S.provInfo.clear();
  const hover = window.matchMedia && window.matchMedia('(hover:hover)').matches;
  S.provGroup = L.geoJSON(fc, {
    style: f => provStyle(String(f.properties.code)),
    onEachFeature: (f, l) => {
      const id = String(f.properties.code); S.provLayer.set(id, l); S.provInfo.set(id, labelInfo(f.geometry));
      if (hover) l.bindTooltip(f.properties.name_th, { sticky: true, direction: 'top', opacity: .95 });
      l.on('click', () => selectProvince(id, 'map'));
    }
  }).addTo(map);
  S.provGroup.bringToBack();
  const mk = (sel, first) => { sel.length = 1; sel.options[0].textContent = first; for (const p of S.prov) { const o = document.createElement('option'); o.value = p.id; o.textContent = p.name_th; sel.append(o); } sel.disabled = false; };
  mk($('provSel'), 'ทั้งประเทศ (ยังไม่เลือกจังหวัด)'); mk($('originSel'), 'ยังไม่ได้เลือก'); mk($('destSel'), 'ยังไม่ได้เลือก');
  $('q').disabled = false; S.dataReady = true; syncOd();
  fit(nationBounds());
  boundaryStatus('ok', 'โหลดขอบเขต 77 จังหวัดแล้ว (ข้อมูลในโปรเจกต์)', false);
  renderExplore(); scheduleLabels();
}
async function loadDistricts(p, signal, bypass) {
  const buf = await fetchJson(DATA + p.district_path, signal, bypass);
  let hashNote = '';
  if (window.crypto && crypto.subtle) { const h = hex(await crypto.subtle.digest('SHA-256', buf)); if (h !== p.district_sha256) { const e = new Error('ไฟล์ข้อมูลไม่ตรงกับค่าแฮชในดัชนี (ข้อมูลอาจเสียหายหรือไม่ตรงเวอร์ชัน)'); e.kind = 'corrupt'; throw e; } } else hashNote = ' (ไม่ได้ตรวจแฮช: ไม่ใช่การเชื่อมต่อที่ปลอดภัย)';
  let fc; try { fc = JSON.parse(new TextDecoder().decode(buf)); } catch (e) { const er = new Error('ไฟล์ข้อมูลอ่านไม่ได้ (JSON เสียหาย)'); er.kind = 'corrupt'; throw er; }
  const feats = fc && fc.features; if (!Array.isArray(feats)) { const er = new Error('โครงสร้างไฟล์ไม่ถูกต้อง'); er.kind = 'corrupt'; throw er; }
  const codes = feats.map(f => String(f.properties && f.properties.code)).sort();
  if (JSON.stringify(codes) !== JSON.stringify(p.district_codes)) { const er = new Error('รหัส' + distWord(p.id) + 'ไม่ครบ/ไม่ตรง (' + codes.length + ' จาก ' + p.district_codes.length + ')'); er.kind = 'corrupt'; throw er; }
  for (const f of feats) { if (String(f.properties.province_code) !== p.id) { const er = new Error('พบพื้นที่ที่ไม่ใช่ของจังหวัดนี้: ' + f.properties.code); er.kind = 'corrupt'; throw er; } if (!validGeom(f)) { const er = new Error('รูปร่างไม่ถูกต้อง: ' + f.properties.code); er.kind = 'corrupt'; throw er; } }
  feats.sort((a, b) => String(a.properties.code).localeCompare(String(b.properties.code)));
  return { feats, hashNote };
}

/* ---------- selection ---------- */
function clearDistrictState() {
  if (S.distLayer) { map.removeLayer(S.distLayer); S.distLayer = null; }
  S.distByCode.clear(); S.distInfo.clear(); S.distList = []; S.selDist = null; S.distState = 'idle'; S.distError = '';
  map.closePopup(); labelLayer.clearLayers();
}
async function selectProvince(id, from, bypass) {
  const p = S.byId.get(id); if (!p) return;
  const my = ++S.token; if (S.ctrl) S.ctrl.abort(); S.ctrl = new AbortController(); const signal = S.ctrl.signal;
  clearDistrictState();
  S.selProv = id; S.distState = 'loading';
  S.lastAction = () => selectProvince(id, 'retry', true);
  restyleProvinces(); syncUi(); fit(bboxBounds(p.bbox));
  boundaryStatus('info', 'กำลังโหลดขอบเขต' + distWord(id) + 'ของ' + p.name_th + '…', false);
  announce('เลือก' + p.name_th + ' กำลังโหลด' + distWord(id));
  try {
    const { feats, hashNote } = await loadDistricts(p, signal, bypass);
    if (my !== S.token) return;                      // stale response: discard
    feats.forEach((f, i) => { const c = String(f.properties.code); S.distInfo.set(c, { idx: i, name: f.properties.name_th, en: f.properties.name_en, label: labelInfo(f.geometry) }); });
    S.distLayer = L.geoJSON({ type: 'FeatureCollection', features: feats }, {
      style: f => distStyle(String(f.properties.code), S.distInfo.get(String(f.properties.code)).idx),
      onEachFeature: (f, l) => {
        const c = String(f.properties.code); S.distByCode.set(c, l);
        const box = document.createElement('span'); box.textContent = f.properties.name_th; l.bindPopup(box);
        if (window.matchMedia && window.matchMedia('(hover:hover)').matches) l.bindTooltip(f.properties.name_th, { sticky: true, direction: 'top', opacity: .95 });
        l.on('click', ev => { L.DomEvent.stopPropagation(ev); selectDistrict(c, 'map'); });
      }
    }).addTo(map);
    S.distList = feats.map(f => ({ code: String(f.properties.code), name: f.properties.name_th, en: f.properties.name_en }));
    S.distState = 'ready';
    boundaryStatus('ok', 'โหลดขอบเขตครบ ' + feats.length + ' ' + distWord(id) + ' ของ' + p.name_th + hashNote, false);
    announce('โหลดครบ ' + feats.length + ' ' + distWord(id));
  } catch (e) {
    if (e.name === 'AbortError' || my !== S.token) return;
    S.distState = e.kind === 'missing' ? 'missing' : 'error'; S.distError = e.message;
    boundaryStatus('error', e.kind === 'missing' ? 'ไม่มีข้อมูล' + distWord(id) + 'ของ' + p.name_th + ' (ไฟล์ไม่พบ) — ไม่แสดงข้อมูลแทน' : 'โหลดข้อมูล' + distWord(id) + 'ไม่สำเร็จ: ' + e.message, true);
    announce('โหลดข้อมูล' + distWord(id) + 'ไม่สำเร็จ');
  }
  if (my === S.token) { syncUi(); renderExplore(); scheduleLabels(); }
}
function selectDistrict(code, from) {
  if (!code) { S.selDist = null; map.closePopup(); restyleDistricts(); syncUi(); renderExplore(); scheduleLabels(); if (S.selProv) fit(bboxBounds(S.byId.get(S.selProv).bbox)); return; }
  const l = S.distByCode.get(code); if (!l) return;
  S.selDist = code; restyleDistricts(); l.bringToFront();
  syncUi(); renderExplore();
  if (S.view !== 'map') setView('map');
  fit(l.getBounds()); map.closePopup(); l.openPopup(l.getBounds().getCenter());
  announce('เลือก' + S.distInfo.get(code).name); scheduleLabels();
}
function resetNational() {
  S.token++; if (S.ctrl) S.ctrl.abort(); clearDistrictState(); S.selProv = null;
  restyleProvinces(); syncUi(); renderExplore();
  if (S.dataReady) boundaryStatus('ok', 'โหลดขอบเขต 77 จังหวัดแล้ว (ข้อมูลในโปรเจกต์)', false);
  fit(nationBounds()); announce('กลับสู่ภาพรวมทั้งประเทศ'); scheduleLabels();
}

/* ---------- origin / destination (province level only; no routing) ---------- */
function setOd(which, id) { S[which] = id || null; syncOd(); restyleProvinces(); scheduleLabels(); announce((which === 'origin' ? 'ต้นทาง' : 'ปลายทาง') + (id ? ': ' + S.byId.get(id).name_th : ' ล้างแล้ว')); }
function syncOd() {
  const n = id => id ? S.byId.get(id).name_th : '—';
  $('originSel').value = S.origin || ''; $('destSel').value = S.dest || '';
  const same = S.origin && S.origin === S.dest;
  $('odSummary').textContent = 'ต้นทาง: ' + n(S.origin) + ' • ปลายทาง: ' + n(S.dest) + (same ? ' (จังหวัดเดียวกัน)' : '') + ' — ยังไม่มีการคำนวณเส้นทาง';
  const has = S.dataReady;
  $('setOrigin').disabled = !has || !S.selProv; $('setDest').disabled = !has || !S.selProv;
  $('swapOd').disabled = !has || !(S.origin || S.dest); $('clearOd').disabled = !has || !(S.origin || S.dest);
}

/* ---------- UI sync ---------- */
function syncUi() {
  const pn = S.selProv ? S.byId.get(S.selProv).name_th : null, w = S.selProv ? distWord(S.selProv) : 'อำเภอ';
  $('provSel').value = S.selProv || '';
  $('distLabel').textContent = w;
  const ds = $('distSel'); ds.length = 1;
  ds.options[0].textContent = !S.selProv ? 'เลือกจังหวัดก่อน' : S.distState === 'loading' ? 'กำลังโหลด…' : S.distState === 'ready' ? 'ทุก' + w + ' (' + S.distList.length + ')' : 'ไม่มีข้อมูล' + w;
  if (S.distState === 'ready') for (const d of S.distList) { const o = document.createElement('option'); o.value = d.code; o.textContent = d.name; ds.append(o); }
  ds.disabled = S.distState !== 'ready'; ds.value = S.selDist || '';
  const dn = S.selDist ? S.distInfo.get(S.selDist).name : null;
  $('selText').textContent = !pn ? 'ภาพรวมทั้งประเทศ' : dn ? pn + ' › ' + dn : pn + (S.distState === 'ready' ? ' (' + S.distList.length + ' ' + w + ')' : '');
  document.title = 'Project 77 — ' + (dn ? dn + ', ' : '') + (pn || 'ประเทศไทย 77 จังหวัด');
  syncOd();
}
function renderExplore() {
  const t = $('exploreTitle'), b = $('exploreBody'); b.textContent = '';
  if (!S.dataReady) { t.textContent = 'สำรวจ'; b.textContent = 'ยังไม่มีข้อมูลจังหวัด'; return; }
  const list = (items, onPick, cur) => { const ul = document.createElement('ul'); ul.className = 'biglist'; for (const it of items) { const li = document.createElement('li'), btn = document.createElement('button'); btn.type = 'button'; btn.textContent = it.name; if (it.id === cur) btn.setAttribute('aria-current', 'true'); btn.onclick = () => onPick(it.id); li.append(btn); ul.append(li); } return ul; };
  if (!S.selProv) { t.textContent = 'จังหวัดทั้งหมด (77)'; b.append(list(S.prov.map(p => ({ id: p.id, name: p.name_th })), id => selectProvince(id, 'explore'), null)); return; }
  const p = S.byId.get(S.selProv), w = distWord(S.selProv); t.textContent = p.name_th;
  const back = document.createElement('button'); back.type = 'button'; back.textContent = 'เลือกจังหวัดอื่น'; back.onclick = resetNational; b.append(back);
  if (S.distState === 'ready') { const h = document.createElement('p'); h.textContent = 'เลือก' + w + 'เพื่อดูบนแผนที่ (' + S.distList.length + ' ' + w + ')'; b.append(h); b.append(list(S.distList.map(d => ({ id: d.code, name: d.name })), c => selectDistrict(c, 'explore'), S.selDist)); }
  else { const m = document.createElement('p'); m.className = 'msg ' + (S.distState === 'loading' ? 'info' : 'error'); m.textContent = S.distState === 'loading' ? 'กำลังโหลด' + w + '…' : S.distState === 'missing' ? 'ไม่มีข้อมูล' + w + 'ของจังหวัดนี้' : 'โหลดข้อมูล' + w + 'ไม่สำเร็จ: ' + S.distError; b.append(m); if (S.distState !== 'loading') { const r = document.createElement('button'); r.type = 'button'; r.textContent = 'ลองใหม่'; r.onclick = () => S.lastAction && S.lastAction(); b.append(r); } }
}
function setView(v) {
  S.view = v; $('map').hidden = v !== 'map'; $('explore').hidden = v !== 'explore';
  $('mapBtn').setAttribute('aria-pressed', v === 'map'); $('exploreBtn').setAttribute('aria-pressed', v === 'explore');
  if (v === 'map') { map.invalidateSize({ animate: false }); if (S.pendingFit && S.lastFit) { S.pendingFit = false; fit(S.lastFit); } scheduleLabels(); }
  else { renderExplore(); $('exploreTitle').focus({ preventScroll: true }); }
}

/* ---------- search (combobox) ---------- */
let sActive = -1, sItems = [];
function searchRun(raw) {
  const q = norm(raw.replace(/^(จังหวัด|จ\.)/, '').replace(/^(อำเภอ|อ\.)/, ''));
  if (!q) return [];
  const rank = (name, en) => { const a = norm(name), b = norm(en || ''); if (a === q || b === q) return 0; if (a.startsWith(q) || b.startsWith(q)) return 1; if (a.includes(q) || b.includes(q)) return 2; return 9; };
  const res = [];
  for (const p of S.prov) { const r = rank(p.name_th, p.name_en); if (r < 9) res.push({ r, type: 'จังหวัด', name: p.name_th, en: p.name_en, id: p.id, kind: 'prov' }); }
  if (S.distState === 'ready') for (const d of S.distList) { const r = rank(d.name.replace(/^เขต/, ''), d.en); const r2 = rank(d.name, d.en); const rr = Math.min(r, r2); if (rr < 9) res.push({ r: rr + .5, type: distWord(S.selProv), name: d.name, en: d.en, id: d.code, kind: 'dist' }); }
  return res.sort((a, b) => a.r - b.r).slice(0, 12);
}
function searchRender(raw) {
  const ul = $('results'), q = $('q'); ul.textContent = ''; sActive = -1;
  sItems = searchRun(raw);
  if (!raw.trim()) { ul.hidden = true; q.setAttribute('aria-expanded', 'false'); $('searchMsg').textContent = ''; return; }
  if (!sItems.length) { ul.hidden = true; q.setAttribute('aria-expanded', 'false'); $('searchMsg').className = 'msg warn'; $('searchMsg').classList.remove('sr'); $('searchMsg').textContent = 'ไม่พบ “' + raw.trim() + '” — ลองพิมพ์ชื่อบางส่วน หรือชื่อภาษาอังกฤษ'; return; }
  $('searchMsg').className = 'sr'; $('searchMsg').textContent = 'พบ ' + sItems.length + ' รายการ';
  sItems.forEach((it, i) => { const li = document.createElement('li'); li.id = 'opt' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false'); const a = document.createElement('span'); a.textContent = it.name + (it.en ? ' · ' + it.en : ''); const s = document.createElement('small'); s.textContent = it.type; li.append(a, s); li.addEventListener('mousedown', e => e.preventDefault()); li.addEventListener('click', () => searchPick(i)); ul.append(li); });
  ul.hidden = false; q.setAttribute('aria-expanded', 'true');
}
function searchMove(d) { const lis = $('results').children; if (!lis.length) return; if (sActive >= 0) lis[sActive].setAttribute('aria-selected', 'false'); sActive = (sActive + d + lis.length) % lis.length; lis[sActive].setAttribute('aria-selected', 'true'); lis[sActive].scrollIntoView({ block: 'nearest' }); $('q').setAttribute('aria-activedescendant', lis[sActive].id); }
function searchClose() { $('results').hidden = true; $('q').setAttribute('aria-expanded', 'false'); $('q').removeAttribute('aria-activedescendant'); sActive = -1; }
function searchPick(i) { const it = sItems[i]; if (!it) return; $('q').value = ''; searchClose(); $('searchMsg').className = 'sr'; $('searchMsg').textContent = ''; if (it.kind === 'prov') selectProvince(it.id, 'search'); else selectDistrict(it.id, 'search'); }

/* ---------- tiles ---------- */
function tileStatus() {
  const { ok, bad, loading } = S.tiles;
  if (loading) return setMsg('statusTiles', 'info', 'แผนที่พื้นฐาน: กำลังโหลด…');
  if (bad > 0 && ok === 0) { setMsg('statusTiles', 'error', 'แผนที่พื้นฐาน: โหลดไม่สำเร็จ (' + bad + ' ภาพ) — ขอบเขตจังหวัดและ' + 'อำเภอยังใช้งานได้ ตรวจสอบอินเทอร์เน็ตแล้วลองใหม่'); $('retryTiles').hidden = false; }
  else if (bad > 0) { setMsg('statusTiles', 'warn', 'แผนที่พื้นฐาน: โหลดไม่ครบบางส่วน (สำเร็จ ' + ok + ' ล้มเหลว ' + bad + ' ภาพ)'); $('retryTiles').hidden = false; }
  else { setMsg('statusTiles', 'ok', 'แผนที่พื้นฐาน: โหลดแล้ว (' + ok + ' ภาพ)'); $('retryTiles').hidden = true; }
}
function watchTiles(tl) {
  tl.on('loading', () => { S.tiles = { ok: 0, bad: 0, loading: true }; tileStatus(); });
  tl.on('tileload', () => { S.tiles.ok++; }); tl.on('tileerror', () => { S.tiles.bad++; });
  tl.on('load', () => { S.tiles.loading = false; tileStatus(); announce($('statusTiles').textContent); });
}

/* ---------- init ---------- */
function init() {
  if (!window.L) { boundaryStatus('error', 'โหลด Leaflet ไม่สำเร็จ — ตรวจสอบอินเทอร์เน็ตแล้วเปิดใหม่', false); setMsg('statusTiles', 'error', 'แผนที่พื้นฐาน: ไม่พร้อมใช้งาน'); return; }
  map = L.map('map', { preferCanvas: true, zoomSnap: 0.5, minZoom: 4, worldCopyJump: false }).setView([13.2, 101.0], 5.5);
  map.createPane('labelPane').style.zIndex = 650; map.getPane('labelPane').style.pointerEvents = 'none';
  labelLayer = L.layerGroup().addTo(map);
  tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(map);
  watchTiles(tileLayer);
  map.on('movestart', () => { if (!S.fitting) S.userMoved = true; });
  map.on('moveend zoomend', scheduleLabels);
  let rt = 0;
  const onResize = () => { clearTimeout(rt); rt = setTimeout(() => { if (S.view !== 'map') return; map.invalidateSize({ animate: false }); if (!S.userMoved && S.lastFit) fit(S.lastFit); scheduleLabels(); }, 120); };
  if (window.ResizeObserver) new ResizeObserver(onResize).observe($('map')); window.addEventListener('orientationchange', onResize); window.addEventListener('resize', onResize);

  $('mapBtn').onclick = () => setView('map'); $('exploreBtn').onclick = () => setView('explore');
  $('resetBtn').onclick = resetNational;
  $('provSel').onchange = e => e.target.value ? selectProvince(e.target.value, 'select') : resetNational();
  $('distSel').onchange = e => selectDistrict(e.target.value, 'select');
  $('originSel').onchange = e => setOd('origin', e.target.value); $('destSel').onchange = e => setOd('dest', e.target.value);
  $('setOrigin').onclick = () => S.selProv && setOd('origin', S.selProv); $('setDest').onclick = () => S.selProv && setOd('dest', S.selProv);
  $('swapOd').onclick = () => { const o = S.origin, d = S.dest; S.origin = d; S.dest = o; syncOd(); restyleProvinces(); scheduleLabels(); announce('สลับต้นทางและปลายทางแล้ว'); };
  $('clearOd').onclick = () => { S.origin = S.dest = null; syncOd(); restyleProvinces(); scheduleLabels(); announce('ล้างต้นทางและปลายทางแล้ว'); };
  $('showProvLabels').onchange = scheduleLabels;
  $('retryBoundary').onclick = () => { if (S.lastAction) S.lastAction(); };
  $('retryTiles').onclick = () => { S.tiles = { ok: 0, bad: 0, loading: true }; tileStatus(); $('retryTiles').hidden = true; tileLayer.redraw(); };
  const q = $('q');
  q.addEventListener('input', () => searchRender(q.value));
  q.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); if ($('results').hidden) searchRender(q.value); searchMove(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); searchMove(-1); }
    else if (e.key === 'Enter') { if (!sItems.length) searchRender(q.value); if (sItems.length) { e.preventDefault(); searchPick(sActive >= 0 ? sActive : 0); } }
    else if (e.key === 'Escape') { if (!$('results').hidden) { searchClose(); } else q.value = ''; }
  });
  document.addEventListener('click', e => { if (!e.target.closest('.combo')) searchClose(); });
  syncUi(); renderExplore();
  loadNational(false);
}
window.__p77 = { state: () => ({ selProv: S.selProv, selDist: S.selDist, origin: S.origin, dest: S.dest, distState: S.distState, distCount: S.distList.length, view: S.view, zoom: map && map.getZoom(), labels: labelLayer ? labelLayer.getLayers().length : 0, tiles: { ...S.tiles }, provLayers: S.provLayer.size, token: S.token }),
  labelBoxes: () => labelLayer.getLayers().map(m => { const e = m.getElement().firstChild.getBoundingClientRect(); return { t: m.getElement().firstChild.textContent, x: e.left, y: e.top, w: e.width, h: e.height }; }),
  point: id => { const l = S.provLayer.get(id); const i = S.provInfo.get(id); const p = map.latLngToContainerPoint([i.lat, i.lng]); const r = $('map').getBoundingClientRect(); return { x: r.left + p.x, y: r.top + p.y }; },
  distPoint: c => { const i = S.distInfo.get(c); const p = map.latLngToContainerPoint([i.label.lat, i.label.lng]); const r = $('map').getBoundingClientRect(); return { x: r.left + p.x, y: r.top + p.y }; },
  mapObj: () => map };
init();
})();
