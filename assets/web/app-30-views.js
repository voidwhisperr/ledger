// ═══════════════════════════════════════════════
//  ОГЛЯД
// ═══════════════════════════════════════════════
function _mon(d){ return String(d||'').slice(0,7); }
async function renderOverview(){
  try{
    const [pl, q, tb, inv, ed] = await Promise.all([
      fetch('/api/pl').then(r=>r.json()).catch(()=>({})),
      fetch('/api/mail/queue').then(r=>r.json()).catch(()=>({})),
      fetch('/api/taobao').then(r=>r.json()).catch(()=>({})),
      fetch('/api/inventory').then(r=>r.json()).catch(()=>({})),
      fetch('/api/eldorado').then(r=>r.json()).catch(()=>({}))
    ]);
    const pur = Array.isArray(pl.purchases) ? pl.purchases : [];
    const now = new Date();
    const cur = localDate(now).slice(0,7);
    const prevD = new Date(now.getFullYear(), now.getMonth()-1, 15);
    const prev = localDate(prevD).slice(0,7);
    const edRows = (ed.sales||[]).map(x=>({date:x.date, title:x.title, src:'eldorado',
      srcName:'Eldorado', sell:Number(x.price||0), buy:Number(x.buy||0),
      afterFee:Number(x.profit||0), _ed:true}));
    const all = (pl.purchases||[]).concat(edRows);
    try{ const qs=g('quickStart'); if(qs) qs.style.display = (all.length ? 'none' : 'block'); }catch(e){}
    const sum = (m)=> all.filter(r=>_mon(r.date)===m)
                        .reduce((a,r)=>a+Number(r.afterFee||0),0);
    const profit = sum(cur), profitPrev = sum(prev);
    const delta = profitPrev ? ((profit-profitPrev)/Math.abs(profitPrev)*100) : 0;
    if(g('ovProfit')) g('ovProfit').textContent = (profit>=0?'+':'-')+locMoney(Math.abs(profit));
    if(g('ovProfitD')) g('ovProfitD').textContent = profitPrev
      ? (t('u.vs')+' '+(delta>=0?'+':'')+fmtPct(delta)) : '';
    const nq = Number(q.new||0);
    if(g('ovActions')) g('ovActions').textContent = nq;
    if(g('ovActionsD')) g('ovActionsD').textContent = nq ? t('u.orders') : t('u.none');
    if(g('ovStock')) g('ovStock').textContent = Number(inv.in_stock||0);
    if(g('ovStockD')) g('ovStockD').textContent = t('u.frozen')+' '+locMoney(inv.frozen);
    const agentOk = !!tb.agent_online;
    const bad = !agentOk;
    if(g('ovHealth')){
      // нейтрально: агент — опційна функція, його відсутність не «проблема»
      g('ovHealth').textContent = bad ? t('st.setup') : t('st.ok');
      g('ovHealth').style.color = bad ? 'var(--mu)' : 'var(--gr)';
    }
    if(g('ovHealthD')) g('ovHealthD').textContent =
      t('u.agent')+': '+(agentOk?t('u.online'):t('u.offline'));
    const feed = all.slice().sort((a,b)=>String(b.date||'').localeCompare(String(a.date||''))).slice(0,6);
    if(g('ovFeed')){
      g('ovFeed').innerHTML = feed.length ? feed.map(r=>{
        const p = Number(r.afterFee||0);
        return '<div class="bub" style="padding:11px 13px">'
          + '<div style="display:flex;justify-content:space-between;gap:10px">'
          + '<div style="font-weight:600;font-size:.86rem">'+esc(String(r.title||'—')).slice(0,80)+'</div>'
          + '<div style="color:'+(p>=0?'var(--gr)':'var(--rd)')+';font-weight:600;white-space:nowrap">'
          + (p>=0?'+':'-')+locMoney(Math.abs(p))+'</div></div>'
          + '<div style="font-size:.72rem;color:var(--mu);margin-top:4px">'+esc(fmtDate(r.date))
          + ' · '+esc(String(r.srcName||r.src||''))+'</div></div>';
      }).join('') : '<div class="none">'+(LANG==='en'?'No deals yet':LANG==='ru'?'Пока нет сделок':'Ще немає угод')+'</div>';
    }
  }catch(e){ console.warn('overview', e); }
}

// ═══════════════════════════════════════════════
//  КАНАЛИ: Eldorado + Платформи в одній вкладці
// ═══════════════════════════════════════════════
async function renderChAll(){
  const box = g('chAll'); if(!box) return;
  try{
    const [pl, ed] = await Promise.all([
      fetch('/api/pl').then(r=>r.json()).catch(()=>({})),
      fetch('/api/eldorado').then(r=>r.json()).catch(()=>({}))
    ]);
    const rows = [];
    const clean = (t)=>String(t||'').replace(/^[\u{1F000}-\u{1FAFF}\u2600-\u27BF]+\s*/u,'');
    (pl.purchases||[]).forEach(r=>rows.push({d:r.date, ch:clean(r.srcName||r.src||'—'),
      game:String(r.title||'—'), sell:Number(r.sell||0), pf:Number(r.afterFee||0)}));
    (ed.sales||[]).forEach(r=>rows.push({d:r.date, ch:'Eldorado',
      game:String(r.title||'—'), sell:Number(r.price||0), pf:Number(r.profit||0)}));
    rows.sort((a,b)=>String(b.d||'').localeCompare(String(a.d||'')));
    const top = rows.slice(0, 15);
    const month = localDate(new Date()).slice(0,7);
    const msum = rows.filter(r=>String(r.d||'').startsWith(month)).reduce((s,r)=>s+r.pf,0);
    if(g('chAllSum')) g('chAllSum').textContent = (LANG==='ru'?'прибыль за месяц: ':LANG==='en'?'profit this month: ':'прибуток за місяць: ') + (msum>=0?'+':'-') + locMoney(Math.abs(msum));
    if(!top.length){ box.innerHTML = '<div class="none">'+(LANG==='ru'?'Пока нет продаж':LANG==='en'?'No sales yet':'Ще немає продажів')+'</div>'; return; }
    const LOGO = {'FunPay':'/logo/funpay.png','Eldorado':'/logo/eldorado.png','ZeusX':'/logo/zeusx.png'};
    const logoOf = (ch)=> LOGO[ch] ? '<img src="'+LOGO[ch]+'" alt="" style="width:14px;height:14px;border-radius:3px;object-fit:contain">' : '';
    const th = (al, t) => '<th style="text-align:'+al+';font-size:11px;color:var(--mu);padding:6px 8px;border-bottom:1px solid var(--brd)">'+t+'</th>';
    box.innerHTML = '<table style="width:100%;border-collapse:collapse;font-size:.85rem">'
      + '<tr>' + th('left',t('th.date')) + th('left',t('th.channel')) + th('left',t('th.game')) + th('right',t('th.sell')) + th('right',t('th.profit')) + '</tr>'
      + top.map(r=>'<tr><td style="padding:8px;color:var(--mu);white-space:nowrap">'+esc(String(r.d||''))+'</td>'
        + '<td style="padding:8px"><span style="display:inline-flex;align-items:center;gap:6px">'
        + logoOf(r.ch)
        + esc(r.ch)+'</span></td>'
        + '<td style="padding:8px;max-width:520px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(r.game.slice(0,90))+'</td>'
        + '<td style="padding:8px;text-align:right;white-space:nowrap">'+locMoney(r.sell)+'</td>'
        + '<td style="padding:8px;text-align:right;white-space:nowrap;color:'+(r.pf>=0?'var(--gr)':'var(--rd)')+';font-weight:600">'
        + (r.pf>=0?'+':'-')+locMoney(Math.abs(r.pf))+'</td></tr>').join('')
      + '</table>';
  }catch(e){ box.innerHTML = '<div class="none">Помилка: '+esc(String(e))+'</div>'; }
}

function openCookiePanel(){
  try{ mnavGo('channels'); }catch(e){}
  setTimeout(function(){
    try{ chView('bal'); }catch(e){}
    try{ const el=g('ckFunpay'); if(el) el.scrollIntoView({behavior:'smooth',block:'center'}); }catch(e){}
  }, 250);
}

function chView(v){
  const host = g('tab-channels'); if(!host) return;
  const pl = g('tab-platforms'), ed = g('tab-eldorado');
  if(pl) pl.style.display = (v === 'ed') ? 'none' : 'block';
  if(ed) ed.style.display = (v === 'ed') ? 'block' : 'none';
  document.querySelectorAll('#chSeg .seg-b').forEach((b,i)=>{
    b.classList.toggle('on', (i===0 && v!=='ed') || (i===1 && v==='ed'));
  });
}

function _mergeChannels(){
  const host = g('tab-channels'); if(!host) return;
  ['tab-platforms','tab-eldorado'].forEach(id=>{
    const el = g(id);
    if(el && el.parentElement !== host){
      host.appendChild(el);
    }
  });
  chView('bal');
  renderChAll();
}

function syncMnav(id){
  const DIRECT=['overview','tracker','mail','inventory','stats'];
  document.querySelectorAll('#mnav .mn').forEach(b=>b.classList.toggle('on', b.dataset.tab===id));
  const more=g('mnMore'); if(more) more.classList.toggle('on', DIRECT.indexOf(id)<0);
  document.querySelectorAll('#mnavMore .mn-more-item').forEach(b=>b.classList.toggle('on', b.dataset.tab===id));
}
/* Фільтр категорій налаштувань прибрано (task-20): усі секції завжди видимі,
   а панелі згорнуті в "острівці". Функція лишається безпечним no-op для сумісності. */
function setSettingsCat(){ return false; }
function mnavMoreToggle(ev){
  if(ev && ev.stopPropagation) ev.stopPropagation();
  const p=g('mnavMore'), b=g('mnMore');
  if(!p) return;
  const open = !p.classList.contains('on');
  p.classList.toggle('on', open);
  if(b) b.setAttribute('aria-expanded', open ? 'true' : 'false');
  if(open){ const first=p.querySelector('.mn-more-item'); if(first) setTimeout(()=>{ try{ first.focus(); }catch(e){} }, 0); }
}
function mnavMoreClose(){
  const p=g('mnavMore'), b=g('mnMore');
  if(p) p.classList.remove('on');
  if(b) b.setAttribute('aria-expanded','false');
}
function mnavGo(id){
  try{ mnavMoreClose(); }catch(e){}
  const tab=tabEl(id);
  if(!tab) return;
  sw(id,tab);
  if(id==='mail'){ clearOrderAlert(); try{ loadMailQueue(); }catch(e){} }
  if(id==='channels'){ try{ loadPlatforms(); }catch(e){} }
  if(id==='supply'||id==='buy'){ try{ loadSupply(); loadBuyList(); }catch(e){} }
  if(id==='plus'){ try{ loadPlus(); }catch(e){} }
  if(id==='setup'){ try{ loadSettings(); loadBackupList(); }catch(e){} }
  if(id==='stats'){ try{ loadSupplierROI(); loadCashflow(); loadReport(); loadAnalytics(); }catch(e){} }
  if(id==='taobao'){ try{ loadAgentCfg(); }catch(e){} }
  if(id==='inventory'){ try{ loadInventory(); }catch(e){} }
  if(id==='stats'){ try{ renderStats(); setTimeout(renderRevenueChart,80); }catch(e){} }
}
function sw(id,el){
  document.querySelectorAll('.tabs .tab').forEach(t=>{ t.classList.remove('on'); t.setAttribute('aria-selected','false'); });
  document.querySelectorAll('.tc').forEach(t=>t.classList.remove('on'));
  el.classList.add('on'); el.setAttribute('aria-selected','true'); g('tab-'+id).classList.add('on');
  try{ syncMnav(id); }catch(e){}
  try{ window.scrollTo({top:0,behavior:'smooth'}); }catch(e){}
  if(id==='overview'){ renderOverview(); }
  if(id==='mail'){ clearOrderAlert(); try{ loadMailQueue(); }catch(e){} }
  if(id==='tracker'){ setTimeout(()=>{ renderPurchases(); renderRevenueChart(); },50); }
  if(id==='channels'){ renderChAll(); setTimeout(()=>{ try{ translateAll(); }catch(e){} }, 700); }
  if(id==='stats'){ try{ loadSupplierROI(); loadCashflow(); loadReport(); loadAnalytics(); }catch(e){} }
  if(id==='taobao'){ try{ loadAgentCfg(); }catch(e){} }
  if(id==='inventory'){ try{ loadInventory(); }catch(e){} }
}
function toast(msg,ok=true){
  const t=document.createElement('div');
  t.style.cssText=`position:fixed;bottom:28px;right:28px;background:${ok?'#10b981':'#ef4444'};color:#fff;padding:11px 18px;border-radius:8px;font-family:var(--font);font-size:11px;z-index:9999;box-shadow:0 4px 20px rgba(0,0,0,.3)`;
  t.textContent=trDialog(msg);document.body.appendChild(t);setTimeout(()=>t.remove(),3000);
}

// ═══════════════════════════════════════════════
// 💰 P&L ТРЕКЕР
// ═══════════════════════════════════════════════

// Встановлюємо сьогоднішню дату в формі
;(()=>{ const d=g('plDate'); if(d) d.value=todayLocal(); })();

let _zeusxTier = (()=>{ try{ return localStorage.getItem('gt_zeusx_tier') || 'iron'; }catch(e){ return 'iron'; } })();
function defaultFeePct(src, title){
  let base = src==='eldorado' ? Number(FEE_PROFILES.eldorado ?? ED_FEE)
           : (FEE_PROFILES[src] ?? FEES[src] ?? 0);
  const games = FEE_PROFILES.games || {};
  const t = String(title || '').trim().toLowerCase();
  if(t){
    for(const name of Object.keys(games)){
      if(name && t.includes(String(name).toLowerCase())){
        const row = games[name] || {};
        if(row[src] != null) return Number(row[src]) || 0;
        break;
      }
    }
  }
  return base;
}
function applyProfileFee(){
  const plat=g('plPlatform')?.value, fp=g('plFeePct');
  if(!plat || !fp) return;
  const title=g('plTitle')?.value || '';
  const base=defaultFeePct(plat, '');
  const cur=parseFloat(fp.value);
  if(!Number.isFinite(cur) || Math.abs(cur/100 - base) < 1e-6){
    fp.value=(defaultFeePct(plat,title)*100).toFixed(1).replace(/\.0$/,'');
    updateFeePreview();
  }
}
async function saveFeeProfiles(){
  const pct=id=>{ const v=parseFloat(g(id)?.value); return Number.isFinite(v)?Math.max(0,Math.min(100,v))/100:0; };
  const games={};
  String(g('feeGames')?.value||'').split(/\r?\n/).forEach(line=>{
    const parts=line.split('|').map(s=>s.trim());
    if(parts.length<3) return;
    const name=parts[0].slice(0,80);
    const plat=parts[1].toLowerCase();
    if(!name || !['funpay','eldorado','other'].includes(plat)) return;
    let v=parseFloat(String(parts[2]).replace('%','').replace(',','.'));
    if(!Number.isFinite(v)) return;
    if(v>1) v/=100;
    v=Math.max(0,Math.min(1,v));
    (games[name]=games[name]||{})[plat]=v;
  });
  FEE_PROFILES={funpay:pct('feeFunpay'), eldorado:pct('feeEldorado'), other:pct('feeOther'), games};
  try{
    const r=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({fee_profiles:FEE_PROFILES})});
    if(!r.ok) throw new Error('HTTP '+r.status);
    toast('✅ Комісії збережено');
    applyProfileFee();
  }catch(e){ toast('⚠ '+e, false); }
}
function zeusxTiers(){
  return (FEE_CFG.zeusx_tiers && FEE_CFG.zeusx_tiers.length) ? FEE_CFG.zeusx_tiers : [
    {id:'iron',name:'Iron',fee:0.10},{id:'bronze',name:'Bronze',fee:0.09},
    {id:'silver',name:'Silver',fee:0.08},{id:'gold',name:'Gold',fee:0.07},
    {id:'platinum',name:'Platinum',fee:0.06},{id:'vibranium',name:'Vibranium',fee:0.05}
  ];
}
function fillZeusRanks(){
  const sel=g('plZeusRank'); if(!sel) return;
  sel.innerHTML=zeusxTiers().map(t=>'<option value="'+t.id+'" title="'+esc(t.criteria||'')+'">'+t.name+' · '+(t.fee*100).toFixed(0)+'%</option>').join('');
}
function applyZeusTier(id, save){
  const tiers=zeusxTiers();
  const t=tiers.find(x=>x.id===id) || tiers[0];
  _zeusxTier=t.id;
  fillZeusRanks();
  const sel=g('plZeusRank'), fp=g('plFeePct');
  if(sel) sel.value=t.id;
  if(fp) fp.value=(t.fee*100).toFixed(1).replace(/\.0$/,'');
  try{ localStorage.setItem('gt_zeusx_tier', t.id); }catch(e){}
  if(save){
    try{
      fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({zeusx_tier:t.id})}).catch(()=>{});
    }catch(e){}
  }
  updateFeePreview();
}
function plZeusRankPick(){
  const sel=g('plZeusRank');
  if(!sel) return;
  applyZeusTier(sel.value, true);
}
function feePctOf(p){
  if(!p) return 0;
  if(p._ed){
    const sell=Number(p.sell||0);
    if(sell>0) return Math.max(0, Math.min(1, Number(p.fee||0)/sell));
    return ED_FEE;
  }
  let raw = Number(p.feePct);
  if(p.feePct!=null && Number.isFinite(raw)){
    if(raw>1 && raw<=100) raw/=100;
    if(raw>=0 && raw<=1) return raw;
  }
  const sell=Number(p.sell||0), buy=Number(p.buy||0), aft=Number(p.afterFee);
  if(p.afterFee!=null && sell>0 && Number.isFinite(aft)){
    const v=(sell-buy-aft)/sell;
    if(v>=0 && v<=1) return v;
  }
  return defaultFeePct(p.src);
}
function updateFeePreview(){
  const sell = parseFloat(g('plSell').value)||0;
  const buy  = parseFloat(g('plBuy').value)||0;
  const raw  = parseFloat(g('plFeePct')?.value);
  const fee  = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw))/100 : 0;
  const exp  = parseFloat(g('plExpenses')?.value)||0;
  const after = sell*(1-fee) - buy;
  const net = after - exp;
  const _dc = g('plCur')?.value || 'USD';
  const _ds = dealSym(_dc) + ' ';
  const el = g('plFeePreview');
  el.textContent = (after>=0?'+':'')+_ds+after.toFixed(2);
  el.style.color = after>0?'var(--gr)':after<0?'var(--rd)':'var(--mu)';
  const ne = g('plNetPreview');
  if(ne){
    ne.textContent = (net>=0?'+':'')+_ds+net.toFixed(2);
    ne.style.color = net>0?'var(--gr)':net<0?'var(--rd)':'var(--mu)';
  }
}
// ── task-29: перший продаж — «Більше опцій», підказка й валідація без native alert ──
function plToggleMore(){
  const form=g('plFormPanel'), btn=g('plMoreBtn');
  if(!form) return;
  const open=!form.classList.contains('pl-more');
  form.classList.toggle('pl-more', open);
  if(btn){
    btn.setAttribute('aria-expanded', open?'true':'false');
    const sp=btn.querySelector('[data-i18n]');
    if(sp) sp.textContent=t(open?'f.lessOptions':'f.moreOptions');
  }
}
function plClearErr(el){
  if(el && el.classList) el.classList.remove('inp-err');
  const h=g('plHelper');
  if(h){ h.classList.remove('err'); h.textContent=t('f.helper'); }
}
function plMarkErr(el,msg){
  if(el && el.classList) el.classList.add('inp-err');
  const h=g('plHelper');
  if(h){ h.classList.add('err'); h.textContent=msg; }
  try{ if(el && el.focus) el.focus(); }catch(e){}
}
function plValidateDeal(){
  const buyRaw=String(g('plBuy')?.value||'').trim();
  const sellRaw=String(g('plSell')?.value||'').trim();
  if(!buyRaw){ plMarkErr(g('plBuy'), t('f.needBuy')); return false; }
  if(!sellRaw){ plMarkErr(g('plSell'), t('f.needSell')); return false; }
  const buyNum=parseFloat(buyRaw), sellNum=parseFloat(sellRaw);
  if(!isFinite(buyNum) || buyNum<0){ plMarkErr(g('plBuy'), t('f.needNum')); return false; }
  if(!isFinite(sellNum) || sellNum<0){ plMarkErr(g('plSell'), t('f.needNum')); return false; }
  plClearErr(g('plBuy')); plClearErr(g('plSell'));
  return true;
}

const PKEY = 'gt4_pl_v2';
let _plSaving = 0;
let _plRev = '';
let _plDirty = false;      // локальні зміни ще не на сервері
let _plRetry = null;
async function savePL(){
  _plSaving++;
  let res = null;                 // потрібен у catch: інакше ReferenceError
  try{
    const r = await fetch('/api/pl/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({purchases, rev:_plRev, force: purchases.length === 0})});
    const res = await r.json().catch(()=>({}));
    if(!r.ok || res.ok === false) throw new Error(res.error || ('HTTP '+r.status));
    _plRev = res.rev || _plRev;
    _plDirty = false;
  }catch(e){
    // локальна копія + повтор, щоб авто-синхронізація не затерла запис
    if(res && res.stale){ _plDirty = false; toast('⚠ P&L змінено на іншому пристрої — перезавантажено', false); await reloadAllData(); return; }
    _plDirty = true;
    try{ localStorage.setItem(PKEY, JSON.stringify(purchases)); }catch(e2){}
    toast('⚠ Не збережено на сервері: '+e+' — повторю', false);
    if(_plRetry) clearTimeout(_plRetry);
    _plRetry = setTimeout(()=>{ _plRetry=null; if(_plDirty) savePL(); }, 10000);
  } finally {
    _plSaving--;
  }
}

async function runBackup(){
  try{
    const r = await fetch('/api/backup/run',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(x=>x.json());
    if(r.ok){
      const cl = r.cloud||{};
      const extra = cl.copied && cl.copied.length ? (' · ☁ '+cl.copied.length) : (cl.error ? (' · ⚠ '+cl.error) : '');
      toast(t('bk.saved')+' '+(r.files||[]).length+extra);
      loadBackupList(); loadSettings();
    }
  }catch(e){ toast(t('bk.error')+' '+e, false); }
}

async function diagLoad(){
  const box = g('diagBox'); if(!box) return;
  box.textContent = t('diag.loading');
  try{
    const d = await fetch('/api/diag').then(r=>r.json());
    if(!d.ok) throw new Error(d.error || '');
    const c = d.counts || {}, tk = d.tokens || {};
    box.innerHTML = '<div style="line-height:1.7">'
      + '<b>'+t('diag.version')+':</b> '+esc(d.version||'—')+' · uptime '+Math.round(d.uptime||0)+' s<br>'
      + '<b>'+t('diag.counts')+':</b> P&L '+Number(c.purchases||0)
      + ' · ELDORADO '+Number(c.eldorado||0)
      + ' · '+t('bk.typeInventory')+' '+Number(c.inventory||0)
      + ' · '+(LANG==='ru'?'товаров ':LANG==='en'?'products ':'товарів ')+Number(c.suppliers||0)+'<br>'
      + '<b>'+t('diag.tokens')+':</b> '+(LANG==='ru'?'нажмите «Проверить токены»':LANG==='en'?'press “Check tokens”':'натисніть «Перевірити токени»')+'</div>';
  }catch(e){
    box.innerHTML = '<span style="color:var(--rd)">⚠ '+esc(String(e))+'</span>';
  }
}

async function tokensCheck(){
  const el=g('tokenStates'); if(!el) return;
  el.innerHTML='⏳ '+t('tk.checking');
  try{
    const d=await fetch('/api/tokens/check').then(r=>r.json());
    if(!d.ok) throw new Error(d.error||'');
    const L=({uk:{valid:'активний',expired:'прострочений',missing:'не задано',error:'не вдалося перевірити'},
             en:{valid:'active',expired:'expired',missing:'not set',error:'check failed'},
             ru:{valid:'активен',expired:'просрочен',missing:'не задан',error:'не удалось проверить'}})[LANG]
           || {valid:'active',expired:'expired',missing:'not set',error:'check failed'};
    const icon={valid:'✅',expired:'⚠',missing:'—',error:'❔'};
    const row=(name,key)=>{
      const st=(d.states||{})[key]||'error';
      const msg=(d.details||{})[key]||'';
      return '<div style="margin:2px 0">'+(icon[st]||'❔')+' <b>'+name+'</b>: '+(L[st]||st)
        + (msg?' <span style="opacity:.65">· '+esc(String(msg))+'</span>':'')+'</div>';
    };
    el.innerHTML=row('FunPay','funpay')+row('ZeusX','zeusx')+row('Gmail','gmail')+row('Telegram','telegram');
  }catch(e){ el.innerHTML='<span style="color:var(--rd)">⚠ '+esc(String(e))+'</span>'; }
}

async function reloadAllData(){
  try{ const pl = await fetch('/api/pl').then(r=>r.json()); purchases = pl.purchases || []; _plRev = pl.rev || ''; }catch(e){}
  try{ const ed = await fetch('/api/eldorado').then(r=>r.json()); edSales = ed.sales || []; _edRev = ed.rev || ''; edLoaded = true; }catch(e){}
  try{ await loadInventory(); }catch(e){}
  try{ renderPurchases(); renderEldorado(); renderStats(); renderOverview(); }catch(e){}
}

async function demoLoad(){
  if(!confirm(t('demo.loadConfirm'))) return;
  try{
    const d = await fetch('/api/demo/load',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    await reloadAllData();
    toast(t('demo.loaded'));
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}

async function demoClear(){
  if(!confirm(t('demo.clearConfirm'))) return;
  try{
    const d = await fetch('/api/demo/clear',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    await reloadAllData();
    toast(t('demo.cleared'));
  }catch(e){ toast('⚠ '+e, false); }
}

async function csvImport(input){
  const f = input && input.files && input.files[0];
  if(input) input.value = '';
  if(!f) return;
  if(!confirm(t('csv.importConfirm').replace('%s', f.name))) return;
  try{
    const text = await f.text();
    if(!text.trim()){ toast(t('csv.empty'), false); return; }
    const d = await fetch('/api/import/csv',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({csv:text})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    await reloadAllData();
    toast(t('csv.imported').replace('%s', d.added||0).replace('%s', d.skipped||0));
  }catch(e){ toast('⚠ '+e, false); }
}

async function supAdd(){
  const name = (g('supNewName')?.value || '').trim();
  const base = (g('supNewBase')?.value || '').trim();
  if(!name || !base){ toast(t('sup.enterName'), false); return; }
  if(!/^https?:\/\//i.test(base)){ toast(t('sup.badUrl'), false); return; }
  try{
    const d = await fetch('/api/suppliers/add',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name, base})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    g('supNewName').value=''; g('supNewBase').value='';
    toast(t('sup.added'));
    loadSupStatus(); loadSupply(1, true);
  }catch(e){ toast('⚠ '+e, false); }
}

function _askCurrent(){ return prompt(LANG==='ru'?'Текущий пароль':LANG==='en'?'Current password':'Поточний пароль') || ''; }
function _askOtp(){ return prompt(LANG==='ru'?'Код 2FA':LANG==='en'?'2FA code':'Код 2FA') || ''; }

async function pwEnable(){
  const el = g('pwEnableNew'); const pw = (el && el.value) || '';
  if(pw.length < 8){ toast(t('pw.short'), false); return; }
  let cur='', otp='';
  if(window.AUTH_ENABLED){ cur=_askCurrent(); if(!cur) return; otp=_askOtp(); }
  try{
    const d = await fetch('/api/auth/toggle',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({enabled:true,new:pw,current:cur,otp:otp})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    if(el) el.value='';
    toast(t('pw.enabledToast'));
    setTimeout(()=>location.reload(), 1000);
  }catch(e){ toast('⚠ '+e, false); }
}

async function pwDisable(){
  if(!confirm(t('pw.disable')+'?')) return;
  const cur=_askCurrent(); if(!cur) return; const otp=_askOtp();
  try{
    const d = await fetch('/api/auth/toggle',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({enabled:false,current:cur,otp:otp})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    toast(t('pw.disabledToast'));
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}

function backupTypeKey(f){
  if(f.startsWith('gt_eldorado_') || f.startsWith('snap_ed_') || /^gt_eldorado_before_restore/.test(f)) return 'bk.typeED';
  if(f.startsWith('gt_goal_')) return 'bk.typeGoal';
  if(f.startsWith('gt_pl_') || f.startsWith('snap_pl_') || /^gt_pl_before_restore/.test(f)) return 'bk.typePL';
  if(f.startsWith('gt_settings_') || f.startsWith('snap_settings_')) return 'bk.typeSettings';
  if(f.startsWith('gt_inventory_') || f.startsWith('snap_inv_')) return 'bk.typeInventory';
  if(f.startsWith('gt_mail_') || f.startsWith('snap_mail_')) return 'bk.typeMail';
  if(f.startsWith('archive')) return 'bk.typeArchive';
  return 'bk.typeOther';
}
function backupRestorable(f){
  return /^(gt_pl_|gt_eldorado_|gt_goal_|snap_pl_|snap_ed_|snap_settings_|snap_inv_|snap_mail_)/.test(f);
}

async function loadBackupList(){
  try{
    const r = await fetch('/api/backup/list').then(x=>x.json());
    const el = g('backupList');
    if(!el) return;
    if(!r.files||!r.files.length){ el.textContent=t('bk.none'); return; }
    el.innerHTML = r.files.map(f=>{
      const type = t(backupTypeKey(f));
      const btn = backupRestorable(f)
        ? '<button class="btn" data-restore="'+esc(f)+'" style="font-size:9px;padding:2px 8px;white-space:nowrap">↩ '+t('bk.restore')+'</button>'
        : '<span style="font-size:9px;color:var(--mu)">'+t('bk.notRestorable')+'</span>';
      return '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;border-bottom:1px solid var(--brd)">'
        + '<span style="font-size:11px">📄 '+esc(f)+' <span style="color:var(--a3);font-size:9px;margin-left:4px">'+type+'</span></span>'
        + btn
        + '</div>';
    }).join('');
  }catch(e){}
}

async function restoreBackup(name){
  if(!confirm(t('bk.restoreConfirm').replace('%s', name))) return;
  try{
    const d = await fetch('/api/backup/restore',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({file:name})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||'error'), false); return; }
    await reloadAllData();
    try{ await loadSettings(); }catch(e){}
    try{ await loadMailQueue(); }catch(e){}
    loadBackupList();
    toast(t('bk.restored')+': '+name+(d.count!=null?(' · '+d.count+' '+plural(d.count,'records')):''));
    if(d.kind === 'settings') setTimeout(()=>location.reload(), 1100);
  }catch(e){ toast('⚠ '+e, false); }
}

async function exportEncrypted(){
  const pw = prompt('Пароль для зашифрованого бекапу (мін. 8 символів)');
  if(!pw) return;
  if(pw.length < 4){ toast('⚠ Пароль закороткий', false); return; }
  try{
    toast('🔒 Шифрую бекап…');
    const r = await fetch('/api/backup/export/encrypted',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({password:pw})});
    if(!r.ok){ const d=await r.json().catch(()=>({})); toast('⚠ '+(d.error||('HTTP '+r.status)), false); return; }
    const blob=await r.blob();
    const a=document.createElement('a'); a.href=URL.createObjectURL(blob);
    a.download='ledger_backup_'+new Date().toISOString().slice(0,16).replace(/[:T]/g,'-')+'.ledger.enc';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),3000);
    toast('✅ Зашифрований бекап завантажено');
  }catch(e){ toast('⚠ '+e, false); }
}
async function importBackup(input){
  const f = input.files && input.files[0];
  input.value = '';
  if(!f) return;
  const enc = /\.enc$/i.test(f.name);
  const pw = enc ? prompt('Пароль від зашифрованого бекапу') : '';
  if(enc && !pw) return;
  try{
    toast(t('loading'));
    const headers={'Content-Type':'application/octet-stream'};
    if(enc) headers['X-Backup-Password']=pw;
    const buf=await f.arrayBuffer();
    const insp=await fetch('/api/backup/inspect',{method:'POST',headers,body:buf}).then(r=>r.json());
    if(!insp.ok){ toast('⚠ '+(insp.error||'invalid backup'), false); return; }
    const c=insp.counts||{};
    const msg='Бекап: '+(insp.created||'—')+'\nФайлів: '+(insp.files||[]).length+'\nP&L: '+(c.pl||0)+' · Eldorado: '+(c.ed||0)+'\n\nВідновити? Поточна версія буде збережена.';
    if(!confirm(msg)) return;
    const r = await fetch('/api/backup/import',{method:'POST',
      headers, body:buf});
    const d = await r.json().catch(()=>({}));
    if(!r.ok || d.ok === false){ toast('⚠ '+(d.error||('HTTP '+r.status)), false); return; }
    await reloadAllData();
    loadSettings(); loadBackupList();
    toast(LANG==='ru' ? ('Импортировано: '+(d.files||[]).join(', ')) : LANG==='en' ? ('Imported: '+(d.files||[]).join(', ')) : ('✅ Імпортовано: '+(d.files||[]).join(', ')));
    setTimeout(()=>location.reload(), 1100);
  }catch(e){ toast('⚠ '+e, false); }
}

