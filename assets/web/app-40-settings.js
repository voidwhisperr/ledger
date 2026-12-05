// ═══════════════════════════════════════════════
// ⚙️ НАЛАШТУВАННЯ: курс, Telegram, хмара
// ═══════════════════════════════════════════════
let _rate = 0;
let _rateAutoDone = false;

const CUR_SYM = {UAH:'₴', EUR:'€', USD:'$', PLN:'zł', CZK:'Kč', TRY:'₺', GBP:'£', KZT:'₸', GEL:'₾', RUB:'₽',
  CHF:'Fr', CAD:'C$', AUD:'A$', NZD:'NZ$', JPY:'¥', CNY:'¥', HKD:'HK$', SGD:'S$', INR:'₹', KRW:'₩',
  BRL:'R$', MXN:'MX$', ZAR:'R', SEK:'kr', NOK:'kr', DKK:'kr', ILS:'₪', AED:'د.إ', SAR:'﷼'};
const CURRENCIES = ['USD','EUR','GBP','UAH','PLN','CZK','TRY','CHF','CAD','AUD','NZD','JPY','CNY','HKD','SGD','INR','KRW','BRL','MXN','ZAR','SEK','NOK','DKK','ILS','AED','SAR','KZT','GEL','RUB'];
let _cur = 'USD';
let _currencyManual = false;
function curSym(){ return CUR_SYM[_cur] || _cur; }
function dealSym(c){ return c==='USD' ? 'USD' : (CUR_SYM[c] || c); }
function dealMoney(v,c){ return dealSym(c)+' '+fmtNum(v,2); }
function currencyOptions(sel){
  return CURRENCIES.map(c=>'<option value="'+c+'"'+(c===sel?' selected':'')+'>'+c+' '+(CUR_SYM[c]||'')+'</option>').join('');
}
function initCurrencySelects(){
  if(g('curSel')) g('curSel').innerHTML = currencyOptions(_cur);
  if(g('plCur')){
    const keep=g('plCur').value || _cur;
    g('plCur').innerHTML = currencyOptions(keep);
    g('plCur').value = keep;
  }
}
function fmtUah(usd){
  const v=Number(usd||0);
  if(_cur==='USD') return '$'+v.toLocaleString(dateLocale(),{minimumFractionDigits:2,maximumFractionDigits:2});
  return _rate ? curSym()+(v*_rate).toLocaleString(dateLocale(),{minimumFractionDigits:2,maximumFractionDigits:2}) : '';
}
function fmtPct(v,d=1){
  return Number(v||0).toLocaleString(dateLocale(),{minimumFractionDigits:d,maximumFractionDigits:d})+'%';
}
function curFmt(v, cur){
  // Сума у власній валюті джерела (FunPay віддає € / $ / ₽), без конвертації.
  const c = String(cur || 'USD').toUpperCase().slice(0, 3);
  const s = CUR_SYM[c] || (c === 'RUB' ? '₽' : c === 'EUR' ? '€' : '$');
  return s + Number(v || 0).toLocaleString(dateLocale(), {minimumFractionDigits: 2, maximumFractionDigits: 2});
}
function locMoney(usd){
  const v=Number(usd||0);
  const loc=dateLocale();
  if(_cur==='USD') return '$'+v.toLocaleString(loc,{minimumFractionDigits:2,maximumFractionDigits:2});
  if(!_rate) return '$'+v.toLocaleString(loc,{minimumFractionDigits:2,maximumFractionDigits:2});
  return curSym()+(v*_rate).toLocaleString(loc,{minimumFractionDigits:2,maximumFractionDigits:2});
}
let _moneyNodes=[];
let _moneyOrig=new WeakMap();
let _moneyTimer=null;
function _canMoneyNode(node){
  const el=node && node.parentElement;
  if(!el) return false;
  if(el.closest('script,style,input,textarea,select,option,code,pre,[data-no-currency]')) return false;
  return true;
}
function _moneyConvertNode(node){
  if(!_canMoneyNode(node)) return;
  const txt=node.nodeValue||'';
  if(txt.indexOf('$') < 0) return;
  // сервер уже міг відрендерити локальну суму поруч ($10.00 (₴415.00)):
  // вдруге перераховувати весь вузол не можна, інакше ₴415.00 стає ₴17015.00
  if(txt.indexOf(curSym()) >= 0) return;
  const rate=parseFloat(_rate)||0;
  if(!rate || _cur==='USD') return;
  // вже перераховано для цієї валюти — не чіпаємо (інакше C$ → CC$ → CCC$)
  if(node.__moneyCur === _cur) return;
  // $ не має бути частиною C$, A$, NZ$, S$, R$, HK$ тощо
  const re=/(^|[^A-Za-z])\$(\d[\d,]*(?:\.\d+)?)/g;
  if(!re.test(txt)) return;
  // Оригінал тримаємо на самому вузлі: після перерендеру WeakMap втрачав
  // звʼязок, і сума лишалася перерахованою за старим курсом.
  if(node.__moneyOrig === undefined) node.__moneyOrig = txt;
  if(node.isConnected && _moneyNodes.indexOf(node) < 0) _moneyNodes.push(node);
  if(_moneyNodes.length > 4000) _moneyNodes = _moneyNodes.filter(function(n){ return n.isConnected; });
  node.nodeValue=txt.replace(re,(m,pre,num)=>{
    const v=(parseFloat(num.replace(/,/g,''))||0)*rate;
    return pre+curSym()+v.toFixed(2);
  });
  node.__moneyCur=_cur;
}
function convertMoneyText(root){
  if(_cur==='USD' || !_rate) return;
  const base=root||document.body;
  if(!base) return;
  if(base.nodeType===3){ _moneyConvertNode(base); return; }
  const w=document.createTreeWalker(base, NodeFilter.SHOW_TEXT, null);
  let n; while((n=w.nextNode())) _moneyConvertNode(n);
}
function restoreMoneyText(){
  try{
    const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
    let n;
    while((n=w.nextNode())){
      if(n.__moneyOrig !== undefined){
        try{ n.nodeValue=n.__moneyOrig; }catch(e){}
        delete n.__moneyOrig; delete n.__moneyCur;
      }
    }
  }catch(e){}
  _moneyNodes=[]; _moneyOrig=new WeakMap();
}
function scheduleMoneyConvert(){
  clearTimeout(_moneyTimer);
  _moneyTimer=setTimeout(()=>{ try{ convertMoneyText(document.body); }catch(e){} }, 40);
}
try{
  const mo=new MutationObserver(()=>scheduleMoneyConvert());
  mo.observe(document.body,{childList:true,subtree:true,characterData:true});
}catch(e){}
function plCurPick(){
  const c=g('plCur')?.value || 'USD';
  const fx=g('plFx');
  if(fx){
    if(c === _cur && _rate) fx.value = Number(_rate).toFixed(4);
    else if(c === 'USD') fx.value = '1';
    else if(!parseFloat(fx.value)) fx.value = '';
  }
  updateFeePreview();
}
function applyCurrency(){
  restoreMoneyText();
  initCurrencySelects();
  if(g('curSel')) g('curSel').value = _cur;
  const s = curSym();
  const L = ({uk:{t:'ВАЛЮТА',l:'КУРС (',p:' за $1)'},en:{t:'CURRENCY',l:'RATE (',p:' per $1)'},ru:{t:'ВАЛЮТА',l:'КУРС (',p:' за $1)'}})[LANG] || {t:'CURRENCY',l:'RATE (',p:' per $1)'};
  if(g('rateLbl')) g('rateLbl').textContent = L.l + s + L.p;
  if(g('rateTitle')) g('rateTitle').textContent = _cur==='USD' ? (L.t+' · USD') : (L.t+' · USD → '+_cur);
  scheduleMoneyConvert();
  // Перерахувати одразу: після зміни курсу/валюти суми не мають лишатися
  // порахованими за попереднім курсом до наступного тіка таймера.
  try{ restoreMoneyText(); convertMoneyText(document.body); }catch(e){}
}
async function pickCurrency(){
  _cur = (g('curSel') && g('curSel').value) || 'USD';
  _currencyManual = true;
  applyCurrency();
  try{
    await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({currency: _cur, currency_manual: true})});
    await refreshRate();
    setTimeout(()=>location.reload(),300);
  }catch(e){}
}

async function checkUpdates(){
  const el=g('updateInfo'); if(el) el.innerHTML=t('upd.checking');
  try{
    const d=await fetch('/api/update/check').then(r=>r.json());
    if(!d.ok){ el.innerHTML=t('upd.fail')+' '+esc(d.error||''); return; }
    const same=String(d.latest||'').replace(/^v/,'')===String(d.current||'').replace(/^v/,'');
    el.innerHTML='<div>'+t('upd.current')+': <b>v'+esc(d.current||'?')+'</b> · '+t('upd.latest')+': <b>'+esc(d.latest||'?')+'</b></div>'+
      '<div style="margin-top:4px;color:'+(same?'var(--gr)':'var(--yw)')+'">'+(same?t('upd.same'):t('upd.newer'))+'</div>'+
      (d.url?'<div style="margin-top:8px"><a class="btn" style="text-decoration:none" href="'+esc(safeLinkUrl(d.url))+'" rel="noopener noreferrer" target="_blank" rel="noopener">'+t('upd.open')+'</a></div>':'')+
      (d.body?'<pre style="margin-top:8px;max-height:180px;overflow:auto;white-space:pre-wrap;font-size:11px">'+esc(d.body)+'</pre>':'');
  }catch(e){ el.innerHTML=t('upd.fail')+' '+esc(String(e)); }
}

async function loadAudit(){
  const el=g('auditList'); if(!el) return;
  const labelOf=ev=>{
    const key='aud.e.'+String(ev||'').replace(/\./g,'_');
    const v=t(key);
    return (v && v!==key) ? v : (ev||'');
  };
  try{
    const d=await fetch('/api/audit').then(r=>r.json());
    const rows=d.rows||[];
    if(!rows.length){ el.innerHTML='<div class="none">'+t('aud.none')+'</div>'; return; }
    el.innerHTML='<table class="sup-table"><thead><tr><th>'+t('aud.time')+'</th><th>'+t('aud.action')+'</th><th>'+t('aud.details')+'</th></tr></thead><tbody>'+
      rows.map(r=>{
        const dt=new Date((r.ts||0)*1000);
        const ts=dt.toLocaleString(dateLocale());
        const _L={uk:{title:'назва',cost:'ціна',price:'ціна',count:'кількість',status:'статус',platform:'платформа',game:'гра',qty:'кільк.',name:'назва'},en:{title:'title',cost:'cost',price:'price',count:'count',status:'status',platform:'platform',game:'game',qty:'qty',name:'name'},ru:{title:'название',cost:'цена',price:'цена',count:'количество',status:'статус',platform:'платформа',game:'игра',qty:'кол-во',name:'название'}}[LANG]||{};
        const det=Object.entries(r.detail||{}).filter(([k,v])=>k!=='keys'&&k!=='id'&&v!==''&&v!=null).map(([k,v])=>{
          const lbl=_L[k]||k;
          const val=(k==='cost'||k==='price') && !isNaN(Number(v)) ? locMoney(Number(v)) : String(v);
          return lbl+': '+val;
        }).join(' · ')||'—';
        return '<tr><td style="font-size:10px;color:var(--mu);white-space:nowrap">'+esc(ts)+'</td>'+
          '<td style="font-size:11px">'+esc(labelOf(r.event))+'</td>'+
          '<td style="font-size:10px;color:var(--mu);word-break:break-word">'+esc(det)+'</td></tr>';
      }).join('')+'</tbody></table>';
  }catch(e){ el.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}

async function load2FA(){
  try{
    const d=await fetch('/api/2fa/status').then(r=>r.json());
    const st=g('twofaStatus');
    if(!st) return;
    const _btn=document.querySelector('button[data-act="setup2FA"]');
    if(!d.available){
      st.innerHTML='⚠ '+(LANG==='en'?'Enable a login password first':LANG==='ru'?'Сначала включи пароль входа':'Спочатку увімкни пароль входу');
      if(_btn){ _btn.disabled=true; _btn.style.opacity='.5'; _btn.title=(LANG==='en'?'Enable a login password first':LANG==='ru'?'Сначала включи пароль входа':'Спочатку увімкни пароль входу'); }
      if(g('twofaSetup')) g('twofaSetup').style.display='none';
      if(g('twofaEnabled')) g('twofaEnabled').style.display='none';
      return;
    }
    if(_btn){ _btn.disabled=false; _btn.style.opacity=''; _btn.title=''; }
    st.innerHTML = d.enabled
      ? '✅ '+(LANG==='en'?'2FA is enabled':LANG==='ru'?'2FA включена':'2FA увімкнена')
      : '○ '+(LANG==='en'?'2FA is not enabled':LANG==='ru'?'2FA не включена':'2FA не увімкнена');
    if(g('twofaSetup')) g('twofaSetup').style.display='none';
    if(g('twofaEnabled')) g('twofaEnabled').style.display=d.enabled?'block':'none';
    if(g('twofaRecovery')) g('twofaRecovery').style.display='none';
  }catch(e){}
}
async function setup2FA(){
  const cur=_askCurrent(); if(!cur) return; const otp=_askOtp();
  try{
    const d=await fetch('/api/2fa/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({current:cur,otp:otp})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    g('twofaSecret').textContent=d.secret||'';
    g('twofaUri').textContent=d.uri||'';
    g('twofaSetup').style.display='block';
    g('twofaEnabled').style.display='none';
    if(g('twofaCode')) g('twofaCode').value='';
    toast(t('twofa.secretCreated'));
  }catch(e){ toast('⚠ '+e, false); }
}
function showRecovery(codes){
  if(!codes || !codes.length) return;
  const box=g('twofaRecovery'), list=g('twofaRecoveryList');
  if(!box || !list) return;
  list.textContent=codes.join('\n');
  box.style.display='block';
}
function copyRecovery(){
  const txt=g('twofaRecoveryList')?.textContent||'';
  navigator.clipboard.writeText(txt).then(()=>toast(t('twofa.copied'))).catch(()=>toast(t('twofa.clipboardFail'), false));
}
async function enable2FA(){
  const code=(g('twofaCode')?.value||'').trim();
  const cur=_askCurrent(); if(!cur) return; const otp=_askOtp();
  try{
    const d=await fetch('/api/2fa/enable',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code,current:cur,otp:otp})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    toast(t('twofa.enabledToast')); await load2FA(); showRecovery(d.recovery);
  }catch(e){ toast('⚠ '+e, false); }
}
async function regenRecovery(){
  const cur=_askCurrent(); if(!cur) return;
  const code=prompt(t('twofa.regenPrompt'));
  if(!code) return;
  try{
    const d=await fetch('/api/2fa/recovery',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code, current:cur})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    showRecovery(d.recovery);
    toast(t('twofa.regenDone'));
  }catch(e){ toast('⚠ '+e, false); }
}
async function logoutAll(){
  if(!confirm(t('twofa.logoutConfirm'))) return;
  try{
    const d=await fetch('/api/logout/all',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    location.href='/login';
  }catch(e){ toast('⚠ '+e, false); }
}
async function disable2FA(){
  const code=(g('twofaDisableCode')?.value||'').trim();
  if(!confirm(LANG==='en'?'Disable 2FA?':LANG==='ru'?'Выключить 2FA?':'Вимкнути 2FA?')) return;
  const cur=_askCurrent(); if(!cur) return;
  try{
    const d=await fetch('/api/2fa/disable',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code,current:cur})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    toast(t('twofa.disabledToast')); await load2FA();
  }catch(e){ toast('⚠ '+e, false); }
}

async function loadPlus(){
  const box=g('plusBody'); if(!box) return;
  try{
    const [st,set]=await Promise.all([fetch('/api/license/status').then(r=>r.json()), fetch('/api/settings').then(r=>r.json())]);
    const lic=st.license||null;
    if(g('plusStatus')) g('plusStatus').textContent = lic ? (lic.plan.toUpperCase()+' · '+lic.days_left+'d') : t('plus.free');
    const row=(k,v)=>'<div style="display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid var(--brd)"><span style="color:var(--mu)">'+k+'</span><b>'+esc(String(v))+'</b></div>';
    const card=(title,price,desc)=>'<div style="background:var(--card2);border:1px solid var(--brd);border-radius:12px;padding:14px;min-width:220px;flex:1"><div style="font-weight:800">'+title+'</div><div style="font-size:22px;font-weight:800;color:var(--gr);margin:6px 0">'+price+'</div><div style="font-size:11px;color:var(--mu)">'+desc+'</div></div>';
    const pay=(id,label,val,ph)=>'<label style="font-size:11px;color:var(--mu)">'+label+'<br><input id="'+id+'" value="'+esc(val||'')+'" placeholder="'+esc(ph||'')+'" style="width:100%;margin-top:4px;font-size:12px"></label>';
    box.innerHTML =
      '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px">'
      + card(t('plus.solo'),'$7',t('plus.perMonth')) + card(t('plus.team'),'$29',t('plus.perMonth')) + card(t('plus.setup'),'$29',t('plus.once'))
      + '</div>'
      + '<div style="font-size:12px;color:var(--mu);margin-bottom:14px">'+t('plus.features')+'</div>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px">'
      + '<input id="licCode" placeholder="'+t('plus.codePh')+'" style="flex:1;min-width:260px;font-size:12px">'
      + '<button class="btn gr" '+actAttr("activateLicense")+'>'+t('plus.activate')+'</button>'
      + (lic?'<button class="btn" '+actAttr("deactivateLicense")+'>'+t('plus.deactivate')+'</button>':'')
      + '</div>'
      + (lic ? row(t('plus.plan'),lic.plan)+row(t('plus.expires'),lic.exp)+row(t('plus.days'),lic.days_left) : '<div class="al info">'+t('plus.needKey')+'</div>')
      + '<div class="ph" style="margin:18px 0 8px"><span>'+t('plus.pay')+'</span></div>'
      + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px">'
      + pay('payUsdt',t('plus.usdt'),set.pay_usdt,'T... / 0x...') + pay('payBinance',t('plus.binance'),set.pay_binance,'Binance Pay ID')
      + pay('payPayoneer',t('plus.payoneer'),set.pay_payoneer,'email@payoneer') + pay('payTg',t('plus.tg'),set.pay_tg,'@ledger_os')
      + '</div>'
      + '<div style="display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap"><button class="btn" '+actAttr("savePayDetails")+'>'+t('plus.save')+'</button><span style="font-size:11px;color:var(--mu)">'+t('plus.hint')+'</span></div>'
      + '<div style="font-size:11px;color:var(--mu);margin-top:10px">'+t('plus.trialNote')+'</div>'
      + '<div style="font-size:11px;color:var(--mu);margin-top:4px">'+t('plus.stars')+'</div>'
      + '<div class="ph" style="margin:18px 0 8px"><span>TEAM</span></div><div id="teamBox">⏳</div>';
    loadTeam();
  }catch(e){ box.innerHTML='<div class="al err">⚠ '+esc(String(e))+'</div>'; }
}
// Переклад відомих помилок API: спершу machine-readable error_code (backend),
// далі — старі текстові помилки (сумісність). Невідоме повертаємо як є.
const API_ERR_MAP = [
  // task-30: коди каналів і помилок входу/2FA — локалізуємо в UI
  [/zeusx_not_connected/i, {uk:'ZeusX не підключено — вставте access_token у Канали → поле ZeusX', en:'ZeusX is not connected — paste access_token in Channels → ZeusX field', ru:'ZeusX не подключён — вставьте access_token в Каналы → поле ZeusX'}],
  [/funpay_not_connected/i, {uk:'FunPay не підключено — вставте golden_key у Канали → поле FunPay', en:'FunPay is not connected — paste golden_key in Channels → FunPay field', ru:'FunPay не подключён — вставьте golden_key в Каналы → поле FunPay'}],
  [/eldorado_not_connected/i, {uk:'Eldorado не підключено — додайте Client ID і Secret у Канали', en:'Eldorado is not connected — add the Client ID and Secret in Channels', ru:'Eldorado не подключён — добавьте Client ID и Secret в Каналы'}],
  [/funpay_cookie_expired/i, {uk:'Cookie FunPay прострочено — увійдіть на funpay.com і оновіть golden_key у Каналах', en:'FunPay cookie expired — sign in at funpay.com and refresh golden_key in Channels', ru:'Cookie FunPay истёк — войдите на funpay.com и обновите golden_key в Каналах'}],
  [/zeusx_auth_failed/i, {uk:'ZeusX відхилив access_token — увійдіть на zeusx.com і оновіть токен у Каналах', en:'ZeusX rejected the access_token — sign in at zeusx.com and refresh it in Channels', ru:'ZeusX отклонил access_token — войдите на zeusx.com и обновите токен в Каналах'}],
  [/invalid_otp/i, {uk:'Невірний код 2FA', en:'Wrong 2FA code', ru:'Неверный код 2FA'}],
  [/otp_required/i, {uk:'Введіть 6-значний код 2FA', en:'Enter the 6-digit 2FA code', ru:'Введите 6-значный код 2FA'}],
  [/too_many_attempts/i, {uk:'Забагато спроб — зачекайте кілька хвилин', en:'Too many attempts — wait a few minutes', ru:'Слишком много попыток — подождите несколько минут'}],
  [/invalid_password/i, {uk:'Невірний пароль', en:'Wrong password', ru:'Неверный пароль'}],
  [/password_too_short/i, {uk:'Пароль має бути мінімум 8 символів', en:'Password must be at least 8 characters', ru:'Пароль должен быть минимум 8 символов'}],
  [/password_same/i, {uk:'Новий пароль має відрізнятися від поточного', en:'The new password must differ from the current one', ru:'Новый пароль должен отличаться от текущего'}],
  [/password_disabled/i, {uk:'Пароль вимкнено', en:'Password is disabled', ru:'Пароль отключён'}],
  [/step_up_required/i, {uk:'Потрібен поточний пароль і 2FA-код', en:'Current password and 2FA code required', ru:'Нужен текущий пароль и 2FA-код'}],
  [/enable_password_first/i, {uk:'Спочатку увімкни пароль входу', en:'Enable a login password first', ru:'Сначала включи пароль входа'}],
  [/setup_secret_first/i, {uk:'Спочатку згенеруй секрет', en:'Generate the 2FA secret first', ru:'Сначала сгенерируй секрет'}],
  [/csrf_token_missing/i, {uk:'CSRF: онови сторінку (Ctrl+F5)', en:'CSRF: reload the page (Ctrl+F5)', ru:'CSRF: обнови страницу (Ctrl+F5)'}],
  [/zeusx_cookie_missing_token/i, {uk:'У cookie ZeusX немає access_token — скопіюйте повний cookie', en:'The ZeusX cookie has no access_token — copy the full cookie', ru:'В cookie ZeusX нет access_token — скопируйте полный cookie'}],
  [/cookie_too_long/i, {uk:'Cookie задовгий (макс. 8000 символів)', en:'Cookie is too long (max 8000 characters)', ru:'Cookie слишком длинный (макс. 8000 символов)'}],
  [/gmail_nothing_to_save/i, {uk:'Немає що зберігати', en:'Nothing to save', ru:'Нечего сохранять'}],
  [/nothing_to_save/i, {uk:'Немає що зберігати', en:'Nothing to save', ru:'Нечего сохранять'}],
  [/gmail_invalid_address/i, {uk:'Невірна Gmail-адреса', en:'Invalid Gmail address', ru:'Неверный Gmail-адрес'}],
  [/gmail_credentials_required/i, {uk:'Вкажи адресу і App Password', en:'Enter the address and App Password', ru:'Укажите адрес и App Password'}],
  [/gmail_notifications_disabled/i, {uk:'Поштові сповіщення вимкнено', en:'Mail notifications are disabled', ru:'Почтовые уведомления отключены'}],
  [/gmail_login_failed/i, {uk:'Не вдалося увійти в Gmail — перевір App Password', en:'Gmail sign-in failed — check the App Password', ru:'Не удалось войти в Gmail — проверьте App Password'}],
  [/gmail_not_configured/i, {uk:'Gmail не налаштовано', en:'Gmail is not configured', ru:'Gmail не настроен'}],
  [/tg_not_configured/i, {uk:'Вкажи токен і chat_id', en:'Token and chat_id are required', ru:'Укажите токен и chat_id'}],
  [/tg_disabled/i, {uk:'Telegram-сповіщення вимкнено', en:'Telegram notifications are disabled', ru:'Telegram-уведомления отключены'}],
  [/check_in_progress/i, {uk:'Перевірка вже виконується', en:'A check is already running', ru:'Проверка уже выполняется'}],
  [/https_openssl_missing/i, {uk:'OpenSSL не знайдено — встанови або вкажи cert/key вручну', en:'OpenSSL not found — install it or set cert/key manually', ru:'OpenSSL не найден — установите или укажите cert/key вручную'}],
  [/zeusx_seller_missing/i, {uk:'На ZeusX не знайдено продавця — увійдіть у кабінет продавця', en:'No ZeusX seller found — sign in to the seller cabinet', ru:'На ZeusX не найден продавец — войдите в кабинет продавца'}],
  [/eldorado_api_error/i, {uk:'Eldorado API повернув помилку — спробуй пізніше', en:'Eldorado API returned an error — try again later', ru:'Eldorado API вернул ошибку — попробуйте позже'}],
  [/funpay_api_error/i, {uk:'FunPay повернув помилку — оновіть cookie', en:'FunPay returned an error — refresh the cookie', ru:'FunPay вернул ошибку — обновите cookie'}],
  [/zeusx_api_error/i, {uk:'ZeusX API повернув помилку — спробуй оновити пізніше', en:'ZeusX API returned an error — try refreshing later', ru:'ZeusX API вернул ошибку — попробуйте обновить позже'}],
  [/unknown_platform/i, {uk:'Невідома платформа', en:'Unknown platform', ru:'Неизвестная платформа'}],
  [/bad_request/i, {uk:'Некоректний запит', en:'Bad request', ru:'Некорректный запрос'}],
  [/no_data/i, {uk:'Немає даних', en:'No data', ru:'Нет данных'}],
  // сумісність зі старими текстовими помилками сервера
  [/^team plan required\.?$/i, {uk:'Потрібен командний тариф', en:'A team plan is required', ru:'Требуется командный тариф'}],
  [/потрібен поточний пароль і 2FA-код/i, {uk:'Потрібен поточний пароль і 2FA-код', en:'Current password and 2FA code required', ru:'Нужен текущий пароль и 2FA-код'}],
  [/Спочатку увімкни пароль входу/i, {uk:'Спочатку увімкни пароль входу', en:'Enable a login password first', ru:'Сначала включи пароль входа'}],
  [/Спочатку згенеруй секрет/i, {uk:'Спочатку згенеруй секрет', en:'Generate the 2FA secret first', ru:'Сначала сгенерируй секрет'}],
  [/Невірний код 2FA|Невірний код/i, {uk:'Невірний код 2FA', en:'Wrong 2FA code', ru:'Неверный код 2FA'}],
  [/Пароль вимкнено/i, {uk:'Пароль вимкнено', en:'Password is disabled', ru:'Пароль отключён'}],
  [/Невірний поточний пароль|Невірний пароль/i, {uk:'Невірний поточний пароль', en:'Wrong current password', ru:'Неверный текущий пароль'}],
  [/мінімум 8/i, {uk:'Пароль має бути мінімум 8 символів', en:'Password must be at least 8 characters', ru:'Пароль должен быть минимум 8 символов'}]
];
function _apiErrMapped(s){
  for(const pair of API_ERR_MAP){ if(pair[0].test(s)) return pair[1][LANG] || pair[1].uk; }
  return '';
}
function apiErrText(msg){
  let s = '';
  if(msg && typeof msg === 'object'){
    const code = String(msg.error_code || msg.code || '').trim();
    const byCode = code ? _apiErrMapped(code) : '';
    if(byCode) return byCode;
    s = String(msg.error == null ? '' : msg.error);
  } else {
    s = String(msg == null ? '' : msg);
  }
  s = s.trim();
  return _apiErrMapped(s) || s;
}
async function loadTeam(){
  const box=g('teamBox'); if(!box) return;
  const L=(uk,en,ru)=>LANG==='en'?en:(LANG==='ru'?ru:uk);
  try{
    const d=await fetch('/api/team').then(r=>r.json());
    if(!d.ok){ box.innerHTML='<div class="al info">'+esc(apiErrText(d))+'</div>'; return; }
    const rows=(d.members||[]).filter(m=>m.active).map(m=>'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--brd)"><span>'+esc(m.name)+' · <b>'+esc(m.role)+'</b></span><button class="btn" style="font-size:11px;padding:4px 8px" '+actAttr("teamRemoveMember",[m.id])+'>✕</button></div>').join('');
    const inv=(d.invites||[]).map(i=>'<div style="font-size:11px;color:var(--mu);padding:4px 0">'+esc(i.name)+' · '+esc(i.role)+' · <a style="color:var(--gr)" target="_blank" rel="noopener noreferrer" href="'+location.origin+'/join?token='+encodeURIComponent(i.token)+'">'+L('посилання','link','ссылка')+'</a></div>').join('');
    box.innerHTML='<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px"><input id="teamName" placeholder="'+L('Ім’я','Name','Имя')+'" style="flex:1;min-width:160px;font-size:12px"><select id="teamRole" style="font-size:12px;width:auto"><option value="manager">manager</option><option value="viewer">viewer</option></select><button class="btn gr" '+actAttr("teamInvite")+'>'+L('Створити інвайт','Create invite','Создать инвайт')+'</button></div><div id="teamLink" style="font-size:12px;color:var(--gr);word-break:break-all;margin-bottom:6px"></div>'+(rows||'<div class="none">'+L('Немає учасників','No members','Нет участников')+'</div>')+(inv?'<div style="margin-top:8px">'+inv+'</div>':'');
  }catch(e){ box.innerHTML='<div class="al err">⚠ '+esc(String(e))+'</div>'; }
}
async function teamInvite(){
  const L=(uk,en,ru)=>LANG==='en'?en:(LANG==='ru'?ru:uk);
  try{
    const name=(g('teamName')&&g('teamName').value||'').trim();
    const role=(g('teamRole')&&g('teamRole').value)||'viewer';
    const d=await fetch('/api/team/invite',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,role,days:30})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+apiErrText(d), false); return; }
    if(g('teamLink')) g('teamLink').textContent=d.link;
    toast(L('Інвайт створено','Invite created','Инвайт создан'));
    loadTeam();
  }catch(e){ toast('⚠ '+e, false); }
}
async function teamRemoveMember(id){
  try{ await fetch('/api/team/remove',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})}); loadTeam(); }catch(e){ toast('⚠ '+e, false); }
}

async function activateLicense(){
  const code=(g('licCode')&&g('licCode').value||'').trim();
  if(!code){ toast(t('plus.codePh'), false); return; }
  try{
    const d=await fetch('/api/license/activate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast(t('plus.activated')+' · '+d.license.plan);
    setTimeout(()=>location.reload(), 700);
  }catch(e){ toast('⚠ '+e, false); }
}
async function deactivateLicense(){
  if(!confirm(t('plus.deactivate')+'?')) return;
  try{
    await fetch('/api/license/deactivate',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    setTimeout(()=>location.reload(), 500);
  }catch(e){ toast('⚠ '+e, false); }
}
async function savePayDetails(){
  try{
    const body={pay_usdt:(g('payUsdt')&&g('payUsdt').value)||'', pay_binance:(g('payBinance')&&g('payBinance').value)||'', pay_payoneer:(g('payPayoneer')&&g('payPayoneer').value)||'', pay_tg:(g('payTg')&&g('payTg').value)||''};
    await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    toast(t('plus.saved'));
  }catch(e){ toast('⚠ '+e, false); }
}

async function loadMobile(){
  const box=g('mobileBody'); if(!box) return;
  const L=(uk,en,ru)=>LANG==='en'?en:(LANG==='ru'?ru:uk);
  try{
    const d=await fetch('/api/mobile/info').then(r=>r.json());
    const items=(d.items||[]);
    if(!items.length){ box.innerHTML='<div class="al info">'+L('Посилання недоступне: застосунок слухає лише 127.0.0.1. Запусти з GT_BIND=0.0.0.0 для доступу з телефона.','No link: the app listens on 127.0.0.1 only. Start with GT_BIND=0.0.0.0 to allow phones.','Ссылка недоступна: приложение слушает только 127.0.0.1. Запусти с GT_BIND=0.0.0.0 для доступа с телефона.')+'</div>'; return; }
    window.__mobileItems=items;
    const sel=items.map((it,i)=>'<option value="'+i+'">'+esc(it.label==='lan'?L('локальна мережа','local network','локальная сеть'):L('поточне посилання','current link','текущая ссылка'))+' — '+esc(it.url)+'</option>').join('');
    box.innerHTML='<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:10px"><select id="mobileSel" '+actAttr("renderMobileQr",[],"change")+' style="flex:1;min-width:240px;font-size:12px">'+sel+'</select><button class="btn" '+actAttr("copyMobileLink")+' style="font-size:12px;padding:6px 10px">⧉ '+L('Копіювати','Copy','Копировать')+'</button></div>'
      + '<div style="display:flex;gap:14px;flex-wrap:wrap;align-items:flex-start"><img id="mobileQr" alt="QR" style="width:180px;height:180px;background:#fff;border-radius:10px;padding:6px"><div style="flex:1;min-width:220px;line-height:1.7">'+L('Відскануй QR телефоном.','Scan the QR with your phone.','Отсканируй QR телефоном.')+'<br>'+L('Якщо є пароль — введи його на телефоні.','If a password is set, enter it on the phone.','Если есть пароль — введи его на телефоне.')+(d.auth?'<br><b style="color:var(--gr)">'+L('Потрібен пароль','Password required','Нужен пароль')+'</b>':'')+'</div></div>';
    if(!d.lan_ok && /(^|\/\/)(127\.0\.0\.1|localhost)/.test(String(d.origin||''))){ box.insertAdjacentHTML('beforeend','<div class="al info" style="margin-top:8px">'+L('Телефон у тій самій Wi‑Fi мережі зможе відкрити застосунок, якщо запустити його з GT_BIND=0.0.0.0. Зараз сервер слухає лише 127.0.0.1.','A phone on the same Wi‑Fi can open the app if you start it with GT_BIND=0.0.0.0. The server currently listens on 127.0.0.1 only.','Телефон в той же Wi‑Fi сети сможет открыть приложение, если запустить его с GT_BIND=0.0.0.0. Сейчас сервер слушает только 127.0.0.1.')+'</div>'); }
    renderMobileQr();
  }catch(e){ box.innerHTML='<div class="al err">⚠ '+esc(String(e))+'</div>'; }
}
function renderMobileQr(){
  const items=window.__mobileItems||[]; const sel=g('mobileSel'); const img=g('mobileQr'); if(!img) return;
  const it=items[Number(sel&&sel.value||0)]; if(!it){ img.style.display='none'; return; }
  img.style.display='block';
  let _u=String(it.url||'');
  if(window.__mobileV) _u += (_u.includes('?')?'&':'?')+'m='+window.__mobileV;
  img.src='/api/mobile/qr?url='+encodeURIComponent(_u)+'&t='+Date.now();
}
async function copyMobileLink(){
  const items=window.__mobileItems||[]; const sel=g('mobileSel'); const it=items[Number(sel&&sel.value||0)]; if(!it) return;
  try{ await navigator.clipboard.writeText(it.url); toast('⧉ '+it.url); }catch(e){ prompt('URL', it.url); }
}

function setCompact(on){
  document.body.classList.toggle('compact-ui', !!on);
  try{ localStorage.setItem('gt_compact', on?'1':'0'); }catch(e){}
  const cb=g('compactMode'); if(cb) cb.checked=!!on;
}
try{ if(localStorage.getItem('gt_compact')==='1') document.body.classList.add('compact-ui'); }catch(e){}

async function refreshMobile(){
  const L=(uk,en,ru)=>LANG==='en'?en:(LANG==='ru'?ru:uk);
  window.__mobileV=Date.now();
  await loadMobile();
  const el=g('mobileUpdated');
  if(el) el.textContent=L('Оновлено: ','Updated: ','Обновлено: ')+new Date().toLocaleTimeString();
  toast(L('QR оновлено','QR refreshed','QR обновлён'));
}

function initDesktopPrefs(){
  const panel=g('desktopPanel'); if(!panel) return;
  if(!(window.pywebview && window.pywebview.api && window.pywebview.api.get_prefs)){ panel.style.display='none'; return; }
  try{ window.pywebview.api.get_prefs().then(p=>{ const cb=g('closeToTray'); if(cb) cb.checked = !!(p&&p.close_to_tray); const cm=g('compactMode'); if(cm) cm.checked=(localStorage.getItem('gt_compact')==='1'); panel.style.display='block'; }).catch(()=>{ panel.style.display='none'; }); }catch(e){ panel.style.display='none'; }
}
async function saveDesktopPrefs(){
  try{
    const on=!!(g('closeToTray')&&g('closeToTray').checked);
    await window.pywebview.api.set_close_to_tray(on);
    toast((on?'✅ ':'✅ ')+(LANG==='en'?'Close to tray: ':(LANG==='ru'?'Сворачивать в трей: ':'Закривати в трей: '))+(on?'ON':'OFF'));
  }catch(e){ toast('⚠ '+e, false); }
}
window.addEventListener('pywebviewready', ()=>setTimeout(initDesktopPrefs, 300));

async function saveScraperKeys(){
  const el=g('stScraperKeys'); if(!el) return;
  const lines=(el.value||'').split(/[\n,]+/).map(x=>x.trim()).filter(Boolean);
  try{
    const d=await fetch('/api/secrets/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scraper_api_keys:lines})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(apiErrText(d)||d.error||''), false); return; }
    el.value=''; if(g('stScraperKeysInfo')) g('stScraperKeysInfo').textContent=lines.length+' saved';
    toast(LANG==='en'?'✅ ScraperAPI keys saved':LANG==='ru'?'✅ Ключи ScraperAPI сохранены':'✅ Ключі ScraperAPI збережено');
  }catch(e){ toast('⚠ '+e, false); }
}

async function loadSettings(){
  try{
    const d = await fetch('/api/settings').then(r=>r.json());
    if(d.currency) _cur = d.currency;
    _rate = parseFloat(d.usd_uah)||0;
    // Захист від старих/зіпсованих налаштувань, де курс зберігся ×100:
    // інакше Overview показував суму у 100 разів більшою за Deals.
    if((_cur==='UAH' && _rate > 200) || (_cur==='RUB' && _rate > 500)) _rate = _rate/100;
    _currencyManual = !!d.currency_manual;
    applyCurrency();
    if(g('plCur')){ g('plCur').value = _cur; }
    if(g('plFx')){ g('plFx').value = (_cur === 'USD' ? 1 : (_rate || '')); }
    if(g('rateVal')) g('rateVal').value = _rate ? _rate.toFixed(2) : '';
    if(g('rateInfo')) g('rateInfo').textContent = d.rate_ts
      ? (t('cur.updated')+' '+new Date(d.rate_ts*1000).toLocaleString(dateLocale())+' · '+(d.rate_source||''))
      : (LANG==='ru'?'курс ещё не задан':LANG==='en'?'rate not set yet':'курс ще не задано');
    if(!_rateAutoDone){
      _rateAutoDone = true;
      const _stale = !d.rate_ts || (Date.now()/1000 - Number(d.rate_ts) > 6*3600);
      if(_cur !== 'USD' && _stale) setTimeout(()=>{ try{ refreshRate(); }catch(e){} }, 400);
    }
    if(g('cloudDir')) g('cloudDir').value = d.cloud_dir || '';
    if(g('backupHours')) g('backupHours').value = d.backup_hours || 24;
    if(g('backupKeep')) g('backupKeep').value = d.backup_keep || 30;
    if(g('backupEncrypt')) g('backupEncrypt').checked = !!d.backup_encrypt;
    if(g('backupInfo')) g('backupInfo').textContent = d.backup_last_ts
      ? (t('bk.last')+': '+new Date(d.backup_last_ts*1000).toLocaleString(dateLocale())+' · '+(d.backup_last_status||'')+(d.backup_last_verify?(' · '+t('bk.check')+': '+d.backup_last_verify):'')+(d.backup_last_restore_test?(' · '+t('bk.restore')+': '+d.backup_last_restore_test):'')+(d.backup_password_protected?' · 🔐 DPAPI':''))
      : (LANG==='ru'?'Автобэкап ещё не запускался':LANG==='en'?'Auto-backup has not run yet':'Автобекап ще не запускався');
    if(g('targetPrices')) g('targetPrices').value = (d.price_targets || []).map(x => x.q + ' | ' + x.max).join('\n');
    ['g2g','gameflip','pa','zeusx','funpay','eldorado','other'].forEach(k=>{
      const el=g('pd_'+k); if(el) el.value=(d.payout_days&&d.payout_days[k]!=null)?d.payout_days[k]:3;
    });
    if(g('cloudInfo')) g('cloudInfo').innerHTML = d.cloud_effective
      ? ((LANG==='ru'?'Копирование в: ':LANG==='en'?'Copying to: ':'Копіювання у: ')+'<code>'+esc(d.cloud_effective)+'</code> '+(d.cloud_exists?'✓':(LANG==='ru'?'· папка создастся при бэкапе':LANG==='en'?'· folder will be created on backup':'· папка створиться при бекапі')))
      : (LANG==='ru'?'⚠ Облако не найдено — укажи папку вручную':LANG==='en'?'⚠ Cloud folder not found — set it manually':'⚠ Хмару не знайдено — вкажи папку вручну');
    const https = d.https||{};
    if(g('httpsEnabled')) g('httpsEnabled').checked = !!https.enabled;
    if(g('httpsCert')) g('httpsCert').value = https.cert||'';
    if(g('httpsKey')) g('httpsKey').value = https.key||'';
    if(g('httpsInfo')) g('httpsInfo').textContent = https.active
      ? (LANG==='ru'?'✅ HTTPS активен (после перезапуска)':LANG==='en'?'✅ HTTPS active (after restart)':'✅ HTTPS активний (після перезапуску)')
      : https.enabled
        ? (LANG==='ru'?'⚠ включён, но cert/key не найден — исправь и перезапусти':LANG==='en'?'⚠ enabled, but cert/key not found — fix and restart':'⚠ увімкнено, але cert/key не знайдено — виправ і перезапусти')
        : (LANG==='ru'?'HTTPS отключён · на хостинге HTTPS обычно обеспечивает прокси':LANG==='en'?'HTTPS disabled · on hosting a proxy usually provides HTTPS':'HTTPS вимкнено · на хостингу HTTPS зазвичай забезпечує проксі');
    const tg = d.tg||{};
    if(g('tgChat')) g('tgChat').value = tg.chat_id||'';
    if(typeof d.onboarded !== 'undefined') _onboarded = !!d.onboarded;
    if(d.app_name){ window._appName = d.app_name; try{ localStorage.setItem('gt_appname', d.app_name); }catch(e){} applyAppName(); }
    if(d.zeusx_tier){
      _zeusxTier = String(d.zeusx_tier);
      try{ localStorage.setItem('gt_zeusx_tier', _zeusxTier); }catch(e){}
      if(g('plPlatform')?.value === 'zeusx'){ try{ applyZeusTier(_zeusxTier, false); }catch(e){} }
    }
    if(d.fee_profiles){
      FEE_PROFILES = {
        funpay: Number(d.fee_profiles.funpay ?? FEES.funpay),
        eldorado: Number(d.fee_profiles.eldorado ?? ED_FEE),
        other: Number(d.fee_profiles.other ?? (FEES.other||0)),
        games: d.fee_profiles.games || {}
      };
      if(g('feeFunpay')) g('feeFunpay').value=(FEE_PROFILES.funpay*100).toFixed(1).replace(/\.0$/,'');
      if(g('feeEldorado')) g('feeEldorado').value=(FEE_PROFILES.eldorado*100).toFixed(1).replace(/\.0$/,'');
      if(g('feeOther')) g('feeOther').value=(FEE_PROFILES.other*100).toFixed(1).replace(/\.0$/,'');
      if(g('feeGames')){
        const lines=[];
        Object.keys(FEE_PROFILES.games||{}).forEach(name=>{
          const row=FEE_PROFILES.games[name]||{};
          Object.keys(row).forEach(plat=>lines.push(name+' | '+plat+' | '+(Number(row[plat])*100).toFixed(1).replace(/\.0$/,'')));
        });
        g('feeGames').value=lines.join('\n');
      }
      try{ applyProfileFee(); }catch(e){}
    }
  if(d.lang && d.lang !== LANG){ LANG = d.lang; try{ localStorage.setItem('gt_lang', LANG); }catch(e){} }
  applyLang();
  try{ if(g('tab-overview') && g('tab-overview').classList.contains('on')) renderOverview(); }catch(e){}
  // task-29: прибрано авто-перемикання валюти за мовою (UX-03) — мова й валюта
  // незалежні; валюта лишається тією, що обрана в онбордингу або в Налаштуваннях.
  try{ load2FA(); }catch(e){}
  try{ loadAudit(); }catch(e){}
  if(g('tgEnabled')) g('tgEnabled').checked = !!tg.enabled;
  if(g('autoAddOrders')){ g('autoAddOrders').checked = !!d.auto_add_orders; if(!GT_PAID){ g('autoAddOrders').disabled = true; g('autoAddOrders').parentElement.title = t('plus.needKey'); } }
  if(g('vaultEnabled')){ g('vaultEnabled').checked = !!d.vault_enabled; g('vaultEnabled').disabled = !d.vault_available; }
  const nt = d.notify || {};
  const map = {ntOrder:'order', ntMessage:'message', ntWatchdog:'watchdog', ntAgent:'agent',
               ntDigest:'digest', ntNew:'new', ntPrice:'price', ntRestock:'restock', ntDeal:'deal', ntDeadstock:'deadstock'};
  Object.keys(map).forEach(id => { if(g(id)) g(id).checked = !!nt[map[id]]; });
    if(g('tgPrice')) g('tgPrice').checked = tg.notify_price !== false;
    if(g('tgNew')) g('tgNew').checked = tg.notify_new !== false;
    if(g('tgMail')) g('tgMail').checked = tg.notify_mail !== false;
    if(g('tgStatus')) g('tgStatus').textContent = tg.configured
      ? ('✅ '+(LANG==='ru'?'настроено':LANG==='en'?'configured':'налаштовано')+(tg.enabled?(LANG==='ru'?' · включено':LANG==='en'?' · enabled':' · увімкнено'):(LANG==='ru'?' · отключено':LANG==='en'?' · disabled':' · вимкнено')))
      : (LANG==='ru'?'⚠ не настроено':LANG==='en'?'⚠ not configured':'⚠ не налаштовано');
    const gm = d.gmail || {};
    if(g('gmailUser')) g('gmailUser').value = gm.user || '';
    if(g('recoveryEmail')) g('recoveryEmail').value = d.recovery_email || (gm.user || '');
    renderGmailInfo(gm);
    const au = d.auth || {};
    window.AUTH_ENABLED = !!d.auth_enabled;
if(g('pwStatus')) g('pwStatus').textContent = d.auth_enabled ? t('pw.statusOn') : t('pw.statusOff');
    if(g('pwEnableBtn')) g('pwEnableBtn').style.display = d.auth_enabled ? 'none' : '';
    if(g('pwDisableBtn')) g('pwDisableBtn').style.display = d.auth_enabled ? '' : 'none';
    const am = g('authModeInfo');
    if(am){
      if(au.mode === 'off'){
        am.style.display='block';
        const _off = LANG==='ru'
          ? 'Доступ открыт для всех, у кого есть ссылка. Включите пароль, если приложение доступно из интернета.'
          : LANG==='en'
            ? 'Access is open to anyone with the link. Enable a password if the app is reachable from the internet.'
            : 'Доступ відкритий для всіх, хто має посилання. Увімкніть пароль, якщо застосунок доступний з інтернету.';
        am.innerHTML = '🔓 <b>'+t('pw.statusOff')+'</b>' + (au.access_required ? ' · Access header required' : '') + '. ' + _off;
      } else { am.style.display='none'; am.innerHTML=''; }
    }
    fetch('/api/tunnel').then(r=>r.json()).then(t=>{
      const el=g('tunnelInfo'); if(!el) return;
      el.innerHTML = (t && t.url)
        ? '🌐 '+(LANG==='ru'?'Туннель: ':LANG==='en'?'Tunnel: ':'Тунель: ')+'<a href="'+esc(safeLinkUrl(t.url))+'" rel="noopener noreferrer" target="_blank" style="color:var(--a1)">'
          + esc(t.url.replace('https://','')) + '</a>'
        : (LANG==='ru'?'🌐 Туннель: адрес не найден (нет лога cloudflared)':LANG==='en'?'🌐 Tunnel: no address found (no cloudflared log)':'🌐 Тунель: адресу не знайдено (немає логу cloudflared)');
    }).catch(()=>{});
    if(g('statsTable') && g('tab-stats') && g('tab-stats').classList.contains('on')) renderStats();
    if(g('edList')) renderEldorado();
    // Якщо курс ще не заданий — тихо пробуємо взяти з НБУ
    if(!_rate){
      fetch('/api/rate').then(r=>r.json()).then(d=>{
        if(!d.ok) return;
        _rate = parseFloat(d.usd_uah)||0;
        if(g('rateVal')) g('rateVal').value = _rate?_rate.toFixed(2):'';
        if(g('rateInfo')) g('rateInfo').textContent = t('cur.updated')+' '+new Date((d.rate_ts||0)*1000).toLocaleString(dateLocale())+' · '+(d.source||'');
        if(g('edList')) renderEldorado();
        if(g('tab-stats') && g('tab-stats').classList.contains('on')) renderStats();
      }).catch(()=>{});
    }
    if(g('tab-setup') && g('tab-setup').classList.contains('on')) diagLoad();
  }catch(e){}
}

async function refreshRate(){
  try{
    if(_cur === 'USD'){
      _rate = 1;
      toast(t('cur.baseToast'));
      await loadSettings();
      return;
    }
    toast(t('cur.nbu'));
    const d = await fetch('/api/rate?refresh=1').then(r=>r.json());
    if(d.ok){ _rate = parseFloat(d.usd_uah)||0; toast(t('cur.refreshed')+' '+_rate.toFixed(2)+' '+curSym()); restoreMoneyText(); await loadSettings(); restoreMoneyText(); try{ convertMoneyText(document.body); }catch(e){} }
    else toast(t('cur.nbuFail'), false);
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveRate(){
  try{ restoreMoneyText(); }catch(e){}
  const v = parseFloat(g('rateVal').value)||0;
  try{
    await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({usd_uah:v})});
    _rate = v;
    toast(t('cur.set')+': '+v.toFixed(2)+' '+curSym());
    await loadSettings(); renderStats();
  }catch(e){ toast('⚠ '+e, false); }
}

async function tgDisconnect(){
  const q = LANG==='ru' ? 'Отключить Telegram-бота?' : LANG==='en' ? 'Disconnect the Telegram bot?' : 'Відключити Telegram-бота?';
  if(!confirm(q)) return;
  try{
    const d = await fetch('/api/tg/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({clear:true})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast(LANG==='ru'?'✅ Telegram отключён':LANG==='en'?'✅ Telegram disconnected':'✅ Telegram відключено');
    loadSettings();
  }catch(e){ toast('⚠ '+e, false); }
}
async function gmailDisconnect(){
  const q = LANG==='ru' ? 'Отключить Gmail?' : LANG==='en' ? 'Disconnect Gmail?' : 'Відключити Gmail?';
  if(!confirm(q)) return;
  try{
    const d = await fetch('/api/gmail/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({clear:true})}).then(r=>r.json());
    if(!d.ok){ toast('⚠ '+(d.error||''), false); return; }
    toast(LANG==='ru'?'✅ Gmail отключён':LANG==='en'?'✅ Gmail disconnected':'✅ Gmail відключено');
    loadSettings(); loadGmailStatus();
  }catch(e){ toast('⚠ '+e, false); }
}
async function saveTg(){
  const body = {
    token: (g('tgToken').value||'').trim(),
    chat_id: (g('tgChat').value||'').trim(),
    enabled: g('tgEnabled').checked,
    notify_mail: g('tgMail') ? g('tgMail').checked : true,
  };
  try{
    const d = await fetch('/api/tg/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body)}).then(r=>r.json());
    if(d.ok){ g('tgToken').value=''; toast('✅ Telegram збережено'); await loadSettings(); }
    else toast('⚠ '+(d.error||'помилка'), false);
  }catch(e){ toast('⚠ '+e, false); }
}

async function saveNotify(){
  const val = {
    order: !!(g('ntOrder') && g('ntOrder').checked),
    message: !!(g('ntMessage') && g('ntMessage').checked),
    watchdog: !!(g('ntWatchdog') && g('ntWatchdog').checked),
    agent: !!(g('ntAgent') && g('ntAgent').checked),
    digest: !!(g('ntDigest') && g('ntDigest').checked),
    new: !!(g('ntNew') && g('ntNew').checked),
    price: !!(g('ntPrice') && g('ntPrice').checked),
    restock: !!(g('ntRestock') && g('ntRestock').checked),
    deal: !!(g('ntDeal') && g('ntDeal').checked),
    deadstock: !!(g('ntDeadstock') && g('ntDeadstock').checked),
  };
  try{
    const d = await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({notify: val})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    const on = Object.keys(val).filter(k => val[k]).length;
    toast('✅ Сповіщення: увімкнено ' + on + ' з 10');
  }catch(e){ toast('⚠ ' + e, false); }
}

async function testTg(){
  try{
    toast('⏳ Надсилаю тест...');
    const d = await fetch('/api/tg/test',{method:'POST',headers:{'Content-Type':'application/json'},
      body:'{}'}).then(r=>r.json());
    toast(d.ok?'📨 Тест надіслано в Telegram!':'⚠ '+(d.error||'не вдалось'), !!d.ok);
  }catch(e){ toast('⚠ '+e, false); }
}

