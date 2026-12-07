// ═══════════════════════════════════════════════
// 📧 GMAIL → TELEGRAM
// ═══════════════════════════════════════════════
function renderGmailInfo(gm){
  const el = g('gmailInfo');
  const badge = g('gmailBadge');
  if(badge) badge.textContent = gm && gm.configured
    ? ((LANG==='ru'?'проверка каждые ':LANG==='en'?'check every ':'перевірка кожні ')+Math.round((gm.interval||120)/60)+(LANG==='ru'?' мин':LANG==='en'?' min':' хв')) : '';
  if(!el) return;
  if(!gm || !gm.configured){
    el.innerHTML = LANG==='ru' ? '⚠ Gmail не настроен — уведомлений из почты не будет'
      : LANG==='en' ? '⚠ Gmail not configured — no mail notifications'
      : '⚠ Gmail не налаштовано — сповіщень з пошти не буде';
    return;
  }
  let s = '✅ ' + esc(gm.user || 'Gmail');
  if(gm.has_pass === false) s += ' · <span style="color:var(--yw)">'+(LANG==='ru'?'нет App Password':LANG==='en'?'no App Password':'немає App Password')+'</span>';
  if(gm.last_ok) s += ' · '+(LANG==='ru'?'проверено ':LANG==='en'?'checked ':'перевірено ') + new Date(gm.last_ok*1000).toLocaleString(dateLocale());
  if(gm.last_found) s += ' · '+(LANG==='ru'?'писем: ':LANG==='en'?'emails: ':'листів: ') + gm.last_found + ', '+(LANG==='ru'?'отправлено: ':LANG==='en'?'sent: ':'надіслано: ') + (gm.last_sent||0);
  if(gm.last_error) s += ' · <span style="color:var(--rd)">⚠ ' + esc(gm.last_error) + '</span>';
  el.innerHTML = s;
}

async function loadGmailStatus(){
  try{
    const d = await fetch('/api/gmail/status').then(r=>r.json());
    if(d && d.ok) renderGmailInfo(d);
  }catch(e){}
}

async function saveGmail(){
  const user = (g('gmailUser')?.value||'').trim();
  const password = (g('gmailPass')?.value||'').trim();
  if(!user){ toast('⚠ Введи Gmail-адресу', false); return; }
  try{
    toast('⏳ Перевіряю Gmail...');
    const d = await fetch('/api/gmail/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({user, password})}).then(r=>r.json());
    if(d.ok){
      g('gmailPass').value = '';
      toast('✅ Gmail підключено — сповіщення активні');
      loadGmailStatus();
    } else {
      let msg = d.error || '';
      if(/Gmail-адрес/i.test(msg)) msg = t('set.gmailBad');
      else if(/Нема що зберігати/i.test(msg)) msg = LANG==='ru'?'Введи адрес и пароль':LANG==='en'?'Enter the address and password':'Введи адресу і пароль';
      else if(/App Password/i.test(msg)) msg = LANG==='ru'?'Нужен App Password (16 символов)':LANG==='en'?'App Password required (16 characters)':'Потрібен App Password (16 символів)';
      toast('⚠ '+msg, false);
    }
  }catch(e){ toast('⚠ '+e, false); }
}

async function checkGmailNow(){
  try{
    toast('⏳ Перевіряю пошту...');
    const d = await fetch('/api/gmail/check',{method:'POST',headers:{'Content-Type':'application/json'},
      body:'{}'}).then(r=>r.json());
    if(d.ok) toast('📧 Листів: '+(d.found||0)+' · надіслано: '+(d.sent||0));
    else toast('⚠ '+(d.error||'помилка'), false);
    loadGmailStatus();
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveCloud(){
  try{
    const r = await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({cloud_dir:(g('cloudDir').value||'').trim()})});
    const d = await r.json().catch(()=>({}));
    if(!r.ok || d.ok === false){ toast('⚠ '+(d.error||('HTTP '+r.status)), false); return; }
    toast('✅ Папку хмари збережено');
    await loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveRecoveryEmail(){
  const el=g('recoveryEmail'); if(!el) return;
  const email=(el.value||'').trim();
  try{
    const d=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({recovery_email:email})}).then(r=>r.json());
    const info=g('recoveryEmailInfo');
    if(d.ok){ if(info) info.textContent='✓ Saved'; toast('✓'); }
    else { if(info) info.textContent=d.error||'Error'; }
  }catch(e){ const info=g('recoveryEmailInfo'); if(info) info.textContent='Network error'; }
}

async function changePassword(){
  const old = (g('pwOld').value||'');
  const n1  = (g('pwNew').value||'');
  const n2  = (g('pwNew2').value||'');
  if(n1.length < 8){ toast(t('pw.short'), false); return; }
  if(n1 !== n2){ toast(t('pw.mismatch'), false); return; }
  const otp=_askOtp();
  try{
    const d = await fetch('/api/auth/password',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({old,new:n1,otp:otp})}).then(r=>r.json());
    if(d.ok){
      g('pwOld').value=''; g('pwNew').value=''; g('pwNew2').value='';
      toast(t('pw.changed'));
      setTimeout(()=>location.reload(), 1100);
    } else {
      let msg = apiErrText(d);
      if(d.reason === 'auth_off') msg = LANG==='ru' ? 'Пароль отключён. Включите его в блоке «Пароль» выше.' : LANG==='en' ? 'Password is disabled. Enable it in the Password block above.' : 'Пароль вимкнено. Увімкніть його в блоці «Пароль» вище.';
      else if(/Невірний/i.test(msg)) msg = LANG==='ru' ? 'Неверный текущий пароль' : LANG==='en' ? 'Wrong current password' : 'Невірний поточний пароль';
      else if(/мінімум 8/i.test(msg)) msg = t('pw.short');
      toast('⚠ '+msg, false);
    }
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveHttps(){
  try{
    const d = await fetch('/api/https/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        enabled: g('httpsEnabled').checked,
        cert: (g('httpsCert').value||'').trim(),
        key:  (g('httpsKey').value||'').trim(),
      })}).then(r=>r.json());
    if(d.ok){ toast('✅ HTTPS-налаштування збережено. Перезапусти трекер.'); await loadSettings(); }
    else toast('⚠ '+(d.error||'помилка'), false);
  }catch(e){ toast('⚠ '+e, false); }
}

async function genHttps(){
  try{
    toast(t('loading'));
    const d = await fetch('/api/https/generate',{method:'POST',headers:{'Content-Type':'application/json'},
      body:'{}'}).then(r=>r.json());
    if(d.ok){
      g('httpsCert').value = d.cert;
      g('httpsKey').value = d.key;
      toast(t('set.certCreated'));
    } else {
      const er = String(d.error || '');
      const msg = /openssl/i.test(er)
        ? (LANG==='ru'?'OpenSSL не найден. Установи OpenSSL или укажи cert/key вручную.':LANG==='en'?'OpenSSL not found. Install OpenSSL or specify cert/key manually.':'OpenSSL не знайдено. Встанови OpenSSL або вкажи cert/key вручну.')
        : (LANG==='ru'?'Не удалось создать сертификат.':LANG==='en'?'Could not create the certificate.':'Не вдалося створити сертифікат.');
      toast('⚠ '+msg, false);
    }
  }catch(e){ toast('⚠ '+e, false); }
}

function openBulkRename(){
  // Групуємо записи без назви по сумі продажу + платформа
  const noTitle = purchases.filter(p=>!(p.title||'').trim());
  if(!noTitle.length){toast(t('deal.bulkNoTitles'));return;}

  // Групуємо по ключу src+sell (округлено до цента)
  const groups = {};
  noTitle.forEach(p=>{
    const key = `${p.src||'zeusx'}|${(p.sell||0).toFixed(2)}`;
    if(!groups[key]) groups[key]={src:p.src,sell:p.sell,count:0,dates:[],ids:[]};
    groups[key].count++;
    if(groups[key].dates.length<3) groups[key].dates.push(p.date||'');
    groups[key].ids.push(p.id);
  });

  // Сортуємо по кількості (найчастіші зверху)
  const sorted = Object.entries(groups).sort((a,b)=>b[1].count-a[1].count);

  const srcIcon = s=>s==='funpay'?'🔵':'⚡';
  let html = sorted.map(([key,g])=>`
    <div style="display:flex;align-items:center;gap:8px;padding:7px 0;border-bottom:1px solid var(--brd)">
      <div style="min-width:140px;font-size:11px">
        <span style="font-family:var(--font);font-weight:700;color:var(--gr)">$${parseFloat(g.sell).toFixed(2)}</span>
        <span style="color:var(--mu);margin-left:6px">${srcIcon(g.src)} ×${g.count}</span>
        <div style="font-size:9px;color:var(--mu)">${g.dates.join(', ')}</div>
      </div>
      <input data-key="${esc(key)}" placeholder="${t('deal.bulkPlaceholder')}" style="flex:1;font-size:12px;padding:4px 8px;background:var(--card2);border:1px solid var(--brd);border-radius:5px;color:var(--tx)">
    </div>`).join('');

  g('bulkRenameList').innerHTML = html || '<div style="color:var(--mu);text-align:center;padding:20px">'+t('deal.bulkEmpty')+'</div>';
  g('bulkRenameModal').style.display = 'flex';
}

async function applyBulkRename(){
  const inputs = g('bulkRenameList').querySelectorAll('input[data-key]');
  let changed = 0;
  inputs.forEach(inp=>{
    const title = inp.value.trim();
    if(!title) return;
    const [src, sell] = inp.dataset.key.split('|');
    const sellVal = parseFloat(sell);
    purchases.forEach(p=>{
      if((p.title||'').trim()) return;
      if((p.src||'zeusx')===src && Math.abs((p.sell||0)-sellVal)<0.01){
        p.title = title;
        changed++;
      }
    });
  });
  if(changed){
    await savePL();
    renderPurchases();
    renderStats();
    g('bulkRenameModal').style.display='none';
    toast(t('deal.bulkDone').replace('%s', changed));
  } else {
    toast(t('deal.bulkNeedName'));
  }
}

function openBulkFee(){
  const list = (plFilt||[]).slice();
  if(!list.length){ toast(t('deal.bulkEmpty'), false); return; }
  const el=g('bulkFeeCount');
  if(el) el.textContent = list.length + ' ' + t('deal.bulkFeeCount');
  const inp=g('bulkFeePct'); if(inp) inp.value='';
  g('bulkFeeModal').style.display='flex';
  setTimeout(()=>{ try{ g('bulkFeePct').focus(); }catch(e){} }, 100);
}
async function applyBulkFee(){
  const pct=parseFloat(g('bulkFeePct')?.value);
  if(!Number.isFinite(pct) || pct<0 || pct>100){ toast(t('deal.bulkFeeNeed'), false); return; }
  const list=(plFilt||[]).slice();
  if(!list.length){ toast(t('deal.bulkEmpty'), false); return; }
  if(!confirm(t('deal.bulkFeeConfirm').replace('%s', pct).replace('%n', list.length))) return;
  let changed=0, edChanged=0;
  const f=pct/100;
  list.forEach(p=>{
    if(p._ed){
      const s=(edSales||[]).find(x=>String(x.id)===String(p._edId));
      if(s){
        s.fee=Math.round(Number(s.price||0)*f*100)/100;
        s.profit=Math.round((Number(s.price||0)-Number(s.fee||0)-Number(s.buy||0))*100)/100;
        edChanged++;
      }
    } else {
      p.feePct=Math.round(f*1000000)/1000000;
      p.afterFee=Math.round((Number(p.sell||0)*(1-f)-Number(p.buy||0))*10000)/10000;
      changed++;
    }
  });
  if(edChanged) await saveED();
  if(changed) await savePL();
  g('bulkFeeModal').style.display='none';
  renderPurchases();
  if(typeof renderStats==='function') renderStats();
  if(typeof renderEldorado==='function') renderEldorado();
  toast(t('deal.bulkFeeDone').replace('%s', changed+edChanged));
}

async function syncPLToServer(){
  try{
    // Явна дія користувача: відправляємо поточний стан (без «воскрешання»
    // видалених записів із localStorage — це вже одного разу губило дані)
    const resp = await fetch('/api/pl/save',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({purchases, force: purchases.length === 0})
    });
    const result = await resp.json().catch(()=>({}));
    if(resp.ok && result.ok){
      _plRev = result.rev || _plRev;
    _plDirty = false;
      renderPurchases();
      toast(t('deal.synced').replace('%s', purchases.length));
    } else {
      toast('⚠ ' + (result.error||resp.status), false);
    }
  }catch(e){
    console.error('Sync error:', e);
    toast(t('deal.syncError')+' '+e, false);
  }
}

const PL_INFO = {
  zeusx:{name:'ZeusX', logo:'/logo/zeusx.png'},
  funpay:{name:'FunPay', logo:'/logo/funpay.png'},
  eldorado:{name:'Eldorado', logo:'/logo/eldorado.png'},
  other:{name:'Інше', logo:''}
};
function plPlatToggle(ev){
  if(ev) ev.stopPropagation();
  const el = g('plPlatSel'); if(!el) return;
  el.classList.toggle('open');
}
function plPlatPick(val){
  const hid = g('plPlatform'), info = PL_INFO[val] || PL_INFO.other;
  if(hid) hid.value = val;
  if(g('plPlatName')) g('plPlatName').textContent = val==='other' ? t('f.other2') : info.name;
  const lg = g('plPlatLogo');
  if(lg){
    if(info.logo){ lg.style.display=''; lg.src = info.logo; }
    else { lg.style.display='none'; }
  }
  document.querySelectorAll('#plPlatSel .psel-opt').forEach(o=>o.classList.toggle('on', o.dataset.val===val));
  const el = g('plPlatSel'); if(el) el.classList.remove('open');
  const fp = g('plFeePct');
  const zw = g('plZeusRankWrap');
  if(zw) zw.style.display = val==='zeusx' ? '' : 'none';
  if(val==='zeusx'){
    fillZeusRanks();
    const tier=zeusxTiers().find(x=>x.id===_zeusxTier) || zeusxTiers()[0];
    const sel=g('plZeusRank');
    if(sel) sel.value=tier.id;
    if(fp) fp.value=(tier.fee*100).toFixed(1).replace(/\.0$/,'');
  } else if(fp){
    fp.value=(defaultFeePct(val, g('plTitle')?.value||'')*100).toFixed(1).replace(/\.0$/,'');
  }
  try{ updateFeePreview(); }catch(e){}
}
document.addEventListener('click', (e)=>{
  const el = g('plPlatSel');
  if(el && !el.contains(e.target)) el.classList.remove('open');
});
try{ plPlatPick(g('plPlatform')?.value || 'zeusx'); }catch(e){}

async function addPLRecord(){
  if(!plValidateDeal()) return;
  const sell = parseFloat(g('plSell').value)||0;
  const buy  = parseFloat(g('plBuy').value)||0;
  const plat = g('plPlatform').value;
  const feeRaw = parseFloat(g('plFeePct')?.value);
  const fee  = Number.isFinite(feeRaw) ? Math.max(0, Math.min(100, feeRaw))/100 : defaultFeePct(plat);
  const expenses = Math.max(0, parseFloat(g('plExpenses')?.value)||0);
  // task-29: збиткову угоду не зберігаємо мовчки — питаємо підтвердження
  const _netDeal = sell*(1-fee) - buy - expenses;
  if(_netDeal < -0.005 && !confirm(t('deal.negConfirm'))) return;
  const dealCur = (g('plCur')?.value || 'USD').toUpperCase().slice(0,3);
  const dealFx = Math.max(0.000001, parseFloat(g('plFx')?.value) || 1);
  const buyUsd = buy / dealFx, sellUsd = sell / dealFx, expUsd = expenses / dealFx;
  const invId = _invSellId;

  if(plat === 'eldorado'){
    // Eldorado веде окремий облік — пишемо туди, щоб не було дублів
    const rec = { id: Date.now(), date: g('plDate')?.value || todayLocal(),
      title: g('plTitle')?.value.trim() || 'Eldorado', price: sellUsd, buy: buyUsd,
      fee: Math.round(sellUsd*fee*100)/100,
      profit: Math.round((sellUsd - sellUsd*fee - buyUsd)*100)/100,
      currency: dealCur, fxRate: dealFx, origPrice: sell, origBuy: buy,
      orderId: '', category: 'Eldorado' };
    edSales.unshift(rec);
    await saveED();
    if(invId) await markInvSold(invId);
    await finishMailDraft();
    g('plTitle').value=''; g('plBuy').value=''; g('plSell').value='';
    g('plExpenses').value='0';
    try{ plClearErr(); }catch(e){}
    g('plFeePreview').textContent='$0.00';
    if(g('plNetPreview')) g('plNetPreview').textContent='$0.00';
    plPlatPick(plat);
    plPg=1; renderPurchases();
    if(typeof renderEldorado==='function') renderEldorado();
    toast(t('deal.addedED'));
    return;
  }
  const afterFee = sellUsd*(1-fee) - buyUsd;
  purchases.unshift({
    id: Date.now(),
    title: g('plTitle').value.trim(),
    src: plat,
    srcName: plat==='zeusx'?'ZeusX':plat==='funpay'?'FunPay':plat==='eldorado'?'Eldorado':t('f.other2'),
    buy: buyUsd, sell: sellUsd, feePct: Math.round(fee*1000000)/1000000,
    expenses: Math.round(expUsd*100)/100,
    afterFee: Math.round(afterFee*10000)/10000,
    currency: dealCur, fxRate: dealFx,
    origBuy: buy, origSell: sell, origExpenses: expenses,
    qty: 1,
    date: g('plDate').value || todayLocal(),
    platform: plat,
    ...(invId ? {inventoryId: invId} : {}),
  });
  await savePL();
  if(invId) await markInvSold(invId);
  await finishMailDraft();
  g('plTitle').value=''; g('plBuy').value=''; g('plSell').value='';
  g('plExpenses').value='0';
  try{ plClearErr(); }catch(e){}
  g('plFeePreview').textContent='$0.00';
  if(g('plNetPreview')) g('plNetPreview').textContent='$0.00';
  plPlatPick(plat);
  plPg=1; renderPurchases();
  toast(t('deal.added'));
  // v4.6: без Telegram-сповіщення — це ручне внесення, користувач і так знає
}

async function delPurchase(id){
  if(!confirm(t('deal.deleteConfirm'))) return;
  purchases = purchases.filter(p=>p.id!==id);
  await savePL(); renderPurchases();
}

function edAsPL(){
  return (edSales||[]).map(s=>({
    id: 'ed:' + s.id, date: s.date, title: s.title,
    src: 'eldorado', srcName: 'Eldorado',
    buy: Number(s.buy||0), sell: Number(s.price||0),
    afterFee: Number(s.profit||0), fee: Number(s.fee||0), expenses: Number(s.expenses||0),
    feePct: Number(s.price||0)>0 ? Math.max(0, Math.min(1, Number(s.fee||0)/Number(s.price||1))) : ED_FEE,
    qty: 1, platform: 'eldorado',
    _ed: true, _edId: s.id
  }));
}

function allDeals(){
  return (purchases||[]).concat(edAsPL());
}

function renderPurchases(){
  fillMonthOptions();
  const q   = (g('purQ')?.value||'').toLowerCase();
  const sf  = g('purFilter')?.value||'';
  const df  = g('plDateFilter')?.value||'';
  const srt = g('plSortF')?.value||'date_d';
  // зміна фільтра/пошуку/сортування завжди повертає на першу сторінку:
  // інакше після звуження списку лишаємось на стор. 2 і бачимо "нічого не знайдено"
  const _sig = [q, sf, df, srt, g('plDateFrom')?.value||'', g('plDateTo')?.value||''].join('|');
  if(_sig !== plSig){ plSig = _sig; plPg = 1; }
  const now = new Date();
  const todayStr = localDate(now);
  const wkStart = new Date(now); wkStart.setDate(now.getDate()-now.getDay());
  const moStart = todayStr.slice(0,7);

  plFilt = allDeals().filter(p=>{
    if(sf==='notitle') return !(p.title||'').trim();
    if(sf && p.src!==sf) return false;
    if(q && !(p.title||'').toLowerCase().includes(q) && !(p.srcName||'').toLowerCase().includes(q)) return false;
    if(df){
      const d = p.date||'';
      if(df==='today' && d!==todayStr) return false;
      if(df==='week' && d<localDate(wkStart)) return false;
      if(df==='month' && !d.startsWith(moStart)) return false;
      if(df.startsWith('m:') && !d.startsWith(df.slice(2))) return false;
      if(df==='custom'){
        const from=g('plDateFrom')?.value||'';
        const to=g('plDateTo')?.value||'';
        if(from && d<from) return false;
        if(to && d>to) return false;
      }
    }
    return true;
  });

  // Sort
  if(srt==='date_d') plFilt=[...plFilt].sort((a,b)=>(b.date||'').localeCompare(a.date||'') || (Number(b.id)||0)-(Number(a.id)||0));
  else if(srt==='date_a') plFilt=[...plFilt].sort((a,b)=>(a.date||'').localeCompare(b.date||'') || (Number(a.id)||0)-(Number(b.id)||0));
  else if(srt==='profit_d'){ const net=r=>(Number(r.afterFee)||0)-Number(r.expenses||0); plFilt=[...plFilt].sort((a,b)=>net(b)-net(a)); }
  else if(srt==='sell_d') plFilt=[...plFilt].sort((a,b)=>(b.sell||0)-(a.sell||0));

  // Stats
  const totalSell   = plFilt.reduce((s,p)=>s+(p.sell||0),0);
  const totalBuy    = plFilt.reduce((s,p)=>s+(p.buy||0),0);
  const totalExpenses = plFilt.reduce((s,p)=>s+Number(p.expenses||0),0);
  const totalProfit = plFilt.reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
  const totalFees   = plFilt.reduce((s,p)=>s+(p.sell||0)*feePctOf(p),0);
  const margin      = totalSell>0?(totalProfit/totalSell*100).toFixed(1):0;

  g('purCnt').textContent = plFilt.length;
  if(g('plProfit')){
    g('plProfit').textContent=(totalProfit>=0?'+':'-')+locMoney(Math.abs(totalProfit));
    g('plProfit').style.color=totalProfit>0?'var(--gr)':totalProfit<0?'var(--rd)':'var(--mu)';
    g('plRevenue').textContent=locMoney(totalSell);
    g('plCost').textContent=locMoney(totalBuy);
    g('plMargin').textContent=fmtPct(margin);
    g('plMargin').style.color=parseFloat(margin)>0?'var(--gr)':'var(--mu)';
    g('plCount').textContent=plFilt.length;
    g('plFees').textContent=locMoney(totalFees);
    if(g('plExpenses')) g('plExpenses').textContent=locMoney(totalExpenses);
  }

  refreshCombinedStats();

  // Render rows
  const pp=50;
  const _pages=Math.max(1, Math.ceil(plFilt.length/pp));
  if(plPg > _pages) plPg = _pages;
  if(plPg < 1) plPg = 1;
  const page=plFilt.slice((plPg-1)*pp, plPg*pp);
  const el=g('purList');
  if(!el) return;
  if(!page.length){el.innerHTML='<div class="none">Записів не знайдено</div>';g('plPag').style.display='none';return;}

  const inpStyle='width:100%;background:var(--bg2);border:1px solid var(--a1);border-radius:4px;color:var(--tx);padding:2px 4px;font-size:11px;font-family:inherit';
  el.innerHTML = '<div class="bub-wrap">' + page.map(p=>{
    const _fp=feePctOf(p);
    const fee=p._ed?Number(p.fee||0):(p.sell||0)*_fp;
    const exp=Number(p.expenses||0);
    const profit=(p.afterFee!=null?p.afterFee:((p.sell||0)*(1-_fp)-(p.buy||0)))-exp;
    const platClr=p._ed?'var(--yw)':p.src==='zeusx'?'var(--a1)':p.src==='funpay'?'var(--a3)':'var(--mu)';
    const LOGO2={zeusx:'/logo/zeusx.png',funpay:'/logo/funpay.png',eldorado:'/logo/eldorado.png'};
    const logoImg=LOGO2[p.src]?'<img src="'+LOGO2[p.src]+'" alt="" style="width:13px;height:13px;border-radius:3px;object-fit:contain;vertical-align:-2px;margin-right:4px">':'';
    if(_editId===p.id){
      return '<div class="bub" style="border-color:color-mix(in srgb, var(--a1) 55%, transparent)">'
        + '<div style="display:flex;flex-direction:column;gap:8px">'
        + '<input id="ei_date" value="'+esc(p.date||'')+'" type="date" style="'+inpStyle+'">'
        + '<input id="ei_title" value="'+esc(p.title||'')+'" placeholder="Назва" style="'+inpStyle+'">'
        + '<select id="ei_plat" style="'+inpStyle+'"><option value="zeusx"'+(p.src==='zeusx'?' selected':'')+'>⚡ ZeusX</option><option value="funpay"'+(p.src==='funpay'?' selected':'')+'>🔵 FunPay</option><option value="other"'+(p.src==='other'?' selected':'')+' data-i18n="f.other2">Інше</option></select>'
        + '<input id="ei_feePct" value="'+(feePctOf(p)*100).toFixed(2).replace(/\.?0+$/,'')+'" type="number" step="0.1" min="0" max="100" placeholder="Комісія %" style="'+inpStyle+'">'
        + '<input id="ei_expenses" value="'+Number(p.expenses||0).toFixed(2)+'" type="number" step="0.01" min="0" placeholder="Інші витрати" style="'+inpStyle+'">'
        + '<div style="display:flex;gap:8px"><input id="ei_buy" value="'+(p.buy||0).toFixed(2)+'" type="number" step="0.01" placeholder="Купив" style="'+inpStyle+';flex:1"><input id="ei_sell" value="'+(p.sell||0).toFixed(2)+'" type="number" step="0.01" placeholder="Продав" style="'+inpStyle+';flex:1"></div>'
        + '<div style="display:flex;gap:8px">'
        + '<button '+actAttr("saveEdit",[p.id])+' style="flex:1;background:var(--gr);border:none;color:#000;padding:9px;border-radius:8px;font-size:13px;cursor:pointer;font-weight:700">✓ Зберегти</button>'
        + '<button '+actAttr("cancelEdit")+' style="flex:1;background:transparent;border:1px solid var(--brd);color:var(--mu);padding:9px;border-radius:8px;font-size:13px;cursor:pointer">✕ Скасувати</button>'
        + '</div></div></div>';
    }
    return '<div class="bub">'
      + '<div class="bub-head">'
      + '<span class="bub-date">'+esc(fmtDate(p.date))+'</span>'
      + '<span class="bub-chip" style="color:'+platClr+'">'+logoImg+esc(p.srcName||p.src)+'</span>'
      + '<span class="bub-title">'+esc(p.title||'—')+'</span>'
      + '<div class="bub-acts">'
      + (p._ed
          ? '<button class="bub-btn" '+actAttr("editEdSale",[p._edId])+' title="Редагувати">✏</button>'
            + '<button class="bub-btn del" '+actAttr("delEdSale",[p._edId])+' title="Видалити">🗑</button>'
          : '<button class="bub-btn" '+actAttr("startEdit",[p.id])+' title="Редагувати">✏</button>'
            + '<button class="bub-btn del" '+actAttr("delPurchase",[p.id])+' title="Видалити">🗑</button>')
      + '</div></div>'
      + (()=>{
          const dcur=p.currency||'USD';
          const hasOrig=p.origBuy!=null || p.origSell!=null;
          const m=v=>hasOrig ? dealMoney(v,dcur) : '$'+Number(v||0).toFixed(2);
          const dFee=hasOrig ? fee*(Number(p.fxRate)||1) : fee;
          const dExp=hasOrig ? Number(p.origExpenses!=null?p.origExpenses:exp*(Number(p.fxRate)||1)) : exp;
          const dProfit=hasOrig ? ((Number(p.afterFee)||0)-exp)*(Number(p.fxRate)||1) : profit;
          return '<div class="bub-stats">'
            + '<span class="bs">'+t('k.buy')+' <b>'+m(hasOrig?p.origBuy:p.buy)+'</b></span>'
            + '<span class="bs">'+t('k.sell')+' <b>'+m(hasOrig?p.origSell:p.sell)+'</b></span>'
            + '<span class="bs">'+t('k.fee')+' <b class="neg">-'+m(dFee)+'</b></span>'
            + (dExp>0 ? '<span class="bs">'+t('k.expenses')+' <b class="neg">-'+m(dExp)+'</b></span>' : '')
            + '<span class="bs '+(dProfit>=0?'pos':'negp')+'">'+t('k.net')+' <b>'+(dProfit>=0?'+':'')+m(dProfit)+'</b></span>'
            + '</div></div>';
        })()
  }).join('') + '</div>';

  // Pagination
  const tot=Math.ceil(plFilt.length/pp), pag=g('plPag');
  if(tot<=1){pag.style.display='none';return;}
  let h='';
  if(plPg>1)h+=`<button class="pb" ${actAttr("plGo",[plPg-1])}>←</button>`;
  const s=Math.max(1,plPg-2),en=Math.min(tot,plPg+2);
  for(let i=s;i<=en;i++)h+=`<button class="pb${i===plPg?' on':''}" ${actAttr("plGo",[i])}>${i}</button>`;
  if(plPg<tot)h+=`<button class="pb" ${actAttr("plGo",[tot])}>→</button>`;
  h+=`<span style="font-size:10px;color:var(--mu)">${plFilt.length} ${plural(plFilt.length,'records')}</span>`;
  pag.innerHTML=h; pag.style.display='flex';
}
function plGo(n){plPg=n;renderPurchases();window.scrollTo({top:0,behavior:'smooth'});}



