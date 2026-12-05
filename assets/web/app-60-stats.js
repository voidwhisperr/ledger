// ═══════════════════════════════════════════════
// 📊 СТАТИСТИКА ПО ІГРАХ
// ═══════════════════════════════════════════════
let _statsChart = null;

async function loadAgentCfg(){
  if(!g('agentServer')) return;
  try{
    const d=await fetch('/api/taobao/agent-config').then(r=>r.json());
    if(!d.ok) return;
    g('agentServer').textContent=d.server||'—';
    g('agentToken').textContent=d.token||'—';
  }catch(e){}
}
async function copyAgent(id){
  const el=g(id); if(!el) return;
  const txt=el.textContent||'';
  try{ await navigator.clipboard.writeText(txt); toast('✅ Скопійовано'); }
  catch(e){ prompt('Скопіюй:', txt); }
}
let _impRows=[];
function parseCsvText(text){
  const rows=[]; let row=[], cur='', q=false;
  for(let i=0;i<text.length;i++){
    const ch=text[i];
    if(q){
      if(ch==='"' && text[i+1]==='"'){ cur+='"'; i++; }
      else if(ch==='"'){ q=false; }
      else cur+=ch;
    } else {
      if(ch==='"'){ q=true; }
      else if(ch===','){ row.push(cur); cur=''; }
      else if(ch==='\n'){ row.push(cur); rows.push(row); row=[]; cur=''; }
      else if(ch!=='\r'){ cur+=ch; }
    }
  }
  row.push(cur); if(row.some(x=>String(x).trim())) rows.push(row);
  return rows;
}
function _num(s){ return parseFloat(String(s==null?'':s).replace(/[^0-9.,-]/g,'').replace(',', '.'))||0; }
function _date(s){
  const v=String(s||'').trim();
  if(/^\d{4}-\d{2}-\d{2}/.test(v)) return v.slice(0,10);
  const m=v.match(/^(\d{1,2})[./](\d{1,2})[./](\d{2,4})/);
  if(m){ const y=m[3].length===2?'20'+m[3]:m[3]; return y+'-'+String(m[2]).padStart(2,'0')+'-'+String(m[1]).padStart(2,'0'); }
  return new Date().toISOString().slice(0,10);
}
async function importCsvFile(input){
  const f=input.files&&input.files[0]; if(!f) return;
  const text=await f.text();
  const rows=parseCsvText(text);
  if(rows.length<2){ toast('⚠ '+t('imp.emptyCsv'), false); return; }
  const hdr=rows[0].map(x=>String(x).trim().toLowerCase());
  const col=function(){ for(let i=0;i<arguments.length;i++){ const k=arguments[i]; const ix=hdr.findIndex(h=>h===k||h.includes(k)); if(ix>=0) return ix; } return -1; };
  const ci={date:col('date','created','sale date'),title:col('title','item','product','name','description'),price:col('price','amount','total','gross'),fee:col('fee','commission'),order:col('order','id')};
  if(ci.title<0||ci.price<0){ toast('⚠ '+t('imp.noColumns'), false); return; }
  const plat=g('impPlatform').value;
  const def=Number((FEE_CFG.fees||{})[plat]||0);
  _impRows=rows.slice(1).map(function(r){
    const sell=_num(r[ci.price]); if(!(sell>0)) return null;
    const feeV=ci.fee>=0?_num(r[ci.fee]):sell*def;
    const fee=Math.max(0,Math.min(sell,feeV));
    return {date:_date(ci.date>=0?r[ci.date]:''),title:String(ci.title>=0?r[ci.title]:'Import').slice(0,200),
            sell:sell,fee:fee,feePct:sell>0?fee/sell:0,order:ci.order>=0?String(r[ci.order]||''):'',platform:plat};
  }).filter(Boolean).slice(0,1000);
  if(!_impRows.length){ toast('⚠ '+t('imp.noRows'), false); return; }
  // автоматичний матчинг зі складом (перші 100 рядків, без повторного використання однієї позиції)
  const used=new Set(); let matched=0;
  for(let i=0;i<Math.min(_impRows.length,100);i++){
    const x=_impRows[i];
    try{
      const q=encodeURIComponent(x.title||'');
      if(q){
        const mm=await fetch('/api/inventory/match?title='+q).then(r=>r.json());
        const hit=(mm.matches||[]).find(z=>!used.has(String(z.id)));
        if(hit){
          used.add(String(hit.id));
          x.buy=Number(hit.cost||0); x.inventoryId=hit.id; x.matchTitle=hit.title; matched++;
        }
      }
    }catch(e){}
  }
  g('impRun').style.display='inline-flex';
  g('impInfo').textContent=f.name+' · '+_impRows.length+' · '+t('imp.foundCost')+': '+matched;
  g('impPreview').innerHTML='<div style="overflow-x:auto"><table class="sup-table"><thead><tr><th>'+t('imp.titleCol')+'</th><th>'+t('imp.name')+'</th><th>'+t('imp.price')+'</th><th>'+t('imp.fee')+'</th><th>'+t('imp.cost')+'</th><th>'+t('imp.stock')+'</th></tr></thead><tbody>'+
    _impRows.slice(0,20).map(function(x){return '<tr><td>'+esc(x.date)+'</td><td>'+esc(x.title)+'</td><td>$'+x.sell.toFixed(2)+'</td><td>$'+x.fee.toFixed(2)+'</td><td>'+(x.buy?'$'+Number(x.buy).toFixed(2):'<span style="color:var(--rd)">—</span>')+'</td><td>'+esc(x.matchTitle||'—')+'</td></tr>';}).join('')+
    '</tbody></table></div>'+( _impRows.length>20?'<div style="font-size:10px;color:var(--mu);margin-top:4px">…ще '+(_impRows.length-20)+'</div>':'');
}
async function runSalesImport(){
  if(!_impRows.length) return;
  const plat=g('impPlatform').value;
  let added=0, skipped=0;
  const newRecords=[];
  _impRows.forEach(function(x){
    if(x.order && purchases.some(p=>String(p.orderId||'')===x.order)){ skipped++; return; }
    const after=x.sell*(1-x.feePct)-(x.buy||0);
    const rec={id:Date.now()+added,title:x.title,src:plat,srcName:(FEE_CFG.marketplaces||[]).find(m=>m.id===plat)?.name||plat,
      buy:Number(x.buy||0),sell:x.sell,feePct:x.feePct,expenses:0,afterFee:after,currency:'USD',fxRate:1,
      orderId:x.order,date:x.date,platform:plat,imported:true,needsCost:!x.buy,
      ...(x.inventoryId?{inventoryId:x.inventoryId}:{})};
    purchases.unshift(rec);
    newRecords.push({id:rec.id, x, after});
    added++;
  });
  await savePL();
  let holds=0;
  if(g('impCashflow')?.checked){
    for(const rec of newRecords){
      try{
        const r=await fetch('/api/cashflow/add',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({platform:plat,amount:Math.max(0,Number(rec.x.sell||0)*(1-Number(rec.x.feePct||0))),status:'hold',date:rec.x.date,
            note:rec.x.title,saleId:'pl:'+rec.id,order:rec.x.order||''})});
        const d=await r.json().catch(()=>({}));
        if(d.ok) holds++;
      }catch(e){}
    }
  }
  for(const x of _impRows){
    if(x.inventoryId){
      try{ await fetch('/api/inventory/status',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:x.inventoryId,status:'sold'})}); }catch(e){}
    }
  }
  try{ loadInventory().catch(()=>{}); }catch(e){}
  renderPurchases();
  toast('✅ '+t('imp.imported')+': '+added+(skipped?' · '+t('imp.skipped')+': '+skipped:'')+(holds?' · Hold: '+holds:''));
  _impRows=[]; g('impRun').style.display='none'; g('impInfo').textContent=''; g('impPreview').innerHTML='';
  if(g('impFile')) g('impFile').value='';
}
const CF_NAMES={g2g:'G2G',gameflip:'Gameflip',pa:'PlayerAuctions',zeusx:'ZeusX',funpay:'FunPay',eldorado:'Eldorado',other:'Інше'};
async function loadCashflow(){
  const el=g('cfList'); if(!el) return;
  try{
    const d=await fetch('/api/cashflow').then(r=>r.json());
    const it=d.items||[], tot=d.totals||{};
    if(g('cfCards')) g('cfCards').innerHTML=[
      [t('cf.hold'),'hold','var(--yw)'],[t('cf.available'),'available','var(--gr)'],[t('cf.withdrawn'),'withdrawn','var(--a1)'],[t('cf.total'),'all','var(--tx)']
    ].map(function(a){var k=a[0],key=a[1],c=a[2];return '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:9px;padding:8px 12px;min-width:110px"><div style="font-size:10px;color:var(--mu)">'+k+'</div><div style="font-size:17px;font-weight:800;color:'+c+'">$'+Number(key==='all'?d.all:(tot[key]||0)).toFixed(2)+'</div></div>';}).join('');
    if(!it.length){ el.innerHTML='<div class="none">'+esc(t('cf.empty'))+'</div>'; return; }
    var rows=it.slice().reverse().map(function(x){
      var id=esc(x.id);
      const _st=(x.status||'hold'); const stLbl=t('cf.'+_st)||_st;
      return '<tr><td>'+esc(x.date||'')+'</td><td>'+esc(CF_NAMES[x.platform]||x.platform||'—')+'</td><td>$'+Number(x.amount||0).toFixed(2)+'</td><td>'+esc(stLbl)+'</td><td>'+esc(x.availableDate||'—')+'</td><td>'+esc((x.note||'').substring(0,60))+'</td><td style="white-space:nowrap">'
        +'<button class="btn" style="padding:3px 7px;font-size:10px" '+actAttr("cashflowSet",[id,"available"])+'>A</button> '
        +'<button class="btn" style="padding:3px 7px;font-size:10px" '+actAttr("cashflowSet",[id,"withdrawn"])+'>W</button> '
        +'<button class="btn rd" style="padding:3px 7px;font-size:10px" '+actAttr("cashflowDel",[id])+'>✕</button>'
        +'</td></tr>';
    }).join('');
    el.innerHTML='<div style="overflow-x:auto"><table class="sup-table"><thead><tr><th>'+t('cf.date')+'</th><th>'+t('cf.platform')+'</th><th>'+t('cf.amount')+'</th><th>'+t('cf.status')+'</th><th>'+t('cf.availableDate')+'</th><th>'+t('cf.note')+'</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  }catch(e){ el.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}
async function cashflowAdd(){
  const amount=Number(g('cfAmount')?.value||0);
  if(!(amount>0)){ toast('⚠ '+t('cf.amountRequired'), false); return; }
  const body={platform:g('cfPlatform')?.value||'other',amount,status:g('cfStatus')?.value||'hold',
    date:g('cfDate')?.value||new Date().toISOString().slice(0,10),note:g('cfNote')?.value||'',
    availableDate:g('cfAvailable')?.value||''};
  try{
    const d=await fetch('/api/cashflow/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    g('cfAmount').value=''; g('cfNote').value='';
    await loadCashflow();
  }catch(e){ toast('⚠ '+e, false); }
}
async function saveBackupSettings(){
  const body={backup_hours:Math.max(1,Math.min(168,parseFloat(g('backupHours')?.value||24)||24)),
              backup_keep:Math.max(1,Math.min(365,parseInt(g('backupKeep')?.value||30)||30))};
  try{
    const d=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json());
    toast(d.ok?'✅ Розклад бекапів збережено':'⚠ '+(d.error||''), !!d.ok);
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function saveBackupEncryption(){
  const en=!!g('backupEncrypt')?.checked;
  const pw=String(g('backupPass')?.value||'');
  if(en && !pw){ toast('⚠ Введи пароль шифрування', false); return; }
  try{
    const d=await fetch('/api/backup/encrypt',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({enabled:en,password:pw})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    if(g('backupPass')) g('backupPass').value='';
    toast(en?'🔒 Автошифрування увімкнено':'🔓 Автошифрування вимкнено');
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function backupVerify(){
  try{
    const d=await fetch('/api/backup/verify',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(d.ok) toast('✅ Бекап цілий · файлів: '+(d.files||0));
    else toast('⚠ '+(d.error||'перевірка не пройдена'), false);
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function backupRestoreTest(){
  try{
    toast('🧪 Тестую відновлення...', true);
    const d=await fetch('/api/backup/restore-test',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(d.ok) toast('✅ Restore-test OK · P&L: '+((d.counts||{}).pl||0));
    else toast('⚠ '+(d.error||'restore test failed'), false);
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function backupNow(){
  try{
    toast('⏳ Бекап...', true);
    const d=await fetch('/api/backup/run',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast('✅ Бекап: '+(d.files||[]).length+' файлів');
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function savePayoutRules(){
  const days={};
  ['g2g','gameflip','pa','zeusx','funpay','eldorado','other'].forEach(k=>{
    const v=parseInt(g('pd_'+k)?.value||'3'); days[k]=Number.isFinite(v)?Math.max(0,Math.min(90,v)):3;
  });
  try{
    const d=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({payout_days:days})}).then(r=>r.json());
    toast(d.ok?'✅ Правила payout збережено':'⚠ '+(d.error||''), !!d.ok);
  }catch(e){ toast('⚠ '+e, false); }
}
async function importCashflowCsv(input){
  const f=input.files&&input.files[0]; if(!f) return;
  const rows=parseCsvText(await f.text());
  if(rows.length<2){ toast('⚠ '+t('imp.emptyCsv'), false); return; }
  const hdr=rows[0].map(x=>String(x).trim().toLowerCase());
  const col=function(){ for(let i=0;i<arguments.length;i++){ const ix=hdr.findIndex(h=>h===arguments[i]||h.includes(arguments[i])); if(ix>=0) return ix; } return -1; };
  const ci={date:col('date','created'),platform:col('platform','marketplace','source'),amount:col('amount','total','payout','net'),status:col('status','state'),note:col('note','comment','description'),available:col('available','payout date','release'),order:col('order','transaction','sale','id')};
  if(ci.amount<0){ toast('⚠ Немає колонки amount', false); return; }
  let added=0, matched=0;
  let open=[];
  try{ const cur=await fetch('/api/cashflow').then(r=>r.json()); open=(cur.items||[]).filter(x=>x.status==='hold'||x.status==='available'); }catch(e){}
  for(const r of rows.slice(1)){
    const amount=_num(r[ci.amount]); if(!(amount>0)) continue;
    let plat=ci.platform>=0?String(r[ci.platform]||'').toLowerCase().trim():'other';
    if(plat.includes('g2g'))plat='g2g'; else if(plat.includes('gameflip'))plat='gameflip'; else if(plat.includes('player')||plat==='pa')plat='pa'; else if(plat.includes('zeus'))plat='zeusx'; else if(plat.includes('fun'))plat='funpay'; else if(plat.includes('eldorado'))plat='eldorado';
    const st=ci.status>=0?String(r[ci.status]||'').toLowerCase():'withdrawn';
    const order=ci.order>=0?String(r[ci.order]||'').trim():'';
    // 1) звіряємо з відкритим Hold/Available: order, потім платформа + сума
    let hit=null;
    if(order) hit=open.find(x=>String(x.order||'')===order);
    if(!hit) hit=open.find(x=>String(x.platform||'')===plat && Math.abs(Number(x.amount||0)-amount)<0.02);
    if(hit){
      try{ await fetch('/api/cashflow/status',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:hit.id,status:['hold','available','withdrawn'].includes(st)?st:'withdrawn'})}); matched++; }catch(e){}
      open=open.filter(x=>x.id!==hit.id);
      continue;
    }
    const body={platform:plat,amount,status:['hold','available','withdrawn'].includes(st)?st:'withdrawn',
      date:ci.date>=0?_date(r[ci.date]):new Date().toISOString().slice(0,10),
      availableDate:(ci.available>=0&&String(r[ci.available]||'').trim())?_date(r[ci.available]):'',
      note:ci.note>=0?String(r[ci.note]||'').slice(0,200):'',order};
    try{ const d=await fetch('/api/cashflow/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()); if(d.ok) added++; }catch(e){}
  }
  await loadCashflow();
  toast('✅ Звірено: '+matched+' · нових: '+added);
  if(g('cfImport')) g('cfImport').value='';
}
async function cashflowSet(id,status){
  try{ const d=await fetch('/api/cashflow/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,status})}).then(r=>r.json()); if(d.ok) await loadCashflow(); }catch(e){}
}
async function cashflowDel(id){
  if(!confirm(t('cf.deleteConfirm'))) return;
  try{ const d=await fetch('/api/cashflow/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})}).then(r=>r.json()); if(d.ok) await loadCashflow(); }catch(e){}
}
async function loadSupplierROI(){
  const el=g('supRoi'); if(!el) return;
  try{
    const d=await fetch('/api/supplier_roi').then(r=>r.json());
    const rows=d.suppliers||[];
    if(!rows.length){ el.innerHTML='<div class="none">'+esc(t('roi.empty'))+'</div>'; return; }
    const H=['roi.supplier','roi.items','roi.sold','roi.stock','roi.cost','roi.revenue','roi.profit','roi.roi','roi.st','roi.days'].map(k=>t(k));
    el.innerHTML='<div style="overflow-x:auto"><table class="sup-table"><thead><tr>'+
      H.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map(x=>'<tr><td><b>'+esc(x.source||'—')+'</b></td><td>'+x.items+'</td><td>'+x.sold+'</td><td>'+x.stock+
        '</td><td>$'+Number(x.cost_total||0).toFixed(2)+'</td><td>$'+Number(x.revenue||0).toFixed(2)+
        '</td><td style="color:'+(x.profit>=0?'var(--gr)':'var(--rd)')+';font-weight:700">$'+Number(x.profit||0).toFixed(2)+
        '</td><td style="color:'+(x.roi>=0?'var(--gr)':'var(--rd)')+'">'+Number(x.roi||0).toFixed(1)+'%</td><td>'+
        Number(x.sell_through||0).toFixed(1)+'%</td><td>'+(x.avg_days==null?'—':x.avg_days)+'</td></tr>').join('')+
      '</tbody></table></div>';
  }catch(e){ el.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}

function refreshCombinedStats(rows){
  if(!g('plProfit')) return;
  const _filtered = Array.isArray(rows);
  const pl = _filtered ? rows : (purchases || []);
  const ed = _filtered ? [] : (edSales || []);
  const plRev = pl.reduce((s,p)=>s+Number(p.sell||0),0);
  const plBuy = pl.reduce((s,p)=>s+Number(p.buy||0),0);
  const plExp = pl.reduce((s,p)=>s+Number(p.expenses||0),0);
  const plProfit = pl.reduce((s,p)=>s+Number(p.afterFee||0)-Number(p.expenses||0),0);
  const plFees = pl.reduce((s,p)=>s+Number(p.sell||0)*feePctOf(p),0);
  const edRev = ed.reduce((s,x)=>s+Number(x.price||0),0);
  const edBuy = ed.reduce((s,x)=>s+Number(x.buy||0),0);
  const edFee = ed.reduce((s,x)=>s+Number(x.fee||0),0);
  const edProfit = ed.reduce((s,x)=>s+Number(x.profit||0)-Number(x.expenses||0),0);
  const rev = plRev + edRev, cost = plBuy + edBuy;
  const profit = plProfit + edProfit;
  // та сама маржа, що й у таблиці платформ: profit / revenue (а не /cost)
  const margin = rev > 0 ? (profit / rev * 100) : 0;
  g('plProfit').textContent=(profit>=0?'+':'-')+locMoney(Math.abs(profit));
  g('plProfit').style.color=profit>0?'var(--gr)':profit<0?'var(--rd)':'var(--mu)';
  if(g('plRevenue')) g('plRevenue').textContent=locMoney(rev);
  if(g('plCost')) g('plCost').textContent=locMoney(cost);
  if(g('plMargin')){ g('plMargin').textContent=fmtPct(margin); g('plMargin').style.color=margin>0?'var(--gr)':'var(--mu)'; }
  if(g('plCount')) g('plCount').textContent=pl.length + ed.length;
  if(g('plFees')) g('plFees').textContent=locMoney(plFees + edFee);
  if(g('plExpenses')) g('plExpenses').textContent=locMoney(plExp);
}

function renderStats(){
  fillMonthOptions();
  const platform = g('statsPlatform')?.value || '';
  const period   = g('statsPeriod')?.value || '';
  const now      = new Date();
  const moStart  = localDate(now).slice(0,7);

  // Фільтр
  let recs = purchases.concat(edAsPL()).filter(p=>{
    if(platform && p.src !== platform) return false;
    if(period === 'month' && !(p.date||'').startsWith(moStart)) return false;
    if(period.startsWith('m:') && !(p.date||'').startsWith(period.slice(2))) return false;
    return true;
  });

  // Групуємо по грі (з назви лоту або srcName)
  const gameMap = {};
  recs.forEach(p=>{
    let game = (p.game || p.base_name || '').trim();
    if(!game){
      const t = (p.title||'').trim();
      if(t){
        game = t.length > 50 ? t.substring(0,50) : t;
      } else {
        // Без назви — одна група (раніше кожен запис ставав окремим рядком)
        game = '__noname__';
      }
    }
    if(!gameMap[game]) gameMap[game] = {count:0, revenue:0, profit:0, buy:0,
      displayName: game === '__noname__' ? 'Без назви' : game};
    gameMap[game].count++;
    gameMap[game].revenue += p.sell||0;
    gameMap[game].profit  += (p.afterFee||0) - Number(p.expenses||0);
    gameMap[game].buy     += p.buy||0;
  });

  const games = Object.entries(gameMap)
    .map(([key,s])=>({name: s.displayName||key, ...s, margin: s.revenue>0?(s.profit/s.revenue*100):0}))
    .sort((a,b)=>b.profit-a.profit);

  const top = games.slice(0,15);

  // Картки загальної статистики
  const totRev    = recs.reduce((s,p)=>s+(p.sell||0),0);
  const totProfit = recs.reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
  const totBuy    = recs.reduce((s,p)=>s+(p.buy||0),0);
  const avgMargin = totBuy>0?(totProfit/totBuy*100).toFixed(1):0;

  // Зведений підсумок P&L + ELDORADO (весь час)
  const plAllProfit = purchases.reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
  const edAllProfit = edSales.reduce((s,x)=>s+(x.profit||0),0);
  const plAllRev    = purchases.reduce((s,p)=>s+(p.sell||0),0);
  const edAllRev    = edSales.reduce((s,x)=>s+(x.price||0),0);
  const combinedAll = plAllProfit + edAllProfit;
  const combinedRev = plAllRev + edAllRev;

  const cards = g('statsCards');
  if(cards) cards.innerHTML = [
    {l:t('an.deals'),       v:recs.length,                    c:'var(--a1)'},
    {l:t('an.revenue'),     v:locMoney(totRev),           c:'var(--tx)'},
    {l:t('an.profit'),      v:(totProfit>=0?'+':'-')+locMoney(Math.abs(totProfit)), c:'var(--gr)'},
    {l:t('an.margin'),      v:fmtPct(avgMargin),              c:'var(--yw)'},
    {l:t('an.games'),       v:games.length,                    c:'var(--a3)'},
    {l:t('an.best'),        v:esc((top[0]?.name||'—').substring(0,18)), c:'var(--gr)'},
    {l:t('an.profitED'),    v:(edAllProfit>=0?'+':'-')+locMoney(Math.abs(edAllProfit)), c:'var(--a3)'},
    {l:t('an.total'),       v:(combinedAll>=0?'+':'-')+locMoney(Math.abs(combinedAll)), c:combinedAll>=0?'var(--gr)':'var(--rd)'},
  ].concat(_rate ? [
    {l:t('an.totalIn')+' '+curSym(), v:curSym()+(combinedAll*_rate).toFixed(2), c:'var(--a1)'},
  ] : []).map(c=>`<div style="background:var(--card);border:1px solid var(--brd);border-radius:8px;padding:12px 14px">
    <div style="font-size:10px;color:var(--mu);letter-spacing:1px;margin-bottom:4px">${c.l}</div>
    <div style="font-size:18px;font-weight:700;color:${c.c};font-family:var(--font)">${c.v}</div>
  </div>`).join('');

  // ── Порівняння місяць до місяця ──
  const cmpEl = g('statsCompare');
  if(cmpEl){
    const curKey   = now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0');
    const prevDate = new Date(now.getFullYear(), now.getMonth()-1, 1);
    const prevKey  = prevDate.getFullYear()+'-'+String(prevDate.getMonth()+1).padStart(2,'0');
    const ym   = p => (p.date||'').slice(0,7);
    const plSum = (key, field) => purchases.filter(p=>ym(p)===key).reduce((s,p)=>s+(p[field]||0),0);
    const plNet = key => purchases.filter(p=>ym(p)===key).reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
    const edSum = (key, field) => edSales.filter(s=>ym(s)===key).reduce((s,x)=>s+(x[field]||0),0);
    const rows = [
      {l:t('an.profitPL'),   cur:plNet(curKey), prev:plNet(prevKey)},
      {l:t('an.revenuePL'),  cur:plSum(curKey,'sell'),     prev:plSum(prevKey,'sell')},
      {l:t('an.profitED'),   cur:edSum(curKey,'profit'), prev:edSum(prevKey,'profit')},
      {l:t('an.totalProfit'), cur:plNet(curKey)+edSum(curKey,'profit'),
                            prev:plNet(prevKey)+edSum(prevKey,'profit')},
    ];
    const pct = (a,b)=> b>0 ? ((a-b)/b*100) : (a>0?100:0);
    const fmtPct = (a,b)=> b>0 ? ((a-b)>=0?'+':'')+pct(a,b).toFixed(1)+'%' : (a>0?t('an.new'):'—');
    cmpEl.innerHTML = '<div style="font-size:11px;color:var(--mu);letter-spacing:1px;margin-bottom:8px">'+t('an.thisVsLast')+' ('+prevKey+' → '+curKey+')</div>'+
      '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px">'+
      rows.map(r=>{
        const good = (r.cur-r.prev) >= 0;
        return `<div style="background:var(--card);border:1px solid var(--brd);border-radius:8px;padding:12px 14px">
          <div style="font-size:10px;color:var(--mu);letter-spacing:1px;margin-bottom:4px">${r.l}</div>
          <div style="font-size:17px;font-weight:700;font-family:var(--font);color:${good?'var(--gr)':'var(--rd)'}">${r.cur>=0?'+':''}$${r.cur.toFixed(2)}</div>
          <div style="font-size:11px;color:var(--mu);margin-top:3px">${t('an.was')} $${r.prev.toFixed(2)} · <b style="color:${good?'var(--gr)':'var(--rd)'}">${fmtPct(r.cur,r.prev)}</b></div>
        </div>`;
      }).join('')+'</div>';
  }

  // ── Прибуток по платформах ──
  const platEl = g('platformStats');
  if(platEl){
    const pm = {};
    const addP = (name, rev, fee, exp, net) => {
      const a = pm[name] || (pm[name] = {n:0, rev:0, fee:0, exp:0, net:0});
      a.n++; a.rev += rev||0; a.fee += fee||0; a.exp += exp||0; a.net += net||0;
    };
    recs.forEach(p=>{
      // у Eldorado комісія вже порахована в записі; sell*feePct давав інше округлення
      const fee = p._ed ? Number(p.fee||0) : Number(p.sell||0)*feePctOf(p);
      addP(p.srcName || p.src || '—', Number(p.sell||0), fee, Number(p.expenses||0),
           (Number(p.afterFee)||0) - Number(p.expenses||0));
    });
    // ELDORADO вже є в recs через edAsPL(): повторний цикл по edSales
    // подвоював усі показники Eldorado (угоди, виторг, комісію, прибуток).
    const rows = Object.entries(pm).map(([name,a])=>({name,...a,
      margin: a.rev>0 ? a.net/a.rev*100 : 0
    })).sort((a,b)=>b.net-a.net);
    if(!rows.length){
      platEl.innerHTML = '<div class="none">'+t('an.noData')+'</div>';
    } else {
      platEl.innerHTML = '<div style="font-size:11px;color:var(--mu);letter-spacing:1px;margin-bottom:8px">'+t('an.platforms')+'</div>'+
        '<table class="sup-table"><thead><tr>'+
        '<th>'+t('an.platform')+'</th><th style="text-align:right">'+t('an.dealsCol')+'</th>'+
        '<th style="text-align:right">'+t('an.revenueCol')+'</th><th style="text-align:right">'+t('an.feeCol')+'</th>'+
        '<th style="text-align:right">'+t('an.expenseCol')+'</th><th style="text-align:right">'+t('an.netCol')+'</th>'+
        '<th style="text-align:right">'+t('an.netPct')+'</th></tr></thead><tbody>'+
        rows.map(r=>'<tr><td style="font-weight:600">'+esc(r.name)+'</td>'+
          '<td style="text-align:right;color:var(--mu)">'+r.n+'</td>'+
          '<td style="text-align:right;font-family:var(--font);font-size:11px">'+locMoney(r.rev)+'</td>'+
          '<td style="text-align:right;font-family:var(--font);font-size:11px;color:var(--rd)">-'+locMoney(r.fee)+'</td>'+
          '<td style="text-align:right;font-family:var(--font);font-size:11px;color:var(--yw)">-'+locMoney(r.exp)+'</td>'+
          '<td style="text-align:right;font-family:var(--font);font-size:12px;font-weight:700;color:'+(r.net>=0?'var(--gr)':'var(--rd)')+'">'+(r.net>=0?'+':'-')+locMoney(Math.abs(r.net))+'</td>'+
          '<td style="text-align:right;font-size:11px;color:var(--mu)">'+fmtPct(r.margin)+'</td></tr>').join('')+
        '</tbody></table>';
    }
  }

  // Графік
  if(_statsChart){_statsChart.destroy();_statsChart=null;}
  const ctx = g('statsChart');
  if(ctx && top.length){
    const _cm = _rate ? Number(_rate) : 1;
    const _cs = _rate ? curSym() : '$';
    _statsChart = new Chart(ctx,{
      type:'bar',
      data:{
        labels: top.map(g=>g.name.length>15?g.name.substring(0,15)+'…':g.name),
        datasets:[
          {label:t('an.profitChart'), data:top.map(g=>parseFloat((g.profit*_cm).toFixed(2))),
           backgroundColor:'rgba(16,185,129,.5)',borderColor:'rgba(16,185,129,.9)',borderWidth:1,borderRadius:4},
          {label:t('an.revenueChart'),  data:top.map(g=>parseFloat((g.revenue*_cm).toFixed(2))),
           backgroundColor:'rgba(99,102,241,.35)',borderColor:'rgba(99,102,241,.8)',borderWidth:1,borderRadius:4},
        ]
      },
      options:{
        responsive:true,maintainAspectRatio:false,
        plugins:{legend:{labels:{color:'#94a3b8',font:{size:11}}}},
        scales:{
          x:{ticks:{color:'#64748b',font:{size:9},maxRotation:35},grid:{color:'rgba(255,255,255,.04)'}},
          y:{ticks:{color:'#64748b',callback:v=>_cs+Number(v).toLocaleString(dateLocale())},grid:{color:'rgba(255,255,255,.05)'}},
        }
      }
    });
  }

  // Таблиця
  const tbl = g('statsTable');
  if(tbl){
    if(!top.length){tbl.innerHTML='<div class="none">'+t('an.noData')+'</div>';return;}
    tbl.innerHTML='<table class="sup-table"><thead><tr>'+
      '<th>#</th><th>'+t('an.game')+'</th><th style="text-align:right">'+t('an.dealsCol')+'</th>'+
      '<th style="text-align:right">'+t('an.revenueCol')+'</th><th style="text-align:right">'+t('an.profitCol')+'</th><th style="text-align:right">'+t('an.marginCol')+'</th>'+
      '</tr></thead><tbody>'+
      games.map((g2,i)=>{
        const pcls=g2.profit>0?'profit-pos':g2.profit<0?'profit-neg':'profit-neu';
        const medal=i===0?'🥇':i===1?'🥈':i===2?'🥉':'';
        return `<tr>
          <td style="color:var(--mu);font-size:11px">${medal||('#'+(i+1))}</td>
          <td style="font-weight:600;max-width:200px">${esc(g2.name)}</td>
          <td style="text-align:right;color:var(--mu)">${g2.count}</td>
          <td style="text-align:right;font-family:var(--font);font-size:11px">$${g2.revenue.toFixed(2)}</td>
          <td style="text-align:right;font-family:var(--font);font-size:12px;font-weight:700" class="${pcls}">${g2.profit>=0?'+':''}$${g2.profit.toFixed(2)}</td>
          <td style="text-align:right;font-size:11px;color:${g2.margin>50?'var(--gr)':g2.margin>20?'var(--yw)':'var(--mu)'}">${g2.margin.toFixed(0)}%</td>
        </tr>`;
      }).join('')+'</tbody></table>';
  }
}

let _editId = null;
let _invSellId = null;

function startEdit(id){ _editId=id; renderPurchases(); }
function cancelEdit(){ _editId=null; renderPurchases(); }

async function saveEdit(id){
  const p = purchases.find(x=>x.id===id);
  if(!p) return;
  const buy  = parseFloat(g('ei_buy').value)||0;
  const sell = parseFloat(g('ei_sell').value)||0;
  const plat = g('ei_plat').value;
  const feeRaw = parseFloat(g('ei_feePct')?.value);
  const fee  = Number.isFinite(feeRaw) ? Math.max(0, Math.min(100, feeRaw))/100 : defaultFeePct(plat);
  const expenses = Math.max(0, parseFloat(g('ei_expenses')?.value)||0);
  p.title    = g('ei_title').value.trim();
  p.date     = g('ei_date').value;
  p.buy      = buy;
  p.sell     = sell;
  p.src      = plat;
  p.srcName  = plat==='zeusx'?'ZeusX':plat==='funpay'?'FunPay':plat==='eldorado'?'Eldorado':t('f.other2');
  p.feePct   = Math.round(fee*1000000)/1000000;
  p.expenses = Math.round(expenses*100)/100;
  p.afterFee = Math.round((sell*(1-fee)-buy)*10000)/10000;
  // валюта й курс лишаються; оригінальні суми не відповідають відредагованим
  if(!p.currency){ p.currency = 'USD'; p.fxRate = 1; }
  delete p.origBuy; delete p.origSell; delete p.origExpenses;
  _editId    = null;
  await savePL(); renderPurchases();
  toast(t('deal.updated'));
}

// Графік виторгу по днях
let _chartInst = null;
function renderRevenueChart(){
  const el = g('revenueChart');
  if(!el) return;
  // Беремо останні 30 днів
  const days = 30;
  const now = new Date();
  const labels=[], profits=[], revenues=[];
  for(let i=days-1;i>=0;i--){
    const d=new Date(now); d.setDate(d.getDate()-i);
    const ds=localDate(d);
    labels.push(ds.slice(5)); // MM-DD
    const dayRecs=purchases.concat(edAsPL()).filter(p=>p.date===ds);
    revenues.push(dayRecs.reduce((s,p)=>s+(p.sell||0),0));
    profits.push(dayRecs.reduce((s,p)=>s+((p.afterFee||0)-(p.expenses||0)),0));
  }
  if(_chartInst){ _chartInst.destroy(); _chartInst=null; }
  const _cm = _rate ? Number(_rate) : 1;
  const _cs = _rate ? curSym() : '$';
  const ctx=el.getContext('2d');
  _chartInst=new Chart(ctx,{
    type:'bar',
    data:{
      labels,
      datasets:[
        {label:t('an.revenueChart'),data:revenues.map(v=>parseFloat((v*_cm).toFixed(2))),backgroundColor:'rgba(99,102,241,.35)',borderColor:'rgba(99,102,241,.8)',borderWidth:1,borderRadius:3},
        {label:t('an.profitChart'),data:profits.map(v=>parseFloat((v*_cm).toFixed(2))),backgroundColor:'rgba(16,185,129,.35)',borderColor:'rgba(16,185,129,.8)',borderWidth:1,borderRadius:3},
      ]
    },
    options:{
      responsive:true,maintainAspectRatio:false,
      plugins:{legend:{labels:{color:'#94a3b8',font:{size:11}}},
        tooltip:{callbacks:{label:ctx=>_cs+ctx.raw.toFixed(2)}}},
      scales:{
        x:{ticks:{color:'#64748b',font:{size:9},maxRotation:45},grid:{color:'rgba(255,255,255,.04)'}},
        y:{ticks:{color:'#64748b',font:{size:10},callback:v=>_cs+Number(v).toLocaleString(dateLocale())},grid:{color:'rgba(255,255,255,.06)'}}
      }
    }
  });
}

function exportCSV(){
  // CSV тільки P&L (поточний фільтр)
  const rows=[[t('th.date'),t('inv.name'),t('f.platform'),t('th.buy')+' $',t('th.sell')+' $',t('th.fee')+' $',t('k.expenses')+' $',t('an.profit')+' $']];
  plFilt.forEach(p=>{
    const _fp=feePctOf(p);
    const fee=(p.sell||0)*_fp;
    const exp=Number(p.expenses||0);
    const profit=(p.afterFee!=null?p.afterFee:((p.sell||0)*(1-_fp)-(p.buy||0)))-exp;
    rows.push([p.date||'',p.title||'',p.srcName||p.src,(p.buy||0).toFixed(2),(p.sell||0).toFixed(2),fee.toFixed(2),exp.toFixed(2),profit.toFixed(2)]);
  });
  const csv=rows.map(r=>r.map(c=>{let v=String(c==null?'':c);if(/^[=+\-@\t\r]/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"';}).join(',')).join('\n');
  const a=document.createElement('a');
  a.href='data:text/csv;charset=utf-8,\uFEFF'+encodeURIComponent(csv);
  a.download='pl_tracker_'+todayLocal()+'.csv';
  a.click();
  toast(t('deal.csvDone'));
}

async function exportFullExcel(){
  toast(t('loading'));
  if(typeof XLSX==='undefined'){
    await new Promise((res,rej)=>{
      const s=document.createElement('script');
      s.src='/assets/xlsx.full.min.js';
          s.onload=res; s.onerror=rej;
      document.head.appendChild(s);
    });
  }
  const X = LANG==='ru' ? {
    date:'Дата',name:'Название',platform:'Платформа',buy:'Купил $',sell:'Продал $',fee:'Комиссия $',
    fee10:'Комиссия 10% $',expenses:'Расходы $',profit:'Прибыль $',total:'ВСЕГО:',category:'Категория',deals:'Сделок',
    rev:'Выручка $',margin:'Маржа %',noCat:'Без категории',metric:'Показатель',value:'Значение',
    totalDeals:'Всего сделок',totalRev:'Общая выручка $',totalCost:'Общие затраты $',
    totalProfit:'Общая прибыль $',totalFees:'Общие комиссии $',rate:'Курс USD→UAH',
    edProfit:'Прибыль ELDORADO $',allProfit:'ВСЕГО прибыль (P&L + ELD) $',allProfitUah:'ВСЕГО прибыль ₴',
    curMonth:'Текущий месяц',monthDeals:'Сделок за месяц',monthProfit:'Прибыль за месяц $',
    exportDate:'Дата экспорта',sheetPL:'P&L Все записи',sheetCats:'ELDORADO категории',sheetStats:'Статистика'
  } : LANG==='en' ? {
    date:'Date',name:'Name',platform:'Platform',buy:'Bought $',sell:'Sold $',fee:'Fee $',
    fee10:'Fee 10% $',expenses:'Expenses $',profit:'Profit $',total:'TOTAL:',category:'Category',deals:'Deals',
    rev:'Revenue $',margin:'Margin %',noCat:'No category',metric:'Metric',value:'Value',
    totalDeals:'Total deals',totalRev:'Total revenue $',totalCost:'Total cost $',
    totalProfit:'Total profit $',totalFees:'Total fees $',rate:'USD→UAH rate',
    edProfit:'ELDORADO profit $',allProfit:'TOTAL profit (P&L + ELD) $',allProfitUah:'TOTAL profit ₴',
    curMonth:'Current month',monthDeals:'Deals this month',monthProfit:'Profit this month $',
    exportDate:'Export date',sheetPL:'P&L All records',sheetCats:'ELDORADO categories',sheetStats:'Statistics'
  } : {
    date:'Дата',name:'Назва',platform:'Платформа',buy:'Купив $',sell:'Продав $',fee:'Комісія $',
    fee10:'Комісія 10% $',expenses:'Витрати $',profit:'Прибуток $',total:'РАЗОМ:',category:'Категорія',deals:'Угод',
    rev:'Виторг $',margin:'Маржа %',noCat:'Без категорії',metric:'Показник',value:'Значення',
    totalDeals:'Всього угод',totalRev:'Загальна виручка $',totalCost:'Загальні витрати $',
    totalProfit:'Загальний прибуток $',totalFees:'Загальні комісії $',rate:'Курс USD→UAH',
    edProfit:'Прибуток ELDORADO $',allProfit:'РАЗОМ прибуток (P&L + ELD) $',allProfitUah:'РАЗОМ прибуток ₴',
    curMonth:'Поточний місяць',monthDeals:'Угод цього місяця',monthProfit:'Прибуток цього місяця $',
    exportDate:'Дата експорту',sheetPL:'P&L Всі записи',sheetCats:'ELDORADO категорії',sheetStats:'Статистика'
  };
  const wb=XLSX.utils.book_new();

  const plRows=[[X.date,X.name,X.platform,X.buy,X.sell,X.fee,X.expenses,X.profit]];
  purchases.forEach(p=>{
    const _fp=feePctOf(p);
    const fee=(p.sell||0)*_fp;
    const exp=Number(p.expenses||0);
    const profit=(p.afterFee!=null?p.afterFee:((p.sell||0)*(1-_fp)-(p.buy||0)))-exp;
    plRows.push([p.date||'',p.title||'',p.srcName||p.src,
      parseFloat((p.buy||0).toFixed(2)),parseFloat((p.sell||0).toFixed(2)),
      parseFloat(fee.toFixed(2)),parseFloat(exp.toFixed(2)),parseFloat(profit.toFixed(2))]);
  });
  const totSell=purchases.reduce((s,p)=>s+(p.sell||0),0);
  const totBuy=purchases.reduce((s,p)=>s+(p.buy||0),0);
  const totProfit=purchases.reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
  const totFee=purchases.reduce((s,p)=>s+(p.sell||0)*feePctOf(p),0);
  const totExp=purchases.reduce((s,p)=>s+Number(p.expenses||0),0);
  plRows.push([]);
  plRows.push(['','',X.total,parseFloat(totBuy.toFixed(2)),parseFloat(totSell.toFixed(2)),parseFloat(totFee.toFixed(2)),parseFloat(totExp.toFixed(2)),parseFloat(totProfit.toFixed(2))]);
  const wsP=XLSX.utils.aoa_to_sheet(plRows);
  wsP['!cols']=[{wch:12},{wch:40},{wch:12},{wch:10},{wch:10},{wch:10},{wch:10},{wch:12}];
  XLSX.utils.book_append_sheet(wb,wsP,'📋 '+X.sheetPL);

  const edRows=[[X.date,X.name,X.category,X.sell,X.buy,X.fee10,X.profit,'Order ID']];
  edSales.forEach(s=>{
    edRows.push([s.date||'', s.title||'', s.category||'', parseFloat((s.price||0).toFixed(2)),
      parseFloat((s.buy||0).toFixed(2)), parseFloat((s.fee||0).toFixed(2)),
      parseFloat((s.profit||0).toFixed(2)), s.orderId||'']);
  });
  const edSell=edSales.reduce((a,s)=>a+(s.price||0),0);
  const edBuy =edSales.reduce((a,s)=>a+(s.buy||0),0);
  const edFee =edSales.reduce((a,s)=>a+(s.fee||0),0);
  const edProf=edSales.reduce((a,s)=>a+(s.profit||0),0);
  edRows.push([]);
  edRows.push(['','',X.total,parseFloat(edSell.toFixed(2)),parseFloat(edBuy.toFixed(2)),parseFloat(edFee.toFixed(2)),parseFloat(edProf.toFixed(2)),'']);
  const wsEd=XLSX.utils.aoa_to_sheet(edRows);
  wsEd['!cols']=[{wch:12},{wch:40},{wch:16},{wch:10},{wch:10},{wch:14},{wch:10},{wch:38}];
  XLSX.utils.book_append_sheet(wb,wsEd,'🟡 ELDORADO');

  const catMap = {};
  edSales.forEach(s=>{
    const k = (s.category||'').trim() || X.noCat;
    if(!catMap[k]) catMap[k] = {count:0, rev:0, buy:0, profit:0};
    catMap[k].count++;
    catMap[k].rev    += s.price||0;
    catMap[k].buy    += s.buy||0;
    catMap[k].profit += s.profit||0;
  });
  const catRows=[[X.category,X.deals,X.rev,X.buy,X.profit,X.margin]];
  Object.entries(catMap).sort((a,b)=>b[1].profit-a[1].profit).forEach(([k,v])=>{
    catRows.push([k, v.count, parseFloat(v.rev.toFixed(2)), parseFloat(v.buy.toFixed(2)),
      parseFloat(v.profit.toFixed(2)), v.buy>0?parseFloat((v.profit/v.buy*100).toFixed(1)):'—']);
  });
  const wsCat=XLSX.utils.aoa_to_sheet(catRows);
  wsCat['!cols']=[{wch:24},{wch:8},{wch:12},{wch:10},{wch:12},{wch:10}];
  XLSX.utils.book_append_sheet(wb,wsCat,'🏷 '+X.sheetCats);

  const now=new Date();
  const thisMonth=localDate(now).slice(0,7);
  const monthRecs=purchases.filter(p=>(p.date||'').startsWith(thisMonth));
  const monthProfit=monthRecs.reduce((s,p)=>s+(p.afterFee||0),0);
  const statsRows=[
    [X.metric,X.value],
    [X.totalDeals,purchases.length],
    [X.totalRev,parseFloat(totSell.toFixed(2))],
    [X.totalCost,parseFloat(totBuy.toFixed(2))],
    [X.totalProfit,parseFloat(totProfit.toFixed(2))],
    [X.totalFees,parseFloat(totFee.toFixed(2))],
    [X.margin,totBuy>0?parseFloat((totProfit/totBuy*100).toFixed(1)):0],
    [''],
    [X.rate,_rate||'—'],
    [X.edProfit,parseFloat((edProf||0).toFixed(2))],
    [X.allProfit,parseFloat(((totProfit||0)+(edProf||0)).toFixed(2))],
    [X.allProfitUah,_rate?parseFloat((((totProfit||0)+(edProf||0))*_rate).toFixed(2)):'—'],
    [''],
    [X.curMonth+' ('+thisMonth+')',''],
    [X.monthDeals,monthRecs.length],
    [X.monthProfit,parseFloat(monthProfit.toFixed(2))],
    [''],
    [X.exportDate,now.toLocaleString(dateLocale())],
  ];
  const wsSt=XLSX.utils.aoa_to_sheet(statsRows);
  wsSt['!cols']=[{wch:30},{wch:18}];
  XLSX.utils.book_append_sheet(wb,wsSt,'📊 '+X.sheetStats);

  XLSX.writeFile(wb,'game_tracker_'+localDate(now)+'.xlsx');
  toast(t('deal.excelDone')+': P&L · ELDORADO · '+X.sheetCats+' · '+X.sheetStats);
}


