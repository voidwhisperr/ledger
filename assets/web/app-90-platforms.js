// ═══════════════════════════════════════════════
// 💼 ПЛАТФОРМИ (ZeusX / FunPay)
// ═══════════════════════════════════════════════
async function loadOffers(force){
  const el = g('offersList'); if(!el) return;
  el.innerHTML = '<div class="none">'+CT.loading+'</div>';
  try{
    const d = await fetch('/api/offers' + (force ? '?refresh=1' : '')).then(r => r.json());
    if(!d.ok){ el.innerHTML = '<div class="al err">⚠ ' + esc(d.error || CT.nodata) + '</div>'; return; }
    const items = d.items || [];
    if(!items.length){ el.innerHTML = '<div class="none">'+CT.empty+'</div>'; return; }
    el.innerHTML = '<table class="sup-table"><thead><tr><th>'+CT.lot+'</th><th>'+CT.game+'</th><th>'+CT.price+'</th><th>'+CT.supplier+'</th><th>'+CT.diff+'</th><th>'+CT.qty+'</th><th></th></tr></thead><tbody>'
      + items.map(o => {
          const sup = o.supplier;
          const supTxt = sup
            ? '<b>$' + Number(sup.min).toFixed(2) + '</b><div style="font-size:11px;color:var(--mu)">'+CT.median+' $' + Number(sup.median).toFixed(2) + '</div>'
            : '<span style="color:var(--mu)">—</span>';
          let diff = '<span style="color:var(--mu)">—</span>';
          if(sup && o.diff_usd != null){
            const over = o.diff_usd > 0;
            diff = '<b style="color:' + (over ? 'var(--yw)' : 'var(--gr)') + '">' + (over ? '+' : '') + '$' + Number(o.diff_usd).toFixed(2) + '</b>'
                 + '<div style="font-size:11px;color:var(--mu)">' + (over ? CT.over : CT.under) + '</div>';
          }
          return '<tr>'
            + '<td style="max-width:380px">' + (o.url
                ? '<a href="' + esc(safeLinkUrl(o.url)) + '" target="_blank" rel="noopener" style="font-weight:600">' + esc((o.title || '').slice(0, 90)) + '</a>'
                : '<b>' + esc((o.title || '').slice(0, 90)) + '</b>') + '</td>'
            + '<td>' + esc(o.game || '—') + '</td>'
            + '<td style="color:var(--gr);font-weight:700">$' + Number(o.price || 0).toFixed(2) + '</td>'
            + '<td>' + supTxt + '</td>'
            + '<td>' + diff + '</td>'
            + '<td>' + (o.qty ?? '—') + '</td>'
            + '<td>' + (o.url ? '<a class="ilnk" href="' + esc(safeLinkUrl(o.url)) + '" target="_blank" rel="noopener">↗</a>' : '') + '</td>'
            + '</tr>';
        }).join('')
      + '</tbody></table>';
  }catch(e){ el.innerHTML = '<div class="al err">⚠ ' + esc(String(e)) + '</div>'; }
}

async function loadCookieStatus(){
  try{
    const d = await fetch('/api/secrets/status').then(r => r.json());
    const el = g('ckStatus'); if(!el) return d;
    const yes = LANG==='ru' ? '✅ есть' : LANG==='en' ? '✅ set' : '✅ є';
    const no  = LANG==='ru' ? '<span style="color:var(--rd)">❌ нет</span>' : LANG==='en' ? '<span style="color:var(--rd)">❌ missing</span>' : '<span style="color:var(--rd)">❌ немає</span>';
    el.innerHTML = ' · FunPay: ' + (d.funpay_cookie ? yes : no)
      + ' · ZeusX: ' + (d.zeusx_cookie ? yes : no)
      + ' · Eldorado: ' + (d.eldorado_client_id && d.eldorado_client_secret ? yes : no);
    return d;
  }catch(e){ return null; }
}

async function cookieFromBrowser(){
  try{
    const before = await loadCookieStatus();
    if(before && before.funpay_cookie && before.zeusx_cookie){
      toast(LANG==='ru' ? 'Cookie уже сохранены — сначала отключите их' : LANG==='en' ? 'Cookies are already saved — disconnect them first' : 'Cookie вже збережені — спочатку відключіть їх');
      return;
    }
    await fetch('/api/secrets/request',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({what:'both'})});
    toast(LANG==='ru' ? '⏳ Прошу агента скопировать cookie из браузера…' : LANG==='en' ? '⏳ Asking the agent to copy cookies from the browser…' : '⏳ Прошу агента скопіювати cookie з браузера…');
    for(let i=0;i<10;i++){
      await new Promise(r=>setTimeout(r,1500));
      const st = await fetch('/api/secrets/status').then(r=>r.json());
      if(st.funpay_cookie && st.zeusx_cookie){
        toast(LANG==='ru' ? '✅ Cookie скопированы из браузера' : LANG==='en' ? '✅ Cookies copied from browser' : '✅ Cookie скопійовано з браузера');
        loadCookieStatus(); loadPlatforms(true); return;
      }
    }
    toast(LANG==='ru' ? '⚠ Не удалось: откройте funpay.com и zeusx.com в окне агента' : LANG==='en' ? '⚠ Failed: open funpay.com and zeusx.com in the agent window' : '⚠ Не вдалось: відкрийте funpay.com і zeusx.com у вікні агента', false);
  }catch(e){ toast('⚠ ' + e, false); }
}

async function clearCookies(){
  const ok = LANG==='ru' ? 'Отключить сохранённые cookie FunPay и ZeusX?' : LANG==='en' ? 'Disconnect saved FunPay and ZeusX cookies?' : 'Відключити збережені cookie FunPay і ZeusX?';
  if(!confirm(ok)) return;
  try{
    const d = await fetch('/api/secrets/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({clear:true})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (apiErrText(d) || ''), false); return; }
    g('ckFunpay').value = ''; g('ckZeusx').value = '';
    if(g('ckEldoradoId')) g('ckEldoradoId').value = '';
    if(g('ckEldoradoSecret')) g('ckEldoradoSecret').value = '';
    toast(LANG==='ru' ? '✅ Cookie отключены' : LANG==='en' ? '✅ Cookies disconnected' : '✅ Cookie відключено');
    loadCookieStatus(); loadPlatforms(true);
  }catch(e){ toast('⚠ ' + e, false); }
}

async function saveCookies(){
  const fp = (g('ckFunpay') && g('ckFunpay').value || '').trim();
  const zx = (g('ckZeusx') && g('ckZeusx').value || '').trim();
  const eid = (g('ckEldoradoId') && g('ckEldoradoId').value || '').trim();
  const esec = (g('ckEldoradoSecret') && g('ckEldoradoSecret').value || '').trim();
  if(!fp && !zx && !eid && !esec){ toast(t('set.cookieNeed'), false); return; }
  const body = {}; if(fp) body.funpay_cookie = fp; if(zx) body.zeusx_cookie = zx;
  if(eid) body.eldorado_client_id = eid; if(esec) body.eldorado_client_secret = esec;
  try{
    const d = await fetch('/api/secrets/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify(body)}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (apiErrText(d) || ''), false); return; }
    g('ckFunpay').value = ''; g('ckZeusx').value = '';
    if(g('ckEldoradoId')) g('ckEldoradoId').value = '';
    if(g('ckEldoradoSecret')) g('ckEldoradoSecret').value = '';
    toast(LANG==='ru' ? ('✅ Cookie сохранены: '+(d.saved||[]).join(', ')) : LANG==='en' ? ('✅ Cookies saved: '+(d.saved||[]).join(', ')) : ('✅ Cookie збережено: '+(d.saved||[]).join(', ')));
    loadCookieStatus();
    loadPlatforms(true);
  }catch(e){ toast('⚠ ' + e, false); }
}

async function loadPlatforms(force){
  loadCookieStatus();
  const el=g('platList'); if(!el) return;
  el.innerHTML='<div class="none">⏳ Читаю кабінети...</div>';
  try{
    const d=await fetch(force?'/api/platforms/refresh':'/api/platforms',
      force?{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}:{})
      .then(r=>r.json());
    const z=d.zeusx||{}, f=d.funpay||{};
    const platErr=(p,fallback)=>{ const e=(d&&d[p])||{}; return apiErrText(e) || e.error || fallback; };
    const errBox=(msg,info)=>'<div class="al '+(info?'info':'err')+'" style="margin:0">'+esc(msg||'')+'</div>';
    const card=(title,color,rows,badge)=>`<div style="flex:1;min-width:280px;background:var(--card2);border:1px solid var(--brd);border-radius:12px;padding:16px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <div style="font-size:15px;font-weight:800;color:${color}">${title}</div>
        ${badge||''}
      </div>
      ${rows}
    </div>`;

    const TR = {uk:{acc:'Акаунт',bal:'Баланс',hold:'В обробці / на холді',wd:'Виведено всього',tier:'Тіри',orders:'Замовлень',msgs:'нові повідомлення',ordsl:'Замовлень (останні)',nosrc:'немає даних'},
                en:{acc:'Account',bal:'Balance',hold:'Processing / on hold',wd:'Withdrawn total',tier:'Tiers',orders:'Orders',msgs:'new messages',ordsl:'Orders (latest)',nosrc:'no data'},
                ru:{acc:'Аккаунт',bal:'Баланс',hold:'В обработке / холд',wd:'Выведено всего',tier:'Тиры',orders:'Заказов',msgs:'новые сообщения',ordsl:'Заказов (последние)',nosrc:'нет данных'}}[LANG] || {};
    const row=(l,v)=>`<div style="display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid rgba(40,48,63,.5);font-size:14px">
      <span style="color:var(--mu)">${l}</span><b style="text-align:right">${v}</b></div>`;
    const zrows = z.ok
      ? row(TR.acc,esc(z.name||'—'))+row('Email',esc(z.email||'—'))+
        row(TR.bal,locMoney(z.balance))+
        row(TR.hold,locMoney(z.on_going)+' / '+locMoney(z.on_hold))+
        row(TR.wd,locMoney(z.withdraw))+
        row(TR.tier,esc((z.seller_tier||'—')+' / '+(z.buyer_tier||'—')))+
        row(TR.orders,`${z.orders_all||0} · ✅ ${z.orders_good||0} · ⏳ ${z.orders_pending||0} · ↩ ${z.orders_refunded||0}`)+
        row(TR.msgs,(d.mail_msgs||{}).ZeusX||0)
      : `${errBox(platErr('zeusx',CT.zconn),true)}
         <div style="font-size:12px;color:var(--mu);margin-top:8px">${CT.zcookie}</div>`;
    const fl = (f.list || []).slice(0, 4);
    const frows = f.ok
      ? row(TR.ordsl,f.orders_count||0)+
        row(TR.msgs,(d.mail_msgs||{}).FunPay||0)+
        (fl.length ? fl.map(o=>`<div style="padding:7px 0;border-bottom:1px solid rgba(40,48,63,.5);font-size:13px">
            <b>${esc((o.title||'').slice(0,62))}</b>
            <div style="color:var(--mu);font-size:12px">${esc(o.status||'')} · ${curFmt(o.price, o.currency)} · ${esc(o.date||'')}</div>
          </div>`).join('')
        : '<div style="font-size:12px;color:var(--mu);padding-top:6px">'+CT.noorders+'</div>')
      : `${errBox(platErr('funpay',CT.fconn),true)}
         <div style="font-size:12px;color:var(--mu);margin-top:8px">${CT.fcookie}</div>`;
    const e = d.eldorado||{};
    const erows = e.ok
      ? row(CT.sales,e.count||0)+
        row(CT.revenue,locMoney(e.revenue))+
        row(CT.profit,locMoney(e.profit))+
        row(CT.month,(e.month_count||0)+' · '+locMoney(e.month_profit))+
        row(CT.source,esc(e.source||'—'))
      : errBox(apiErrText(e)||e.error||CT.nodata, !!e.error_code);
    el.innerHTML='<div style="display:flex;gap:14px;flex-wrap:wrap">'
      + card('⚡ ZeusX','var(--a1)',zrows+'<div class="online-w" data-plat="zeusx"></div>',z.ok?'<span style="color:var(--gr);font-size:12px">'+CT.online+'</span>':'')
      + card('🔵 FunPay','var(--a3)',frows+'<div class="online-w" data-plat="funpay"></div>',f.ok?'<span style="color:var(--gr);font-size:12px">'+CT.online+'</span>':'')
      + card('🟡 Eldorado','var(--yw)',erows+'<div class="online-w" data-plat="eldorado"></div>',e.ok?'<span style="color:var(--gr);font-size:12px">'+CT.accounting+'</span>':'')
      + '</div>'
      + ((d.zeusx_imported||d.funpay_imported)?'<div class="al ok" style="margin-top:14px">'+CT.imported.replace('{z}',String(d.zeusx_imported||0)).replace('{f}',String(d.funpay_imported||0))+'</div>':'')
      + '<div style="font-size:12px;color:var(--mu);margin-top:10px">'+CT.connNote+'</div>'
      + '<div style="font-size:12px;color:var(--mu);margin-top:6px">'+CT.eldnote+'</div>';
  calcMarkets();
  loadOffers();
  loadOnline();
  }catch(e){ el.innerHTML='<div class="al err">⚠ '+esc(String(e))+'</div>'; }
}

const TZ_OPTS=[-720,-660,-600,-570,-540,-480,-420,-360,-300,-240,-210,-180,-120,-60,0,60,120,180,210,240,270,300,330,345,360,390,420,480,525,540,570,600,630,660,720,765,780,840];
function fmtTz(m){ const sign=m>=0?'+':'-'; const a=Math.abs(m); return 'UTC'+sign+String(Math.floor(a/60)).padStart(2,'0')+':'+String(a%60).padStart(2,'0'); }
function tzOpts(cur){ const vals=TZ_OPTS.slice(); if(!vals.includes(cur)) vals.push(cur); vals.sort((a,b)=>a-b); return vals.map(v=>'<option value="'+v+'" '+(v===cur?'selected':'')+'>'+fmtTz(v)+'</option>').join(''); }
let ONLINE = null;
const ONL_TXT = {
 uk:{always:'Завжди онлайн',from:'з',to:'до',online:'сесія активна',scheduled:'за розкладом',off:'вимкнено',error:'помилка',waiting:'перевіряю…',checked:'перевірено',refresh:'Оновити',saved:'Збережено',hint:'Перевірки виконуються 24/7, поки увімкнено. Це не публічний онлайн-статус.',tglOn:'УВІМК',tglOff:'ВИМК',minAgo:' хв тому',notChecked:'перевірок ще не було',eld:'Eldorado не має публічного API — онлайн неможливий',note:'Перевірки йдуть 24/7, поки увімкнено; це не публічний статус «онлайн».'},
 en:{always:'Always online',from:'from',to:'to',online:'session active',scheduled:'scheduled',off:'off',error:'error',waiting:'checking…',checked:'checked',refresh:'Refresh',saved:'Saved',hint:'Checks run 24/7 while ON. This is not a public online status.',tglOn:'ON',tglOff:'OFF',minAgo:' min ago',notChecked:'no checks yet',eld:'Eldorado has no public API — online is not possible',note:'Checks run 24/7 while ON — this is not a public online status.'},
 ru:{always:'Всегда онлайн',from:'с',to:'до',online:'сессия активна',scheduled:'по расписанию',off:'выключено',error:'ошибка',waiting:'проверяю…',checked:'проверено',refresh:'Обновить',saved:'Сохранено',hint:'Проверки выполняются 24/7, пока включено. Это не публичный онлайн-статус.',tglOn:'ВКЛ',tglOff:'ВЫКЛ',minAgo:' мин назад',notChecked:'проверок ещё не было',eld:'Eldorado не имеет публичного API — онлайн невозможен',note:'Проверки идут 24/7, пока включено; это не публичный статус «онлайн».'}
};
function onlT(){ return ONL_TXT[LANG] || ONL_TXT.uk; }
async function loadOnline(){
  try{ const r=await fetch('/api/online'); ONLINE=await r.json(); }catch(e){ ONLINE=null; }
  renderOnline();
}
function renderOnline(){
  document.querySelectorAll('.online-w').forEach(el=>{
    const p=el.dataset.plat, T=onlT();
    const d=ONLINE && ONLINE.platforms ? ONLINE.platforms[p] : null;
    if(!d){ el.innerHTML='<div class="online-box"><div class="online-foot">'+T.waiting+'</div></div>'; return; }
    const st=d.state||'off';
    const cls = st==='online'?'on':(st==='error'?'err':(st==='scheduled'?'wait':''));
    const color = st==='online'?'var(--gr)':(st==='error'?'var(--rd)':(st==='scheduled'?'var(--yw)':'var(--mu)'));
    const label = st==='online'?T.online:(st==='scheduled'?T.scheduled:(st==='error'?T.error:(st==='off'?T.off:T.waiting)));
    const ago = d.last_ts ? Math.max(0, Math.round((Date.now()/1000-d.last_ts)/60)) : null;
    el.innerHTML='<div class="online-box">'
      +'<div class="online-head"><div class="online-title"><span class="online-dot '+cls+'"></span>'+T.always+'</div>'
      +'<span class="online-pill '+cls+'" role="status" aria-live="polite">● '+label+'</span></div>'
      +'<div class="online-row">'
      +'<button type="button" class="online-toggle '+(d.enabled?'on':'')+'" data-onl-toggle="'+p+'" aria-pressed="'+(d.enabled?'true':'false')+'" '+actAttr("saveOnline",[p])+' aria-label="'+esc(T.always)+'">'
      +'<span class="online-knob" aria-hidden="true"></span><span>'+(d.enabled?T.tglOn:T.tglOff)+'</span></button>'
      +'<span class="online-last">'+(ago!==null?(T.checked+' '+ago+T.minAgo):T.notChecked)+'</span>'
      +'<button class="online-refresh" '+actAttr("saveOnline",[p,true])+'>↻ '+T.refresh+'</button>'
      +'</div>'
      +'<div class="online-note">'+esc(T.note)+'</div>'
      +(d.error?'<div class="online-err">'+esc(apiErrText({error_code:d.error_code,error:d.error}).slice(0,160))+'</div>':'')
      +'</div>';
  });
}
async function saveOnline(p, force){
  const el=document.querySelector('.online-w[data-plat="'+p+'"]');
  if(!el) return;
  const btn=el.querySelector('[data-onl-toggle]');
  const cur=!!btn && btn.getAttribute('aria-pressed')==='true';
  const en = force ? cur : !cur;             // перемикач перемикає стан, кнопка ↻ — лише перевіряє
  const tz = -new Date().getTimezoneOffset(); // локальний пояс; без розкладу — 24/7
  try{
    const r=await fetch('/api/online/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({platform:p,enabled:en,start:'00:00',end:'23:59',tz:tz})});
    const j=await r.json().catch(()=>({}));
    if(j && j.ok===false){ toast('⚠ '+(apiErrText(j)||onlT().error), false); return; }
    await loadOnline();
  }catch(e){ toast('⚠ '+e, false); }
}
let mailItems=[];
let _lastMailNew=null;
let _favTimer=null, _titleTimer=null, _alertCount=0, _favTick=0;
function _favFrame(phase){
  const c = phase%2 ? '%2310b981' : '%23f59e0b';
  const r = phase%2 ? 15 : 11;
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="%230b0c0e"/><path d="M9.4 7.5h11.3v31.9h30.6v11.3H9.4z" fill="%23f2f2f2"/><circle cx="50" cy="14" r="'+r+'" fill="'+c+'" stroke="%230b0c0e" stroke-width="3"/><circle cx="50" cy="14" r="22" fill="none" stroke="'+c+'" stroke-width="2" opacity=".5"/></svg>';
}
function _favLinks(){ return Array.from(document.querySelectorAll('link[rel~="icon"]')); }
function setDefaultFavicon(){
  const urls=['/app-icon-32.png?v=5','/app-icon.svg?v=5','/app-icon-192.png?v=5','/app-icon-180.png?v=5'];
  _favLinks().forEach((l,i)=>{ try{ l.type=(i===1?'image/svg+xml':'image/png'); l.href=urls[i]||urls[0]; }catch(e){} });
  window._origFavicons=null;
}
function _paintFavicon(phase){
  const href='data:image/svg+xml,'+_favFrame(phase);
  _favLinks().forEach(l=>{ try{ l.type='image/svg+xml'; l.href=href; }catch(e){} });
}
function setFaviconBadge(show){
  const links=_favLinks(); if(!links.length) return;
  if(!window._origFavicons) window._origFavicons=links.map(l=>({el:l,href:l.href,type:l.type}));
  if(!show){
    clearInterval(_favTimer); clearInterval(_titleTimer);
    _favTimer=null; _titleTimer=null;
    (window._origFavicons||[]).forEach(o=>{ try{ o.el.type=o.type; o.el.href=o.href; }catch(e){} });
    return;
  }
  if(_favTimer) return;
  _favTick=0; _paintFavicon(0);
  _favTimer=setInterval(()=>{ _favTick++; _paintFavicon(_favTick); }, 450);
  const nm=window._appName||'Ledger';
  _titleTimer=setInterval(()=>{
    document.title = (document.title.indexOf('🔔')>=0)
      ? '('+_alertCount+') '+nm
      : '('+_alertCount+') 🔔 '+nm;
  }, 1000);
}
let _audioCtx=null;
function _ensureAudio(){
  try{
    if(!_audioCtx) _audioCtx=new (window.AudioContext||window.webkitAudioContext)();
    if(_audioCtx.state==='suspended') _audioCtx.resume();
    return _audioCtx;
  }catch(e){ return null; }
}
function playOrderSound(){
  try{
    if(g('orderSound') && !g('orderSound').checked) return;
    const ctx=_ensureAudio(); if(!ctx) return;
    const play=()=>{
      const now=ctx.currentTime;
      [[0,660],[0.18,880],[0.36,1320]].forEach(step=>{
        const o=ctx.createOscillator(), gain=ctx.createGain();
        o.type='triangle'; o.frequency.value=step[1];
        gain.gain.setValueAtTime(0.001,now+step[0]);
        gain.gain.exponentialRampToValueAtTime(0.55,now+step[0]+0.02);
        gain.gain.exponentialRampToValueAtTime(0.001,now+step[0]+0.20);
        o.connect(gain).connect(ctx.destination); o.start(now+step[0]); o.stop(now+step[0]+0.22);
      });
    };
    if(ctx.state==='suspended') ctx.resume().then(play).catch(()=>{});
    else play();
  }catch(e){}
}
function updateOrderNotifyUI(){
  const b=g('orderNotifyBtn'); if(!b || !('Notification' in window)) return;
  if(Notification.permission==='granted'){ b.innerHTML='🔔 <span>'+t('order.enabled')+'</span>'; b.style.opacity='.85'; }
  else if(Notification.permission==='denied'){ b.innerHTML='🔕 <span>'+t('order.blocked')+'</span>'; b.style.opacity='.6'; }
  else { b.innerHTML='🔔 <span>'+t('order.notify')+'</span>'; }
}
async function enableOrderNotifications(){
  if(!('Notification' in window)){ toast('⚠ Браузер не підтримує Notification', false); return; }
  _ensureAudio();
  try{
    const p=await Notification.requestPermission();
    updateOrderNotifyUI();
    playOrderSound();
    toast(p==='granted'?('🔔 '+t('order.granted')):('⚠ '+t('order.permissionDenied')), p==='granted');
  }catch(e){ toast('⚠ '+e, false); }
}
function orderNotify(n){
  try{
    if(Notification.permission==='granted'){
      const note=new Notification('🔔 '+t('order.new'), {body:n+' · '+(window._appName||'Ledger'), icon:'/icon-192.png', tag:'ledger-orders', requireInteraction:true});
      note.onclick=()=>{ try{ window.focus(); goOrders(); note.close(); }catch(e){} };
    }
  }catch(e){}
  playOrderSound();
}
function notifyNewOrder(n){
  const mark=g('brandMark'); if(mark) mark.classList.add('order-alert');
  _alertCount=n;
  document.title='('+n+') '+(window._appName||'Ledger');
  setFaviconBadge(true);
  const b=g('orderBanner'); if(b){ b.style.display='flex'; const bt=g('orderBannerText'); if(bt) bt.textContent=t('order.new')+': '+n; }
  orderNotify(n);
  toast('🔔 '+t('order.new')+': '+n);
}
function goOrders(){
  const tab=tabEl('mail');
  if(tab) tab.click();
}
function clearOrderAlert(){
  const mark=g('brandMark'); if(mark) mark.classList.remove('order-alert');
  document.title=(window._appName||'Ledger');
  setFaviconBadge(false);
  const b=g('orderBanner'); if(b) b.style.display='none';
}
// 🏮 Taobao
let tbItems = [], tbGame = '', tbSeg = '', tbSort = 'price', tbRegion = '';
let tbSummaryByGame = {};
let tbShowAll = false;

async function tbCart(href, val){
  try{
    const d = await fetch('/api/taobao/mark', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({href: href, cart: val})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbCartClear(){
  if(!confirm(t('tb.clearCartConfirm'))) return;
  await fetch('/api/taobao/cart-clear', {method:'POST'}).then(r => r.json());
  loadTaobao();
}

async function tbAddManual(){
  const href = prompt(t('tb.manualLink')+':', '');
  if(!href) return;
  const title = prompt(t('tb.manualTitle')+':', '') || (LANG==='ru'?'Ручной лот':LANG==='en'?'Manual lot':'Ручний лот');
  const price = prompt(t('tb.manualPrice')+':', '');
  if(price === null) return;
  const cny = parseFloat(String(price).replace(',', '.')) || 0;
  if(cny <= 0){ toast(t('tb.pricePositive'), false); return; }
  const card = confirm(t('tb.cardQuestion'));
  const opts = prompt(t('tb.optionsQuestion'), '0');
  try{
    const d = await fetch('/api/taobao/manual', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({href: href, title: title, price_cny: cny,
                            card_pay: card, options: parseInt(opts, 10) || 0})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    toast(t('tb.added'));
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbMark(href, val){
  try{
    const d = await fetch('/api/taobao/mark', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({href: href, card_pay: val})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    toast(val ? t('tb.markedCard') : t('tb.cardRemoved'));
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbMarkOpts(href, cur){
  const v = prompt(t('tb.optionsQuestion'), cur || '');
  if(v === null) return;
  const n = Math.max(0, parseInt(v, 10) || 0);
  try{
    const d = await fetch('/api/taobao/mark', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({href: href, options: n})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    toast(t('tb.options')+': '+n);
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbEnrich(){
  if(!confirm(t('tb.checkConfirm'))) return;
  try{
    const d = await fetch('/api/taobao/enrich-request', {method:'POST'}).then(r => r.json());
    toast(d.ok ? '💳 Перевірка запущена — стежте за смугою прогресу' : '⚠ ' + (d.error||'помилка'), !!d.ok);
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbSaveMin(){
  const v = parseFloat(g('tbMinCny') && g('tbMinCny').value);
  if(isNaN(v)) return;
  try{
    await fetch('/api/settings/save', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({taobao_min_cny: v})});
    toast('✅ Мінімальна ціна ¥' + v + ' — нові лоти нижче не зберігаються');
  }catch(e){ toast('⚠ ' + e, false); }
}

async function tbRequest(){
  if(!tbSelectedGames().length){ toast('⚠ ' + t('tb.needGame'), false); return; }
  if(!confirm(t('tb.collectConfirm'))) return;
  try{
    let d = await fetch('/api/taobao/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({games:tbSelectedGames()})}).then(r=>r.json());
    if(!d.ok && d.error === 'зарано'){
      if(!confirm(t('tb.collectCooldown').replace('%s', Math.round((d.next_in||0)/60)))) return;
      d = await fetch('/api/taobao/request',{method:'POST',headers:{'Content-Type':'application/json'},
                                            body:JSON.stringify({force:true,games:tbSelectedGames()})}).then(r=>r.json());
    }
    if(d.ok) toast('⏳ ' + (d.message || 'запит надіслано'));
    else toast('⚠ ' + (d.message || d.error || 'помилка'), false);
    loadTaobao();
  }catch(e){ toast('⚠ ' + e, false); }
}

let tbGamesAll=[], tbSel=[];
try{ tbSel=JSON.parse(localStorage.getItem('tbSel')||'[]'); }catch(e){ tbSel=[]; }
function tbSelectedGames(){
  if(!tbGamesAll.length) return [];
  if(tbSel.length && tbSel[0]==='__none__') return [];
  if(!tbSel.length) return tbGamesAll.map(function(x){ return x.name; });
  return tbGamesAll.filter(function(x){ return tbSel.indexOf(x.name)>=0; }).map(function(x){ return x.name; });
}
function tbSaveSel(){ try{ localStorage.setItem('tbSel', JSON.stringify(tbSel)); }catch(e){} }
function tbRenderGames(games){
  tbGamesAll = games || [];
  const box=g('tbGameList'); if(!box) return;
  const none = tbSel.length && tbSel[0]==='__none__';
  tbSel = tbSel.filter(function(n){ return n==='__none__' || tbGamesAll.some(function(x){ return x.name===n; }); });
  const escA=function(t){ return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); };
  const sumBy = (typeof tbSummaryByGame!=='undefined') ? tbSummaryByGame : {};
  box.innerHTML = tbGamesAll.map(function(x){
    const on = none ? false : (!tbSel.length || tbSel.indexOf(x.name)>=0);
    const lots = (tbItems||[]).filter(function(i){ return i.game===x.name; });
    let minCny = 0;
    lots.forEach(function(i){ const v=Number(i.price_cny||0); if(v>0 && (!minCny || v<minCny)) minCny=v; });
    const sm = sumBy[x.name] || null;
    const sup = sm && sm.sup_min ? Number(sm.sup_min) : 0;
    // minCny — юані, sup — USD: порівнювати напряму можна лише після конверсії
    const _fx = Number(window._tbUsdCny) > 0 ? Number(window._tbUsdCny) : 7.2;
    const tbMinUsd = sm && Number(sm.tb_min) > 0 ? Number(sm.tb_min) : (minCny > 0 ? minCny / _fx : 0);
    const ratio = (tbMinUsd>0 && sup>0) ? (sup/tbMinUsd) : 0;
    const priceTxt = minCny>0 ? '¥'+minCny.toFixed(2) : (sm && sm.tb_min ? '¥'+Number(sm.tb_min).toFixed(2) : '—');
    const meta = (sup>0 ? 'постачальник $'+sup.toFixed(2)+' · ×'+(ratio?ratio.toFixed(1):'—') : lots.length+' лотів');
    const badge = x.custom ? '<span class="tb-badge blue">своя</span>'
      : (sup>0 ? '<span class="tb-badge blue">від $'+sup.toFixed(2)+'</span>' : '<span class="tb-badge">'+(x.queries||[]).length+' кат.</span>');
    return '<div class="tb-gcard'+(on?' on':'')+'" data-tbgame="'+escA(x.name)+'">'
      + badge
      + '<div class="tb-pickrow"><input type="checkbox" '+(on?'checked':'')+' '+actAttr("tbPick",[x.name,{tok:"@checked"}],"change")+'>'
      + '<span class="tb-gname">'+escA(x.name)+'</span></div>'
      + '<div class="tb-gprice">'+priceTxt+(ratio? '<small>×'+ratio.toFixed(1)+'</small>':'')+'</div>'
      + '<div class="tb-gmeta">'+meta+'</div>'
      + '<div class="tb-gactions">'
      +   '<button class="btn" data-tbfilter="'+escA(x.name)+'">🛒 Лоти</button>'
      +   '<button class="btn" data-tbrm2="'+escA(x.name)+'">↗</button>'
      + '</div></div>';
  }).join('');
  box.querySelectorAll('[data-tbfilter]').forEach(function(el){
    el.addEventListener('click', function(ev){ ev.preventDefault(); tbGame=el.getAttribute('data-tbfilter'); const sel=g('tbGame'); if(sel) sel.value=tbGame; renderTaobao(); });
  });
  box.querySelectorAll('[data-tbrm2]').forEach(function(el){
    el.addEventListener('click', function(ev){ ev.preventDefault(); ev.stopPropagation();
      if(!confirm(LANG==='ru'?'Удалить игру из списка сканирования?':LANG==='en'?'Remove this game from the scan list?':'Видалити гру зі списку сканування?')) return;
      tbRemoveGame(el.getAttribute('data-tbrm2')); });
  });
  const active = tbGamesAll.filter(function(x){ return none ? false : (!tbSel.length || tbSel.indexOf(x.name)>=0); });
  const cnt = g('tbGamesCount');
  if(cnt) cnt.textContent = active.length+' / '+tbGamesAll.length+' · '+active.reduce(function(a,x){ return a+(x.queries||[]).length; },0)+' '+t('tb.cats');
  const all = g('tbAllGames'); if(all) all.checked = !none && !tbSel.length;
  tbRenderChips();
}
function tbRenderChips(){
  const box = g('tbChips'); if(!box) return;
  const none = tbSel.length && tbSel[0]==='__none__';
  const sel = tbGamesAll.filter(function(x){ return none ? false : (!tbSel.length || tbSel.indexOf(x.name)>=0); });
  if(!sel.length){ box.innerHTML = '<span class="tb-chip">'+t('tb.selNoneHint')+'</span>'; return; }
  const head = sel.slice(0, 8).map(function(x){ return '<span class="tb-chip on">'+esc(x.name)+' ×</span>'; }).join('');
  const more = sel.length > 8 ? '<span class="tb-chip more">+'+(sel.length-8)+' '+t('tb.more')+'</span>' : '';
  box.innerHTML = head + more + '<span class="tb-chip" style="border-style:dashed;cursor:pointer" '+actAttr("tbFocusAdd")+'>＋ '+t('tb.gameAdd')+'</span>';
}
function tbRenderKpis(d){
  const box = g('tbKpis'); if(!box) return;
  const cart = (d && d.cart) || {};
  const rate = d && d.usd_cny ? '¥'+Number(d.usd_cny).toFixed(4) : '—';
  const up = d && d.ts ? Math.max(0, Math.round((Date.now()/1000 - d.ts)/60))+' '+t('tb.min') : '—';
  const online = d && d.agent_online
    ? '<b style="color:var(--gr)">'+t('tb.online')+'</b>'
    : '<b style="color:var(--rd)">'+t('tb.offline')+'</b>';
  box.innerHTML =
      '<div class="tb-kpi"><span>'+t('tb.kpiLots')+'</span><b>'+(tbItems.length||0)+'</b></div>'
    + '<div class="tb-kpi"><span>'+t('tb.kpiGames')+'</span><b>'+tbGamesAll.length+'</b></div>'
    + '<div class="tb-kpi"><span>'+t('tb.kpiRate')+'</span><b>'+rate+'</b></div>'
    + '<div class="tb-kpi"><span>'+t('tb.kpiUpd')+'</span><b>'+up+'</b></div>'
    + '<div class="tb-kpi"><span>'+t('tb.kpiAgent')+'</span>'+online+'</div>'
    + '<div class="tb-kpi"><span>'+t('tb.kpiCart')+'</span><b style="color:var(--gr)">'+(cart.count||0)+'</b></div>';
}
function tbFocusAdd(){
  const row = g('tbAddRow'); if(!row) return;
  row.style.display = 'flex';
  const n = g('tbGameName'); if(n) n.focus();
}
function tbPick(name,on){
  if(tbSel.length && tbSel[0]==='__none__'){
    if(on){ tbSel = [name]; } else { tbSaveSel(); tbRenderGames(tbGamesAll); return; }
  } else if(on){
    if(tbSel.indexOf(name)<0) tbSel.push(name);
  } else {
    if(!tbSel.length) tbSel = tbGamesAll.map(function(x){ return x.name; });
    tbSel = tbSel.filter(function(n){ return n!==name; });
    if(!tbSel.length) tbSel = ['__none__'];
  }
  if(tbSel.length===tbGamesAll.length) tbSel=[];
  tbSaveSel(); tbRenderGames(tbGamesAll);
}
function tbToggleAll(on){ tbSel = on ? [] : ['__none__']; tbSaveSel(); tbRenderGames(tbGamesAll); }
async function tbAddGame(){
  const n=g('tbGameName'), q=g('tbGameQuery'); if(!n||!q) return;
  const name=n.value.trim(), query=q.value.trim();
  if(!name||!query){ toast(t('tb.gameNeed'),false); return; }
  try{
    const d = await fetch('/api/taobao/games',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'add',name:name,query:query})}).then(r=>r.json());
    if(d.ok){ n.value=''; q.value=''; tbRenderGames(d.games||[]); toast('✅ '+t('tb.gameAdded')); } else toast('⚠ '+(d.error||'error'),false);
  }catch(e){ toast('⚠ '+e,false); }
}
async function tbRemoveGame(name){
  try{
    const d = await fetch('/api/taobao/games',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'remove',name:name})}).then(r=>r.json());
    if(d.ok){ tbSel=tbSel.filter(function(x){ return x!==name; }); tbSaveSel(); tbRenderGames(d.games||[]); }
  }catch(e){}
}
async function loadTaobao(statusOnly){
  const el = g('tbList'); if(!el) return;
  if(!statusOnly) el.innerHTML = '<div class="none">'+t('loading')+'</div>';
  try{
    const d = await fetch('/api/taobao').then(r => r.json());
    tbItems = d.items || [];
    try{ window._tbUsdCny = d.usd_cny; tbRenderGames(d.games || []); }catch(e){}
    try{ tbRenderKpis(d); }catch(e){}
    const ci = g('tbCartInfo');
    if(ci){
      const c = d.cart || {};
      if(c.count){
        ci.innerHTML = '🛒 <b>'+t('tb.cart')+': ' + c.count + ' ' + plural(c.count,'lots') + '</b> · ¥' + Number(c.cny || 0).toFixed(2)
          + ' · $' + Number(c.usd || 0).toFixed(2)
          + ' · <span style="color:var(--yw)">' + t('tb.cardWithMiddleman') + ' $' + Number(c.landed || 0).toFixed(2) + '</span>'
          + ' <button class="btn" style="font-size:10px;padding:2px 8px" '+actAttr("tbCartClear")+'>'+t('tb.clear')+'</button>';
      } else {
        ci.innerHTML = '<span style="color:var(--mu)">🛒 '+t('tb.cartEmpty')+'</span>';
      }
    }
    const ei = g('tbEnrichInfo');
    if(ei){
      const el2 = d.enrich_last || {};
      if(el2.ts){
        const mins = Math.max(0, Math.round((Date.now()/1000 - el2.ts) / 60));
        let tx = (LANG==='ru'?'💳 Проверка оплаты: ':(LANG==='en'?'💳 Payment check: ':'💳 Перевірка оплати: '))
              + (el2.checked || 0) + ' ' + (LANG==='ru'?'лотов сохранено из ':LANG==='en'?'lots saved from ':'лотів збережено з ') + (el2.requested || 0)
              + ' ' + (LANG==='ru'?'проверенных':LANG==='en'?'checked':'перевірених') + ' · ' + mins + ' ' + (LANG==='ru'?'мин назад':LANG==='en'?'min ago':'хв тому');
        if(el2.blocked > 0){
          tx += ' · <span style="color:var(--yw)">' + el2.blocked + (LANG==='ru'?' страниц требовали входа в Taobao':LANG==='en'?' pages required Taobao sign-in':' сторінок вимагали входу в Taobao') + '</span>';
        }
        ei.innerHTML = tx;
      } else {
        ei.innerHTML = '💳 '+t('tb.notChecked');
      }
    }
    if(g('tbMinCny') && d.min_cny != null && document.activeElement !== g('tbMinCny')){
      g('tbMinCny').value = d.min_cny;
    }
    const st = g('tbStatus');
    const agoTxt = d.agent_ago == null ? ''
      : (d.agent_ago < 120 ? ' · ' + d.agent_ago + (LANG==='ru'?' с назад':LANG==='en'?' s ago':' с тому') : ' · ' + Math.round(d.agent_ago/60) + (LANG==='ru'?' мин назад':LANG==='en'?' min ago':' хв тому'));
    const agentTxt = d.agent_online
      ? '<span style="color:var(--gr)">🤖 '+(LANG==='ru'?'онлайн':LANG==='en'?'online':'онлайн') + agoTxt + '</span>'
      : '<span style="color:var(--rd)">🤖 '+(LANG==='ru'?'офлайн':LANG==='en'?'offline':'офлайн') + agoTxt + '</span>';
    if(st) st.innerHTML = (tbItems.length
      ? ((LANG==='ru'?'лотов: ':LANG==='en'?'lots: ':'лотів: ') + tbItems.length + ' · '+(LANG==='ru'?'обновлено ':LANG==='en'?'updated ':'оновлено ') + (d.ts ? Math.round((Date.now()/1000 - d.ts)/60) + (LANG==='ru'?' мин назад':LANG==='en'?' min ago':' хв тому') : '—') + ' · '+(LANG==='ru'?'курс':LANG==='en'?'rate':'курс')+' ¥' + d.usd_cny + '/$')
      : (!GT_PAID
          ? (LANG==='ru'?'автоматизация доступна в платной версии':LANG==='en'?'automation is available in the paid version':'автоматизація доступна в платній версії')
          : (LANG==='ru'?'данных ещё нет — нажмите «Собрать сейчас»':LANG==='en'?'no data yet — press “Collect now”':'даних ще немає — натисніть «Зібрати зараз»')))
      + ' · ' + agentTxt
      + (d.next_in ? ' · '+(LANG==='ru'?'следующий сбор через ':LANG==='en'?'next collection in ':'наступний збір через ') + Math.round(d.next_in/60) + (LANG==='ru'?' мин':LANG==='en'?' min':' хв') : '')
      + ' · '+(LANG==='ru'?'посредник':LANG==='en'?'middleman':'посередник')+' +' + Math.round((d.landed_pct||0)*100) + '%';

    // Смуга прогресу збору
    const pg = d.progress || {};
    const box = g('tbProgress');
    if(box){
      const active = pg.total > 0 && !pg.finished;
      box.style.display = active ? 'block' : 'none';
      if(active){
        const pct = Math.min(100, Math.round((pg.done || 0) / pg.total * 100));
        const pctEl = g('tbProgPct'), bar = g('tbProgBar'), txt = g('tbProgText');
        if(pctEl) pctEl.textContent = pct + '%';
        if(bar) bar.style.width = pct + '%';
        if(txt) txt.textContent = '📥 збір: ' + (pg.done||0) + '/' + pg.total
          + (pg.current ? ' · ' + pg.current : '')
          + (pg.found ? ' · у базі ' + pg.found : '');
      }
    }

    // Поки йде збір — оновлюємо ЛИШЕ статус (без перемальовування списку)
    const pending = (d.request && d.request > (d.last_run || 0)) || (pg.total > 0 && !pg.finished);
    if(pending){
      window._tbWasPending = true;
      clearTimeout(window._tbPoll);
      window._tbPoll = setTimeout(() => { loadTaobao(true); }, 5000);
    }else if(window._tbWasPending){
      window._tbWasPending = false;
      setTimeout(() => loadTaobao(), 300);   // збір завершився — оновлюємо список один раз
    }
    if(statusOnly) return;
    const sel = g('tbGame');
    if(sel){
      const games = [...new Set(tbItems.map(x => x.game).filter(Boolean))].sort();
      const cur = sel.value;
      sel.innerHTML = '<option value="" data-i18n="ta.allGames">Всі ігри</option>' + games.map(x => '<option value="' + esc(x) + '">' + esc(x) + '</option>').join('');
      sel.value = cur || '';
    }
    const sum = g('tbSummary');
    try{ tbSummaryByGame = {}; (d.summary||[]).forEach(function(r){ if(r && r.game) tbSummaryByGame[r.game]=r; }); }catch(e){}
    if(sum){
      sum.innerHTML = (d.summary || []).slice(0, 6).map(r => {
        const x = (r.tb_min > 0 && r.sup_min > 0) ? (r.sup_min / r.tb_min) : 0;
        const col = x >= 3 ? 'var(--gr)' : x >= 1.5 ? 'var(--yw)' : 'var(--mu)';
        return '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:9px 12px;min-width:190px">'
          + '<div style="font-size:12px;font-weight:700;margin-bottom:2px">' + esc(r.game) + '</div>'
          + '<div style="font-size:12px;color:var(--mu)">Taobao $' + Number(r.tb_min).toFixed(2) + ' · ' + t('tb.fromSupplier') + ' $' + Number(r.sup_min).toFixed(2) + '</div>'
          + '<div style="font-size:15px;font-weight:800;color:' + col + '">×' + (x ? x.toFixed(1) : '—') + '</div></div>';
      }).join('');
    }
    const runs = (d.runs || []).slice(0, 5);
    if(g('tbRuns')) g('tbRuns').textContent = runs.length
      ? t('tb.lastRuns') + ': ' + runs.map(r => (r.game || r.query) + ' (' + r.found + ')').join(' · ') : '';
    renderTaobao();
  }catch(e){ el.innerHTML = '<div class="al err">⚠ ' + esc(String(e)) + '</div>'; }
}

function tbSegBadge(s){
  const m = {starter: [t('s.starter'), 'var(--a3)'], developed: [t('s.developed'), 'var(--a1)'],
             endgame: [t('s.endgame'), 'var(--yw)'], other: ['—', 'var(--mu)']};
  const v = m[s] || m.other;
  return '<span style="font-size:11px;font-weight:700;color:' + v[1] + '">' + v[0] + '</span>';
}

// Дії Taobao-лота: події вішаються через addEventListener на контейнер,
// а href/значення передаються через data-*, щоб дані з лотів ніколи не ставали
// inline-JS (esc() у onclick розкодовується парсером HTML і давав stored XSS).
function tbWire(el){
  if(!el || el._tbWired) return;
  el._tbWired = true;
  el.addEventListener('click', function(ev){
    const btn = ev.target && ev.target.closest ? ev.target.closest('button[data-tb-act]') : null;
    if(!btn || !el.contains(btn)) return;
    ev.preventDefault();
    const href = btn.getAttribute('data-href') || '';
    const val  = btn.getAttribute('data-val') || '';
    const act  = btn.getAttribute('data-tb-act');
    if(!href) return;
    if(act === 'mark') tbMark(href, val === '1');
    else if(act === 'opts') tbMarkOpts(href, parseInt(val, 10) || 0);
    else if(act === 'cart') tbCart(href, val === '1');
  });
}
function renderTaobao(){
  const el = g('tbList'); if(!el) return;
  tbWire(el);
  let list = tbItems.slice();
  if(tbGame) list = list.filter(x => x.game === tbGame);
  if(tbSeg) list = list.filter(x => x.segment === tbSeg);
  if(tbRegion) list = list.filter(x => x.region === tbRegion);
  const q = ((g('tbQ') && g('tbQ').value) || '').toLowerCase().trim();
  if(q) list = list.filter(x => ((x.title_en || '') + ' ' + (x.title_cn || '')).toLowerCase().includes(q));
  if(tbSort === 'card') list = list.filter(x => x.card_pay);
  if(tbSort === 'variant') list = list.filter(x => (x.options || 0) > 1);
  list.sort((a, b) => {
    if(tbSort === 'variant') return (b.options || 0) - (a.options || 0);
    if(tbSort === 'card') return (b.options || 0) - (a.options || 0);
    if(tbSort === 'exp') return (b.price_cny || 0) - (a.price_cny || 0);
    return (a.price_cny || 0) - (b.price_cny || 0);
  });
  if(!list.length){ el.innerHTML = '<div class="none">'+t('sup.none')+'</div>'; return; }
  el.innerHTML = '<table class="sup-table"><thead><tr><th>'+t('tbth.lot')+'</th><th>'+t('tbth.price')+'</th><th>≈USD</th><th>'+t('tbth.withAgent')+'</th><th>'+t('tbth.atSup')+'</th><th>'+t('tbth.diff')+'</th><th>'+t('tb.type')+'</th><th></th></tr></thead><tbody>'
    + (tbShowAll ? list : list.slice(0, 60)).map(x => {
        const sup = x.sup
          ? '<b>$' + Number(x.sup.min).toFixed(2) + '</b><div style="font-size:11px;color:var(--mu)">'+(LANG==='ru'?'медиана':LANG==='en'?'median':'медіана')+' $' + Number(x.sup.median).toFixed(2) + ' · ' + x.sup.n + ' ' + (LANG==='ru'?'лотов':LANG==='en'?'lots':'лотів')+'</div>'
          : '<span style="color:var(--mu)">—</span>';
        let diff = '<span style="color:var(--mu)">—</span>';
        if(x.sup && x.diff_usd != null){
          const good = x.diff_usd > 0;
          diff = '<b style="color:' + (good ? 'var(--gr)' : 'var(--rd)') + '">' + (good ? '×' + (x.diff_x || 0).toFixed(1) : (LANG==='ru'?'дороже':LANG==='en'?'more expensive':'дорожче')) + '</b>'
               + '<div style="font-size:11px;color:' + (good ? 'var(--gr)' : 'var(--rd)') + '">' + (good ? '+' : '') + '$' + Number(x.diff_usd).toFixed(2) + '</div>';
        }
        const _rawHref = String(x.href == null ? '' : x.href);
        const _href = safeLinkUrl(_rawHref);   // лише http(s) для <a href>
        const _pay  = !!x.card_pay;
        const _cart = !!x.cart;
        const _opts = Math.max(0, Number(x.options) || 0);
        return '<tr>'
        + '<td style="max-width:380px"><b>' + esc(x.title_en || x.title_cn || '') + '</b>'
        + '<div style="font-size:11px;color:var(--mu)">' + esc(x.title_cn || '') + '</div>'
        + '<div style="font-size:11px;color:var(--mu)">' + esc(x.game || '') + (x.sold ? ' · '+(LANG==='ru'?'продано':LANG==='en'?'sold':'продано')+' ' + esc(x.sold) : '')
        + (_pay ? ' <span title="' + esc(t('tb.cardPaid')) + '" style="color:var(--gr)">💳</span>' : '')
        + (_rawHref ? ' <button class="btn" style="padding:1px 6px;font-size:10px" data-tb-act="mark" data-val="' + (_pay ? '0' : '1') + '" data-href="' + esc(_rawHref) + '" title="' + esc(t('tb.markCard')) + '">💳</button>' : '')
        + (_rawHref ? ' <button class="btn" style="padding:1px 6px;font-size:10px" data-tb-act="opts" data-val="' + String(_opts) + '" data-href="' + esc(_rawHref) + '" title="' + esc(t('tb.markOpts')) + '">🎛</button>' : '')
        + (_rawHref ? ' <button class="btn" style="padding:1px 6px;font-size:10px;' + (_cart ? 'background:var(--a1);color:#000' : '') + '" data-tb-act="cart" data-val="' + (_cart ? '0' : '1') + '" data-href="' + esc(_rawHref) + '" title="' + esc(t('tb.inCart')) + '">🛒</button>' : '')
        + (_opts > 1 ? ' <span title="' + esc(t('tb.variantBadge')) + '" style="color:var(--a3)">🎛 ' + _opts + '</span>' : '')
        + '</div></td>'
        + '<td style="color:var(--gr);font-weight:700">¥' + Number(x.price_cny || 0).toFixed(2) + '</td>'
        + '<td>$' + Number(x.price_usd || 0).toFixed(2) + '</td>'
        + '<td style="color:var(--yw)">$' + Number(x.landed_usd || 0).toFixed(2) + '</td>'
        + '<td>' + sup + '</td>'
        + '<td>' + diff + '</td>'
        + '<td>' + tbSegBadge(x.segment) + '</td>'
        + '<td>' + (_href ? '<a class="ilnk" href="' + esc(_href) + '" target="_blank" rel="noopener">↗</a>' : '<span style="color:var(--mu)">—</span>') + '</td></tr>';
      }).join('')
    + '</tbody></table>'
    + (list.length > 60 && !tbShowAll ? '<div style="padding:12px;text-align:center"><button class="btn" '+actAttr("tbShowAllNow")+'>' + t('tb.showAll') + ' (' + list.length + ')</button></div>' : '');
}

// 📦 Склад
let invItems = [];

async function loadInventory(){
  const el = g('invList'); if(!el) return;
  el.innerHTML = '<div class="none">'+t('loading')+'</div>';
  try{
    const d = await fetch('/api/inventory').then(r => r.json());
    invItems = d.items || [];
    const card = (k, v, c) => '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:10px 14px;min-width:130px">'
      + '<div style="font-size:11px;color:var(--mu)">' + k + '</div>'
      + '<div style="font-size:18px;font-weight:800;color:' + (c || 'var(--tx)') + '">' + v + '</div></div>';
    const _L = {uk:{a:'На складі',b:'Заморожено',c:'Продано',d:'Витрачено всього'},
                en:{a:'In stock',b:'Frozen',c:'Sold',d:'Total spent'},
                ru:{a:'На складе',b:'Заморожено',c:'Продано',d:'Потрачено всего'}}[LANG] || {a:'In stock',b:'Frozen',c:'Sold',d:'Total spent'};
    if(g('invSummary')) g('invSummary').innerHTML =
      card(_L.a, d.in_stock || 0) +
      card(_L.b, '$' + Number(d.frozen || 0).toFixed(2), 'var(--yw)') +
      card(_L.c, d.sold || 0, 'var(--gr)') +
      card(_L.d, '$' + Number(d.cost_total || 0).toFixed(2));
    if(g('invAging')){
      const ag=d.aging||{};
      const _A={uk:{a:'7+ днів',b:'30+ днів',c:'60+ днів',d:'90+ днів',e:'Частка продажів',f:'Сер. днів продажу'},
                en:{a:'7+ days',b:'30+ days',c:'60+ days',d:'90+ days',e:'Sell-through',f:'Avg days to sell'},
                ru:{a:'7+ дней',b:'30+ дней',c:'60+ дней',d:'90+ дней',e:'Доля продаж',f:'Ср. дней продажи'}}[LANG] || {a:'7+ days',b:'30+ days',c:'60+ days',d:'90+ days',e:'Sell-through',f:'Avg days to sell'};
      const cell=(k,v,c)=>'<div style="background:var(--card2);border:1px solid var(--brd);border-radius:9px;padding:8px 11px;min-width:105px"><div style="font-size:10px;color:var(--mu)">'+k+'</div><div style="font-size:15px;font-weight:800;color:'+(c||'var(--tx)')+'">'+v+'</div></div>';
      g('invAging').innerHTML =
        cell(_A.a, (ag['7']?.count||0)+' · '+locMoney(ag['7']?.value||0), 'var(--yw)') +
        cell(_A.b, (ag['30']?.count||0)+' · '+locMoney(ag['30']?.value||0), 'var(--yw)') +
        cell(_A.c, (ag['60']?.count||0)+' · '+locMoney(ag['60']?.value||0), 'var(--rd)') +
        cell(_A.d, (ag['90']?.count||0)+' · '+locMoney(ag['90']?.value||0), 'var(--rd)') +
        cell(_A.e, Number(d.sell_through||0).toFixed(1)+'%', 'var(--gr)') +
        cell(_A.f, d.avg_sold_days==null?'—':d.avg_sold_days, 'var(--mu)');
    }
    if(g('invOld')){
      if((d.old_count || 0) > 0){
        const _oldTxt = LANG==='ru'?'(куплены 30+ дней назад)':LANG==='en'?'(bought 30+ days ago)':'(куплені 30+ днів тому)';
        g('invOld').innerHTML = '🧊 <b>'+t('inv.dead')+':</b> ' + d.old_count + ' ' + locMoney(d.old_value)
          + ' ' + _oldTxt + ' · ' + t('inv.oldest') + ' ' + (d.oldest_days || 0) + ' ' + (LANG==='ru'?'дней':LANG==='en'?'days':'днів');
      } else {
        g('invOld').innerHTML = '<span style="color:var(--mu)">🧊 '+t('inv.noDead')+'</span>'
          + ((d.oldest_days || 0) ? ' · '+t('inv.oldest')+' ' + d.oldest_days + ' ' + (LANG==='ru'?'дней':LANG==='en'?'days':'днів') : '');
      }
    }
    renderInventory();
  }catch(e){ el.innerHTML = '<div class="al err">⚠ ' + esc(String(e)) + '</div>'; }
}

function renderInventory(){
  const el = g('invList'); if(!el) return;
  const f = (g('invFilter') && g('invFilter').value) || '';
  let list = invItems.slice();
  if(f) list = list.filter(x => x.status === f);
  if(!list.length){ el.innerHTML = '<div class="none">'+t('inv.empty')+'</div>'; return; }
  const badge = s => s === 'sold' ? '<span style="color:var(--gr);font-weight:700">'+t('inv.soldShort')+'</span>'
    : s === 'written_off' ? '<span style="color:var(--rd)">'+t('inv.offShort')+'</span>'
    : '<span style="color:var(--yw);font-weight:700">'+t('inv.inStockShort')+'</span>';
  el.innerHTML = '<div class="bub-wrap">' + list.slice().reverse().map(x => {
    const _ia=(d)=>'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+d+'"/></svg>';
    const acts = (x.status === 'in_stock' ? '<button class="bub-btn" '+actAttr("invSell",[x.id])+' title="'+esc(t('inv.actSell'))+'">'+_ia('M12 3v18M16.5 7.5a3.5 3.5 0 0 0-3.5-3H11a3 3 0 0 0 0 6h2a3 3 0 0 1 0 6h-2a3.5 3.5 0 0 1-3.5-3')+'</button>' : '')
      + (x.status !== 'sold' ? '<button class="bub-btn" '+actAttr("invStatus",[x.id,"sold"])+' title="'+esc(t('inv.actSold'))+'">'+_ia('M4 12l5 5L20 6')+'</button>' : '')
      + (x.status !== 'in_stock' ? '<button class="bub-btn" '+actAttr("invStatus",[x.id,"in_stock"])+' title="'+esc(t('inv.actReturn'))+'">'+_ia('M9 14L4 9l5-5M4 9h12a4 4 0 0 1 0 8h-2')+'</button>' : '')
      + '<button class="bub-btn" '+actAttr("invStatus",[x.id,"written_off"])+' title="'+esc(t('inv.actOff'))+'">'+_ia('M5 5l14 14M19 5L5 19')+'</button>'
      + '<button class="bub-btn del" '+actAttr("invDelete",[x.id])+' title="'+esc(t('inv.actDelete'))+'">'+_ia('M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3')+'</button>';
    return '<div class="bub">'
      + '<div class="bub-head">'
      + '<span class="bub-date">' + esc(fmtDate(x.date)) + '</span>'
      + (x.game ? '<span class="bub-chip">' + esc(x.game) + '</span>' : '')
      + '<span class="bub-title">' + esc(x.title || '') + '</span>'
      + '<div class="bub-acts">' + acts + '</div>'
      + '</div>'
      + '<div class="bub-stats">'
      + '<span class="bs">'+t('inv.costShort')+' <b style="color:var(--gr)">' + locMoney(x.cost) + '</b></span>'
      + '<span class="bs">'+t('inv.status')+' ' + badge(x.status) + '</span>'
      + (x.source ? '<span class="bs">'+t('inv.sourceShort')+' <b>' + esc(x.source) + '</b></span>' : '')
      + (x.has_account ? '<span class="bs">🔑 <b>' + esc(x.account_hint || 'дані') + '</b>'
          + '<button class="bub-btn" style="margin-left:8px" '+actAttr("openInvSecret",[x.id])+'>'+t('show')+'</button></span>' : '')
      + '</div></div>';
  }).join('') + '</div>';
}

function lotsCsv(source){
  const m = (g('lotMarkup') && g('lotMarkup').value) || '30';
  window.location = '/api/lots/export?source=' + encodeURIComponent(source)
    + '&markup=' + encodeURIComponent(m) + '&limit=100';
  toast('⬇ CSV лотів (' + source + ', націнка ' + m + '%)');
}

async function invAdd(){
  const title = (g('invTitle').value || '').trim();
  const cost = Number(g('invCost').value) || 0;
  if(!title){ toast(t('inv.enterName'), false); return; }
  try{
    const d = await fetch('/api/inventory/add', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({title, game: g('invGame').value, cost,
        source: g('invSource').value,
        account: (g('invAccount') && g('invAccount').value) || ''})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (apiErrText(d) || ''), false); return; }
    toast(t('inv.added'));
    g('invTitle').value = ''; g('invCost').value = '0';
    if(g('invGame')) g('invGame').value = '';
    if(g('invSource')) g('invSource').value = '';
    if(g('invAccount')) g('invAccount').value = '';
    loadInventory();
  }catch(e){ toast('⚠ ' + e, false); }
}

function invSell(id){
  const x = (invItems||[]).find(i=>String(i.id)===String(id));
  if(!x){ toast('⚠ ' + t('inv.empty'), false); return; }
  _invSellId = x.id;
  const tab = tabEl('tracker');
  if(tab) sw('tracker', tab);
  g('plTitle').value = x.title || '';
  g('plBuy').value = Number(x.cost||0).toFixed(2);
  g('plSell').value = '';
  g('plExpenses').value = '0';
  g('plDate').value = todayLocal();
  // собівартість складу зберігається в USD: не підставляємо локальну валюту/курс
  g('plCur').value = 'USD';
  g('plFx').value = '1';
  g('invSellText').textContent = (x.title||'') + ' · $' + Number(x.cost||0).toFixed(2);
  g('invSellBanner').style.display = 'flex';
  plPlatPick(g('plPlatform')?.value || 'zeusx');
  window.scrollTo({top:0,behavior:'smooth'});
  setTimeout(()=>{ try{ g('plSell').focus(); }catch(e){} }, 250);
}
function clearInvSell(){
  _invSellId = null;
  if(g('invSellBanner')) g('invSellBanner').style.display = 'none';
  if(g('plTitle')) g('plTitle').value = '';
  if(g('plBuy')) g('plBuy').value = '';
  if(g('plSell')) g('plSell').value = '';
  if(g('plExpenses')) g('plExpenses').value = '0';
  updateFeePreview();
}
async function markInvSold(id){
  try{
    await fetch('/api/inventory/status',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id,status:'sold'})});
  }catch(e){}
  _invSellId = null;
  if(g('invSellBanner')) g('invSellBanner').style.display = 'none';
  if(typeof loadInventory === 'function'){ loadInventory().catch(()=>{}); }
}

async function invStatus(id, status){
  try{
    const d = await fetch('/api/inventory/status', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id, status})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (apiErrText(d) || ''), false); return; }
    toast(status === 'sold' ? t('inv.soldToast') : (status === 'written_off' ? t('inv.offToast') : t('inv.returnToast')));
    loadInventory();
  }catch(e){ toast('⚠ ' + e, false); }
}

let _invSecret = '';

async function openInvSecret(id){
  try{
    const d = await fetch('/api/inventory/secret?id=' + encodeURIComponent(id)).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (apiErrText(d) || ''), false); return; }
    _invSecret = d.account || t('inv.noAccount');
    g('invModalTitle').textContent = (d.game || '') + ' · ' + (d.title || '');
    g('invModalText').textContent = _invSecret;
    g('invModal').style.display = 'flex';
  }catch(e){ toast('⚠ ' + e, false); }
}
function closeInvSecret(){ g('invModal').style.display = 'none'; _invSecret = ''; }
function copyInvSecret(){
  navigator.clipboard.writeText(_invSecret)
    .then(() => toast(t('lot.copied')))
    .catch(() => toast('⚠ Буфер обміну недоступний', false));
}

async function invDelete(id){
  if(!confirm(t('inv.deleteConfirm'))) return;
  try{
    const d = await fetch('/api/inventory/delete', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id})}).then(r => r.json());
    toast(d.ok ? t('inv.deleted') : '⚠ ' + (d.error || ''), !!d.ok);
    loadInventory();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function loadReport(){
  const box = g('repBox'); if(!box) return;
  const m = (g('repMonth') && g('repMonth').value) || '';
  box.innerHTML = '<div class="none">'+t('rep.calculating')+'</div>';
  try{
    const d = await fetch('/api/report' + (m ? '?month=' + m : '')).then(r => r.json());
    if(!d.ok){ box.innerHTML = '<div class="al err">⚠ ' + esc(d.error || '') + '</div>'; return; }
    if(g('repMonth') && !g('repMonth').value) g('repMonth').value = d.month;
    if(g('repCsv')) g('repCsv').href = '/api/report/export?lang=' + encodeURIComponent(LANG) + (d.month ? '&month=' + d.month : '');
    if(g('repTaxRate') && d.tax) g('repTaxRate').value = d.tax.rate;
    const card = (k, v, c) => '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:10px 14px;min-width:140px">'
      + '<div style="font-size:11px;color:var(--mu)">' + k + '</div>'
      + '<div style="font-size:18px;font-weight:800;color:' + (c || 'var(--tx)') + '">' + v + '</div></div>';
    const s = d.sales || {};
    const sp = Number(s.profit || 0);
    box.innerHTML = '<div style="display:flex;gap:10px;flex-wrap:wrap">'
      + card(t('rep.count'), s.count || 0)
      + card(t('rep.revenue'), '$' + Number(s.revenue || 0).toFixed(2))
      + card(t('rep.fees'), '−$' + Number(s.fees || 0).toFixed(2), 'var(--rd)')
      + card(t('rep.cogs'), '$' + Number(s.cogs || 0).toFixed(2), 'var(--mu)')
      + card(t('rep.profit'), (sp>=0?'+':'') + '$' + sp.toFixed(2), sp >= 0 ? 'var(--gr)' : 'var(--rd)')
      + card(t('rep.purchases'), '$' + Number((d.purchases || {}).cost || 0).toFixed(2), 'var(--yw)')
      + card(t('rep.cash'), (s2 => (s2 >= 0 ? '' : '−') + '$' + Math.abs(s2).toFixed(2))(Number(d.cash || 0)),
             Number(d.cash || 0) >= 0 ? 'var(--gr)' : 'var(--rd)')
      + card(t('rep.stock'), '$' + Number((d.stock || {}).in_stock_value || 0).toFixed(2), 'var(--mu)')
      + '</div>'
      + '<div style="font-size:12px;color:var(--mu);margin-top:10px">'
      + t('rep.formula')
      + '</div>';
  }catch(e){ box.innerHTML = '<div class="al err">⚠ ' + esc(String(e)) + '</div>'; }
}

async function saveTaxRate(){
  try{
    const v=parseFloat(g('repTaxRate')?.value||0);
    const d=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tax_rate:Math.max(0,Math.min(50,v))})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast('✅ Податок: '+v+'%');
    loadReport();
  }catch(e){ toast('⚠ '+e, false); }
}

async function reportPdf(){
  const m=(g('repMonth')&&g('repMonth').value)||'';
  try{
    const d=await fetch('/api/report'+(m?'?month='+m:'')).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    const s=d.sales||{};
    const rows=[
      [t('rep.count'), s.count||0],
      [t('rep.revenue'), '$'+Number(s.revenue||0).toFixed(2)],
      [t('rep.fees'), '−$'+Number(s.fees||0).toFixed(2)],
      [t('rep.cogs'), '$'+Number(s.cogs||0).toFixed(2)],
      [t('rep.profit'), (Number(s.profit||0)>=0?'+':'')+'$'+Number(s.profit||0).toFixed(2)],
      [t('rep.purchases'), '$'+Number((d.purchases||{}).cost||0).toFixed(2)],
      [t('rep.cash'), (Number(d.cash||0)>=0?'':'−')+'$'+Math.abs(Number(d.cash||0)).toFixed(2)],
      [t('rep.stock'), '$'+Number((d.stock||{}).in_stock_value||0).toFixed(2)],
    ];
    const w=window.open('','_blank','width=900,height=700');
    if(!w){ toast('⚠ Дозволь спливаючі вікна для PDF', false); return; }
    const html='<!doctype html><html><head><meta charset="utf-8"><title>Ledger — '+esc(d.month||'')+'</title>'+
      '<style>body{font-family:system-ui,"Segoe UI",sans-serif;color:#111;margin:34px}h1{font-size:22px;margin:0 0 4px}'+
      '.sub{color:#666;font-size:12px;margin-bottom:22px}table{width:100%;border-collapse:collapse;margin-top:12px}'+
      'td{border-bottom:1px solid #ddd;padding:9px 6px;font-size:13px}td:last-child{text-align:right;font-weight:700}'+
      '.note{font-size:11px;color:#666;margin-top:20px;line-height:1.5}@media print{button{display:none}}</style></head><body>'+
      '<h1>Ledger — '+esc(d.month||'')+'</h1><div class="sub">'+new Date().toLocaleString()+'</div>'+
      '<table>'+rows.map(r=>'<tr><td>'+esc(r[0])+'</td><td>'+esc(String(r[1]))+'</td></tr>').join('')+'</table>'+
      '<h2 style="font-size:15px;margin:24px 0 6px">'+esc(t('rep.cashTax'))+'</h2><table>'+
        '<tr><td>Hold</td><td>$'+Number((d.cashflow||{}).hold||0).toFixed(2)+'</td></tr>'+
        '<tr><td>Available</td><td>$'+Number((d.cashflow||{}).available||0).toFixed(2)+'</td></tr>'+
        '<tr><td>Withdrawn</td><td>$'+Number((d.cashflow||{}).withdrawn||0).toFixed(2)+'</td></tr>'+
        '<tr><td>'+esc(t('rep.taxBase'))+'</td><td>$'+Number((d.tax||{}).base||0).toFixed(2)+'</td></tr>'+
        '<tr><td>'+esc(t('rep.taxRate'))+'</td><td>'+Number((d.tax||{}).rate||0).toFixed(1)+'%</td></tr>'+
        '<tr><td>'+esc(t('rep.taxEst'))+'</td><td>$'+Number((d.tax||{}).estimate||0).toFixed(2)+'</td></tr>'+
      '</table>'+
      ((d.items&&d.items.length)?('<h2 style="font-size:15px;margin:24px 0 6px">'+esc(t('rep.deals'))+'</h2><table><thead><tr><th style="text-align:left;font-size:11px;color:#666;border-bottom:1px solid #ccc">Дата</th><th style="text-align:left;font-size:11px;color:#666;border-bottom:1px solid #ccc">Назва</th><th style="text-align:left;font-size:11px;color:#666;border-bottom:1px solid #ccc">Майданчик</th><th style="text-align:right;font-size:11px;color:#666;border-bottom:1px solid #ccc">Продаж</th><th style="text-align:right;font-size:11px;color:#666;border-bottom:1px solid #ccc">Комісія</th><th style="text-align:right;font-size:11px;color:#666;border-bottom:1px solid #ccc">Собівартість</th><th style="text-align:right;font-size:11px;color:#666;border-bottom:1px solid #ccc">Прибуток</th></tr></thead><tbody>'+d.items.slice(0,200).map(function(x){return '<tr><td>'+esc(x.date)+'</td><td>'+esc((x.title||'').substring(0,55))+'</td><td>'+esc(x.platform||'')+'</td><td style="text-align:right">$'+Number(x.sell||0).toFixed(2)+'</td><td style="text-align:right">$'+Number(x.fee||0).toFixed(2)+'</td><td style="text-align:right">$'+Number(x.buy||0).toFixed(2)+'</td><td style="text-align:right;font-weight:700">$'+Number(x.profit||0).toFixed(2)+'</td></tr>';}).join('')+'</tbody></table>'+((d.items.length>200)?'<div class="note">Показано перші 200 угод.</div>':'')):'')+
      '<div class="note">'+esc(t('rep.formula'))+'</div>'+
      '<button '+actAttr("printPage")+' style="margin-top:20px;padding:9px 14px">Друк / Зберегти PDF</button>'+
      '</body></html>';
    w.document.open(); w.document.write(html); w.document.close();
    /* попап без nonce: кнопку друку підписуємо з opener-а, inline-обробник там заблоковано CSP */
    try{ const _b=w.document.querySelector('button[data-act]'); if(_b) _b.addEventListener('click', function(){ w.print(); }); }catch(e){}
    setTimeout(()=>{ try{ w.focus(); w.print(); }catch(e){} }, 350);
  }catch(e){ toast('⚠ '+e, false); }
}

async function loadAnalytics(){
  try{
    const d = await fetch('/api/analytics').then(r => r.json());
    const gs = d.games || [], m = d.months || [];
    const total = gs.reduce((a, x) => ({n: a.n + x.n, sell: a.sell + x.sell, profit: a.profit + x.profit}), {n: 0, sell: 0, profit: 0});
    if(g('anSummary')) g('anSummary').innerHTML = [
      [t('rep.count'), total.n], [t('an.revenue'), locMoney(total.sell)], [t('an.profit'), (total.profit>=0?'+':'-')+locMoney(Math.abs(total.profit))],
      [LANG==='ru'?'Мёртвых лотов':LANG==='en'?'Dead lots':'Мертвих лотів', d.dead_total || 0]
    ].map(([k, v]) => '<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:10px 14px;min-width:130px">'
        + '<div style="font-size:11px;color:var(--mu)">' + k + '</div><div style="font-size:18px;font-weight:800">' + v + '</div></div>').join('');
    const rows = (arr, keyName) => '<table class="sup-table"><thead><tr><th>' + keyName + '</th><th>'+t('an.dealsCol')+'</th><th>'+t('an.revenueCol')+'</th><th>'+t('an.profitCol')+'</th></tr></thead><tbody>'
      + arr.map(x => '<tr><td><b>' + esc(x.game || x.month) + '</b></td><td>' + x.n + '</td>'
          + '<td>' + locMoney(x.sell) + '</td><td style="color:' + (x.profit >= 0 ? 'var(--gr)' : 'var(--rd)') + ';font-weight:700">' + (x.profit>=0?'+':'-') + locMoney(Math.abs(x.profit)) + '</td></tr>').join('')
      + '</tbody></table>';
    if(g('anGames')) g('anGames').innerHTML = rows(gs.slice(0, 12), t('an.game'));
    if(g('anMonths')) g('anMonths').innerHTML = rows(m.slice(-12).reverse(), LANG==='ru'?'МЕСЯЦ':LANG==='en'?'MONTH':'МІСЯЦЬ');
    if(g('anDead') && (d.dead || []).length){
      g('anDead').innerHTML = '<div style="font-size:12px;color:var(--mu);margin-bottom:6px">🐢 '+(LANG==='ru'?'НЕ ПРОДАВАЛИСЬ 14+ ДНЕЙ':LANG==='en'?'NOT SOLD FOR 14+ DAYS':'НЕ ПРОДАВАЛИСЬ 14+ ДНІВ')+' (' + d.dead_total + ')</div>'
        + '<div style="font-size:12px;color:var(--mu)">' + d.dead.slice(0, 8).map(x => esc(x.title) + ' · $' + x.price + ' · ' + esc(x.sourceName) + ' · ' + x.age + (LANG==='ru'?' дн.':LANG==='en'?' days':' дн.')).join('<br>') + '</div>';
    }
    const st = await fetch('/api/settings').then(r => r.json());
    if(g('stSupHours')) g('stSupHours').value = st.sup_hours || 6;
    if(g('stNewsHours')) g('stNewsHours').value = st.news_hours || 1;
    if(g('stScraperLimit')) g('stScraperLimit').value = st.scraper_limit || 30;
    if(g('stScraperKeysInfo')) g('stScraperKeysInfo').textContent = (st.scraper_keys_count || 0) + ' saved';
    if(g('stDigestHour') && st.digest_hour != null) g('stDigestHour').value = st.digest_hour;
    if(g('stDealX') && st.deal_x != null) g('stDealX').value = st.deal_x;
    if(g('targetPrices')) g('targetPrices').value = (d.price_targets || []).map(x => x.q + ' | ' + x.max).join('\n');
    ['g2g','gameflip','pa','zeusx','funpay','eldorado','other'].forEach(k=>{
      const el=g('pd_'+k); if(el) el.value=(st.payout_days&&st.payout_days[k]!=null)?st.payout_days[k]:3;
    });
    if(g('targetPrices')){
      g('targetPrices').value = (st.price_targets || []).map(x => x.q + ' | ' + x.max).join('\n');
    }
    if(g('repMonth') && !g('repMonth').value){
      const d0 = new Date(); g('repMonth').value = d0.getFullYear() + '-' + String(d0.getMonth()+1).padStart(2,'0');
    }
    loadReport();
  }catch(e){ toast('⚠ ' + e, false); }
}

async function addTargetFromSup(p){
  if(!p) return;
  const cur=Number(p.price||0);
  const dv=(cur>0?cur*0.9:10).toFixed(2);
  const v=prompt((LANG==='ru'?'Купить '+p.title+' до $':LANG==='en'?'Buy '+p.title+' up to $':'Купити '+p.title+' до $'), dv);
  if(v===null) return;
  const mx=parseFloat(String(v).replace(',','.'));
  if(!Number.isFinite(mx)||mx<=0){ toast('⚠ '+(LANG==='ru'?'Неверная цена':LANG==='en'?'Invalid price':'Некоректна ціна'), false); return; }
  try{
    const st=await fetch('/api/settings').then(r=>r.json());
    const rows=(st.price_targets||[]).filter(x=>String(x.q).toLowerCase()!==String(p.title||'').toLowerCase());
    rows.push({q:String(p.title||'').slice(0,80), max:Math.round(mx*100)/100});
    const r=await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({price_targets:rows})});
    const d=await r.json().catch(()=>({}));
    if(!r.ok||d.ok===false){ toast('⚠ '+(d.error||('HTTP '+r.status)), false); return; }
    toast('🎯 '+(LANG==='ru'?'Цель добавлена':LANG==='en'?'Target added':'Ціль додано')+': $'+mx.toFixed(2));
  }catch(e){ toast('⚠ '+e, false); }
}

async function savePriceTargets(){
  const rows = String(g('targetPrices')?.value || '').split(/\r?\n/).map(line => {
    const p = line.split('|').map(s => s.trim());
    if (p.length < 2) return null;
    const q = p[0].slice(0,80);
    let mx = parseFloat(String(p[1]).replace(',', '.'));
    if(!q || !Number.isFinite(mx) || mx <= 0) return null;
    return {q, max: Math.round(mx*100)/100};
  }).filter(Boolean);
  try{
    const r = await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({price_targets: rows})});
    const d = await r.json().catch(()=>({}));
    if(!r.ok || d.ok === false){ toast('⚠ '+(d.error||('HTTP '+r.status)), false); return; }
    toast('🎯 Цілі збережено: '+rows.length);
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveSchedule(){
  const body = {
    sup_hours: Number(g('stSupHours').value) || 6,
    news_hours: Number(g('stNewsHours').value) || 1,
    scraper_limit: Number(g('stScraperLimit').value) || 30,
    digest_hour: Number(g('stDigestHour').value) || 0,
    deal_x: Number(g('stDealX').value) || 5
  };
  try{
    const d = await fetch('/api/settings/save', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)}).then(r => r.json());
    toast(d.ok ? '✅ Збережено' : ('⚠ ' + (d.error || '')), !!d.ok);
  }catch(e){ toast('⚠ ' + e, false); }
}

function calcMarkets(){
  const el = g('mpTable'); if(!el) return;
  const MP_LOCAL={
    uk:{funpay:['FunPay','залежить від розділу; для акаунтів зазвичай 10%'],ggsel:['GGsel',''],own:['Своя вітрина',''],z2u:['Z2U',''],g2g:['G2G','8% комісія продавця + виплата'],gameflip:['Gameflip','10% комісія продавця; можливі платіжні збори'],eldorado:['Eldorado','10% для акаунтів; окремі ігри 15–30%'],zeusx:['ZeusX','5–10% залежно від рангу продавця'],pa:['PlayerAuctions',''],tg:['Telegram (прямо)','']},
    en:{funpay:['FunPay','depends on section; usually 10% for accounts'],ggsel:['GGsel',''],own:['Own storefront',''],z2u:['Z2U',''],g2g:['G2G','8% seller fee + payout'],gameflip:['Gameflip','10% seller fee; payment fees may apply'],eldorado:['Eldorado','10% for accounts; some games 15–30%'],zeusx:['ZeusX','5–10% depending on seller tier'],pa:['PlayerAuctions',''],tg:['Telegram (direct)','']},
    ru:{funpay:['FunPay','зависит от раздела; для аккаунтов обычно 10%'],ggsel:['GGsel',''],own:['Свой магазин',''],z2u:['Z2U',''],g2g:['G2G','8% комиссия продавца + выплата'],gameflip:['Gameflip','10% комиссия продавца; возможны платёжные сборы'],eldorado:['Eldorado','10% для аккаунтов; отдельные игры 15–30%'],zeusx:['ZeusX','5–10% в зависимости от ранга продавца'],pa:['PlayerAuctions',''],tg:['Telegram (напрямую)','']}
  };
  const MPN=MP_LOCAL[LANG]||MP_LOCAL.en;
  const price = Number(g('mpPrice') && g('mpPrice').value) || 0;
  const cost  = Number(g('mpCost')  && g('mpCost').value)  || 0;
  const list = (FEE_CFG.marketplaces || []).map(m => {
    const total = (m.fee||0) + (m.payout||0);
    const net = price * (1 - total);
    const profit = net - cost;
    const margin = price > 0 ? (profit / price) * 100 : 0;
    return Object.assign({}, m, {net, profit, margin});
  }).sort((a,b) => b.net - a.net);
  const best = list.length && list[0].net > 0 ? list[0].id : null;
  el.innerHTML = '<table class="sup-table"><thead><tr><th>'+t('mp.marketplace')+'</th><th>'+t('mp.fee')+'</th><th>'+t('mp.net')+'</th><th>'+t('mp.profit')+'</th><th>'+t('mp.margin')+'</th></tr></thead><tbody>'
    + list.map(m => { const loc=MPN[m.id]||[m.name,m.note||'']; return '<tr' + (m.id===best?' style="background:rgba(34,197,94,.07)"':'') + '>'
        + '<td><b>' + m.emoji + ' ' + esc(loc[0]) + '</b>' + (loc[1]? '<div style="font-size:11px;color:var(--mu)">' + esc(loc[1]) + '</div>' : '') + '</td>'
        + '<td>' + ((m.fee||0)*100).toFixed(1) + '%' + (m.payout? ' + ' + (m.payout*100).toFixed(1) + '%' : '') + '</td>'
        + '<td style="color:var(--gr);font-weight:700">$' + m.net.toFixed(2) + '</td>'
        + '<td style="color:' + (m.profit>=0?'var(--gr)':'var(--rd)') + ';font-weight:700">' + (m.profit>=0?'+':'') + '$' + m.profit.toFixed(2) + '</td>'
        + '<td>' + m.margin.toFixed(1) + '%</td></tr>'; }).join('')
    + '</tbody></table>'
    + (list.length > 60 && !tbShowAll ? '<div style="padding:12px;text-align:center"><button class="btn" '+actAttr("tbShowAllNow")+'>' + t('tb.showAll') + ' (' + list.length + ')</button></div>' : '');
}

async function loadMailQueue(force){
  mailCookieHint();
  const el=g('mailList'); if(!el) return;
  try{
    const d=await fetch('/api/mail/queue' + (force?'?t='+Date.now():'')).then(r=>r.json());
    if(!d.ok) throw new Error('HTTP');
    mailItems=d.items||[];
    renderMailQueue();
    const badge=g('mailBadge'), n=d.new||0;
    const first=_lastMailNew===null;
    if(!first && n>_lastMailNew && !document.querySelector('#tab-mail.on')) notifyNewOrder(n);
    if(n===0) clearOrderAlert();
    _lastMailNew=n;
    if(badge) badge.innerHTML = n ? ` <span style="background:var(--a2);color:#1a0a05;border-radius:20px;padding:0 7px;font-size:11px;font-weight:800">${n}</span>` : '';
    if(g('mailStat')) g('mailStat').textContent = mailItems.length ? `${mailItems.length} ${plural(mailItems.length,'emails')} · ${LANG==='ru'?'новых':LANG==='en'?'new':'нових'} ${n}` : '';
  }catch(e){ el.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}

async function saveVault(){
  const on = !!(g('vaultEnabled') && g('vaultEnabled').checked);
  try{
    const d = await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({vault_enabled:on})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast(on ? t('vault.on') : t('vault.off'));
    setTimeout(()=>{ try{ loadInventory(); }catch(e){} }, 400);
  }catch(e){ toast('⚠ '+e, false); }
}
async function saveAutoAddOrders(){
  if(!GT_PAID){ toast(t('plus.needKey'), false); try{ if(g('autoAddOrders')) g('autoAddOrders').checked=false; }catch(e){} return; }
  const on = !!(g('autoAddOrders') && g('autoAddOrders').checked);
  try{
    await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({auto_add_orders:on})});
    toast(on ? t('order.autoOn') : t('order.autoOff'));
  }catch(e){ toast('⚠ '+e, false); }
}
async function createDemoOrder(){
  try{
    _ensureAudio();
    playOrderSound();
    if('Notification' in window && Notification.permission==='default'){
      try{ Notification.requestPermission().then(updateOrderNotifyUI).catch(()=>{}); }catch(e){}
    }
    const d=await fetch('/api/mail/demo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lang:LANG})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    await loadMailQueue(true);
    notifyNewOrder(1);
    toast('🧪 '+t('order.demoCreated'));
  }catch(e){ toast('⚠ '+e, false); }
}
async function mailCookieHint(){
  const box = g('mailHint'); if(!box) return;
  try{
    const st = await fetch('/api/secrets/status').then(r => r.json());
    box.innerHTML = st.funpay_cookie ? '' :
      '<div class="al warn" style="margin-bottom:12px">⚠ <b>FunPay:</b> ' + (LANG==='uk'?'cookie не задано — замовлення з FunPay сюди не надходять.':(LANG==='ru'?'cookie не задан — заказы с FunPay сюда не поступают.':'cookie is not set — FunPay orders do not arrive here.')) + ' <button class="btn" style="font-size:11px;padding:3px 9px" '
      + actAttr("openCookiePanel")+'>' + (LANG==='uk'?'Вставити cookie':(LANG==='ru'?'Вставить cookie':'Paste cookie')) + '</button></div>';
  }catch(e){}
}

function renderMailQueue(){
  const el=g('mailList'); if(!el) return;
  if(!mailItems.length){
    el.innerHTML='<div class="none">'+t('mail.empty')+'</div>';
    return;
  }
  const order=mailItems.slice().reverse();
  el.innerHTML = order.map(m=>{
    const isOrder=m.kind==='order';
    const clr={'ZeusX':'var(--a1)','FunPay':'var(--a3)','Eldorado':'var(--yw)'}[m.platform]||'var(--mu)';
    const bits=[];
    if(m.orderId) bits.push('🆔 '+esc(m.orderId));
    if(m.price!=null){
      const _mc = String(m.currency || 'USD').toUpperCase().slice(0,3);
      const _ms = (CUR_SYM[_mc] || (_mc === 'RUB' ? '₽' : _mc === 'EUR' ? '€' : '$'));
      bits.push('💵 '+_ms+Number(m.price).toFixed(2));
    }
    if(m.game) bits.push('🎮 '+esc(m.game));
    if(m.category) bits.push('📁 '+esc(m.category));
    const when=m.ts ? new Date(m.ts*1000).toLocaleString(dateLocale()) : '';
    const status = (m.status==='added' || m.status==='auto_added')
      ? `<span style="color:var(--gr);font-size:12px;font-weight:700">${m.status==='auto_added'?'🤖 ':'✓ '}${LANG==='ru'?'добавлено в':LANG==='en'?'added to':'додано в'} ${esc(m.added_to||'')}</span>`
      : m.status==='ignored'
        ? '<span style="color:var(--mu);font-size:12px">✕ '+(LANG==='ru'?'проигнорировано':LANG==='en'?'ignored':'проігноровано')+'</span>' : '';
    const canAdd = m.status !== 'added' && m.status !== 'auto_added';
    const plat = m.platform || '';
    const canEd = canAdd && plat === 'Eldorado';
    const canPl = canAdd && plat !== 'Eldorado';
    return `<div style="background:var(--card2);border:1px solid var(--brd);border-radius:12px;padding:14px;margin-bottom:10px">
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap">
        <div style="flex:1;min-width:240px">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:7px">
            <span style="font-size:12px;font-weight:700;color:${clr};background:${clr}18;border:1px solid ${clr}38;padding:2px 8px;border-radius:6px">${esc(m.platform||'')}</span>
            <span style="font-size:13px;font-weight:700">${isOrder?(LANG==='ru'?'💰 заказ':LANG==='en'?'💰 order':'💰 замовлення'):(LANG==='ru'?'💬 сообщение':LANG==='en'?'💬 message':'💬 повідомлення')}</span>
            <span style="font-size:12px;color:var(--mu)">${when}</span>
          </div>
          <div style="font-weight:700;font-size:14px;margin-bottom:5px">${esc(m.subject||(LANG==='ru'?'(без темы)':LANG==='en'?'(no subject)':'(без теми)'))}</div>
          ${bits.length?`<div style="font-size:13px;margin-bottom:6px">${bits.join(' · ')}</div>`:''}
          <div style="font-size:12px;color:var(--mu);white-space:pre-wrap;max-height:76px;overflow:hidden">${esc((m.body||'').substring(0,240))}</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          ${status}
          ${canEd?`<button class="btn gr" ${actAttr("mailAct",[String(m.id),"add_ed"])}>➕ ELDORADO</button>`:''}
          ${canPl?`<button class="btn" ${actAttr("mailAct",[String(m.id),"add_pl"])}>➕ P&amp;L</button>`:''}
          ${isOrder?`<button class="btn" ${actAttr("openReplyGenerator",[String(m.id)])}>💬 ${LANG==='ru'?'Ответ':LANG==='en'?'Reply':'Відповідь'}</button>`:''}
          ${isOrder?`<button class="btn" ${actAttr("mailDraft",[String(m.id)])}>📝 ${LANG==='ru'?'Черновик':LANG==='en'?'Draft':'Чернетка'}</button>`:''}
          ${m.status==='new'?`<button class="btn" ${actAttr("mailAct",[String(m.id),"ignore"])}>✕</button>`:''}
          <button class="btn rd" ${actAttr("mailAct",[String(m.id),"remove"])}>🗑</button>
        </div>
      </div>
    </div>`;
  }).join('');
}

async function clearMailQueue(){
  if(!confirm(t('mail.clearConfirm'))) return;
  try{
    const d = await fetch('/api/mail/clear',{method:'POST'}).then(r=>r.json());
    toast(d.ok ? (t('mail.cleared')+' '+(d.removed||0)) : ('⚠ '+(d.error||'')), !!d.ok);
    loadMailQueue();
  }catch(e){ toast(String(e), false); }
}

async function mailDraft(id){
  const item=(mailItems||[]).find(x=>x.id===id);
  if(!item){ toast('⚠ замовлення не знайдено', false); return; }
  window._mailDraftId=id;
  const platTxt=String(item.platform||'').toLowerCase();
  const plat=platTxt.includes('zeus')?'zeusx':platTxt.includes('fun')?'funpay':platTxt.includes('eldorado')?'eldorado':'other';
  const tab=tabEl('tracker');
  if(tab) sw('tracker',tab);
  plPlatPick(plat);
  g('plTitle').value=(item.subject||item.game||'').trim();
  // Сума замовлення — у валюті платформи (€/₽/$). У форму пишемо USD, інакше
  // 1000 ₽ зберігалось як $1000, а $20 при UAH-інтерфейсі — як $0.48.
  let _sellUsd = (item.price != null ? Number(item.price) : null);
  const _oc = String(item.currency || 'USD').toUpperCase().slice(0,3);
  if(_sellUsd != null && _oc && _oc !== 'USD'){
    try{
      const _st = await fetch('/api/settings').then(r=>r.json());
      const _r = Number((_st.fx || {})[_oc] || 0);
      _sellUsd = _r > 0 ? _sellUsd * _r : null;
    }catch(e){ _sellUsd = null; }
    if(_sellUsd == null) toast('⚠ курс '+_oc+'→USD недоступний — введи суму вручну', false);
  }
  g('plSell').value = (_sellUsd != null ? String(Math.round(_sellUsd*100)/100) : '');
  g('plDate').value=todayLocal();
  g('plExpenses').value='0';
  g('plCur').value='USD';
  g('plFx').value='1';
  if(item.game) g('plTitle').value=String(item.game)+' · '+g('plTitle').value;
  try{
    const q=encodeURIComponent(((item.subject||'')+' '+(item.game||'')).trim());
    if(q){
      const mm=await fetch('/api/inventory/match?title='+q).then(r=>r.json());
      const match=(mm.matches||[])[0];
      if(match){
        _invSellId=match.id;
        g('plBuy').value=Number(match.cost||0).toFixed(2);
        g('invSellText').textContent=match.title+' · '+Number(match.cost||0).toFixed(2);
        g('invSellBanner').style.display='flex';
      }
    }
  }catch(e){}
  updateFeePreview();
  toast(LANG==='ru'?'📝 Черновик создан — проверь и сохрани':LANG==='en'?'📝 Draft created — review and save':'📝 Чернетку створено — перевір і збережи');
}
let _replyItemId=null, _replyRound=0, _replyCache={};
function _replyHash(s){ let h=0; for(let i=0;i<String(s).length;i++){ h=(h*31+String(s).charCodeAt(i))|0; } return Math.abs(h); }
function _replyData(item){
  const title=String(item.subject||item.game||'').trim() || (LANG==='ru'?'ваш заказ':LANG==='en'?'your order':'ваше замовлення');
  const platform=String(item.platform||'').trim() || 'marketplace';
  const h=_replyHash(String(item.id||'')+title+platform);
  const pick=a=>a[(h+_replyRound)%a.length];
  const fill=s=>s.replace('{title}',title);
  return {
    uk: fill(pick([
      'Добрий день! Дякую за замовлення «{title}». Замовлення прийнято в роботу. Найближчим часом підготую акаунт і надішлю дані для входу. Якщо потрібна допомога — напишіть у цей чат.',
      'Привіт! Замовлення «{title}» прийнято. Вже займаюся підготовкою — дані для входу надішлю сюди найближчим часом.',
      'Вітаю! Ваше замовлення «{title}» вже в обробці. Я підготую все найближчим часом і надішлю дані сюди. Дякую за покупку!',
      'Дякую за замовлення «{title}»! Все прийнято. Очікуйте, будь ласка, повідомлення з даними для входу. Якщо виникнуть питання — я на зв’язку.',
      'Вітаю! Почав підготовку замовлення «{title}». Щойно все буде готово — надішлю дані для входу. Дякую за очікування!',
      'Добрий день! «{title}» в роботі. Намагаюся підготувати якнайшвидше; дані для входу прийдуть у цей чат.',
      'Дякую за покупку «{title}»! Замовлення підтверджено. Будь ласка, зачекайте трохи — скоро надішлю всі дані для входу.',
      'Привіт! Все гаразд, замовлення «{title}» прийнято. Вже готую акаунт; якщо є побажання — напишіть, врахую.',
      'Ваше замовлення «{title}» в черзі на підготовку. Я повідомлю вас тут, щойно з’являться дані для входу. Дякую!',
      'Добрий день! Дякую за «{title}». Замовлення прийнято; найближчим часом надішлю логін і пароль. Гарного дня!'
    ])),
    en: fill(pick([
      'Hi! Thanks for ordering "{title}". Your order is now in progress. I’ll prepare the account and send the login details shortly. If you need anything, just reply here.',
      'Hello! Your order for "{title}" is being processed. I’ll send the account details here as soon as it’s ready. Thanks for your purchase!',
      'Thank you for your order "{title}"! It’s confirmed and in progress. Please wait for the login details — I’ll message you here shortly.',
      'Hi! I’ve started preparing "{title}". I’ll send the login details here as soon as everything is ready. Thanks for your patience!',
      'Hello! Your order "{title}" is in the queue. I’ll message you here with the account details shortly.',
      'Thanks for buying "{title}"! The order is confirmed. Please give me a little time — I’ll send the login details soon.',
      'Hi! Everything is fine — "{title}" is accepted and being prepared. If you have any preferences, just let me know.',
      'Your order "{title}" is being prepared. I’ll update you here as soon as the login details are ready. Thank you!',
      'Hello! Thank you for "{title}". The order is accepted; I’ll send the login and password shortly. Have a great day!',
      'Hi! Just confirming: "{title}" is in progress. I’ll send the account details here as soon as it’s ready.'
    ])),
    ru: fill(pick([
      'Здравствуйте! Спасибо за заказ «{title}». Заказ принят в работу. Скоро подготовлю аккаунт и отправлю данные для входа. Если нужна помощь — напишите в этот чат.',
      'Привет! Заказ «{title}» принят. Уже занимаюсь подготовкой — данные для входа пришлю сюда в ближайшее время.',
      'Здравствуйте! Ваш заказ «{title}» уже в обработке. Я всё подготовлю в ближайшее время и пришлю данные сюда. Спасибо за покупку!',
      'Спасибо за заказ «{title}»! Всё принято. Пожалуйста, ожидайте сообщение с данными для входа. Если появятся вопросы — я на связи.',
      'Здравствуйте! Начал подготовку заказа «{title}». Как только всё будет готово — пришлю данные для входа. Спасибо за ожидание!',
      'Добрый день! «{title}» в работе. Стараюсь подготовить как можно быстрее; данные для входа придут в этот чат.',
      'Спасибо за покупку «{title}»! Заказ подтверждён. Пожалуйста, подождите немного — скоро пришлю все данные для входа.',
      'Привет! Всё в порядке, заказ «{title}» принят. Уже готовлю аккаунт; если есть пожелания — напишите, учту.',
      'Ваш заказ «{title}» в очереди на подготовку. Я сообщу здесь, как только появятся данные для входа. Спасибо!',
      'Добрый день! Спасибо за «{title}». Заказ принят; в ближайшее время пришлю логин и пароль. Хорошего дня!'
    ]))
  };
}
function openReplyGenerator(id){
  const item=(mailItems||[]).find(x=>x.id===id);
  if(!item){ toast('⚠ '+t('reply.notFound'), false); return; }
  _replyItemId=id; _replyRound=0;
  const modal=g('replyModal'); if(modal) modal.style.display='flex';
  renderReplyGenerator();
}
function renderReplyGenerator(){
  const item=(mailItems||[]).find(x=>x.id===_replyItemId); if(!item) return;
  _replyCache=_replyData(item);
  const title=g('replyTitle'), hint=g('replyHint'), body=g('replyBody'), regen=g('replyRegen');
  if(title) title.textContent='💬 '+t('reply.title');
  if(hint) hint.textContent=t('reply.hint');
  if(regen) regen.textContent='↻ '+t('reply.regen');
  if(!body) return;
  const langs=[['uk','УКРАЇНСЬКА'],['en','ENGLISH'],['ru','РУССКИЙ']];
  body.innerHTML=langs.map(([code,label])=>'<div style="background:var(--card2);border:1px solid var(--brd);border-radius:10px;padding:10px">'+
    '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:7px"><b style="font-size:11px;letter-spacing:.08em;color:var(--mu)">'+label+'</b>'+
    '<button class="btn gr" style="font-size:10px;padding:3px 9px" '+actAttr("copyReply",[code,{tok:"@el"}])+'>📋 '+esc(t('reply.copy'))+'</button></div>'+
    '<div style="font-size:12px;line-height:1.55;white-space:pre-wrap">'+esc(_replyCache[code])+'</div></div>').join('');
}
function regenReply(){ _replyRound++; renderReplyGenerator(); }
function closeReplyGenerator(){ const m=g('replyModal'); if(m) m.style.display='none'; }
async function copyReply(code,btn){
  const txt=_replyCache[code]||'';
  try{ await navigator.clipboard.writeText(txt); toast('📋 '+t('reply.copied')); }
  catch(e){
    const ta=document.createElement('textarea'); ta.value=txt; document.body.appendChild(ta); ta.select();
    try{ document.execCommand('copy'); toast('📋 '+t('reply.copied')); }catch(_){ toast('⚠ '+t('reply.copyFail'), false); }
    ta.remove();
  }
}
async function finishMailDraft(){
  const id=window._mailDraftId;
  if(!id) return;
  window._mailDraftId=null;
  try{ await fetch('/api/mail/action',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({id,action:'remove'})}); }catch(e){}
  try{ loadMailQueue(); }catch(e){}
}
function _mailAmountOf(item){
  const src = String((item && (item.subject || '')) + ' ' + (item && (item.body || '')) || '');
  const m = src.match(/(?:US)?\$\s*(\d[\d,]*(?:\.\d{1,2})?)/i)
         || src.match(/(\d[\d,]*(?:\.\d{1,2})?)\s*(?:USD|\$)/i)
         || src.match(/(?:amount|total|sum|сума)\s*[:\-]?\s*(\d[\d,]*(?:\.\d{1,2})?)/i);
  if(!m) return 0;
  const v = parseFloat(String(m[1]).replace(/,/g,'')) || 0;
  return (v > 0 && v < 1e6) ? v : 0;
}
async function mailAct(id, action){
  try{
    let buy = 0, match = null, amount = null, game = '';
    if(action==='add_pl' || action==='add_ed'){
      const item = (mailItems || []).find(x => x.id === id) || {};
      let _detected = Number(item.price || 0);
      if(!(_detected > 0)) _detected = _mailAmountOf(item);
      if(_detected > 0){
        amount = _detected;                       // сума вже є в листі — не питаємо
      } else {
        const pv = prompt(t('mail.amountPrompt'), '');
        if(pv === null) return;
        amount = Math.max(0, parseFloat(String(pv).replace(',', '.')) || 0);
        if(amount <= 0){ toast(t('mail.amountPositive'), false); return; }
      }
      try{
        const q = encodeURIComponent(((item.subject || '') + ' ' + (item.game || '')).trim());
        if(q){
          const mm = await fetch('/api/inventory/match?title=' + q).then(r => r.json());
          match = (mm.matches || [])[0] || null;
        }
      }catch(e){}
      game = (item.game || '').trim();
      if(!game || game === 'Other'){
        const gv = prompt(t('mail.gamePrompt'), '');
        if(gv === null) return;
        game = gv.trim();
      }
      const msg = (match
        ? t('mail.inStock').replace('%s', match.title).replace('%s', Number(match.cost).toFixed(2))
        : t('mail.costPrompt')) + '\n' + t('mail.costZeroHint');
      const v = prompt(msg, match ? String(match.cost) : '0');
      if(v === null) return;
      buy = Math.max(0, parseFloat(String(v).replace(',', '.')) || 0);
    }
    // Валюта кабінету (FunPay: €/₽) конвертується на сервері в USD. Якщо курсу
    // немає (нема інтернету), питаємо суму в USD і повторюємо з price_usd.
    let _usd = null, d = null;
    for(;;){
      const _payload = {id, action, buy, price: amount, game: (game||'')};
      if(match && match.id) _payload.inventoryId = match.id;
      if(_usd) _payload.price_usd = _usd;
      d = await fetch('/api/mail/action',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(_payload)}).then(r=>r.json()).catch(()=>({}));
      if(d && d.ok) break;
      if(d && d.fx_unavailable && !_usd){
        const uv = prompt(t('mail.usdPrompt'), '');
        if(uv === null) return;
        const _u = Math.max(0, parseFloat(String(uv).replace(',', '.')) || 0);
        if(!(_u > 0)){ toast('⚠ '+t('mail.amountPositive'), false); return; }
        _usd = _u; continue;
      }
      toast('⚠ '+((d && d.error)||'помилка'), false); return;
    }
    if(action==='add_ed' || action==='add_pl'){
      toast(t('mail.added')+' '+(action==='add_ed'?'ELDORADO':'P&L') + (match ? ' '+t('mail.fromStock') : ''));
      // склад позначає сам бекенд (inventoryId у payload) — другий status-запит
      // перезаписував sale_id і розсинхронював лінк
      try{
        if(action==='add_pl'){ const pr=await fetch('/api/pl').then(r=>r.json()); _plRev=pr.rev||_plRev; }
        else { const er=await fetch('/api/eldorado').then(r=>r.json()); _edRev=er.rev||_edRev; }
      }catch(e){}
      try{
        if(action==='add_ed'){
          const r=await fetch('/api/eldorado').then(x=>x.json());
          edSales = Array.isArray(r.sales)?r.sales:[]; edLoaded=true;
          try{ localStorage.setItem('eldorado_sales', JSON.stringify(edSales)); }catch(e){}
          renderEldorado();
        } else {
          const r=await fetch('/api/pl').then(x=>x.json());
          purchases = Array.isArray(r.purchases)?r.purchases:[];
          renderPurchases(); renderRevenueChart();
        }
      }catch(e){}
    } else if(action==='ignore'){ toast(t('mail.ignored')); }
    else { toast(t('mail.removed')); }
    loadMailQueue(true);
  }catch(e){ toast('⚠ '+e, false); }
}
document.addEventListener('keydown', e=>{ if(e.key==='Escape'){ closeCmp(); closeHist(); } });

