// ═══════════════════════════════════════════════
// 💰 КАЛЬКУЛЯТОР ЦІНИ (тільки розрахунок, без API)
// ═══════════════════════════════════════════════
// PLATFORM_FEES (майданчик + вивід) визначено у блоці STATE з конфігу Python
let _lotPlatform = 'zeusx';
let _lotSupplierUrl = '';

function openLotModal(p){
  const item = p || {};
  _lotSupplierUrl = item.url || '';
  _lotPlatform = 'zeusx';
  g('lmBtnZX').classList.add('on'); g('lmBtnFP').classList.remove('on');
  g('lmTitle').value = item.title || '';
  g('lmGame').value = item.sourceName || '';
  g('lmBuyPrice').value = parseFloat(item.price || 0).toFixed(2);
  g('lmMarkup').value = '30';
  g('lmDesc').value = item.title || '';
  calcLotPrice();
  g('lmResult').textContent = '';
  g('lotModal').style.display = 'flex';
}

function closeLotModal(){ g('lotModal').style.display='none'; }

function setLotPlatform(p){
  _lotPlatform = p;
  g('lmBtnZX').classList.toggle('on', p==='zeusx');
  g('lmBtnFP').classList.toggle('on', p==='funpay');
  calcLotPrice();
}

function lotShowSummary(sell){
  const buy = parseFloat(g('lmBuyPrice').value)||0;
  if(buy>0){
    const fee = PLATFORM_FEES[_lotPlatform]||0;
    const afterFee = sell*(1-fee);
    const profit = afterFee-buy;
    g('lmSummary').style.display='block';
    g('lmProfit').textContent=(profit>=0?'+':'-')+Math.abs(profit).toFixed(2)+'$';
    g('lmProfit').style.color=profit>=0?'var(--gr)':'var(--rd)';
    g('lmAfterFee').textContent=afterFee.toFixed(2)+'$';
  } else {
    g('lmSummary').style.display='none';
  }
}
function calcLotPrice(){
  const buy = parseFloat(g('lmBuyPrice').value)||0;
  const markup = parseFloat(g('lmMarkup').value)||0;
  const sell = buy*(1+markup/100);
  g('lmSellPrice').value = sell.toFixed(2);
  lotShowSummary(sell);
}
// Ручна правка ціни продажу: перераховуємо націнку й прибуток, а не перетираємо поле
function calcLotFromSell(){
  const sell = parseFloat(g('lmSellPrice').value)||0;
  const buy = parseFloat(g('lmBuyPrice').value)||0;
  if(buy>0 && sell>0){
    g('lmMarkup').value = (Math.round((sell/buy-1)*1000)/10).toFixed(1);
  } else if(sell>0){
    g('lmMarkup').value = '0';
  }
  lotShowSummary(sell);
}

function copyLotLink(){
  const title=g('lmTitle').value.trim();
  const sell=parseFloat(g('lmSellPrice').value)||0;
  const game=g('lmGame').value.trim();
  const desc=g('lmDesc').value.trim();
  if(!title){ g('lmResult').innerHTML='<span style="color:var(--rd)">⚠️ '+t('lot.enterName')+'</span>'; return; }
  const priceWord = LANG==='ru'?'Цена':LANG==='en'?'Price':'Ціна';
  const srcWord = LANG==='ru'?'Источник':LANG==='en'?'Source':'Джерело';
  const text=title+(game?' ['+game+']':'')+'\n'+priceWord+': $'+sell.toFixed(2)
    +(desc?'\n\n'+desc:'')+(_lotSupplierUrl?'\n\n'+srcWord+': '+_lotSupplierUrl:'');
  navigator.clipboard.writeText(text)
    .then(()=>{ toast(t('lot.copied')); g('lmResult').textContent=''; })
    .catch(()=>{ g('lmResult').innerHTML='<span style="color:var(--rd)">❌ '+t('lot.clipboard')+'</span>'; });
}

g('lotModal').addEventListener('click', e=>{ if(e.target===g('lotModal')) closeLotModal(); });

;(async()=>{
  // Завантажуємо P&L з сервера (синхронізується між пристроями)
  let serverOk = false, plBroken = false;
  try{
    const r = await fetch('/api/pl');
    const plResp = await r.json();
    if(!r.ok || plResp.ok === false){
      // файл пошкоджено / не читається — НЕ перезаписуємо його і не сіємо демо
      plBroken = true;
      purchases = [];
      toast('⚠ P&L не прочитано: '+(plResp.error||('HTTP '+r.status)), false);
    } else {
      purchases = Array.isArray(plResp.purchases) ? plResp.purchases : [];
      _plRev = plResp.rev || '';      // optimistic-lock з першого завантаження
      serverOk = true;
    }
  }catch(e){
    // сервер недоступний — працюємо з локальною копією, нічого не перезаписуємо
    purchases = safeParse(localStorage.getItem(PKEY)||'[]', []);
    toast('⚠ Сервер недоступний — показано локальну копію', false);
  }
  // Міграція: сервер порожній, але в браузері є записи → переносимо їх.
  // Демо-дані (IMPORTED_DATA) більше не підставляються ніколи.
  // Сервер — єдине джерело істини. Дані з браузера на сервер НЕ переносимо,
  // інакше старі тестові записи з localStorage повертаються в чистий застосунок.
  try{ localStorage.removeItem(PKEY); }catch(e){}
  loadTheme();
  applyFs();
  applyLang();
  renderOverview();
  // перший запуск: вікно мови показуємо лише якщо на сервері ще не обрано
  loadSettings().then(()=>{ if(!_onboarded) setTimeout(onbOpen, 250); });
  try{
    new MutationObserver(translateAll).observe(document.body, {childList:true, subtree:true});
    translateAll();
  }catch(e){}
  renderPurchases();
  setTimeout(renderRevenueChart, 300);
  loadEldorado();   // серверні продажі ELDORADO + міграція з localStorage
  loadSettings();   // курс, Telegram, хмара + зведена статистика
  loadMailQueue();  // бейдж нових замовлень у вкладці
  loadSupStatus();
  setInterval(loadSupStatus, 60000);
  setInterval(()=>{ try{ loadMailQueue(); }catch(e){} }, 45000);
  try{ updateOrderNotifyUI(); }catch(e){}

  // PWA: встановлення застосунку
  let _pwaPrompt=null;
  window.addEventListener('beforeinstallprompt', e=>{
    e.preventDefault(); _pwaPrompt=e; window.__pwaEarly=e;
    const s=g('pwaStatus'); if(s) s.textContent='✅ '+(LANG==='ru'?'Готово к установке':LANG==='en'?'Ready to install':'Готово до встановлення');
  });
  window.addEventListener('appinstalled', ()=>{
    _pwaPrompt=null; window.__pwaEarly=null;
    const s=g('pwaStatus'); if(s) s.textContent='✅ '+(LANG==='ru'?'Установлено':LANG==='en'?'Installed':'Встановлено');
  });
  function pwaInstall(){
    if(window.matchMedia('(display-mode: standalone)').matches){
      toast(LANG==='ru'?'Уже открыто как приложение':LANG==='en'?'Already running as an app':'Вже відкрито як застосунок'); return;
    }
    if(!window.isSecureContext){
      const _h=location.hostname;
      const secure = 'https://' + location.host + '/';   // той самий хост, але HTTPS
      const s=g('pwaStatus');
      if(s) s.textContent=LANG==='ru'?'🔒 Нужен HTTPS — открываю защищённую версию…':LANG==='en'?'🔒 HTTPS required — opening the secure version…':'🔒 Потрібен HTTPS — відкриваю захищену версію…';
      if(confirm(LANG==='ru'?'Установка приложения работает только по HTTPS. Открыть защищённую версию?':LANG==='en'?'App installation only works over HTTPS. Open the secure version?':'Встановлення застосунку працює лише через HTTPS. Відкрити захищену версію?')){
        location.href=secure;
      }
      return;
    }
    const ua=navigator.userAgent||'';
    const isOpera=/OPR\/|Opera/i.test(ua);
    if(isOpera){ openPwaHelp('opera'); return; }
    const _pp=_pwaPrompt||window.__pwaEarly;
    if(_pp){
      try{
        _pp.prompt();
        _pp.userChoice.then(c=>{
          if(c && c.outcome==='accepted') toast('✅ '+(LANG==='ru'?'Установлено':LANG==='en'?'Installed':'Встановлено'));
          _pwaPrompt=null; window.__pwaEarly=null;
        }).catch(()=>{ openPwaHelp('manual'); });
      }catch(e){ openPwaHelp('manual'); }
      return;
    }
    const ios=/iphone|ipad|ipod/i.test(ua);
    openPwaHelp(ios?'ios':'manual');
  }
  function closePwaHelp(){
    const m=g('pwaHelpModal');
    if(m){ m.style.display='none'; m.setAttribute('aria-hidden','true'); }
  }
  window.closePwaHelp=closePwaHelp;
  window.pwaCopyLink=pwaCopyLink;
  window.pwaDownloadShortcut=pwaDownloadShortcut;
  document.addEventListener('keydown',function(e){ if(e.key==='Escape'){ try{ closePwaHelp(); }catch(_){} } });
  function pwaCopyLink(){
    const u=location.origin+'/';
    (navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(()=>toast('📋 '+(LANG==='ru'?'Ссылка скопирована':LANG==='en'?'Link copied':'Посилання скопійовано'))).catch(()=>{ prompt('URL',u); });
  }
  function pwaDownloadShortcut(){
    const u=location.origin+'/';
    const ico=location.origin+'/app-icon-192.png';
    const body='[InternetShortcut]\r\nURL='+u+'\r\nIconFile='+ico+'\r\n';
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([body],{type:'application/internet-shortcut'}));
    a.download='Ledger.url'; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  function openPwaHelp(reason){
    const m=g('pwaHelpModal'); if(!m) return;
    const ru=LANG==='ru', en=LANG==='en';
    const title=g('pwaHelpTitle'), body=g('pwaHelpBody');
    const short=reason==='opera'?(ru?'Opera на компьютере не поддерживает установку PWA. Открой эту же ссылку в Chrome или Edge — там кнопка работает. На Android в Opera: меню → «Добавить на главный экран».':en?'Opera on desktop does not support PWA installation. Open this link in Chrome or Edge — the button works there. On Opera Android: menu → “Add to Home screen”.':'Opera на комп’ютері не підтримує встановлення PWA. Відкрий це саме посилання в Chrome або Edge — там кнопка працює. На Android в Opera: меню → «Додати на головний екран».')
      : reason==='ios'?(ru?'Safari → «Поделиться» → «На экран Домой».':en?'Safari → Share → Add to Home Screen.':'Safari → «Поділитися» → «На екран Домівки».')
      : (ru?'Браузер не показал окно установки. Попробуй меню ⋮ → «Установить приложение». Если пункта нет — открой в Chrome или Edge.':en?'The browser did not show the install prompt. Try menu ⋮ → Install app. If that item is missing, open in Chrome or Edge.':'Браузер не показав вікно встановлення. Спробуй меню ⋮ → «Встановити застосунок». Якщо пункту немає — відкрий у Chrome або Edge.');
    if(title) title.textContent='⬇ '+(ru?'Установка приложения':en?'Install app':'Встановлення застосунку');
    if(body) body.innerHTML='<div style="margin-bottom:8px">'+esc(short)+'</div><div style="font-size:11px;word-break:break-all"><code>'+esc(location.origin+'/')+'</code></div>';
    const sb=g('pwaShortcutBtn'), cb=g('pwaCopyBtn'), xb=g('pwaCloseBtn');
    if(sb) sb.textContent='⬇ '+(ru?'Скачать ярлык':en?'Download shortcut':'Скачати ярлик');
    if(cb) cb.textContent='📋 '+(ru?'Копировать ссылку':en?'Copy link':'Скопіювати посилання');
    if(xb) xb.textContent=(ru?'Закрыть':en?'Close':'Закрити');
    m.style.display='flex';
  }
  window.pwaInstall = pwaInstall;
  try{
    const s=g('pwaStatus');
    if(s && window.matchMedia('(display-mode: standalone)').matches) s.textContent='✅ '+(LANG==='ru'?'Установлено':LANG==='en'?'Installed':'Встановлено');
    else if(s && !window.isSecureContext) s.textContent='🔒 '+(LANG==='ru'?'Для установки открой по HTTPS':LANG==='en'?'Open over HTTPS to install':'Для встановлення відкрий через HTTPS');
  }catch(e){}

  // Paid Ledger: без продажної сторінки Taobao, тільки робочий інтерфейс
  function applyPaidMode(){
    const hero=g('tbHero'), work=g('tbWorkPanel'), bar=g('tbPaidBar');
    const paid=(typeof GT_PAID!=='undefined' && GT_PAID);
    try{ applyAppName(); }catch(e){}
    document.querySelectorAll('[data-paid-only]').forEach(el=>{ el.style.display=paid?'':'none'; });
    document.querySelectorAll('[data-free-only]').forEach(el=>{ el.style.display=paid?'none':''; });
    if(!paid){
      if(hero) hero.style.display='block';
      if(work) work.style.display='none';
      return;
    }
    if(hero) hero.style.display='none';
    if(work) work.style.display='block';
    if(bar){
      bar.style.display='block';
      ['tbStatus','tbProgress'].forEach(id=>{
        const el=g(id); if(el){ bar.appendChild(el); }
      });
    }
  }
  try{ applyPaidMode(); }catch(e){}

  // PWA: реєструємо service worker (без кешу — тільки для встановлення застосунку)
  if('serviceWorker' in navigator){
    navigator.serviceWorker.register('/sw.js').catch(()=>{});
  }

  // Перемальовуємо таблиці при зміні ширини (мобільні картки ↔ таблиця)
  let _rsz = null;
  window.addEventListener('resize', ()=>{
    clearTimeout(_rsz);
    _rsz = setTimeout(()=>{ renderPurchases(); renderEldorado(); if(g('supList')) renderSupPage(); }, 250);
  });

  // Авто-синхронізація P&L з сервера кожні 60 сек (ПК ↔ телефон)
  setInterval(async ()=>{
    try{
      if(_plSaving || _plDirty) return;   // є незбережені зміни → не перетираємо їх
      const r = await fetch('/api/pl');
      const d = await r.json();
      if(!r.ok || d.ok === false || !Array.isArray(d.purchases)) return;
      const srv = d.purchases;
      if(JSON.stringify(srv) !== JSON.stringify(purchases)){
        purchases = srv;
        _plRev = d.rev || _plRev;
        renderPurchases();
        renderRevenueChart();
        console.log('P&L авто-оновлено:', srv.length, 'записів');
      }
    }catch(e){}
  }, 60000);

  // Авто-синхронізація ELDORADO між пристроями
  setInterval(async ()=>{
    try{
      if(_edSaving || _edDirty || Date.now()-_edTouched < 7000) return;
      const r = await fetch('/api/eldorado');
      const d = await r.json();
      if(!r.ok || d.ok === false || !Array.isArray(d.sales)) return;
      const srv = d.sales;
      if(JSON.stringify(srv) !== JSON.stringify(edSales)){
        edSales = srv;
        _edRev = d.rev || _edRev;
        try{ localStorage.setItem('eldorado_sales', JSON.stringify(edSales)); }catch(e){}
        renderEldorado();
        console.log('ELDORADO авто-оновлено:', srv.length, 'записів');
      }
    }catch(e){}
  }, 60000);
})();
