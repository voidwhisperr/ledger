// ═══════════════════════════════════════════════
// 🛒 ЗАКУПІВЛЯ (постачальники)
// ═══════════════════════════════════════════════

// ===== ELDORADO (зберігається на сервері + кеш у localStorage) =====
let edSales = [];
let edLoaded = false;
let _edSaving = 0;
let _edRev = '';
let _edTouched = 0;
let edFilt = [];
let edPg = 1;
let _edDirty = false;

function toggleEdRange(){
  const v = g('edDateFilter')?.value || '';
  const el = g('edCustomRange');
  if(el) el.style.display = v==='custom' ? 'flex' : 'none';
}

function suggestEdBuy(){
  const box = g('edBuy');
  if(!box || box.value) return;          // не перетираємо вже введене
  const t = (g('edTitle')?.value||'').trim().toLowerCase();
  if(t.length < 4) return;
  const hit = purchases.find(p=>{
    const pt = (p.title||'').trim().toLowerCase();
    if(!pt || pt.length < 4) return false;
    return pt === t || pt.includes(t) || t.includes(pt);
  });
  if(hit && (hit.buy||0) > 0){
    box.value = (hit.buy||0).toFixed(2);
    toast('💰 Підставлено закупівлю $'+(hit.buy||0).toFixed(2)+' з P&L');
  }
}

async function saveED(){
  _edSaving++; _edTouched = Date.now();
  let res = null;                 // потрібен у catch: інакше ReferenceError
  try{
    const r = await fetch('/api/eldorado/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({sales:edSales, rev:_edRev, force: edSales.length === 0})});
    res = await r.json().catch(()=>({}));
    if(!r.ok || res.ok === false) throw new Error(res.error || ('HTTP '+r.status));
    _edRev = res.rev || _edRev;
    _edDirty = false;
  }catch(e){
    // офлайн — дані лишаються в localStorage і повторюємо запис
    if(res && res.stale){ _edDirty = false; toast('⚠ ELDORADO змінено на іншому пристрої — перезавантажено', false); await reloadAllData(); return; }
    _edDirty = true;
    toast('⚠ ELDORADO не збережено на сервері: '+e, false);
    setTimeout(()=>{ if(_edDirty) saveED(); }, 10000);
  } finally {
    try{ localStorage.setItem('eldorado_sales', JSON.stringify(edSales)); }catch(e2){}
    _edSaving--;
  }
}


function importEdCsv(input){
  const file = input.files[0];
  if(!file) return;
  const reader = new FileReader();
  reader.onload = async e => {
    const text = e.target.result;
    const lines = text.trim().split('\n');
    if(lines.length < 2){ alert('Порожній файл'); return; }
    // Визначаємо роздільник (tab або кома)
    const sep = lines[0].includes('\t') ? '\t' : ',';
    const headers = lines[0].split(sep).map(h=>h.trim().replace(/"/g,''));
    const idx = {
      id: headers.findIndex(h=>h.toLowerCase().includes('order id')),
      date: headers.findIndex(h=>h.toLowerCase().includes('order date')),
      title: headers.findIndex(h=>h.toLowerCase().includes('title')),
      price: headers.findIndex(h=>h.toLowerCase().includes('total order amount')),
      state: headers.findIndex(h=>h.toLowerCase().includes('order state')),
      cat: headers.findIndex(h=>['category','type','game'].includes(h.toLowerCase().trim())),
    };
    let added = 0, skipped = 0;
    const existingIds = new Set(edSales.map(s=>s.orderId));
    for(let i=1;i<lines.length;i++){
      const cols = lines[i].split(sep).map(c=>c.trim().replace(/"/g,''));
      if(cols.length < 3) continue;
      const state = idx.state>=0 ? cols[idx.state] : '';
      if(state && !['delivered','completed'].includes(state.toLowerCase())){ skipped++; continue; }
      const orderId = idx.id>=0 ? cols[idx.id] : '';
      if(orderId && existingIds.has(orderId)){ skipped++; continue; }
      const dateRaw = idx.date>=0 ? cols[idx.date] : '';
      const date = dateRaw ? dateRaw.slice(0,10) : todayLocal();
      const title = idx.title>=0 ? cols[idx.title] : 'Невідомо';
      const price = parseFloat(idx.price>=0 ? cols[idx.price] : 0) || 0;
      const category = idx.cat>=0 ? (cols[idx.cat]||'').trim() : '';
      const fee = parseFloat((price * ED_FEE).toFixed(2));
      const profit = parseFloat((price - fee).toFixed(2));
      edSales.unshift({ id: Date.now()+i, date, title, price, fee, profit, orderId, category });
      if(orderId) existingIds.add(orderId);
      added++;
    }
    await saveED();
    input.value = '';
    renderEldorado();
    alert('Імпортовано: ' + added + ' записів' + (skipped ? ', пропущено: ' + skipped : ''));
  };
  reader.readAsText(file, 'UTF-8');
}

async function loadEldorado(force=false){
  const d = g('edDate');
  if(d && !d.value) d.value = todayLocal();
  if(edLoaded && !force){ renderEldorado(); return; }
  edLoaded = true;
  let local = [];
  try{ local = JSON.parse(localStorage.getItem('eldorado_sales')||'[]') || []; }catch(e){ local = []; }
  try{
    const r = await fetch('/api/eldorado').then(x=>x.json());
    _edRev = r.rev || '';              // optimistic-lock: без цього save перетирав чужі зміни
    const srv = Array.isArray(r.sales) ? r.sales : [];
    if(!srv.length){
      // порожньо на сервері — значить порожньо. Кеш браузера не переносимо.
      edSales = [];
      try{ localStorage.removeItem('eldorado_sales'); }catch(e){}
    } else {
      // сервер — джерело істини, localStorage лишаємо як кеш
      edSales = srv;
      try{ localStorage.setItem('eldorado_sales', JSON.stringify(edSales)); }catch(e){}
    }
  }catch(e){
    edSales = local;   // офлайн — беремо кеш браузера
  }
  renderEldorado();
}

async function addEdorado(){
  const date = g('edDate')?.value || todayLocal();
  const title = g('edTitle')?.value.trim() || '';
  const price = parseFloat(g('edPrice')?.value) || 0;
  let buy = parseFloat(g('edBuy')?.value) || 0;
  const orderId = g('edOrderId')?.value.trim() || '';
  const category = g('edCat')?.value.trim() || '';
  if(!title || !price){ alert('Введи назву і ціну продажу'); return; }
  // Захист від дублів
  if(orderId){
    const dup = edSales.find(s=>String(s.orderId||'').toLowerCase()===orderId.toLowerCase());
    if(dup){
      alert('⚠ Запис з Order ID «'+orderId+'» вже є:\n'+dup.title+'\nДата: '+(dup.date||'—'));
      return;
    }
  }
  if(!buy){
    // автопідстановка з P&L, якщо користувач не ввів закупівлю
    const t = title.toLowerCase();
    const hit = purchases.find(p=>{
      const pt=(p.title||'').trim().toLowerCase();
      return pt.length>=4 && (pt===t || pt.includes(t) || t.includes(pt));
    });
    if(hit && (hit.buy||0)>0) buy = hit.buy;
  }
  const same = edSales.find(s=>s.title===title && s.date===date && Math.abs((s.price||0)-price)<0.01);
  if(same && !confirm('Схожий запис уже є:\n'+title+'\n'+date+' · $'+price.toFixed(2)+'\n\nДодати ще раз?')) return;
  const fee = parseFloat((price * ED_FEE).toFixed(2));
  const profit = parseFloat((price - fee - buy).toFixed(2));
  edSales.unshift({ id: Date.now(), date, title, price, buy, fee, profit, orderId, category });
  await saveED();
  g('edTitle').value = '';
  g('edPrice').value = '';
  g('edBuy').value = '';
  g('edOrderId').value = '';
  g('edCat').value = '';
  edPg = 1;
  renderEldorado();
  toast('✅ Продаж додано!');
  // v4.6: без Telegram-сповіщення — ручне внесення
}

function editEdSale(id){
  const s = edSales.find(x => x.id === id);
  if(!s) return;
  document.getElementById('edModal')?.remove();
  const d = document.createElement('div');
  d.id = 'edModal';
  d.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.7);display:flex;align-items:center;'
    + 'justify-content:center;z-index:9999;padding:16px';
  const fld = (k, label, val, type) =>
    `<label style="display:flex;flex-direction:column;gap:4px;font-size:11px;color:var(--mu)">${label}`
    + `<input id="edM_${k}" type="${type || 'text'}" ${type === 'number' ? 'step="0.01"' : ''}`
    + ` value="${esc(String(val == null ? '' : val))}"></label>`;
  d.innerHTML = `<div style="background:var(--card);border:1px solid var(--brd);border-radius:14px;`
    + `padding:18px;max-width:580px;width:100%;max-height:90vh;overflow:auto">`
    + `<div style="font-weight:800;font-size:15px;margin-bottom:12px">✏ ${t('ed.editTitle')}</div>`
    + `<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">`
    + fld('date', t('th.date'), s.date || '', 'date')
    + fld('oid', 'Order ID', s.orderId || '')
    + `<div style="grid-column:1/-1">` + fld('title', t('inv.name'), s.title || '') + `</div>`
    + fld('cat', t('ed.category'), s.category || '')
    + fld('price', t('th.sell')+' $', s.price || 0, 'number')
    + fld('buy', t('th.buy')+' $', s.buy || 0, 'number')
    + fld('fee', t('th.fee')+' $ (10%)', s.fee || 0, 'number')
    + `</div>`
    + `<div style="font-size:11px;color:var(--mu);margin-top:8px">${t('ed.profitHint')}</div>`
    + `<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:14px">`
    + `<button class="btn" ${actAttr("closeEdModal")}>${t('cancel')}</button>`
    + `<button class="btn gr" ${actAttr("saveEdEdit",[s.id])}>💾 ${t('save')}</button>`
    + `</div></div>`;
  document.body.appendChild(d);
  try{
    d.setAttribute('tabindex','-1');
    d.setAttribute('role','dialog');
    d.setAttribute('aria-modal','true');
    d.setAttribute('aria-label', t('ed.editTitle'));
    if(window.__uiDlgShow) window.__uiDlgShow(d);
  }catch(e){}
}

async function saveEdEdit(id){
  const s = edSales.find(x => x.id === id);
  if(!s) return;
  const v = k => (document.getElementById('edM_' + k) || {}).value || '';
  const num = (x, dflt) => { const n = parseFloat(String(x).replace(',', '.')); return isNaN(n) ? dflt : n; };
  if(v('date')) s.date = v('date');
  s.title = String(v('title')).trim() || s.title;
  s.category = String(v('cat')).trim();
  s.orderId = String(v('oid')).trim();
  s.price = Math.max(0, num(v('price'), 0));
  s.buy = Math.max(0, num(v('buy'), 0));
  const fch = String(v('fee')).trim();
  s.fee = fch === '' ? parseFloat((s.price * ED_FEE).toFixed(2)) : Math.max(0, num(fch, 0));
  s.profit = parseFloat((s.price - s.fee - s.buy).toFixed(2));
  document.getElementById('edModal')?.remove();
  await saveED();
  renderEldorado();
  toast(t('deal.updated'));
}
async function delEdSale(id){
  if(!confirm(t('ed.deleteConfirm'))) return;
  edSales = edSales.filter(s=>s.id!==id);
  await saveED();
  renderEldorado();
}

function renderEldorado(){
  const el = g('edList');
  const sum = g('edSummary');
  if(!el) return;
  refreshCombinedStats();
  const q  = (g('edQ')?.value||'').toLowerCase();
  const df = g('edDateFilter')?.value||'';
  const now = new Date();
  const todayStr = localDate(now);
  const wkStart = new Date(now); wkStart.setDate(now.getDate()-now.getDay());
  const moStart = todayStr.slice(0,7);

  edFilt = edSales.filter(s=>{
    const title = (s.title||'').toLowerCase();
    const oid   = String(s.orderId||'').toLowerCase();
    if(q && !title.includes(q) && !oid.includes(q)) return false;
    if(df){
      const d = s.date||'';
      if(df==='today' && d!==todayStr) return false;
      if(df==='week'  && d<localDate(wkStart)) return false;
      if(df==='month' && !d.startsWith(moStart)) return false;
      if(df==='custom'){
        const from = g('edFrom')?.value||'';
        const to   = g('edTo')?.value||'';
        if(from && d<from) return false;
        if(to && d>to) return false;
      }
    }
    return true;
  });

  const pp = 50;
  const tot = Math.ceil(edFilt.length/pp);
  if(edPg > tot) edPg = Math.max(1,tot);
  const page = edFilt.slice((edPg-1)*pp, edPg*pp);
  const pag = g('edPag');

  if(!edFilt.length){
    el.innerHTML = '<div class="none">'+(edSales.length?t('ed.noMatch'):t('ed.empty'))+'</div>';
    if(sum) sum.innerHTML = '';
    if(pag) pag.style.display='none';
    return;
  }

  const isMobile = window.innerWidth <= 600;
  if(isMobile){
    el.innerHTML = page.map(s=>{
      const prof = s.profit||0;
      return `<div style="background:var(--card2);border:1px solid var(--brd);border-radius:8px;padding:12px;margin-bottom:8px">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:6px">
          <div style="font-weight:700;font-size:14px;flex:1">${esc((s.title||'—').substring(0,60))}</div>
          <div class="${prof>=0?'profit-pos':'profit-neg'}" style="font-family:var(--font);font-size:14px;font-weight:700;white-space:nowrap">${prof>=0?'+':''}$${prof.toFixed(2)}</div>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div style="display:flex;gap:8px;align-items:center;font-size:11px;color:var(--mu)">
            <span>${esc(s.date||'—')}</span>
            ${s.category?`<span style="background:rgba(6,182,212,.12);color:var(--a3);border:1px solid rgba(6,182,212,.3);padding:1px 6px;border-radius:3px">${esc(s.category)}</span>`:''}
            <span>↑$${(s.price||0).toFixed(2)}</span>
            <span>↓${s.buy?'$'+(s.buy||0).toFixed(2):'—'}</span>
          </div>
          <div style="display:flex;gap:6px">
            <button ${actAttr("editEdSale",[s.id])} style="background:transparent;border:1px solid var(--brd);color:var(--a1);padding:5px 9px;border-radius:4px;font-size:12px;cursor:pointer">✏</button>
            <button ${actAttr("delEdSale",[s.id])} style="background:transparent;border:1px solid var(--brd);color:var(--rd);padding:5px 9px;border-radius:4px;font-size:12px;cursor:pointer">🗑</button>
          </div>
        </div>
      </div>`;
    }).join('');
  } else {
    el.innerHTML = '<div class="bub-wrap">' + page.map(s => {
      const pr = Number(s.profit||0);
      return `<div class="bub">
        <div class="bub-head">
          <span class="bub-date">${esc(fmtDate(s.date))}</span>
          ${s.category?`<span class="bub-chip">${esc(s.category)}</span>`:''}
          <span class="bub-title">${esc(s.title)}</span>
          <div class="bub-acts">
            <button class="bub-btn" ${actAttr("editEdSale",[s.id])} title="Редагувати">✏</button>
            <button class="bub-btn del" ${actAttr("delEdSale",[s.id])} title="Видалити">🗑</button>
          </div>
        </div>
        <div class="bub-stats">
          <span class="bs">${t('th.sell')} <b>$${Number(s.price||0).toFixed(2)}</b></span>
          <span class="bs">${t('th.buy')} <b>$${Number(s.buy||0).toFixed(2)}</b></span>
          <span class="bs">${t('th.fee')} <b class="neg">-$${Number(s.fee||0).toFixed(2)}</b></span>
          <span class="bs ${pr>=0?'pos':'negp'}">${t('k.profit')} <b>${pr>=0?'+':''}$${pr.toFixed(2)}</b></span>
        </div>
        ${s.orderId?`<div class="bub-id">🆔 ${esc(s.orderId)}</div>`:''}
      </div>`;
    }).join('') + '</div>';
  }

  // Підсумки по поточному фільтру
  const total       = edFilt.reduce((a,s)=>a+(s.price||0),0);
  const totalProfit = edFilt.reduce((a,s)=>a+(s.profit||0)-Number(s.expenses||0),0);
  const totalFee    = edFilt.reduce((a,s)=>a+(s.fee||0),0);
  const totalBuy    = edFilt.reduce((a,s)=>a+(s.buy||0),0);
  const plProfit    = purchases.reduce((a,p)=>a+(p.afterFee||0)-Number(p.expenses||0),0);
  const combined    = plProfit + totalProfit;
  if(sum){
    const uah = _rate ? ' <span style="color:var(--mu)">(₴'+(totalProfit*_rate).toFixed(2)+')</span>' : '';
    sum.innerHTML = `<span style="color:var(--mu)">${LANG==='uk'?'Продажів':(LANG==='ru'?'Продаж:':'Sales')}: <b style="color:var(--tx)">${edFilt.length}</b>${edFilt.length!==edSales.length?' із '+edSales.length:''}</span>`+
      `<span style="color:var(--mu)">${CT.revenue}: <b style="color:var(--tx)">$${total.toFixed(2)}</b></span>`+
      `<span style="color:var(--mu)">${t('th.buy')}: <b style="color:var(--mu)">$${totalBuy.toFixed(2)}</b></span>`+
      `<span style="color:var(--mu)">${LANG==='uk'?'Комісія':(LANG==='ru'?'Комиссия':'Fee')}: <b style="color:var(--rd)">-$${totalFee.toFixed(2)}</b></span>`+
      `<span style="color:var(--mu)">${CT.profit}: <b style="color:var(--gr)">${totalProfit>=0?'+':''}$${totalProfit.toFixed(2)}</b>${uah}</span>`+
      `<span style="border-left:1px solid var(--brd);padding-left:14px;color:var(--mu)">${t('ed.combined')}: <b style="color:${combined>=0?'var(--gr)':'var(--rd)'}">${combined>=0?'+':''}$${combined.toFixed(2)}</b>${_rate?' <span style="color:var(--mu)">(₴'+(combined*_rate).toFixed(2)+')</span>':''}</span>`;
  }

  // Розбивка по категоріях
  renderEdBreakdown();

  // Пагінація
  if(!pag) return;
  if(tot<=1){ pag.style.display='none'; return; }
  let h='';
  if(edPg>1) h+=`<button class="pb" ${actAttr("edGo",[edPg-1])}>←</button>`;
  const s=Math.max(1,edPg-2), en=Math.min(tot,edPg+2);
  for(let i=s;i<=en;i++) h+=`<button class="pb${i===edPg?' on':''}" ${actAttr("edGo",[i])}>${i}</button>`;
  if(edPg<tot) h+=`<button class="pb" ${actAttr("edGo",[tot])}>→</button>`;
  h+=`<span style="font-size:10px;color:var(--mu)">${edFilt.length} ${plural(edFilt.length,'records')}</span>`;
  pag.innerHTML=h; pag.style.display='flex';
}
function renderEdBreakdown(){
  const el = g('edBreakdown');
  if(!el) return;
  const cats = [...new Set(edSales.map(s=>(s.category||'').trim()).filter(Boolean))].sort();
  const dl = g('edCatList');
  if(dl) dl.innerHTML = cats.map(c=>`<option value="${esc(c)}">`).join('');
  if(!edFilt.length){ el.innerHTML='<div class="none">'+t('an.noData')+'</div>'; return; }
  const map = {};
  edFilt.forEach(s=>{
    const k = (s.category||'').trim() || t('ed.noCat');
    if(!map[k]) map[k]={count:0, rev:0, buy:0, profit:0};
    map[k].count++;
    map[k].rev    += s.price||0;
    map[k].buy    += s.buy||0;
    map[k].profit += (s.profit||0) - Number(s.expenses||0);
  });
  const rows = Object.entries(map).sort((a,b)=>b[1].profit-a[1].profit);
  const max = Math.max(...rows.map(r=>Math.abs(r[1].profit)), 1);
  el.innerHTML = '<table class="sup-table"><thead><tr><th>'+t('ed.category')+'</th><th style="text-align:right">'+t('an.dealsCol')+'</th><th style="text-align:right">'+t('an.revenueCol')+'</th><th style="text-align:right">'+t('an.profitCol')+'</th><th style="text-align:right">'+t('an.marginCol')+'</th><th style="width:140px"></th></tr></thead><tbody>'+
    rows.map(([k,s])=>{
      const margin = s.buy>0 ? (s.profit/s.buy*100) : 0;
      const pct = Math.round(Math.abs(s.profit)/max*100);
      const color = s.profit>=0?'var(--gr)':'var(--rd)';
      return `<tr>
        <td style="font-weight:600">${esc(k)}</td>
        <td style="text-align:right;color:var(--mu)">${s.count}</td>
        <td style="text-align:right;font-family:var(--font);font-size:11px">${locMoney(s.rev)}</td>
        <td style="text-align:right;font-family:var(--font);font-weight:700;color:${color}">${s.profit>=0?'+':'-'}${locMoney(Math.abs(s.profit))}</td>
        <td style="text-align:right;font-size:11px;color:var(--mu)">${s.buy>0?margin.toFixed(0)+'%':'—'}</td>
        <td><div style="background:var(--bg2);border-radius:4px;height:8px;overflow:hidden"><div style="height:100%;width:${pct}%;background:${color};border-radius:4px"></div></div></td>
      </tr>`;
    }).join('')+'</tbody></table>';
}

function edGo(n){ edPg=n; renderEldorado(); window.scrollTo({top:0,behavior:'smooth'}); }

function exportEdCsv(){
  const rows=[['Дата','Назва','Продав $','Купив $','Комісія $',(LANG==='uk'?'Прибуток $':(LANG==='ru'?'Прибыль $':'Profit $')),'Order ID']];
  edFilt.forEach(s=>{
    rows.push([s.date||'', s.title||'', (s.price||0).toFixed(2), (s.buy||0).toFixed(2),
      (s.fee||0).toFixed(2), (s.profit||0).toFixed(2), s.orderId||'']);
  });
  const csv=rows.map(r=>r.map(c=>{let v=String(c==null?'':c);if(/^[=+\-@\t\r]/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"';}).join(',')).join('\n');
  const a=document.createElement('a');
  a.href='data:text/csv;charset=utf-8,\uFEFF'+encodeURIComponent(csv);
  a.download='eldorado_'+todayLocal()+'.csv';
  a.click();
  toast('✅ CSV ELDORADO завантажено!');
}

// ═══════════════════════════════════════════════
// 🛒 ЗАКУПІВЛЯ — посторінково із сервера
//    (раніше вкладка тягла ~970 КБ JSON; тепер 50 товарів на запит + gzip)
// ═══════════════════════════════════════════════
let supPage = {items: [], total: 0, page: 1, per: 50, counts: {}, sale: 0, gone: 0};
let _supReq = 0, _supTimer = null, _supAbort = null;

function supQuery(page){
  const p = new URLSearchParams();
  p.set('page', page||1);
  p.set('per', 50);
  const q=(g('supQ')?.value||'').trim();  if(q) p.set('q', q);
  const src=g('supSrc')?.value||'';       if(src) p.set('src', src);
  const sort=g('supSort')?.value||'';     if(sort) p.set('sort', sort);
  if(g('supAvail')?.checked) p.set('avail','1');
  if(g('supGone')?.checked) p.set('gone','1');
  if(g('supCheaper')?.checked) p.set('cheaper','1');
  return p.toString();
}

async function loadRestock(){
  const box = g('restockBox'); if(!box) return;
  try{
    const d = await fetch('/api/insights/restock').then(r=>r.json());
    if(!d.ok || !d.items || !d.items.length){ box.innerHTML=''; return; }
    const money = v => locMoney(v);
    box.innerHTML = '<div class="ph" style="margin:0 0 8px"><span>'+t('restock.title')+'</span></div>'
      + '<div style="display:flex;gap:10px;flex-wrap:wrap">'
      + d.items.map(x => '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:10px 12px;min-width:200px">'
        + '<div style="font-weight:700;font-size:13px">'+esc(x.game)+'</div>'
        + '<div style="font-size:11px;color:var(--mu);margin-top:3px">'+t('restock.sold')+' '+x.sold+' · '+t('restock.stock')+' '+x.stock+'</div>'
        + '<div style="font-size:12px;color:'+(x.margin>=0?'var(--gr)':'var(--rd)')+';margin-top:4px">'+t('restock.margin')+' '+fmtPct(x.margin)+' · '+money(x.profit)+'</div>'
        + '<div style="font-size:10px;color:var(--yw);margin-top:3px">'+(x.stock===0?t('restock.out'):t('restock.low'))+'</div></div>').join('')
      + '</div>';
  }catch(e){ box.innerHTML=''; }
}
async function loadBuyList(force){
  const el = g('buyList'); if(!el) return;
  loadRestock();
  if(!force && el.dataset.loaded === '1') return;
  el.innerHTML = '<div class="none">'+t('rep.calculating')+'</div>';
  try{
    const d = await fetch('/api/buy-list?limit=15').then(r => r.json());
    if(!d.ok){ el.innerHTML = '<div class="al err">⚠ ' + esc(d.error || t('an.noData')) + '</div>'; return; }
    const items = d.items || [];
    if(!items.length){
      const emptyTxt = LANG==='ru' ? ('Нет прибыльных вариантов за последние '+(d.days||90)+' дней')
        : LANG==='en' ? ('No profitable options in the last '+(d.days||90)+' days')
        : ('Немає прибуткових варіантів за останні '+(d.days||90)+' днів');
      el.innerHTML = '<div class="none">'+emptyTxt+'</div>';
      return;
    }
    el.dataset.loaded = '1';
    el.innerHTML = '<div class="bub-wrap">' + items.map(x => {
      const ttl = x.url
        ? '<a href="' + esc(safeLinkUrl(x.url)) + '" target="_blank" rel="noopener" style="color:var(--tx)">' + esc(x.title) + '</a>'
        : esc(x.title);
      return '<div class="bub">'
        + '<div class="bub-head">'
        + '<span class="bub-chip">' + esc(x.game) + '</span>'
        + '<span class="bub-title">' + ttl + '</span>'
        + '<span class="bub-date" style="color:var(--gr)">ROI ' + Math.round((x.roi || 0) * 100) + '%</span>'
        + '</div>'
        + '<div class="bub-stats">'
        + '<span class="bs">'+t('plan.supplier')+' <b>$' + Number(x.price || 0).toFixed(2) + '</b></span>'
        + '<span class="bs">'+t('plan.yourSale')+' <b>$' + Number(x.expected || 0).toFixed(2) + '</b></span>'
        + '<span class="bs pos">'+t('plan.margin')+' <b>+$' + Number(x.margin || 0).toFixed(2) + '</b></span>'
        + '<span class="bs">'+t('plan.demand')+' <b>' + (x.demand || 0) + '</b> '+plural(x.demand||0,'sales')+'</span>'
        + (x.source ? '<span class="bs">' + esc(x.source) + '</span>' : '')
        + '</div></div>';
    }).join('') + '</div>';
  }catch(e){ el.innerHTML = '<div class="al err">⚠ ' + esc(String(e)) + '</div>'; }
}

async function loadSupply(page=1, force=false){
  loadBuyList();
  loadSupStatus();
  if(supLoaded && !force && page===1 && supPage.items.length) return;
  // Скасовуємо попередній запит: інакше пізніша відповідь може "загубитись"
  // через tag-перевірку і вкладка назавжди лишається на «Завантаження…».
  if(_supAbort){ try{ _supAbort.abort(); }catch(e){} }
  const ctrl=new AbortController(); _supAbort=ctrl;
  const tag = ++_supReq;
  g('supAl').className='al info';
  g('supAl').textContent='⏳ Завантаження...';
  try{
    const t=setTimeout(()=>ctrl.abort(),12000);
    const r = await fetch('/api/suppliers?'+supQuery(page),{signal:ctrl.signal});
    clearTimeout(t);
    if(!r.ok) throw new Error('HTTP '+r.status);
    const d = await r.json();
    if(tag !== _supReq) return;              // відповідь на старіший запит — ігнор
    supPage = {items: d.items||[], total: d.total||0, page: d.page||page,
               per: d.per||50, counts: d.counts||{}, sale: d.sale||0,
               gone: d.gone||0, cheaper: d.cheaper||0};
    supLoaded = supPage.items.length > 0;
    window._supItems = supPage.items;
    renderSupStats();
    renderSupPage();
    renderSupCards(window._supSuppliers || []);
  }catch(ex){
    if(ex && ex.name==='AbortError') return;
    if(tag !== _supReq) return;
    supLoaded=false;
    g('supAl').className='al err';
    g('supAl').textContent='❌ '+ex.message+' (натисни ↺)';
    if(g('supList')) g('supList').innerHTML='';
  }finally{
    if(_supAbort===ctrl) _supAbort=null;
  }
}

function renderSupStats(){
  const c = supPage.counts||{};
  g('supTotal').textContent = supPage.total;
  if(g('supCnt')) g('supCnt').textContent = supPage.total;
  g('supAl').className='al ok';
  g('supAl').style.display = supPage.total ? '' : 'none';
  g('supAl').textContent = '✅ '+(supPage.total)+' '+plural(supPage.total,'products')
    + (supPage.sale ? ' · 🔥 '+(LANG==='ru'?'Скидки: ':LANG==='en'?'Sale: ':'Акція: ')+supPage.sale : '')
    + (supPage.gone ? (LANG==='ru'?' · 🗑 исчезло: ':LANG==='en'?' · 🗑 gone: ':' · 🗑 зникло: ')+supPage.gone : '')
    + (supPage.cheaper ? ' · 💸 '+(LANG==='ru'?'дешевле в других: ':LANG==='en'?'cheaper elsewhere: ':'дешевше в інших: ')+supPage.cheaper : '');
}

function renderSupply(){                 // викликають фільтри/пошук
  if(_supTimer) clearTimeout(_supTimer);
  _supTimer = setTimeout(()=>{ _supTimer=null; loadSupply(1, true); }, 250);
}
function toggleCustomDateRange(){
  const df=g('plDateFilter')?.value||'';
  const el=g('plCustomRange');
  if(el) el.style.display=df==='custom'?'flex':'none';
}
const _dismissedNew = new Set(safeArray(localStorage.getItem('sup_dismissed_new')||'[]'));
const _dismissedChanged = new Set(safeArray(localStorage.getItem('sup_dismissed_changed')||'[]'));
function dismissNew(pid){
  _dismissedNew.add(pid);
  localStorage.setItem('sup_dismissed_new', JSON.stringify([..._dismissedNew]));
  renderSupPage();
}
function dismissChanged(pid){
  _dismissedChanged.add(pid);
  localStorage.setItem('sup_dismissed_changed', JSON.stringify([..._dismissedChanged]));
  renderSupPage();
}
document.addEventListener('click', e=>{
  const b=e.target.closest('.new-badge');
  if(b && b.dataset.pid) { e.stopPropagation(); dismissNew(b.dataset.pid); }
  const c=e.target.closest('.changed-badge');
  if(c && c.dataset.pid) { e.stopPropagation(); dismissChanged(c.dataset.pid); }
  // відновлення бекапу через data-атрибут (без inline-JS і екранування в рядок)
  const r=e.target.closest('button[data-restore]');
  if(r && r.dataset.restore) restoreBackup(r.dataset.restore);
  // порівняння цін
  const cmp=e.target.closest('button[data-cmp]');
  if(cmp && cmp.dataset.cmp) openCompare(cmp.dataset.cmp);
  // історія ціни
  const hst=e.target.closest('button[data-hist]');
  if(hst && hst.dataset.hist) openHistory(hst.dataset.hist);
  if(e.target === g('cmpModal')) closeCmp();
  if(e.target === g('histModal')) closeHist();
});

function supAgeBadge(p, now, DAY){
  const updAge=now-(p.updated_at||0);
  const seenAge=p.seen_at>0 ? now-p.seen_at : Infinity;
  if(p.gone) return `<span style="background:rgba(239,68,68,.12);color:var(--rd);border:1px solid rgba(239,68,68,.3);padding:1px 6px;border-radius:3px;font-size:11px;font-weight:700">🗑 ${t('sup.gone')}</span>`;
  if(seenAge<DAY*3 && !_dismissedNew.has(p.id))
    return `<span class="new-badge" data-pid="${esc(p.id)}" style="background:rgba(16,185,129,.15);color:var(--gr);border:1px solid rgba(16,185,129,.3);padding:1px 6px;border-radius:3px;font-size:11px;font-weight:700;cursor:pointer" title="Клікни щоб прибрати">🆕 ✕</span>`;
  if(p.updated_at>0 && updAge<DAY*3 && !_dismissedChanged.has(p.id))
    return `<span class="changed-badge" data-pid="${esc(p.id)}" style="background:rgba(245,158,11,.12);color:var(--yw);border:1px solid rgba(245,158,11,.3);padding:1px 6px;border-radius:3px;font-size:11px;font-weight:700;cursor:pointer" title="Клікни щоб прибрати">🔄 ✕</span>`;
  if(p.updated_at>0 && updAge<DAY*30) return `<span style="color:var(--mu);font-size:9px">${Math.floor(updAge/DAY)} ${LANG==='ru'?'дн. назад':LANG==='en'?'days ago':'дн. тому'}</span>`;
  return '';
}

function renderSupPage(){
  const page = supPage.items || [];
  if(!page.length){
    g('supList').innerHTML = '<div class="none">'+(supPage.total?t('sup.none'):t('sup.empty'))+'</div>';
    g('supPag').style.display='none';
    return;
  }
  const now=Date.now()/1000, DAY=86400;
  const isMobile = window.innerWidth <= 600;
  const cheapBadge = c => c
    ? `<span style="background:rgba(248,113,113,.12);color:var(--rd);border:1px solid rgba(248,113,113,.3);padding:1px 6px;border-radius:5px;font-size:11px;font-weight:700;white-space:nowrap" title="${esc(c.sourceName)}">💸 −$${Math.abs(c.diff).toFixed(2)}</span>`
    : '';
  if(isMobile){
    g('supList').innerHTML = page.map((p,i)=>{
      const _disc = Number(p.discount);
      const disc=p.isOnSale?`<span style="background:rgba(239,68,68,.1);color:var(--rd);border:1px solid rgba(239,68,68,.2);padding:1px 6px;border-radius:3px;font-size:11px;font-weight:700">${Number.isFinite(_disc)&&_disc>0?('-'+_disc+'%'):t('sup.sale')}</span>`:'';
      return `<div style="background:var(--card2);border:1px solid var(--brd);border:1px solid ${p.gone?'var(--rd)':'var(--brd)'};border-radius:12px;padding:14px;margin-bottom:10px">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:8px">
          <a href="${esc(safeLinkUrl(p.url))}" target="_blank" rel="noopener noreferrer" style="color:var(--tx);text-decoration:none;font-weight:700;font-size:15px;flex:1">${esc((p.title||'').substring(0,70))}</a>
          <span style="font-size:15px;font-weight:800;color:${p.gone?'var(--mu)':'var(--gr)'};white-space:nowrap">$${(p.price||0).toFixed(2)}</span>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:11px">
            <span style="display:inline-flex;padding:2px 7px;border-radius:5px;font-weight:700;border:1px solid;background:${safeColor(p.sourceColor)}18;color:${safeColor(p.sourceColor)};border-color:${safeColor(p.sourceColor)}38">${esc(p.sourceEmoji||'')} ${esc(p.sourceName)}</span>
            ${disc}
            ${cheapBadge(p.cheaper)}
            <span>${p.gone?'<span style="color:var(--mu)">—</span>':(p.available?'<span style="color:var(--gr)">✓ '+t('sup.availYes')+'</span>':'<span style="color:var(--rd)">✗ '+t('sup.availNo')+'</span>')}</span>
            ${supAgeBadge(p, now, DAY)}
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;width:100%">
            <a href="${esc(safeLinkUrl(p.url))}" target="_blank" rel="noopener noreferrer" class="ilnk" style="padding:6px 10px;gap:5px;display:inline-flex;align-items:center" title="Відкрити в магазині"><svg class="ic"><use href="#ic-ext"/></svg>${t('cb.shop')}</a>
            <button class="btn" style="padding:6px 10px" ${actAttr("addTargetFromSup",[_supItems[i]])} title="Цільова ціна">🎯</button>
            <button class="btn" style="padding:6px 10px;gap:5px" data-hist="${esc(p.id)}" title="Історія ціни за 30 днів"><svg class="ic"><use href="#ic-chart"/></svg>${t('cb.history')}</button>
            <button class="btn" style="padding:6px 10px;gap:5px" data-cmp="${esc(p.id)}" title="Порівняти ціну в інших магазинах"><svg class="ic"><use href="#ic-scale"/></svg>${t('cb.compare')}</button>
            <button class="btn" style="padding:6px 10px;gap:5px;white-space:nowrap" ${actAttr("openLotModal",[_supItems[i]])} title="Калькулятор ціни лота"><svg class="ic"><use href="#ic-calc"/></svg>${t('cb.lot')}</button>
          </div>
        </div>
      </div>`;
    }).join('');
  } else {
    g('supList').innerHTML=`<table class="sup-table"><thead><tr><th>${t('ct.name')}</th><th>${t('ct.src')}</th><th>${t('ct.price')}</th><th>${t('ct.disc')}</th><th>${t('ct.avail')}</th><th>${t('ct.date')}</th><th></th></tr></thead><tbody>`+
    page.map((p,i)=>{
      const bc=`background:${safeColor(p.sourceColor)}18;color:${safeColor(p.sourceColor)};border-color:${safeColor(p.sourceColor)}38`;
      const _disc = Number(p.discount);
      const disc=p.isOnSale?`<span style="background:rgba(239,68,68,.1);color:var(--rd);border:1px solid rgba(239,68,68,.2);padding:1px 5px;border-radius:3px;font-size:11px;font-weight:700">${Number.isFinite(_disc)&&_disc>0?('-'+_disc+'%'):t('sup.sale')}</span>`:'—';
      const cheap=p.cheaper?`<span style="display:block;margin-top:3px;color:var(--rd);font-size:11px">💸 −$${Math.abs(p.cheaper.diff).toFixed(2)} · ${esc(p.cheaper.sourceName)}</span>`:'';
      return`<tr${p.gone?' style="opacity:.62"':''}><td style="max-width:300px"><a href="${esc(safeLinkUrl(p.url))}" target="_blank" rel="noopener noreferrer" style="text-decoration:none;font-weight:600">${esc(p.title)}</a></td>
        <td><span style="display:inline-flex;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:700;border:1px solid;${bc}">${esc(p.sourceEmoji||'')} ${esc(p.sourceName)}</span></td>
        <td><span style="font-size:14px;font-weight:800;color:${p.gone?'var(--mu)':'var(--gr)'}">$${(p.price||0).toFixed(2)}</span>${p.comparePrice>0?`<span style="font-size:11px;color:var(--mu);text-decoration:line-through;display:block">$${p.comparePrice.toFixed(2)}</span>`:''}${cheap}</td>
        <td>${disc}</td>
        <td>${p.gone?'<span style="color:var(--mu)">—</span>':(p.available?'<span style="color:var(--gr)">✓</span>':'<span style="color:var(--rd)">✗</span>')}</td>
        <td>${supAgeBadge(p, now, DAY)}</td>
        <td style="white-space:nowrap;text-align:right"><div style="display:inline-flex;gap:5px;align-items:center;justify-content:flex-end"><a href="${esc(safeLinkUrl(p.url))}" target="_blank" rel="noopener noreferrer" class="ilnk" style="padding:6px 10px;gap:5px;display:inline-flex;align-items:center" title="Відкрити в магазині"><svg class="ic"><use href="#ic-ext"/></svg>${t('cb.shop')}</a><button class="btn" style="padding:6px 10px" ${actAttr("addTargetFromSup",[_supItems[i]])} title="Цільова ціна">🎯</button><button class="btn" style="padding:6px 10px;gap:5px" data-hist="${esc(p.id)}" title="Історія ціни за 30 днів"><svg class="ic"><use href="#ic-chart"/></svg>${t('cb.history')}</button><button class="btn" style="padding:6px 10px;gap:5px" data-cmp="${esc(p.id)}" title="Порівняти ціну в інших магазинах"><svg class="ic"><use href="#ic-scale"/></svg>${t('cb.compare')}</button><button class="btn" style="padding:6px 10px;gap:5px;white-space:nowrap" ${actAttr("openLotModal",[_supItems[i]])} title="Калькулятор ціни лота"><svg class="ic"><use href="#ic-calc"/></svg>${t('cb.lot')}</button></div></td></tr>`;
    }).join('')+'</tbody></table>';
  }
  window._supItems=page;
  const tot=Math.ceil(supPage.total/supPage.per), pag=g('supPag');
  if(tot<=1){pag.style.display='none';return;}
  const cur=supPage.page;
  let h='';
  if(cur>1)h+=`<button class="pb" ${actAttr("supGo",[cur-1])}>←</button>`;
  const s=Math.max(1,cur-2),en=Math.min(tot,cur+2);
  for(let i=s;i<=en;i++)h+=`<button class="pb${i===cur?' on':''}" ${actAttr("supGo",[i])}>${i}</button>`;
  if(cur<tot)h+=`<button class="pb" ${actAttr("supGo",[tot])}>→</button>`;
  h+=`<span style="font-size:10px;color:var(--mu)">${supPage.total} · стор. ${cur}/${tot}</span>`;
  pag.innerHTML=h;pag.style.display='flex';
}
function supGo(n){ loadSupply(n, true); window.scrollTo({top:0,behavior:'smooth'}); }

// ── стан оновлення бази + ручне оновлення ──
function _supColor(v){
  const raw = String(v || '').trim();
  return /^var\(--[\w-]+\)$/.test(raw) ? raw : safeColor(raw);
}
function renderSupCards(list){
  const box = g('supCards'); if(!box) return;
  if(!list || !list.length){
    const cached = Number((window.supPage && supPage.total) || 0) || (window._supItems ? _supItems.length : 0);
    if(cached > 0){
      box.innerHTML = '<div class="none">'+esc(cached+' '+plural(cached,'products'))+' · '+(LANG==='ru'?'из кеша':LANG==='en'?'from cache':'з кешу')+'</div>';
    } else {
      box.innerHTML = '<div class="none">'+t('sup.noSuppliers')+'</div>';
    }
    return;
  }
  box.innerHTML = list.map(s=>
    '<div style="background:var(--card2);border:1px solid color-mix(in srgb,'+_supColor(s.color)+' 35%,var(--brd));border-radius:10px;padding:10px 14px;min-width:130px">'
    + '<div style="font-size:11px;color:var(--mu)">'+esc(String(s.emoji||''))+' '+esc(s.name)+'</div>'
    + '<div style="font-size:18px;font-weight:700;color:'+_supColor(s.color)+'">'+Number(s.count||0)+'</div></div>'
  ).join('');
  // оновимо селект
  const sel = g('supSrc');
  if(sel && sel.options.length <= 1){
    list.forEach(s=>{
      const o = document.createElement('option');
      o.value = s.key; o.textContent = (s.emoji?s.emoji+' ':'') + s.name;
      sel.appendChild(o);
    });
  }
}

// ═══════════════ ОНБОРДИНГ (3 кроки) ═══════════════
let _onbStep = 0;
const ONB = {
  uk: { t1:'Вітання в Ledger', t2:'Назва й тема', t3:'Підключення кабінетів',
        lng:'Оберіть мову інтерфейсу', nm:'Назва застосунку', th:'Тема оформлення',
        tok:'Вставте свої токени (можна пропустити й працювати вручну)',
        next:'Далі →', fin:'Готово', skip:'Пропустити' },
  en: { t1:'Welcome to Ledger', t2:'Name & theme', t3:'Connect your accounts',
        lng:'Choose interface language', nm:'App name', th:'Theme',
        tok:'Paste your tokens (or skip — manual mode works fine)',
        next:'Next →', fin:'Done', skip:'Skip' },
  ru: { t1:'Добро пожаловать в Ledger', t2:'Название и тема', t3:'Подключение кабинетов',
        lng:'Выберите язык интерфейса', nm:'Название приложения', th:'Тема оформления',
        tok:'Вставьте свои токены (можно пропустить — ручной режим работает)',
        next:'Далее →', fin:'Готово', skip:'Пропустить' }
};

let _onboarded = true;   // читаємо з сервера в loadSettings
function onbOpen(){
  if(_onboarded) return;
  g('onb').style.display = 'flex';
  onbRender();
}
function onbRender(){
  g('onbStepInfo').textContent = '';
  g('onbSkip').style.display = 'none';
  g('onbNext').style.display = 'none';
  g('onbTitle').textContent = (LANG==='uk' ? 'Оберіть мову та валюту'
                            : LANG==='ru' ? 'Выберите язык и валюту'
                            : 'Choose language and currency');
  g('onbBody').innerHTML =
      '<div class="onb-lang" style="gap:10px">'
    + '<button class="' + (LANG==='uk'?'on':'') + '" '+actAttr("onbSetLang",["uk"])+'>Українська</button>'
    + '<button class="' + (LANG==='en'?'on':'') + '" '+actAttr("onbSetLang",["en"])+'>English</button>'
    + '<button class="' + (LANG==='ru'?'on':'') + '" '+actAttr("onbSetLang",["ru"])+'>Русский</button>'
    + '</div>'
    + '<div style="margin-top:14px"><div style="font-size:10px;color:var(--mu);letter-spacing:1px;margin-bottom:5px">'+(LANG==='en'?'CURRENCY':LANG==='ru'?'ВАЛЮТА':'ВАЛЮТА')+'</div>'
    + '<select id="onbCur" aria-label="Currency" '+actAttr("onbSetCurrency",[{tok:"@value"}],"change")+' style="width:100%;font-size:15px">'+currencyOptions(_cur)+'</select></div>'
    + '<button class="btn gr" style="width:100%;margin-top:14px;padding:12px" '+actAttr("onbDone")+'>'+(LANG==='en'?'Start':LANG==='ru'?'Начать':'Почати')+'</button>'
    + '<div style="color:var(--mu);font-size:11.5px;margin-top:12px;text-align:center">'
    + t('onb.hint')+'</div>';
}
let _onbCurManual = false;
function onbSetLang(l){
  // Не setLang(): він перезавантажує сторінку й ламає вибір валюти в онбордингу.
  LANG = (l==='en') ? 'en' : (l==='ru' ? 'ru' : 'uk');
  try{ localStorage.setItem('gt_lang', LANG); }catch(e){}
  // У онбордингу мова теж не змінює валюту — її вибирають окремо.
  applyLang(); onbRender();
}
function onbSetCurrency(v){ _onbCurManual = true; _currencyManual = true; _cur = v || 'USD'; applyCurrency(); }
function onbDone(){
  _onboarded = true;
  try{ localStorage.setItem('gt_onboarded','1'); }catch(e){}
  try{ fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({onboarded: true, lang: LANG, currency: _cur, currency_manual: _onbCurManual})})
        .then(()=>{ location.reload(); }); }catch(e){ location.reload(); }
  const el = g('onb'); if(el) el.style.display = 'none';
}
function onbSkip(){ onbDone(); }
function onbNext(){ onbDone(); }

async function loadSupStatus(){
  try{
    const d = await fetch('/api/suppliers/status').then(r=>r.json());
    const el = g('supStatus'); if(!el) return;
    const secAgo = Math.max(0, Date.now()/1000 - (d.last_ok||0));
    const next = Math.round((d.next_in||0)/60);
    window._supSuppliers = d.suppliers || [];
    renderSupCards(window._supSuppliers);
    const sc = d.scraper||{};
    const keys = sc.keys || [];
    const usable = keys.filter(k => !(k.banned > Date.now()/1000) && (k.left == null || k.left > 5)).length;
    const left = keys.reduce((a, k) => a + (Number(k.left) || 0), 0);
    const nextTxt = d.busy ? (LANG==='ru'?'сейчас обновляю…':LANG==='en'?'refreshing now…':'зараз оновлюю…')
      : (next >= 60 ? (LANG==='ru'?'следующее через ':LANG==='en'?'next in ':'наступне через ') + Math.round(next/60) + (LANG==='ru'?' ч':LANG==='en'?' h':' год')
                    : (LANG==='ru'?'следующее через ':LANG==='en'?'next in ':'наступне через ') + next + (LANG==='ru'?' мин':LANG==='en'?' min':' хв'));
    const updTxt = d.last_ok ? (secAgo < 60
      ? (LANG==='ru'?'только что':LANG==='en'?'just now':'щойно')
      : secAgo < 3600
        ? Math.round(secAgo/60) + (LANG==='ru'?' мин назад':LANG==='en'?' min ago':' хв тому')
        : secAgo < 86400
          ? Math.round(secAgo/3600) + (LANG==='ru'?' ч назад':LANG==='en'?' h ago':' год тому')
          : Math.round(secAgo/86400) + (LANG==='ru'?' дн назад':LANG==='en'?' d ago':' дн тому')) : '—';
    el.innerHTML = (LANG==='ru'?'обновлено ':LANG==='en'?'updated ':'оновлено ') + updTxt
      + ' · ' + nextTxt
      + ' · '+(LANG==='ru'?'сегодня ':LANG==='en'?'today ':'сьогодні ') + (sc.used||0) + '/' + (sc.limit||30)
      + (keys.length ? ' · '+(LANG==='ru'?'ключи ':LANG==='en'?'keys ':'ключі ') + usable + '/' + keys.length + ' ('+(LANG==='ru'?'остаток ':LANG==='en'?'left ':'залишок ') + left + ')' : '')
      + (d.news && d.news.checked ? ' · 🆕 ' + (Math.round((Date.now()/1000 - d.news.checked)/60)) + (LANG==='ru'?' мин, новых ':LANG==='en'?' min, new ':' хв, нових ') + (d.news.last_new||0) : '')
      + (d.busy ? ' · ⏳ '+(LANG==='ru'?'обновление идёт':LANG==='en'?'refresh in progress':'оновлення йде') : '');
  }catch(e){}
}

async function checkNews(){
  toast(t('sup.newsChecking'));
  try{
    const d = await fetch('/api/suppliers/news',{method:'POST'}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(apiErrText(d)||t('sup.error')), false); return; }
    toast(d.baseline ? t('sup.newsBaseline') : (t('sup.newsNew').replace('%s', d.new) + (d.notified ? t('sup.newsTg') : '')));
    loadSupStatus();
  }catch(e){ toast('⚠ '+e, false); }
}

async function refreshSuppliers(){
  if(!confirm(t('sup.refreshConfirm'))) return;
  toast(t('sup.refreshing'));
  try{ await fetch('/api/suppliers/refresh',{method:'POST'}); }catch(e){}
  for(let i=0;i<100;i++){
    await new Promise(r=>setTimeout(r,3000));
    try{
      const d = await fetch('/api/suppliers/status').then(r=>r.json());
      if(!d.busy){ toast(t('sup.refreshed')); break; }
    }catch(e){}
  }
  loadSupStatus(); loadSupply(1,true); loadBuyList();
}

