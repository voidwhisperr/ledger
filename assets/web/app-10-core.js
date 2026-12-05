
// (v4.5: 326 демо-записів IMPORTED_DATA видалено — вони засівались у реальний P&L)
// (v4.6: ручне внесення продажу більше не шле Telegram — тільки пошта + ціль)
// ═══════════════════════════════════════════════
// STATE
// ═══════════════════════════════════════════════
let purchases=[];
let plPg=1, plFilt=[], plSig='';
// Комісії приходять з Python (єдине джерело істини: PLATFORM_FEES/PAYOUT_FEES/ED_FEE)
const FEE_CFG = window.__FEE_CONFIG__;
const GT_PAID = window.__PAID_MODE__;
const FEES        = FEE_CFG.fees;                 // комісія майданчика → P&L
const PAYOUT_FEES = FEE_CFG.payout;               // вивід грошей → калькулятор
const ED_FEE      = FEE_CFG.ed;                   // ELDORADO
let FEE_PROFILES = {funpay: FEES.funpay, eldorado: ED_FEE, other: (FEES.other||0), games:{}};
const PLATFORM_FEES = {                           // калькулятор = майданчик + вивід
  zeusx:  (FEES.zeusx  || 0) + (PAYOUT_FEES.zeusx  || 0),
  funpay: (FEES.funpay || 0) + (PAYOUT_FEES.funpay || 0),
};
let supLoaded=false;
const PP=25; // per page

// Локальна дата YYYY-MM-DD (toISOString() дає UTC: з 00:00 до 03:00 в Україні
// «сьогодні» показувало вчорашній день і записи падали в чужий місяць)
function localDate(d){
  const x = d ? new Date(d) : new Date();
  return new Date(x.getTime() - x.getTimezoneOffset()*60000).toISOString().slice(0,10);
}
function todayLocal(){ return localDate(); }
function safeParse(text, fallback){
  try{ const v = JSON.parse(text); return v==null ? fallback : v; }
  catch(e){ return fallback; }
}
function safeArray(text){
  const v = safeParse(text, []);
  return Array.isArray(v) ? v : [];
}

// Динамічні місяці у фільтрах (замість захардкожених «Січень/Лютий 2026»)
const MONTH_NAMES={
  uk:['Січень','Лютий','Березень','Квітень','Травень','Червень',
      'Липень','Серпень','Вересень','Жовтень','Листопад','Грудень'],
  en:['January','February','March','April','May','June',
      'July','August','September','October','November','December'],
  ru:['Январь','Февраль','Март','Апрель','Май','Июнь',
      'Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь']
};
let _monthsSig='';
function monthLabel(key){
  const p=String(key).split('-');
  const names=MONTH_NAMES[LANG]||MONTH_NAMES.uk;
  return (names[(+p[1])-1]||key)+' '+p[0];
}
function fillMonthOptions(){
  const keys=[...new Set(purchases.map(p=>(p.date||'').slice(0,7)).filter(k=>/^\d{4}-\d{2}$/.test(k)))]
    .sort().reverse();
  const sig=LANG+'|'+keys.join(',');
  if(sig===_monthsSig) return;
  _monthsSig=sig;
  const html=keys.map(k=>`<option value="m:${k}">${monthLabel(k)}</option>`).join('');
  const a=g('plMonthGroup'), b=g('statsMonthGroup');
  if(a) a.innerHTML=html;
  if(b) b.innerHTML=html;
  // після перебудови optgroup повертаємо вибір користувача
  ['plDateFilter','statsPeriod'].forEach(id=>{
    const el=g(id); if(!el) return; const v=el.value; el.value=v;
  });
}
// INIT


function g(i){return document.getElementById(i)}

// ═══════════════════════════════════════════════
// 🔐 CSRF: токен з cookie → заголовок X-GT-CSRF для всіх мутацій
//    (працює за будь-яким доменом/проксі; без нього POST відхиляється)
// ═══════════════════════════════════════════════
function csrfToken(){
  const m = document.cookie.match(/(?:^|;\s*)gt_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : '';
}
function _sameOrigin(u){
  try{
    const base = (window.location && window.location.origin) || location.origin;
    return new URL(String(u), base).origin === base;
  }catch(e){ return false; }
}
const _nativeFetch = window.fetch.bind(window);
window.fetch = function(url, opts){
  opts = opts || {};
  const method = (opts.method || 'GET').toUpperCase();
  if(method !== 'GET' && method !== 'HEAD' && _sameOrigin(url)){
    const t = csrfToken();
    if(t){
      const h = new Headers(opts.headers || {});
      h.set('X-GT-CSRF', t);
      opts.headers = h;
    }
  }
  return _nativeFetch(url, opts);
};

// ═══════════════════════════════════════════════
// 🎨 ТЕМИ
// ═══════════════════════════════════════════════
const THEMES = {
  ledger:{bg:'#08090A',bg2:'#0B0C0E',card:'#0B0C0E',card2:'#111214',brd:'#1D1F23',
          a1:'#EDEEF0',a2:'#D9A05B',a3:'#8B95F0',a4:'#8FBFD9',a5:'#4CB782',
          tx:'#E6E6E6',mu:'#82878F',gr:'#4CB782',rd:'#E08A8A',yw:'#D9A05B'},
  slate:{bg:'#0d1017',bg2:'#11151e',card:'#151a24',card2:'#1b2130',brd:'#28303f',
         a1:'#7c8cff',a2:'#ff7a59',a3:'#a78bfa',a4:'#22d3ee',a5:'#34d399',
         tx:'#e9ebf2',mu:'#8b95a9',gr:'#34d399',rd:'#f87171',yw:'#fbbf24'},
  nord:{bg:'#0b1220',bg2:'#0f1728',card:'#131c2e',card2:'#182236',brd:'#26334a',
        a1:'#5aa9e6',a2:'#f4a259',a3:'#9d8df1',a4:'#38bdf8',a5:'#4ade80',
        tx:'#e6edf6',mu:'#8ea1bb',gr:'#4ade80',rd:'#fb7185',yw:'#facc15'},
  carbon:{bg:'#12100e',bg2:'#181512',card:'#1e1a16',card2:'#26211b',brd:'#3a322a',
        a1:'#e8a33d',a2:'#f2705a',a3:'#c4a2f0',a4:'#68c4b8',a5:'#9ecb6a',
        tx:'#f2ece4',mu:'#a89a89',gr:'#9ecb6a',rd:'#f2705a',yw:'#e8c547'},
  aurora:{bg:'#0A0B14',bg2:'#0E1020',card:'#0F1223',card2:'#161B33',brd:'#252C4A',
        a1:'#8B7BFF',a2:'#FF8A5C',a3:'#5CD6C0',a4:'#57A8FF',a5:'#4ADE80',
        tx:'#E9EAF7',mu:'#9096B8',gr:'#4ADE80',rd:'#FF7B7B',yw:'#FFC861'},
  paper:{bg:'#F7F4EE',bg2:'#FFFFFF',card:'#FFFFFF',card2:'#EFEBE3',brd:'#DCD5C8',
        a1:'#8A3B2E',a2:'#B85C38',a3:'#3F6B5A',a4:'#2E6E8E',a5:'#4C7A3F',
        tx:'#1C1A16',mu:'#6B6459',gr:'#2F7D5B',rd:'#B23A2E',yw:'#9A6B12'},
  light:{bg:'#f5f6fa',bg2:'#ffffff',card:'#ffffff',card2:'#f1f3f8',brd:'#dde2ec',
        a1:'#4f5bd5',a2:'#e05f3c',a3:'#7c5cd6',a4:'#0e8fa8',a5:'#12876f',
        tx:'#141a24',mu:'#5d6675',gr:'#0f7a5a',rd:'#c0392b',yw:'#a86a00'},
};
// Light themes need the inverted mark: the master logo is a light tile
// with a dark slash and disappears on a pale canvas.
const INK_LOGO = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#20242B"/><stop offset="1" stop-color="#0F1217"/></linearGradient><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#333A45"/><stop offset="1" stop-color="#1B2028"/></linearGradient></defs><rect width="64" height="64" rx="14" fill="url(#a)"/><path d="M64 0 L64 64 L0 64 Z" fill="url(#b)"/><line x1="-4.5" y1="68.5" x2="68.5" y2="-4.5" stroke="#F4F6FA" stroke-width="5.4"/></svg>');
const INK_LOGO_PLUS = 'data:image/svg+xml;utf8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#20242B"/><stop offset="1" stop-color="#0F1217"/></linearGradient><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#333A45"/><stop offset="1" stop-color="#1B2028"/></linearGradient></defs><rect width="64" height="64" rx="14" fill="url(#a)"/><path d="M64 0 L64 64 L0 64 Z" fill="url(#b)"/><line x1="-4.5" y1="68.5" x2="68.5" y2="-4.5" stroke="#F4F6FA" stroke-width="5.4"/><path d="M41.6 47.4h11.2M47.2 41.8v11.2" stroke="#F4F6FA" stroke-width="3.6" stroke-linecap="round"/></svg>');
const THEME_VARS = ['bg','bg2','card','card2','brd','a1','a2','a3','a4','a5','tx','mu','gr','rd','yw'];

function setTheme(name){
  const t = THEMES[name] || THEMES.slate;
  if(!THEMES[name]) name = 'slate';
  const r = document.documentElement.style;
  THEME_VARS.forEach(k => { if(t[k]) r.setProperty('--'+k, t[k]); });
  localStorage.setItem('gt_theme2', name);
  document.documentElement.dataset.theme = name;
  // The master logo is a light tile with a dark slash: it disappears on a light
  // canvas. Light themes get the inverted ink tile instead.
  try {
    const bm = document.getElementById('brandMark');
    const ink = (name === 'light' || name === 'paper');
    if (bm) {
      if (!bm.dataset.darkSrc) bm.dataset.darkSrc = bm.getAttribute('src');
      const darkSrc = bm.dataset.darkSrc || '/app-icon-192.png';
      bm.src = ink ? (/plus/i.test(darkSrc) ? INK_LOGO_PLUS : INK_LOGO) : darkSrc;
      bm.style.boxShadow = ink ? '0 4px 14px rgba(20,18,16,.18)' : '0 6px 18px rgba(0,0,0,.45)';
    }
  } catch (e) {}
  document.querySelectorAll('.theme-btn').forEach(b=>{
    b.classList.toggle('active', b.dataset.theme===name);
  });
}

function pickTheme(name){
  try{ localStorage.setItem('gt_theme_pick','1'); }catch(e){}
  setTheme(name);
}

function loadTheme(){
  _mergeChannels();
  const picked = localStorage.getItem('gt_theme_pick') === '1';
  const t = localStorage.getItem('gt_theme2');
  setTheme((picked && THEMES[t]) ? t : 'ledger');
}

// ── розмір шрифту (A− / A+), запам'ятовується в браузері ──
let _fs = parseFloat(localStorage.getItem('gt_fs') || '1');
function applyFs(){
  _fs = Math.min(1.35, Math.max(0.85, Math.round(_fs*100)/100));
  document.documentElement.style.setProperty('--fs', _fs);
  localStorage.setItem('gt_fs', _fs);
  const b = document.getElementById('fsVal');
  if(b) b.textContent = Math.round(_fs*100)+'%';
}
function setFs(d){ _fs += d; applyFs(); }
function resetFs(){ _fs = 1; applyFs(); }
function safeColor(c){var s=String(c==null?'':c).trim();return /^#[0-9a-fA-F]{3,8}$/.test(s)?s:'#7c8f6a'}
function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')}
// Безпечне посилання для href: тільки http(s), protocol-relative -> https.
// "javascript:" / "data:" та інші схеми не рендеряться як клікабельні.
function safeLinkUrl(u){
  let s = String(u==null?'':u).trim();
  if(/^\/\//.test(s)) s = 'https:' + s;
  return /^https?:\/\//i.test(s) ? s : '';
}

