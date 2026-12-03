
// (v4.5: 326 демо-записів IMPORTED_DATA видалено — вони засівались у реальний P&L)
// (v4.6: ручне внесення продажу більше не шле Telegram — тільки пошта + ціль)
// ═══════════════════════════════════════════════
// STATE
// ═══════════════════════════════════════════════
let purchases=[];
let plPg=1, plFilt=[];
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
const _nativeFetch = window.fetch.bind(window);
window.fetch = function(url, opts){
  opts = opts || {};
  const method = (opts.method || 'GET').toUpperCase();
  if(method !== 'GET' && method !== 'HEAD'){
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
  light:{bg:'#f5f6fa',bg2:'#ffffff',card:'#ffffff',card2:'#f1f3f8',brd:'#dde2ec',
        a1:'#4f5bd5',a2:'#e05f3c',a3:'#7c5cd6',a4:'#0e8fa8',a5:'#12876f',
        tx:'#141a24',mu:'#5d6675',gr:'#0f7a5a',rd:'#c0392b',yw:'#a86a00'},
};
const THEME_VARS = ['bg','bg2','card','card2','brd','a1','a2','a3','a4','a5','tx','mu','gr','rd','yw'];

function setTheme(name){
  const t = THEMES[name] || THEMES.slate;
  if(!THEMES[name]) name = 'slate';
  const r = document.documentElement.style;
  THEME_VARS.forEach(k => { if(t[k]) r.setProperty('--'+k, t[k]); });
  localStorage.setItem('gt_theme2', name);
  document.documentElement.dataset.theme = name;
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

// ═══════════════════════════════════════════════
//  МОВА (UA / EN)
// ═══════════════════════════════════════════════


const UI_BUILD = '2026-12-02-mailfix27';
const I18N = {
  uk:{'ch.src':'Дані читаються з ваших кабінетів за збереженими cookie (ZeusX — API, FunPay — сторінка замовлень). Оновлюється не частіше ніж раз на 2 хвилини.','an.detail':'ДЕТАЛЬНА ТАБЛИЦЯ','f.other2':'Інше','ta.allGames':'Всі ігри','ta.allTypes':'Всі типи','ta.allRegions':'Всі регіони','s.dateDesc':'Дата ↓','s.dateAsc':'Дата ↑','s.profitDesc':'Прибуток ↓','s.sellDesc':'Продаж ↓','s.cheapFirst':'Дешевші спершу','s.expFirst':'Дорожчі спершу','s.starter':'Стартові','s.developed':'Розвинені','s.endgame':'Ендгейм','s.noTitle':'⚠ Без назви','s.moreVariants':'🎛 Більше варіантів','s.cardOnly':'💳 Тільки з оплатою карткою','ed.title':'Назва товару','ph.dealTitle':'напр. Arknights Starter','ph.pw6':'мін. 6 символів','ph.desc':'Опис...', 'nav.overview':'Огляд','nav.deals':'Угоди','nav.orders':'Замовлення','nav.channels':'Канали',
       'nav.catalog':'Каталог','nav.plan':'План','nav.taobao':'Taobao','nav.inventory':'Інвентар',
       'nav.analytics':'Аналітика','hdr.sub':'УГОДИ · СКЛАД · АНАЛІТИКА','hdr.sub.plus':'ХОСТИНГ · АЛЕРТИ · БЕКАПИ',
       'ov.today':'Сьогодні','ov.add':'Угода','ov.channels':'Канали','ov.profit':'Прибуток · місяць',
       'ov.actions':'Потребує дії','ov.stock':'Склад','ov.health':'Стан системи','ov.feed':'Що сталось',
       'ch.title':'Канали','ch.refresh':'Оновити','ch.bal':'Баланси',
       'th.date':'Дата','th.channel':'Канал','th.game':'Гра','th.buy':'Купив','th.sell':'Продав',
       'th.fee':'Комісія','th.profit':'Прибуток','st.ok':'Все гаразд','st.bad':'Є проблеми',
       'u.orders':'замовлення в черзі','u.none':'нічого не чекає','u.frozen':'заморожено',
       'u.agent':'агент','u.online':'онлайн','u.offline':'офлайн','u.vs':'проти',
       'ph.newDeal':'+ НОВИЙ ПРОДАЖ','ph.records':'ЗАПИСИ','ph.cats':'РОЗБИВКА ПО КАТЕГОРІЯХ',
       'ph.products':'ТОВАРИ','ph.orders':'ЗАМОВЛЕННЯ З ПОШТИ','ph.channels':'Канали',
       'ph.taobao':'TAOBAO — ціни з Китаю','ph.stock':'СКЛАД — куплені акаунти',
       'ph.theme':'ТЕМА ІНТЕРФЕЙСУ','ph.backup':'БЕКАП P&L','ph.rate':'КУРС USD → UAH',
       'ph.tg':'TELEGRAM-СПОВІЩЕННЯ','ph.gmail':'GMAIL → TELEGRAM','ph.cloud':'ХМАРНИЙ БЕКАП',
       'ph.sec':'БЕЗПЕКА','ph.contact':'ПОТРІБНА АВТОМАТИЗАЦІЯ?','ph.contact.desc':'Автоматизація, гайди та оновлення — приєднуйся до Telegram або Discord.','ph.allch':'Усі канали — останні продажі','ph.edsales':'Eldorado — продажі',
       'btn.add':'Додати','btn.refresh':'Оновити','btn.save':'Зберегти','btn.clear':'Очистити',
       'btn.csv':'CSV','btn.excel':'Excel (всі дані)','btn.search':'Пошук…','btn.month':'Весь час',
       'f.title':'НАЗВА (необов.)','f.platform':'ПЛАТФОРМА','f.feePct':'КОМІСІЯ %','f.zeusRank':'РАНГ ZEUSX','f.buy':'КУПИВ $','f.sell':'ПРОДАВ $',
       'f.after':'ПІСЛЯ КОМІСІЇ','f.date':'ДАТА','f.other':'Інше',
       'b.add':'+ ДОДАТИ','b.sync':'СИНХРОНІЗУВАТИ','b.bulk':'МАСОВО','b.bulkFee':'КОМІСІЯ','b.clear':'Очистити',
       'search':'Пошук…','allPlat':'Всі платформи','allTime':'Весь час','byDate':'Дата ↓',
       'cf.search':'Пошук...','cf.sortNone':'Без сорт.','cf.sortNew':'Нові першими','cf.sortUpdated':'Оновлені першими','cf.priceUp':'Ціна ↑','cf.priceDown':'Ціна ↓','cf.saleFirst':'Sale першими','cf.avail':'є в наявності','cf.gone':'зниклі','cf.cheaper':'дешевше','ct.name':'НАЗВА','ct.src':'ДЖЕРЕЛО','ct.price':'ЦІНА','ct.disc':'ЗНИЖКА','ct.avail':'НАЯ.','ct.date':'ДАТА','cb.shop':'Магазин','cb.history':'Історія','cb.compare':'Порівняти','cb.lot':'Лот','tb.lot':'Лот','tb.checkPay':'Перевірити оплату','tb.collect':'Зібрати зараз','plan.title':'ЩО КУПИТИ СЬОГОДНІ','plan.hint':'Ціна постачальника проти вашої медіани продажу по схожих лотах (та сама гра + спільні слова назви), комісія ZeusX 5–10% за рангом.','inv.name':'Назва','inv.game':'Гра','inv.cost':'Собівартість, $','inv.source':'Джерело','inv.account':'Дані акаунта (логін / пароль / пошта)','inv.all':'Всі','inv.inStock':'На складі','inv.sold':'Продані','inv.off':'Списані','inv.intro':'Тут куплені акаунти: скільки коштували, у кого, і чи продані. Дає реальну маржу й показує, скільки грошей «заморожено».','inv.csvStock':'CSV (склад, +30%)','inv.csvSup':'CSV (постач., +30%)','tbth.lot':'ЛОТ','tbth.game':'ГРА','tbth.price':'ЦІНА','tbth.atSup':'У ПОСТАЧАЛЬНИКА','tbth.diff':'РІЗНИЦЯ','tbth.qty':'К-СТЬ','tbth.withAgent':'З ПОСЕРЕДНИКОМ','per.all':'Весь час','per.today':'Сьогодні','per.week':'Цей тиждень','per.month':'Цей місяць','per.months':'Місяці','per.custom':'Свій період','st.setup':'Готово до роботи','tb.d1':'Збирається колектором на вашому ПК. Агент працює у фоні (автозапуск при вході в Windows) і сам відкриває вікно браузера, якщо його немає. Капчу проходите ви — колектор чекає. Ціни в юанях, нижче — орієнтовний долар.','tb.d2':'Мітки: натисніть 💳 біля лота, якщо там оплата карткою, і 🎛 — скільки варіантів акаунтів. Taobao часто блокує автоматичне читання сторінок лотів, тому ручна мітка — найнадійніше.','tb.d3':'Оплата: картка / Apple Pay через Alipay International (платформа, не продавець). Лоти «代充 / 充值 / 话费» (поповнення балансу, телефон, ключі) не підходять під таку оплату — вони вже відфільтровані.','tg.hint':'Бот пише лише про те, що прийшло з пошти (нові замовлення й повідомлення FunPay / ZeusX / Eldorado) та про досягнення цілі. Ручне внесення продажу в таблицю не сповіщає. Створи бота у @BotFather, встав токен і свій chat_id (дізнатись у @userinfobot).','pw.hint':'Без пароля будь-хто, хто відкриє посилання, отримає доступ. Увімкніть пароль, якщо застосунок доступний з інтернету.','tg.cmds':'Бот відповідає на команди (тільки ваш чат): /stats — продажі сьогодні й за місяць · /balance — баланс ZeusX / FunPay / Eldorado · /new — останні замовлення · /taobao — топ вигідних лотів · /help','gm.hint':'Трекер читає пошту (IMAP) і надсилає в Telegram нові замовлення та повідомлення FunPay / ZeusX / Eldorado. Потрібен App Password (не звичайний пароль): Google Account → Security → 2-Step Verification → App passwords + увімкнений IMAP у Gmail.','inv.ph':'логін: user@mail.com\nпароль: 12345\nпошта: user@mail.com','tb.need':'Щоб збір запрацював, потрібно: 1) агент збору на вашому ПК (окремий файл, запускається разом із Windows); 2) акаунт Taobao; 3) один раз увійти в браузері агента — сканування QR-коду з телефона; 4) капчу при першому запиті проходите ви вручну. Після цього лоти оновлюються у фоні, а ви бачите ціни тут.','cta.screens':'Скріншоти функцій →','ed.buy':'Ціна купівлі $','ed.sell':'Ціна продажу $','ed.oid':'Order ID (необов\'язково)','ed.cat':'Категорія (необов\'язково)','ed.csvbtn':'CSV (фільтр)','ed.empty':'Ще немає записів','k.buy':'Купив','k.sell':'Продав','k.fee':'Комісія','k.profit':'Прибуток','feeProf.title':'КОМІСІЇ ЗА ЗАМОВЧУВАННЯМ','feeProf.hint':'Дефолти для нових угод. Старі угоди зберігають свою комісію. ZeusX керується рангом у формі угоди.','feeProf.games':'ОКРЕМІ ІГРИ (назва | платформа | %)','feeProf.gamesHint':'Один рядок на гру. Платформа: funpay / eldorado / other. Порожньо — без overrides.','k.expenses':'Витрати','k.net':'Чистий','pl.expenses':'ВИТРАТИ','f.expenses':'ІНШІ ВИТРАТИ $','f.net':'ЧИСТИЙ ПРИБУТОК','inv.sellFromStock':'Продаж зі складу',
       'k.records':'ЗАПИСИ','k.search':'Пошук…','k.clear':'Очистити',

     },
  en:{'ch.src':'Data is read from your accounts using saved cookies (ZeusX — API, FunPay — order page). Refreshed no more than once every 2 minutes.','an.detail':'DETAIL TABLE','f.other2':'Other','ta.allGames':'All games','ta.allTypes':'All types','ta.allRegions':'All regions','s.dateDesc':'Date ↓','s.dateAsc':'Date ↑','s.profitDesc':'Profit ↓','s.sellDesc':'Sale ↓','s.cheapFirst':'Cheapest first','s.expFirst':'Most expensive first','s.starter':'Starter','s.developed':'Developed','s.endgame':'Endgame','s.noTitle':'⚠ Untitled','s.moreVariants':'🎛 More variants','s.cardOnly':'💳 Card payment only','ed.title':'Product name','ph.dealTitle':'e.g. Arknights Starter','ph.pw6':'min. 6 chars','ph.desc':'Description...', 'nav.overview':'Overview','nav.deals':'Deals','nav.orders':'Orders','nav.channels':'Channels',
       'nav.catalog':'Catalog','nav.plan':'Plan','nav.taobao':'Taobao','nav.inventory':'Inventory',
       'nav.analytics':'Analytics','hdr.sub':'DEALS · STOCK · ANALYTICS','hdr.sub.plus':'HOSTING · ALERTS · BACKUPS',
       'ov.today':'Today','ov.add':'Deal','ov.channels':'Channels','ov.profit':'Profit · month',
       'ov.actions':'Needs action','ov.stock':'Stock','ov.health':'System','ov.feed':'What happened',
       'ch.title':'Channels','ch.refresh':'Refresh','ch.bal':'Balances',
       'th.date':'Date','th.channel':'Channel','th.game':'Game','th.buy':'Bought','th.sell':'Sold',
       'th.fee':'Fee','th.profit':'Profit','st.ok':'All good','st.bad':'Issues found',
       'u.orders':'orders in queue','u.none':'nothing waiting','u.frozen':'frozen',
       'u.agent':'agent','u.online':'online','u.offline':'offline','u.vs':'vs',
       'ph.newDeal':'+ NEW DEAL','ph.records':'RECORDS','ph.cats':'BREAKDOWN BY CATEGORY',
       'ph.products':'PRODUCTS','ph.orders':'ORDERS FROM MAIL','ph.channels':'Channels',
       'ph.taobao':'TAOBAO — prices from China','ph.stock':'STOCK — bought accounts',
       'ph.theme':'INTERFACE THEME','ph.backup':'P&L BACKUP','ph.rate':'USD → UAH RATE',
       'ph.tg':'TELEGRAM NOTIFICATIONS','ph.gmail':'GMAIL → TELEGRAM','ph.cloud':'CLOUD BACKUP',
       'ph.sec':'SECURITY','ph.contact':'NEED AUTOMATION?','ph.contact.desc':'Automation, guides and updates — join us on Telegram or Discord.','ph.allch':'All channels — recent sales','ph.edsales':'Eldorado — sales',
       'btn.add':'Add','btn.refresh':'Refresh','btn.save':'Save','btn.clear':'Clear',
       'btn.csv':'CSV','btn.excel':'Excel (all data)','btn.search':'Search…','btn.month':'All time',
       'f.title':'TITLE (optional)','f.platform':'PLATFORM','f.feePct':'FEE %','f.zeusRank':'ZEUSX TIER','f.buy':'BOUGHT $','f.sell':'SOLD $',
       'f.after':'AFTER FEE','f.date':'DATE','f.other':'Other',
       'b.add':'+ ADD','b.sync':'SYNC','b.bulk':'BULK','b.bulkFee':'COMMISSION','b.clear':'Clear',
       'search':'Search…','allPlat':'All platforms','allTime':'All time','byDate':'Date ↓',
       'cf.search':'Search...','cf.sortNone':'No sorting','cf.sortNew':'Newest first','cf.sortUpdated':'Recently updated','cf.priceUp':'Price ↑','cf.priceDown':'Price ↓','cf.saleFirst':'On sale first','cf.avail':'in stock','cf.gone':'gone','cf.cheaper':'cheaper','ct.name':'NAME','ct.src':'SOURCE','ct.price':'PRICE','ct.disc':'DISCOUNT','ct.avail':'STOCK','ct.date':'DATE','cb.shop':'Shop','cb.history':'History','cb.compare':'Compare','cb.lot':'Lot','tb.lot':'Lot','tb.checkPay':'Check payment','tb.collect':'Collect now','plan.title':'WHAT TO BUY TODAY','plan.hint':'Supplier price against your median sale price for similar lots (same game + shared title words), ZeusX fee 5–10% by tier.','inv.name':'Name','inv.game':'Game','inv.cost':'Cost, $','inv.source':'Source','inv.account':'Account data (login / password / mail)','inv.all':'All','inv.inStock':'In stock','inv.sold':'Sold','inv.off':'Written off','inv.intro':'Bought accounts: what they cost, from whom, and whether they sold. Shows real margin and how much money is frozen.','inv.csvStock':'CSV (stock, +30%)','inv.csvSup':'CSV (suppliers, +30%)','tbth.lot':'LOT','tbth.game':'GAME','tbth.price':'PRICE','tbth.atSup':'AT SUPPLIER','tbth.diff':'DIFF','tbth.qty':'QTY','tbth.withAgent':'WITH AGENT','per.all':'All time','per.today':'Today','per.week':'This week','per.month':'This month','per.months':'Months','per.custom':'Custom range','st.setup':'Ready to use','tb.d1':'Collected by the agent on your PC. The agent runs in the background (autostart on Windows sign-in) and opens the browser window itself if needed. You pass the captcha — the agent waits. Prices are in CNY; approximate USD below.','tb.d2':'Marks: press 💳 next to a lot if card payment is available there, and 🎛 for how many account variants. Taobao often blocks automatic page reading of lots, so the manual mark is the most reliable.','tb.d3':'Payment: card / Apple Pay via Alipay International (platform, not a seller). Lots «代充 / 充值 / 话费» (balance top-up, phone, keys) do not support this payment — they are already filtered out.','tg.hint':'The bot writes only about what came from mail (new orders and messages from FunPay / ZeusX / Eldorado) and about reaching the goal. Manual sale entries in the table do not notify. Create a bot at @BotFather, paste the token and your chat_id (find it at @userinfobot).','pw.hint':'Without a password anyone who opens the link gets in. Set one if the app is reachable from the internet.','tg.cmds':'The bot answers commands (your chat only): /stats — sales today and for the month · /balance — ZeusX / FunPay / Eldorado balance · /new — latest orders · /taobao — top profitable lots · /help','gm.hint':'The tracker reads mail (IMAP) and sends new orders and messages from FunPay / ZeusX / Eldorado to Telegram. An App Password is required (not a regular password): Google Account → Security → 2-Step Verification → App passwords + IMAP enabled in Gmail.','inv.ph':'login: user@mail.com\npassword: 12345\nmail: user@mail.com','tb.need':'To start collecting you need: 1) the collector agent on your PC (separate file, starts with Windows); 2) a Taobao account; 3) sign in once in the agent\'s browser — scan the QR code with your phone; 4) pass the first captcha yourself. After that lots refresh in the background and you see prices here.','cta.screens':'Feature screenshots →','ed.buy':'Purchase price $','ed.sell':'Sale price $','ed.oid':'Order ID (optional)','ed.cat':'Category (optional)','ed.csvbtn':'CSV (filter)','ed.empty':'No records yet','k.buy':'Bought','k.sell':'Sold','k.fee':'Fee','k.profit':'Profit','feeProf.title':'DEFAULT MARKETPLACE FEES','feeProf.hint':'Defaults for new deals. Existing deals keep their saved fee. ZeusX is controlled by the tier in the deal form.','feeProf.games':'GAME OVERRIDES (name | platform | %)','feeProf.gamesHint':'One line per game. Platform: funpay / eldorado / other. Empty means no overrides.','k.expenses':'Expenses','k.net':'Net','pl.expenses':'EXPENSES','f.expenses':'OTHER EXPENSES $','f.net':'NET PROFIT','inv.sellFromStock':'Sell from stock',
       'k.records':'RECORDS','k.search':'Search…','k.clear':'Clear',

     },
  ru:{'ch.src':'Данные читаются из ваших кабинетов по сохранённым cookie (ZeusX — API, FunPay — страница заказов). Обновляется не чаще раза в 2 минуты.','an.detail':'ДЕТАЛЬНАЯ ТАБЛИЦА','f.other2':'Другое','ta.allGames':'Все игры','ta.allTypes':'Все типы','ta.allRegions':'Все регионы','s.dateDesc':'Дата ↓','s.dateAsc':'Дата ↑','s.profitDesc':'Прибыль ↓','s.sellDesc':'Продажа ↓','s.cheapFirst':'Дешевле сначала','s.expFirst':'Дороже сначала','s.starter':'Стартовые','s.developed':'Развитые','s.endgame':'Эндгейм','s.noTitle':'⚠ Без названия','s.moreVariants':'🎛 Больше вариантов','s.cardOnly':'💳 Только с оплатой картой','ed.title':'Название товара','ph.dealTitle':'напр. Arknights Starter','ph.pw6':'мин. 6 символов','ph.desc':'Описание...', 'nav.overview':'Обзор','nav.deals':'Сделки','nav.orders':'Заказы','nav.channels':'Каналы',
       'nav.catalog':'Каталог','nav.plan':'План','nav.taobao':'Taobao','nav.inventory':'Инвентарь',
       'nav.analytics':'Аналитика','hdr.sub':'СДЕЛКИ · СКЛАД · АНАЛИТИКА','hdr.sub.plus':'ХОСТИНГ · АЛЕРТЫ · БЭКАПЫ',
       'ov.today':'Сегодня','ov.add':'Сделка','ov.channels':'Каналы','ov.profit':'Прибыль · месяц',
       'ov.actions':'Требует действия','ov.stock':'Склад','ov.health':'Состояние системы','ov.feed':'Что произошло',
       'ch.title':'Каналы','ch.refresh':'Обновить','ch.bal':'Балансы',
       'th.date':'Дата','th.channel':'Канал','th.game':'Игра','th.buy':'Купил','th.sell':'Продал',
       'th.fee':'Комиссия','th.profit':'Прибыль','st.ok':'Всё хорошо','st.bad':'Есть проблемы',
       'u.orders':'заказов в очереди','u.none':'ничего не ждёт','u.frozen':'заморожено',
       'u.agent':'агент','u.online':'онлайн','u.offline':'офлайн','u.vs':'против',
       'ph.newDeal':'+ НОВАЯ ПРОДАЖА','ph.records':'ЗАПИСИ','ph.cats':'РАЗБИВКА ПО КАТЕГОРИЯМ',
       'ph.products':'ТОВАРЫ','ph.orders':'ЗАКАЗЫ ИЗ ПОЧТЫ','ph.channels':'Каналы',
       'ph.taobao':'TAOBAO — цены из Китая','ph.stock':'СКЛАД — купленные аккаунты',
       'ph.theme':'ТЕМА ИНТЕРФЕЙСА','ph.backup':'БЭКАП P&L','ph.rate':'КУРС USD → UAH',
       'ph.tg':'TELEGRAM-УВЕДОМЛЕНИЯ','ph.gmail':'GMAIL → TELEGRAM','ph.cloud':'ОБЛАЧНЫЙ БЭКАП',
       'ph.sec':'БЕЗОПАСНОСТЬ','ph.contact':'НУЖНА АВТОМАТИЗАЦИЯ?','ph.contact.desc':'Автоматизация, гайды и обновления — присоединяйся в Telegram или Discord.','ph.allch':'Все каналы — последние продажи','ph.edsales':'Eldorado — продажи',
       'btn.add':'Добавить','btn.refresh':'Обновить','btn.save':'Сохранить','btn.clear':'Очистить',
       'btn.csv':'CSV','btn.excel':'Excel (все данные)','btn.search':'Поиск…','btn.month':'Всё время',
       'f.title':'НАЗВАНИЕ (необяз.)','f.platform':'ПЛАТФОРМА','f.feePct':'КОМИССИЯ %','f.zeusRank':'РАНГ ZEUSX','f.buy':'КУПИЛ $','f.sell':'ПРОДАЛ $',
       'f.after':'ПОСЛЕ КОМИССИИ','f.date':'ДАТА','f.other':'Другое',
       'b.add':'+ ДОБАВИТЬ','b.sync':'СИНХРОНИЗИРОВАТЬ','b.bulk':'МАССОВО','b.bulkFee':'КОМИССИЯ','b.clear':'Очистить',
       'search':'Поиск…','allPlat':'Все платформы','allTime':'Всё время','byDate':'Дата ↓',
       'cf.search':'Поиск...','cf.sortNone':'Без сорт.','cf.sortNew':'Новые первыми','cf.sortUpdated':'Обновлённые','cf.priceUp':'Цена ↑','cf.priceDown':'Цена ↓','cf.saleFirst':'Sale первыми','cf.avail':'в наличии','cf.gone':'исчезли','cf.cheaper':'дешевле','ct.name':'НАЗВАНИЕ','ct.src':'ИСТОЧНИК','ct.price':'ЦЕНА','ct.disc':'СКИДКА','ct.avail':'В НАЛ.','ct.date':'ДАТА','cb.shop':'Магазин','cb.history':'История','cb.compare':'Сравнить','cb.lot':'Лот','tb.lot':'Лот','tb.checkPay':'Проверить оплату','tb.collect':'Собрать сейчас','plan.title':'ЧТО КУПИТЬ СЕГОДНЯ','plan.hint':'Цена поставщика против вашей медианы продажи по похожим лотам (та же игра + общие слова названия), комиссия ZeusX 5–10% по рангу.','inv.name':'Название','inv.game':'Игра','inv.cost':'Себестоимость, $','inv.source':'Источник','inv.account':'Данные аккаунта (логин / пароль / почта)','inv.all':'Все','inv.inStock':'На складе','inv.sold':'Проданы','inv.off':'Списаны','inv.intro':'Купленные аккаунты: сколько стоили, у кого, и проданы ли. Даёт реальную маржу и показывает, сколько денег «заморожено».','inv.csvStock':'CSV (склад, +30%)','inv.csvSup':'CSV (постав., +30%)','tbth.lot':'ЛОТ','tbth.game':'ИГРА','tbth.price':'ЦЕНА','tbth.atSup':'У ПОСТАВЩИКА','tbth.diff':'РАЗНИЦА','tbth.qty':'КОЛ-ВО','tbth.withAgent':'С ПОСРЕДНИКОМ','per.all':'Все время','per.today':'Сегодня','per.week':'Эта неделя','per.month':'Этот месяц','per.months':'Месяцы','per.custom':'Свой период','st.setup':'Готово к работе','tb.d1':'Собирается коллектором на вашем ПК. Агент работает в фоне (автозапуск при входе в Windows) и сам открывает окно браузера, если его нет. Капчу проходите вы — коллектор ждёт. Цены в юанях, ниже — ориентировочный доллар.','tb.d2':'Метки: нажмите 💳 у лота, если там оплата картой, и 🎛 — сколько вариантов аккаунтов. Taobao часто блокирует автоматическое чтение страниц лотов, поэтому ручная метка — надёжнее всего.','tb.d3':'Оплата: карта / Apple Pay через Alipay International (площадка, не продавец). Лоты «代充 / 充值 / 话费» (пополнение баланса, телефон, ключи) не поддерживают такую оплату — они уже отфильтрованы.','tg.hint':'Бот пишет только о том, что пришло из почты (новые заказы и сообщения FunPay / ZeusX / Eldorado) и о достижении цели. Ручное внесение продажи в таблицу не уведомляет. Создай бота в @BotFather, вставь токен и свой chat_id (узнать в @userinfobot).','pw.hint':'Без пароля любой, кто откроет ссылку, получит доступ. Включите пароль, если приложение доступно из интернета.','tg.cmds':'Бот отвечает на команды (только ваш чат): /stats — продажи сегодня и за месяц · /balance — баланс ZeusX / FunPay / Eldorado · /new — последние заказы · /taobao — топ выгодных лотов · /help','gm.hint':'Трекер читает почту (IMAP) и отправляет в Telegram новые заказы и сообщения FunPay / ZeusX / Eldorado. Нужен App Password (не обычный пароль): Google Account → Security → 2-Step Verification → App passwords + включённый IMAP в Gmail.','inv.ph':'логин: user@mail.com\nпароль: 12345\nпочта: user@mail.com','tb.need':'Чтобы сбор заработал, нужно: 1) агент сбора на вашем ПК (отдельный файл, запускается вместе с Windows); 2) аккаунт Taobao; 3) один раз войти в браузере агента — сканирование QR-кода с телефона; 4) капчу при первом запросе проходите вы вручную. После этого лоты обновляются в фоне, а вы видите цены здесь.','cta.screens':'Скриншоты функций →','ed.buy':'Цена покупки $','ed.sell':'Цена продажи $','ed.oid':'Order ID (необязательно)','ed.cat':'Категория (необязательно)','ed.csvbtn':'CSV (фильтр)','ed.empty':'Пока нет записей','k.buy':'Купил','k.sell':'Продал','k.fee':'Комиссия','k.profit':'Прибыль','feeProf.title':'КОМИССИИ ПО УМОЛЧАНИЮ','feeProf.hint':'Дефолты для новых сделок. Старые сделки сохраняют свою комиссию. ZeusX управляется рангом в форме сделки.','feeProf.games':'ОТДЕЛЬНЫЕ ИГРЫ (название | платформа | %)','feeProf.gamesHint':'Одна строка на игру. Платформа: funpay / eldorado / other. Пусто — без overrides.','k.expenses':'Расходы','k.net':'Чистая','pl.expenses':'РАСХОДЫ','f.expenses':'ДРУГИЕ РАСХОДЫ $','f.net':'ЧИСТАЯ ПРИБЫЛЬ','inv.sellFromStock':'Продажа со склада',
       'k.records':'ЗАПИСИ','k.search':'Поиск…','k.clear':'Очистить' },
};
// ── Додаткові ключі для динамічного UI (не чіпаючи великі словники вище) ──
const EXTRA_I18N = {
  uk: {
    "all":"Всі","total":"ВСЬОГО","loading":"Завантаження…","noData":"Немає даних",
    "save":"Зберегти","close":"Закрити","copy":"Копіювати","delete":"Видалити",
    "edit":"Редагувати","show":"Показати","refresh":"Оновити","cancel":"Скасувати",
    "apply":"Застосувати","disconnect":"Відключити",
    "inv.costShort":"Собівартість","inv.status":"Статус","inv.inStockShort":"на складі",
    "inv.soldShort":"продано","inv.offShort":"списано","inv.sourceShort":"Джерело",
    "inv.empty":"Порожньо — додайте першу закупівлю","inv.dead":"Мертвий склад",
    "inv.noDead":"Мертвого складу немає","inv.oldest":"найстаріша позиція",
    "inv.added":"Додано на склад","inv.soldToast":"Позначено як продано",
    "inv.offToast":"Списано","inv.returnToast":"Повернуто на склад","inv.deleted":"Видалено",
    "inv.deleteConfirm":"Видалити запис зі складу?","inv.noAccount":"(даних немає)",
    "inv.enterName":"Введіть назву",
    "an.deals":"Угод","an.revenue":"Виручка","an.profit":"Прибуток","an.margin":"Маржа","an.platforms":"ПРИБУТОК ПО ПЛАТФОРМАХ","an.platform":"ПЛАТФОРМА","an.feeCol":"КОМІСІЇ","an.expenseCol":"ВИТРАТИ","an.netCol":"ЧИСТИЙ","an.netPct":"NET %",
    "an.games":"Різних ігор","an.best":"Найкраща","an.total":"РАЗОМ P&L + ELD",
    "an.totalIn":"Разом у","an.game":"ГРА","an.dealsCol":"УГОД","an.revenueCol":"ВИРУЧКА",
    "an.profitCol":"ПРИБУТОК","an.marginCol":"МАРЖА",
    "an.thisVsLast":"ЦЕЙ МІСЯЦЬ ПРОТИ МИНУЛОГО","an.profitPL":"Прибуток P&L",
    "an.revenuePL":"Виторг P&L","an.profitED":"Прибуток ELDORADO",
    "an.totalProfit":"Разом прибуток","an.was":"було","an.new":"новий",
    "an.revenueChart":"Виторг","an.profitChart":"Прибуток","an.noData":"Немає даних",
    "rep.count":"Продажів","rep.revenue":"Виторг","rep.fees":"Комісії",
    "rep.cogs":"Собівартість проданого","rep.profit":"Прибуток",
    "rep.purchases":"Закупівлі за місяць","rep.cash":"Касовий потік",
    "rep.stock":"На складі зараз",
    "rep.formula":"Прибуток = виторг − комісії − собівартість проданого. Касовий потік = виторг − комісії − закупівлі цього місяця.",
    "rep.calculating":"Рахую…",
    "sup.noSuppliers":"Ще немає постачальників — додайте: ⚙ Налаштування → Дані й бекапи → Дані й діагностика → Мій постачальник",
    "sup.none":"Нічого не знайдено","sup.empty":"База порожня — натисни ↺ або зачекай оновлення",
    "sup.sale":"ЗНИЖКА","sup.availYes":"є","sup.availNo":"нема","sup.gone":"зник",
    "sup.compareTitle":"Порівняння цін","sup.compareBase":"Базовий",
    "sup.compareFound":"Схожі товари в інших магазинах","sup.compareNone":"Схожих товарів не знайдено",
    "sup.historyTitle":"Історія ціни",
    "sup.historyEmpty":"Історії ще немає. Вона зʼявляється після змін ціни (каталог оновлюється раз на добу).",
    "sup.notFound":"Товар не знайдено","sup.added":"Постачальника додано",
    "sup.enterName":"Введіть назву магазину та URL",
    "sup.badUrl":"URL має починатися з http:// або https://",
    "plan.supplier":"Постачальник","plan.yourSale":"Ваш продаж","plan.margin":"Маржа",
    "plan.demand":"Попит","plan.sales":"продажів",
    "tb.type":"ТИП","tb.lastRuns":"Останні збори","tb.cartEmpty":"Кошик порожній — натисніть 🛒 біля лота, щоб додати",
    "tb.cart":"Кошик","tb.lotOne":"лот","tb.lotMany":"лотів",
    "tb.cardWithMiddleman":"на картці з посередником","tb.clear":"Очистити",
    "tb.fromSupplier":"у постачальника від",
    "tb.notChecked":"Ще не перевіряли. Натисніть «💳 Перевірити оплату» — потрібен вхід у Taobao у вікні браузера.",
    "tb.added":"Лот додано","tb.pricePositive":"Ціна має бути > 0",
    "tb.manualLink":"Посилання на лот Taobao (item.taobao.com/item.htm?id=…)",
    "tb.manualTitle":"Назва лота (коротко)","tb.manualPrice":"Ціна в юанях (¥)",
    "tb.cardQuestion":"Оплата карткою доступна в цьому лоті?",
    "tb.optionsQuestion":"Скільки варіантів акаунтів у лоті? (0 — невідомо)",
    "tb.markedCard":"Позначено: оплата карткою","tb.cardRemoved":"Мітку знято",
    "tb.options":"Варіантів",
    "tb.clearCartConfirm":"Очистити кошик (зняти мітки 🛒 з усіх лотів)?",
    "tb.checkConfirm":"Перевірити оплату карткою та кількість варіантів у топ-25 лотів?\n\nКолектор відкриє кожен лот у браузері (~2 хв). Потрібен вхід у Taobao.",
    "tb.collectConfirm":"Запустити збір з Taobao зараз?\n\nЯкщо вікно браузера закрите — агент відкриє його сам (start_cf_debug.bat). Увійдіть у Taobao і пройдіть капчу, збір почнеться автоматично.",
    "tb.gamesTitle":"Що сканувати","tb.gamesAll":"Усі ігри","tb.gameAdd":"Додати","tb.gameCustom":"своя","tb.gameHint":"Запит — те, що Taobao показує в адресі після ?q=. Приклад: 明日方舟终末地 初始号","tb.gameNeed":"Впиши назву і запит Taobao","tb.gameAdded":"Гру додано","tb.cats":"категорій","tb.needLogin":"Перший запуск: відкриється вікно браузера — увійдіть у Taobao (номер + код/капча). На це дається до 5 хв.","tb.timing":"Одна гра = 1–3 категорії ≈ 20–40 с; усі ігри ≈ 10 хв.","tb.selHint":"Вибрані ігри скануються першими.",
    "tb.collectCooldown":"Збір уже був %s хв тому (кулдаун 3 год). Все одно запустити зараз?",
    "tb.collectRequested":"Запит надіслано",
    "bk.typePL":"P&L","bk.typeED":"ELDORADO","bk.typeGoal":"Ціль",
    "bk.typeSettings":"Налаштування","bk.typeMail":"Пошта","bk.typeInventory":"Склад",
    "bk.typeArchive":"Архів","bk.typeOther":"Інше","bk.restore":"Відновити",
    "bk.notRestorable":"—","bk.none":"Бекапів ще немає",
    "bk.restoreConfirm":"Відновити «%s»?\n\nПоточна версія буде збережена як …_before_restore_….json",
    "bk.restored":"Відновлено","bk.saved":"Бекап збережено! Файлів:","bk.error":"Помилка бекапу:",
    "pw.optional":"ПАРОЛЬ (НЕОБОВ'ЯЗКОВО)","audit.title":"ЖУРНАЛ ДІЙ","audit.hint":"Останні зміни угод, комісій, складу й налаштувань. Секрети й паролі не пишуться.","twofa.title":"ДВОФАКТОРНИЙ ВХІД (2FA)","twofa.hint":"Додай секрет в Authenticator (Google Authenticator, Aegis, 1Password), потім введи 6-значний код.","twofa.enable":"Увімкнути 2FA","twofa.disable":"Вимкнути 2FA","twofa.setup":"Згенерувати новий секрет","twofa.refresh":"Оновити","twofa.note":"2FA працює разом із паролем входу. Пристрій, який уже увійшов, залишається в системі до виходу.","pw.new8":"Новий пароль (мін. 8)",
    "pw.enable":"Увімкнути пароль","pw.disable":"Вимкнути пароль",
    "pw.statusOn":"Пароль увімкнено","pw.statusOff":"Без пароля",
    "pw.enabledToast":"Пароль увімкнено. Перезавантажте сторінку і увійдіть.",
    "pw.disabledToast":"Пароль вимкнено","pw.short":"Пароль має бути мінімум 8 символів",
    "pw.mismatch":"Паролі не співпадають",
    "pw.changed":"Пароль змінено. Перезавантажте сторінку і увійдіть.",
    "cur.title":"ВАЛЮТА","cur.rate":"КУРС (₴ за $1)","cur.refresh":"Оновити курс",
    "cur.save":"Зберегти","cur.updated":"оновлено","cur.manual":"вручну","cur.base":"база",
    "cur.baseToast":"USD — базова валюта (1.00)","cur.set":"Курс збережено",
    "cur.nbu":"Оновлюю курс з НБУ…","cur.nbuFail":"НБУ недоступний — введіть курс вручну",
    "cur.refreshed":"Курс:","nt.saved":"Сповіщення: увімкнено %s з 9",
    "diag.refresh":"Оновити","diag.loading":"Завантажую діагностику…",
    "diag.counts":"Записи","diag.tokens":"Токени","diag.version":"Версія",
    "diag.error":"Помилка діагностики:",
    "demo.loadConfirm":"Завантажити демо-дані? Поточні дані буде замінено.",
    "demo.loaded":"Демо-дані завантажено",
    "demo.clearConfirm":"Стерти всі дані? Це незворотно.","demo.cleared":"Дані стерто",
    "csv.importConfirm":"Імпортувати «%s»?\n\nПоточні дані буде збережено в gt_backups/ перед заміною.",
    "csv.imported":"Імпортовано: додано %s, пропущено %s","csv.empty":"Порожній файл",
    "mail.empty":"Поки порожньо. Сюди потрапляють нові замовлення й повідомлення, які трекер знайшов у пошті.",
    "mail.stat":"листів · нових","mail.clearConfirm":"Очистити всю чергу?\n\nВидалені замовлення більше не зявляться.",
    "mail.cleared":"Видалено:","mail.amountPrompt":"У листі немає суми. Введіть суму замовлення, $?",
    "mail.amountPositive":"Сума має бути більшою за 0",
    "mail.gamePrompt":"Гра (для статистики):\nнапр. Identity V, Zenless Zone Zero, Genshin",
    "mail.inStock":"На складі: %s — $%s\nСобівартість для обліку, $? (Enter = взяти зі складу)",
    "mail.costPrompt":"Скільки коштував цей акаунт (собівартість), $?\n0 — якщо купували не ви",
    "mail.added":"Додано в","mail.fromStock":"(зі складу)","mail.ignored":"Проігноровано","mail.removed":"Видалено",
    "deal.enterPrices":"Введи ціни!","deal.added":"Запис додано","deal.addedED":"Додано в Eldorado",
    "deal.updated":"Запис оновлено","deal.deleteConfirm":"Видалити цей запис?",
    "deal.bulkTitle":"Масове заповнення назв",
    "deal.bulkDesc":"Записи згруповані по сумі продажу. Введи назву — вона застосується до всіх записів з цією сумою без назви.",
    "deal.bulkPlaceholder":"Введи назву...","deal.bulkEmpty":"Немає записів без назви",
    "deal.bulkNeedName":"Нічого не змінено — введи хоча б одну назву",
    "deal.bulkDone":"Заповнено %s записів","deal.bulkNoTitles":"Всі записи вже мають назви!","deal.bulkFeeTitle":"Масова комісія","deal.bulkFeeDesc":"Застосується до поточного фільтра. Перерахує комісію, after-fee і чистий прибуток.","deal.bulkFeeHint":"0–100. Інші витрати не змінюються.","deal.bulkFeeCount":"угод у фільтрі","deal.bulkFeeConfirm":"Застосувати %s%% до %n угод?","deal.bulkFeeNeed":"Введи комісію 0–100%","deal.bulkFeeDone":"Оновлено %s угод",
    "deal.synced":"Синхронізовано %s записів","deal.syncError":"Помилка синхронізації:",
    "deal.csvDone":"CSV завантажено","deal.excelDone":"Excel завантажено! 4 аркуші",
    "deal.clearConfirm":"Очистити всі записи?",
    "deal.recalcPurchase":"Підставлено закупівлю $%s з P&L",
    "ed.editTitle":"Редагувати запис ELDORADO","ed.category":"Категорія",
    "ed.profitHint":"Прибуток рахується сам: продав − комісія − купив",
    "ed.deleteConfirm":"Видалити цей запис Eldorado?","ed.csvDone":"CSV ELDORADO завантажено",
    "lot.title":"КАЛЬКУЛЯТОР ЦІНИ","lot.name":"НАЗВА ТОВАРУ","lot.buy":"ЗАКУПІВЛЯ ($)",
    "lot.markup":"НАЦІНКА %","lot.sell":"ПРОДАЖ ($)","lot.gameSource":"ГРА / ДЖЕРЕЛО",
    "lot.desc":"ОПИС","lot.afterFee":"Після комісії:","lot.copy":"КОПІЮВАТИ ДЛЯ ЛОТУ",
    "lot.copied":"Скопійовано для лоту!","lot.enterName":"Введи назву",
    "lot.clipboard":"Буфер обміну недоступний",
    "onb.hint":"Мову й валюту можна змінити пізніше в ⚙ Налаштування",
    "set.whatToSend":"Що надсилати в Telegram (кожен тип окремо):",
    "set.notifySave":"Зберегти сповіщення","set.chatId":"CHAT ID",
    "set.gmail":"GMAIL","set.appPass":"APP PASSWORD","set.selfSigned":"Згенерувати self-signed",
    "set.cert":"CERT (pem/crt)","set.key":"KEY (pem/key)","set.https":"HTTPS",
    "set.watchdogSite":"⚠️ Watchdog сайту","set.watchdogAgent":"⚠️ Watchdog агента Taobao"
  },
  en: {
    "all":"All","total":"TOTAL","loading":"Loading…","noData":"No data",
    "save":"Save","close":"Close","copy":"Copy","delete":"Delete","edit":"Edit","show":"Show",
    "refresh":"Refresh","cancel":"Cancel","apply":"Apply","disconnect":"Disconnect",
    "inv.costShort":"Cost","inv.status":"Status","inv.inStockShort":"in stock",
    "inv.soldShort":"sold","inv.offShort":"written off","inv.sourceShort":"Source",
    "inv.empty":"Empty — add your first purchase","inv.dead":"Dead stock",
    "inv.noDead":"No dead stock","inv.oldest":"oldest item",
    "inv.added":"Added to stock","inv.soldToast":"Marked as sold","inv.offToast":"Written off",
    "inv.returnToast":"Returned to stock","inv.deleted":"Deleted",
    "inv.deleteConfirm":"Delete this stock item?","inv.noAccount":"(no data)","inv.enterName":"Enter a name",
    "an.deals":"Deals","an.revenue":"Revenue","an.profit":"Profit","an.margin":"Margin","an.platforms":"PROFIT BY PLATFORM","an.platform":"PLATFORM","an.feeCol":"FEES","an.expenseCol":"EXPENSES","an.netCol":"NET","an.netPct":"NET %",
    "an.games":"Different games","an.best":"Best","an.total":"TOTAL P&L + ELD",
    "an.totalIn":"Total in","an.game":"GAME","an.dealsCol":"DEALS","an.revenueCol":"REVENUE",
    "an.profitCol":"PROFIT","an.marginCol":"MARGIN",
    "an.thisVsLast":"THIS MONTH VS LAST","an.profitPL":"Profit P&L","an.revenuePL":"Revenue P&L",
    "an.profitED":"Profit ELDORADO","an.totalProfit":"Total profit","an.was":"was","an.new":"new",
    "an.revenueChart":"Revenue","an.profitChart":"Profit","an.noData":"No data",
    "rep.count":"Sales","rep.revenue":"Revenue","rep.fees":"Fees",
    "rep.cogs":"Cost of goods sold","rep.profit":"Profit","rep.purchases":"Purchases this month",
    "rep.cash":"Cash flow","rep.stock":"In stock now",
    "rep.formula":"Profit = revenue − fees − cost of goods sold. Cash flow = revenue − fees − purchases this month.",
    "rep.calculating":"Calculating…",
    "sup.noSuppliers":"No suppliers yet — add one: ⚙ Settings → Data & backups → Data & diagnostics → My supplier",
    "sup.none":"Nothing found","sup.empty":"Database is empty — press ↺ or wait for refresh",
    "sup.sale":"SALE","sup.availYes":"in stock","sup.availNo":"out of stock","sup.gone":"gone",
    "sup.compareTitle":"Price comparison","sup.compareBase":"Base",
    "sup.compareFound":"Similar products in other shops","sup.compareNone":"No similar products found",
    "sup.historyTitle":"Price history",
    "sup.historyEmpty":"No history yet. It appears after price changes (catalog refreshes once a day).",
    "sup.notFound":"Product not found","sup.added":"Supplier added",
    "sup.enterName":"Enter shop name and URL","sup.badUrl":"URL must start with http:// or https://",
    "plan.supplier":"Supplier","plan.yourSale":"Your sale","plan.margin":"Margin",
    "plan.demand":"Demand","plan.sales":"sales",
    "tb.type":"TYPE","tb.lastRuns":"Last runs","tb.cartEmpty":"Cart is empty — press 🛒 next to a lot to add it",
    "tb.cart":"Cart","tb.lotOne":"lot","tb.lotMany":"lots",
    "tb.cardWithMiddleman":"card + middleman","tb.clear":"Clear",
    "tb.fromSupplier":"at supplier from",
    "tb.notChecked":"Not checked yet. Press «💳 Check payment» — sign in to Taobao in the browser window.",
    "tb.added":"Lot added","tb.pricePositive":"Price must be > 0",
    "tb.manualLink":"Taobao lot link (item.taobao.com/item.htm?id=…)",
    "tb.manualTitle":"Lot title (short)","tb.manualPrice":"Price in CNY (¥)",
    "tb.cardQuestion":"Is card payment available for this lot?",
    "tb.optionsQuestion":"How many account variants? (0 — unknown)",
    "tb.markedCard":"Card payment marked","tb.cardRemoved":"Card mark removed",
    "tb.options":"Variants",
    "tb.clearCartConfirm":"Clear cart (remove 🛒 marks from all lots)?",
    "tb.checkConfirm":"Check card payment and account variants for top 25 lots?\n\nThe collector will open each lot in a browser (~2 min). Taobao sign-in required.",
    "tb.collectConfirm":"Start Taobao collection now?\n\nIf the browser window is closed, the agent will open it (start_cf_debug.bat). Sign in to Taobao and pass the captcha; collection starts automatically.",
    "tb.gamesTitle":"What to scan","tb.gamesAll":"All games","tb.gameAdd":"Add","tb.gameCustom":"custom","tb.gameHint":"The query is what Taobao shows in the address after ?q=. Example: 明日方舟终末地 初始号","tb.gameNeed":"Enter a name and a Taobao query","tb.gameAdded":"Game added","tb.cats":"categories","tb.needLogin":"First run: a browser window opens - sign in to Taobao (phone + code/captcha). You get up to 5 min.","tb.timing":"One game = 1-3 categories, about 20-40 s; all games about 10 min.","tb.selHint":"Selected games are scanned first.",
    "tb.collectCooldown":"Collection ran %s min ago (3 h cooldown). Start anyway?",
    "tb.collectRequested":"Request sent",
    "bk.typePL":"P&L","bk.typeED":"ELDORADO","bk.typeGoal":"Goal",
    "bk.typeSettings":"Settings","bk.typeMail":"Mail","bk.typeInventory":"Inventory",
    "bk.typeArchive":"Archive","bk.typeOther":"Other","bk.restore":"Restore",
    "bk.notRestorable":"—","bk.none":"No backups yet",
    "bk.restoreConfirm":"Restore «%s»?\n\nThe current version will be saved as …_before_restore_….json",
    "bk.restored":"Restored","bk.saved":"Backup saved! Files:","bk.error":"Backup error:",
    "pw.optional":"PASSWORD (OPTIONAL)","audit.title":"ACTION LOG","audit.hint":"Recent changes to deals, fees, stock and settings. Secrets and passwords are never written.","twofa.title":"TWO-FACTOR LOGIN (2FA)","twofa.hint":"Add the secret to an authenticator (Google Authenticator, Aegis, 1Password), then enter the 6-digit code.","twofa.enable":"Enable 2FA","twofa.disable":"Disable 2FA","twofa.setup":"Generate a new secret","twofa.refresh":"Refresh","twofa.note":"2FA works together with the login password. A device that is already signed in stays signed in until logout.","pw.new8":"New password (min 8)",
    "pw.enable":"Enable password","pw.disable":"Disable password",
    "pw.statusOn":"Password enabled","pw.statusOff":"No password",
    "pw.enabledToast":"Password enabled. Reload and sign in.",
    "pw.disabledToast":"Password disabled","pw.short":"Password must be at least 8 characters",
    "pw.mismatch":"Passwords do not match",
    "pw.changed":"Password changed. Reload and sign in.",
    "cur.title":"CURRENCY","cur.rate":"RATE ($ per $1)","cur.refresh":"Refresh rate",
    "cur.save":"Save","cur.updated":"updated","cur.manual":"manual","cur.base":"base",
    "cur.baseToast":"USD is the base currency (1.00)","cur.set":"Rate saved",
    "cur.nbu":"Updating rate from NBU…","cur.nbuFail":"NBU unavailable — enter rate manually",
    "cur.refreshed":"Rate:","nt.saved":"Notifications: %s of 9 enabled",
    "diag.refresh":"Refresh","diag.loading":"Loading diagnostics…",
    "diag.counts":"Records","diag.tokens":"Tokens","diag.version":"Version",
    "diag.error":"Diagnostics error:",
    "demo.loadConfirm":"Load demo data? Current data will be replaced.",
    "demo.loaded":"Demo data loaded",
    "demo.clearConfirm":"Erase all data? This cannot be undone.","demo.cleared":"Data erased",
    "csv.importConfirm":"Import «%s»?\n\nCurrent data will be saved to gt_backups/ before replacing.",
    "csv.imported":"Imported: added %s, skipped %s","csv.empty":"Empty file",
    "mail.empty":"Empty for now. New orders and messages that the tracker found in mail land here.",
    "mail.stat":"emails · new","mail.clearConfirm":"Clear the whole queue?\n\nDeleted orders will not come back.",
    "mail.cleared":"Removed:","mail.amountPrompt":"No amount in the email. Enter order amount, $?",
    "mail.amountPositive":"Amount must be greater than 0",
    "mail.gamePrompt":"Game (for stats):\ne.g. Identity V, Zenless Zone Zero, Genshin",
    "mail.inStock":"In stock: %s — $%s\nCost for accounting, $? (Enter = take from stock)",
    "mail.costPrompt":"How much did this account cost? $?\n0 — if you did not buy it",
    "mail.added":"Added to","mail.fromStock":"(from stock)","mail.ignored":"Ignored","mail.removed":"Deleted",
    "deal.enterPrices":"Enter prices!","deal.added":"Record added","deal.addedED":"Added to Eldorado",
    "deal.updated":"Record updated","deal.deleteConfirm":"Delete this record?",
    "deal.bulkTitle":"Bulk rename",
    "deal.bulkDesc":"Records are grouped by sale amount. Enter a name — it will be applied to all records with that amount without a name.",
    "deal.bulkPlaceholder":"Enter a name...","deal.bulkEmpty":"No records without a name",
    "deal.bulkNeedName":"Nothing changed — enter at least one name",
    "deal.bulkDone":"Filled %s records","deal.bulkNoTitles":"All records already have names!","deal.bulkFeeTitle":"Bulk commission","deal.bulkFeeDesc":"Applies to the current filter. Recalculates fee, after-fee and net profit.","deal.bulkFeeHint":"0–100. Other expenses are not changed.","deal.bulkFeeCount":"deals in filter","deal.bulkFeeConfirm":"Apply %s%% to %n deals?","deal.bulkFeeNeed":"Enter a commission from 0 to 100%","deal.bulkFeeDone":"Updated %s deals",
    "deal.synced":"Synced %s records","deal.syncError":"Sync error:",
    "deal.csvDone":"CSV downloaded","deal.excelDone":"Excel downloaded: 4 sheets",
    "deal.clearConfirm":"Clear all records?",
    "deal.recalcPurchase":"Purchase price $%s filled from P&L",
    "ed.editTitle":"Edit ELDORADO record","ed.category":"Category",
    "ed.profitHint":"Profit is calculated automatically: sold − fee − bought",
    "ed.deleteConfirm":"Delete this Eldorado record?","ed.csvDone":"ELDORADO CSV downloaded",
    "lot.title":"PRICE CALCULATOR","lot.name":"PRODUCT NAME","lot.buy":"PURCHASE ($)",
    "lot.markup":"MARKUP %","lot.sell":"SALE ($)","lot.gameSource":"GAME / SOURCE",
    "lot.desc":"DESCRIPTION","lot.afterFee":"After fee:","lot.copy":"COPY FOR LOT",
    "lot.copied":"Copied for lot!","lot.enterName":"Enter a name",
    "lot.clipboard":"Clipboard unavailable",
    "onb.hint":"You can change language and currency later in ⚙ Settings",
    "set.whatToSend":"What to send to Telegram (each type separately):",
    "set.notifySave":"Save notifications","set.chatId":"CHAT ID",
    "set.gmail":"GMAIL","set.appPass":"APP PASSWORD","set.selfSigned":"Generate self-signed",
    "set.cert":"CERT (pem/crt)","set.key":"KEY (pem/key)","set.https":"HTTPS",
    "set.watchdogSite":"⚠️ Site watchdog","set.watchdogAgent":"⚠️ Taobao agent watchdog"
  },
  ru: {
    "all":"Все","total":"ВСЕГО","loading":"Загрузка…","noData":"Нет данных",
    "save":"Сохранить","close":"Закрыть","copy":"Копировать","delete":"Удалить","edit":"Редактировать",
    "show":"Показать","refresh":"Обновить","cancel":"Отмена","apply":"Применить","disconnect":"Отключить",
    "inv.costShort":"Себестоимость","inv.status":"Статус","inv.inStockShort":"на складе",
    "inv.soldShort":"продан","inv.offShort":"списан","inv.sourceShort":"Источник",
    "inv.empty":"Пусто — добавьте первую закупку","inv.dead":"Мёртвый склад",
    "inv.noDead":"Мёртвого склада нет","inv.oldest":"самая старая позиция",
    "inv.added":"Добавлено на склад","inv.soldToast":"Отмечено как продан",
    "inv.offToast":"Списано","inv.returnToast":"Возвращено на склад","inv.deleted":"Удалено",
    "inv.deleteConfirm":"Удалить запись со склада?","inv.noAccount":"(данных нет)",
    "inv.enterName":"Введите название",
    "an.deals":"Сделок","an.revenue":"Выручка","an.profit":"Прибыль","an.margin":"Маржа","an.platforms":"ПРИБЫЛЬ ПО ПЛАТФОРМАМ","an.platform":"ПЛАТФОРМА","an.feeCol":"КОМИССИИ","an.expenseCol":"РАСХОДЫ","an.netCol":"ЧИСТАЯ","an.netPct":"NET %",
    "an.games":"Разных игр","an.best":"Лучшая","an.total":"ИТОГО P&L + ELD",
    "an.totalIn":"Итого в","an.game":"ИГРА","an.dealsCol":"СДЕЛОК","an.revenueCol":"ВЫРУЧКА",
    "an.profitCol":"ПРИБЫЛЬ","an.marginCol":"МАРЖА",
    "an.thisVsLast":"ЭТОТ МЕСЯЦ ПРОТИВ ПРОШЛОГО","an.profitPL":"Прибыль P&L",
    "an.revenuePL":"Выручка P&L","an.profitED":"Прибыль ELDORADO",
    "an.totalProfit":"Итого прибыль","an.was":"было","an.new":"новый",
    "an.revenueChart":"Выручка","an.profitChart":"Прибыль","an.noData":"Нет данных",
    "rep.count":"Продаж","rep.revenue":"Выручка","rep.fees":"Комиссии",
    "rep.cogs":"Себестоимость проданного","rep.profit":"Прибыль",
    "rep.purchases":"Закупки за месяц","rep.cash":"Денежный поток",
    "rep.stock":"На складе сейчас",
    "rep.formula":"Прибыль = выручка − комиссии − себестоимость проданного. Денежный поток = выручка − комиссии − закупки за месяц.",
    "rep.calculating":"Считаю…",
    "sup.noSuppliers":"Пока нет поставщиков — добавьте: ⚙ Настройки → Данные и бэкапы → Данные и диагностика → Мой поставщик",
    "sup.none":"Ничего не найдено","sup.empty":"База пуста — нажми ↺ или подожди обновления",
    "sup.sale":"СКИДКА","sup.availYes":"в наличии","sup.availNo":"нет в наличии","sup.gone":"исчез",
    "sup.compareTitle":"Сравнение цен","sup.compareBase":"Базовый",
    "sup.compareFound":"Похожие товары в других магазинах","sup.compareNone":"Похожих товаров не найдено",
    "sup.historyTitle":"История цены",
    "sup.historyEmpty":"Истории ещё нет. Она появляется после изменения цены (каталог обновляется раз в сутки).",
    "sup.notFound":"Товар не найден","sup.added":"Поставщик добавлен",
    "sup.enterName":"Введите название магазина и URL",
    "sup.badUrl":"URL должен начинаться с http:// или https://",
    "plan.supplier":"Поставщик","plan.yourSale":"Ваша продажа","plan.margin":"Маржа",
    "plan.demand":"Спрос","plan.sales":"продаж",
    "tb.type":"ТИП","tb.lastRuns":"Последние сборы","tb.cartEmpty":"Корзина пуста — нажмите 🛒 у лота, чтобы добавить",
    "tb.cart":"Корзина","tb.lotOne":"лот","tb.lotMany":"лотов",
    "tb.cardWithMiddleman":"на карте с посредником","tb.clear":"Очистить",
    "tb.fromSupplier":"у поставщика от",
    "tb.notChecked":"Ещё не проверяли. Нажмите «💳 Проверить оплату» — нужен вход в Taobao в окне браузера.",
    "tb.added":"Лот добавлен","tb.pricePositive":"Цена должна быть > 0",
    "tb.manualLink":"Ссылка на лот Taobao (item.taobao.com/item.htm?id=…)",
    "tb.manualTitle":"Название лота (кратко)","tb.manualPrice":"Цена в юанях (¥)",
    "tb.cardQuestion":"Оплата картой доступна в этом лоте?",
    "tb.optionsQuestion":"Сколько вариантов аккаунтов в лоте? (0 — неизвестно)",
    "tb.markedCard":"Отмечено: оплата картой","tb.cardRemoved":"Метка снята",
    "tb.options":"Вариантов",
    "tb.clearCartConfirm":"Очистить корзину (снять метки 🛒 со всех лотов)?",
    "tb.checkConfirm":"Проверить оплату картой и количество вариантов у топ-25 лотов?\n\nКоллектор откроет каждый лот в браузере (~2 мин). Нужен вход в Taobao.",
    "tb.collectConfirm":"Запустить сбор с Taobao сейчас?\n\nЕсли окно браузера закрыто — агент откроет его сам (start_cf_debug.bat). Войдите в Taobao и пройдите капчу, сбор начнётся автоматически.",
    "tb.gamesTitle":"Что сканировать","tb.gamesAll":"Все игры","tb.gameAdd":"Добавить","tb.gameCustom":"своя","tb.gameHint":"Запрос — то, что Taobao показывает в адресе после ?q=. Пример: 明日方舟终末地 初始号","tb.gameNeed":"Впиши название и запрос Taobao","tb.gameAdded":"Игра добавлена","tb.cats":"категорий","tb.needLogin":"Первый запуск: откроется окно браузера — войди в Taobao (номер + код/капча). На это до 5 мин.","tb.timing":"Одна игра = 1-3 категории, около 20-40 с; все игры около 10 мин.","tb.selHint":"Выбранные игры сканируются первыми.",
    "tb.collectCooldown":"Сбор уже был %s мин назад (кулдаун 3 ч). Всё равно запустить сейчас?",
    "tb.collectRequested":"Запрос отправлен",
    "bk.typePL":"P&L","bk.typeED":"ELDORADO","bk.typeGoal":"Цель",
    "bk.typeSettings":"Настройки","bk.typeMail":"Почта","bk.typeInventory":"Склад",
    "bk.typeArchive":"Архив","bk.typeOther":"Другое","bk.restore":"Восстановить",
    "bk.notRestorable":"—","bk.none":"Бэкапов ещё нет",
    "bk.restoreConfirm":"Восстановить «%s»?\n\nТекущая версия будет сохранена как …_before_restore_….json",
    "bk.restored":"Восстановлено","bk.saved":"Бэкап сохранён! Файлов:","bk.error":"Ошибка бэкапа:",
    "pw.optional":"ПАРОЛЬ (ОПЦИОНАЛЬНО)","audit.title":"ЖУРНАЛ ДЕЙСТВИЙ","audit.hint":"Последние изменения сделок, комиссий, склада и настроек. Секреты и пароли не пишутся.","twofa.title":"ДВУХФАКТОРНЫЙ ВХОД (2FA)","twofa.hint":"Добавь секрет в Authenticator (Google Authenticator, Aegis, 1Password), затем введи 6-значный код.","twofa.enable":"Включить 2FA","twofa.disable":"Выключить 2FA","twofa.setup":"Сгенерировать новый секрет","twofa.refresh":"Обновить","twofa.note":"2FA работает вместе с паролем входа. Устройство, которое уже вошло, остаётся в системе до выхода.","pw.new8":"Новый пароль (мин. 8)",
    "pw.enable":"Включить пароль","pw.disable":"Отключить пароль",
    "pw.statusOn":"Пароль включён","pw.statusOff":"Без пароля",
    "pw.enabledToast":"Пароль включён. Перезагрузите страницу и войдите.",
    "pw.disabledToast":"Пароль отключён","pw.short":"Пароль должен быть минимум 8 символов",
    "pw.mismatch":"Пароли не совпадают",
    "pw.changed":"Пароль изменён. Перезагрузите страницу и войдите.",
    "cur.title":"ВАЛЮТА","cur.rate":"КУРС (₴ за $1)","cur.refresh":"Обновить курс",
    "cur.save":"Сохранить","cur.updated":"обновлено","cur.manual":"вручную","cur.base":"база",
    "cur.baseToast":"USD — базовая валюта (1.00)","cur.set":"Курс сохранён",
    "cur.nbu":"Обновляю курс из НБУ…","cur.nbuFail":"НБУ недоступен — введите курс вручную",
    "cur.refreshed":"Курс:","nt.saved":"Уведомления: включено %s из 9",
    "diag.refresh":"Обновить","diag.loading":"Загружаю диагностику…",
    "diag.counts":"Записи","diag.tokens":"Токены","diag.version":"Версия",
    "diag.error":"Ошибка диагностики:",
    "demo.loadConfirm":"Загрузить демо-данные? Текущие данные будут заменены.",
    "demo.loaded":"Демо-данные загружены",
    "demo.clearConfirm":"Стереть все данные? Это необратимо.","demo.cleared":"Данные стёрты",
    "csv.importConfirm":"Импортировать «%s»?\n\nТекущие данные будут сохранены в gt_backups/ перед заменой.",
    "csv.imported":"Импортировано: добавлено %s, пропущено %s","csv.empty":"Пустой файл",
    "mail.empty":"Пока пусто. Сюда попадают новые заказы и сообщения, которые трекер нашёл в почте.",
    "mail.stat":"писем · новых","mail.clearConfirm":"Очистить всю очередь?\n\nУдалённые заказы больше не появятся.",
    "mail.cleared":"Удалено:","mail.amountPrompt":"В письме нет суммы. Введите сумму заказа, $?",
    "mail.amountPositive":"Сумма должна быть больше 0",
    "mail.gamePrompt":"Игра (для статистики):\nнапр. Identity V, Zenless Zone Zero, Genshin",
    "mail.inStock":"На складе: %s — $%s\nСебестоимость для учёта, $? (Enter = взять со склада)",
    "mail.costPrompt":"Сколько стоил этот аккаунт (себестоимость), $?\n0 — если покупали не вы",
    "mail.added":"Добавлено в","mail.fromStock":"(со склада)","mail.ignored":"Проигнорировано","mail.removed":"Удалено",
    "deal.enterPrices":"Введи цены!","deal.added":"Запись добавлена","deal.addedED":"Добавлено в Eldorado",
    "deal.updated":"Запись обновлена","deal.deleteConfirm":"Удалить эту запись?",
    "deal.bulkTitle":"Массовое заполнение названий",
    "deal.bulkDesc":"Записи сгруппированы по сумме продажи. Введи название — оно применится ко всем записям с этой суммой без названия.",
    "deal.bulkPlaceholder":"Введи название...","deal.bulkEmpty":"Нет записей без названия",
    "deal.bulkNeedName":"Ничего не изменено — введи хотя бы одно название",
    "deal.bulkDone":"Заполнено %s записей","deal.bulkNoTitles":"Все записи уже имеют названия!","deal.bulkFeeTitle":"Массовая комиссия","deal.bulkFeeDesc":"Применяется к текущему фильтру. Пересчитывает комиссию, after-fee и чистую прибыль.","deal.bulkFeeHint":"0–100. Другие расходы не меняются.","deal.bulkFeeCount":"сделок в фильтре","deal.bulkFeeConfirm":"Применить %s%% к %n сделкам?","deal.bulkFeeNeed":"Введи комиссию 0–100%","deal.bulkFeeDone":"Обновлено %s сделок",
    "deal.synced":"Синхронизировано %s записей","deal.syncError":"Ошибка синхронизации:",
    "deal.csvDone":"CSV загружен","deal.excelDone":"Excel загружен! 4 листа",
    "deal.clearConfirm":"Очистить все записи?",
    "deal.recalcPurchase":"Подставлена закупка $%s из P&L",
    "ed.editTitle":"Редактировать запись ELDORADO","ed.category":"Категория",
    "ed.profitHint":"Прибыль считается сама: продал − комиссия − купил",
    "ed.deleteConfirm":"Удалить эту запись Eldorado?","ed.csvDone":"CSV ELDORADO загружен",
    "lot.title":"КАЛЬКУЛЯТОР ЦЕНЫ","lot.name":"НАЗВАНИЕ ТОВАРА","lot.buy":"ЗАКУПКА ($)",
    "lot.markup":"НАЦЕНКА %","lot.sell":"ПРОДАЖА ($)","lot.gameSource":"ИГРА / ИСТОЧНИК",
    "lot.desc":"ОПИСАНИЕ","lot.afterFee":"После комиссии:","lot.copy":"КОПИРОВАТЬ ДЛЯ ЛОТА",
    "lot.copied":"Скопировано для лота!","lot.enterName":"Введи название",
    "lot.clipboard":"Буфер обмена недоступен",
    "onb.hint":"Язык и валюту можно изменить позже в ⚙ Настройки",
    "set.whatToSend":"Что отправлять в Telegram (каждый тип отдельно):",
    "set.notifySave":"Сохранить уведомления","set.chatId":"CHAT ID",
    "set.gmail":"GMAIL","set.appPass":"APP PASSWORD","set.selfSigned":"Сгенерировать self-signed",
    "set.cert":"CERT (pem/crt)","set.key":"KEY (pem/key)","set.https":"HTTPS",
    "set.watchdogSite":"⚠️ Watchdog сайта","set.watchdogAgent":"⚠️ Watchdog агента Taobao"
  }
};
Object.keys(EXTRA_I18N).forEach(function(l){ Object.assign(I18N[l], EXTRA_I18N[l]); });
const EXTRA_I18N2 = {
  uk: {"set.telegramSaved":"✅ Telegram збережено","set.cloudSaved":"✅ Папку хмари збережено",
       "set.gmailOk":"✅ Gmail підключено — сповіщення активні",
       "set.httpsSaved":"✅ HTTPS-налаштування збережено. Перезапусти трекер.",
       "set.certCreated":"🔑 Сертифікат створено. Натисни «Зберегти» і перезапусти.",
       "set.gmailNeed":"⚠ Введи Gmail-адресу","set.gmailBad":"⚠ Невірна Gmail-адреса",
       "set.cookieNeed":"⚠ Вставте хоча б один cookie","set.telegramDisconnect":"Відключити Telegram",
       "set.gmailDisconnect":"Відключити Gmail","set.cookieDisconnect":"Відключити cookie"},
  en: {"set.telegramSaved":"✅ Telegram saved","set.cloudSaved":"✅ Cloud folder saved",
       "set.gmailOk":"✅ Gmail connected — notifications active",
       "set.httpsSaved":"✅ HTTPS settings saved. Restart the tracker.",
       "set.certCreated":"🔑 Certificate created. Press “Save” and restart.",
       "set.gmailNeed":"⚠ Enter a Gmail address","set.gmailBad":"⚠ Invalid Gmail address",
       "set.cookieNeed":"⚠ Paste at least one cookie","set.telegramDisconnect":"Disconnect Telegram",
       "set.gmailDisconnect":"Disconnect Gmail","set.cookieDisconnect":"Disconnect cookies"},
  ru: {"set.telegramSaved":"✅ Telegram сохранён","set.cloudSaved":"✅ Папка облака сохранена",
       "set.gmailOk":"✅ Gmail подключён — уведомления активны",
       "set.httpsSaved":"✅ Настройки HTTPS сохранены. Перезапусти трекер.",
       "set.certCreated":"🔑 Сертификат создан. Нажми «Сохранить» и перезапусти.",
       "set.gmailNeed":"⚠ Введи Gmail-адрес","set.gmailBad":"⚠ Неверный Gmail-адрес",
       "set.cookieNeed":"⚠ Вставь хотя бы один cookie","set.telegramDisconnect":"Отключить Telegram",
       "set.gmailDisconnect":"Отключить Gmail","set.cookieDisconnect":"Отключить cookie"}
};
Object.keys(EXTRA_I18N2).forEach(function(l){ Object.assign(I18N[l], EXTRA_I18N2[l]); });
const EXTRA_I18N3 = {
  uk: {"set.test":"Тест","set.checkNow":"Перевірити зараз","set.botToken":"ТОКЕН БОТА",
       "set.folder":"ПАПКА","set.gmailLabel":"GMAIL","set.appPass":"APP PASSWORD",
       "set.cloudHint":"Копія бекапів у OneDrive (або будь-яка папка). Порожнє поле = авто: OneDrive/GameTrackerBackups.",
       "nt.order":"💰 Продажі (замовлення)","nt.message":"💬 Повідомлення покупців",
       "nt.watchdog":"⚠️ Watchdog сайту","nt.agent":"⚠️ Watchdog агента Taobao",
       "nt.digest":"📊 Дайджест (20:00)","nt.new":"🆕 Нові акаунти",
       "nt.price":"💸 Падіння цін","nt.restock":"🔄 Ресток","nt.deal":"🔥 Вигідні лоти Taobao","nt.deadstock":"🧊 Мертвий склад (30+ днів)"},
  en: {"set.test":"Test","set.checkNow":"Check now","set.botToken":"BOT TOKEN",
       "set.folder":"FOLDER","set.gmailLabel":"GMAIL","set.appPass":"APP PASSWORD",
       "set.cloudHint":"Copy backups to OneDrive (or any folder). Empty field = auto: OneDrive/GameTrackerBackups.",
       "nt.order":"💰 Sales (orders)","nt.message":"💬 Buyer messages",
       "nt.watchdog":"⚠️ Site watchdog","nt.agent":"⚠️ Taobao agent watchdog",
       "nt.digest":"📊 Digest (20:00)","nt.new":"🆕 New accounts",
       "nt.price":"💸 Price drops","nt.restock":"🔄 Restock","nt.deal":"🔥 Profitable Taobao lots","nt.deadstock":"🧊 Dead stock (30+ days)"},
  ru: {"set.test":"Тест","set.checkNow":"Проверить сейчас","set.botToken":"ТОКЕН БОТА",
       "set.folder":"ПАПКА","set.gmailLabel":"GMAIL","set.appPass":"APP PASSWORD",
       "set.cloudHint":"Копия бэкапов в OneDrive (или любая папка). Пустое поле = авто: OneDrive/GameTrackerBackups.",
       "nt.order":"💰 Продажи (заказы)","nt.message":"💬 Сообщения покупателей",
       "nt.watchdog":"⚠️ Watchdog сайта","nt.agent":"⚠️ Watchdog агента Taobao",
       "nt.digest":"📊 Дайджест (20:00)","nt.new":"🆕 Новые аккаунты",
       "nt.price":"💸 Падение цен","nt.restock":"🔄 Ресток","nt.deal":"🔥 Выгодные лоты Taobao","nt.deadstock":"🧊 Мертвый склад (30+ дней)"}
};
Object.keys(EXTRA_I18N3).forEach(function(l){ Object.assign(I18N[l], EXTRA_I18N3[l]); });
I18N.uk['ph.pw6'] = 'мін. 8 символів';
I18N.en['ph.pw6'] = 'min. 8 chars';
I18N.ru['ph.pw6'] = 'мин. 8 символов';
I18N.uk['cf.saleFirst'] = 'Спочатку зі знижкою';
I18N.ru['cf.saleFirst'] = 'Сначала со скидкой';
I18N.uk['ch.cookieHelp'] = 'Chrome/Edge: F12 → Application → Cookies → funpay.com → скопіюйте значення golden_key. Зберігається лише на сервері. Без FunPay-cookie замовлення з FunPay не надходять.';
I18N.en['ch.cookieHelp'] = 'Chrome/Edge: F12 → Application → Cookies → funpay.com → copy the golden_key value. Stored on the server only. Without a FunPay cookie, FunPay orders do not arrive.';
I18N.ru['ch.cookieHelp'] = 'Chrome/Edge: F12 → Application → Cookie → funpay.com → скопируйте значение golden_key. Хранится только на сервере. Без FunPay-cookie заказы с FunPay не поступают.';
I18N.uk['set.appPass'] = 'ПАРОЛЬ ДОДАТКА';
I18N.ru['set.appPass'] = 'ПАРОЛЬ ПРИЛОЖЕНИЯ';
I18N.en['set.appPass'] = 'APP PASSWORD';
// Taobao v2: додаткові рядки
const _tbX = {"uk":{"selAll":"Обрати всі","selNone":"Скинути","selNoneHint":"Нічого не обрано — увімкніть гру або «Обрати всі»","more":"ще","min":"хв","online":"онлайн","offline":"офлайн","kpiLots":"Лотів","kpiGames":"Ігор","kpiRate":"Курс ¥/$","kpiUpd":"Оновлено","kpiAgent":"Агент","kpiCart":"Кошик","needGame":"Виберіть хоча б одну гру","gameName":"Назва гри","gameQuery":"Запит Taobao (китайською)","allGames":"Усі ігри","cats":"категорій"},"en":{"selAll":"Select all","selNone":"Clear","selNoneHint":"Nothing selected — enable a game or press 'Select all'","more":"more","min":"min","online":"online","offline":"offline","kpiLots":"Lots","kpiGames":"Games","kpiRate":"Rate ¥/$","kpiUpd":"Updated","kpiAgent":"Agent","kpiCart":"Cart","needGame":"Select at least one game","gameName":"Game name","gameQuery":"Taobao query (Chinese)","allGames":"All games","cats":"categories"},"ru":{"selAll":"Выбрать все","selNone":"Сбросить","selNoneHint":"Ничего не выбрано — включите игру или «Выбрать все»","more":"ещё","min":"мин","online":"онлайн","offline":"офлайн","kpiLots":"Лотов","kpiGames":"Игр","kpiRate":"Курс ¥/$","kpiUpd":"Обновлено","kpiAgent":"Агент","kpiCart":"Корзина","needGame":"Выберите хотя бы одну игру","gameName":"Название игры","gameQuery":"Запрос Taobao (по-китайски)","allGames":"Все игры","cats":"категорий"}};
Object.keys(_tbX).forEach(function(l){ Object.keys(_tbX[l]).forEach(function(k){ I18N[l]['tb.'+k] = _tbX[l][k]; }); });
I18N.uk['mail.costZeroHint'] = '0 — якщо це ваш власний акаунт (без закупівлі)';
I18N.en['mail.costZeroHint'] = '0 — if this is your own account (no purchase)';
I18N.ru['mail.costZeroHint'] = '0 — если это ваш собственный аккаунт (без закупки)';
I18N.uk['mail.usdPrompt'] = 'Ця сума у валюті кабінету (€/₽), а курсу немає. Введіть суму в USD, $';
I18N.en['mail.usdPrompt'] = 'This amount is in the cabinet currency (€/₽) and no rate is available. Enter the USD amount, $';
I18N.ru['mail.usdPrompt'] = 'Эта сумма в валюте кабинета (€/₽), а курса нет. Введите сумму в USD, $';
I18N.uk['tb.gamesTitle']='Що скачувати';
I18N.uk['tb.showAll']='Показати всі';
I18N.en['tb.showAll']='Show all';
I18N.ru['tb.showAll']='Показать все';
I18N.en['tb.gamesTitle']='What to download';
I18N.ru['tb.gamesTitle']='Что скачивать';
// ═══ task-14 i18n: Channels / Analytics / Settings backup / Ledger+ team ═══
Object.assign(I18N.uk, {
  'ed.category':'КАТЕГОРІЯ','ed.noCat':'Без категорії','ed.combined':'Разом з P&L',
  'bk.last':'Останній бекап','bk.check':'перевірка','bk.restore':'Відновити',
  'ch.refreshCab':'↺ Оновити з кабінетів','ch.cookieTitle':'Cookie кабінетів',
  'ch.saveCookie':'Зберегти cookie','ch.fromBrowser':'Взяти з браузера',
  'ch.howTo':'Як отримати cookie / токени','ch.loading':'⏳ Завантаження...',
  'ch.marketsTitle':'🏦 Де вигідніше продавати','ch.sellPrice':'Ціна продажу, USD',
  'ch.costUsd':'Собівартість, USD','ch.feesNote':'Комісії орієнтовні — уточнюйте тарифи майданчика',
  'ch.myOffers':'🏷 Мої лоти на ZeusX','ch.refreshOffers':'↻ Оновити',
  'tb.markCard':'Позначити/зняти оплату карткою','tb.markOpts':'Скільки варіантів у лоті',
  'tb.inCart':'У кошик покупок','tb.cardPaid':'Оплата карткою','tb.variantBadge':'Варіантів у лоті'
});
Object.assign(I18N.en, {
  'ed.category':'CATEGORY','ed.noCat':'No category','ed.combined':'Combined with P&L',
  'bk.last':'Last backup','bk.check':'check','bk.restore':'Restore',
  'ch.refreshCab':'↺ Refresh from cabinets','ch.cookieTitle':'Cabinet cookies',
  'ch.saveCookie':'Save cookies','ch.fromBrowser':'Take from browser',
  'ch.howTo':'How to get cookies / tokens','ch.loading':'⏳ Loading...',
  'ch.marketsTitle':'🏦 Where selling pays more','ch.sellPrice':'Sale price, USD',
  'ch.costUsd':'Cost, USD','ch.feesNote':'Fees are approximate — check the marketplace rates',
  'ch.myOffers':'🏷 My lots on ZeusX','ch.refreshOffers':'↻ Refresh',
  'tb.markCard':'Mark/unmark card payment','tb.markOpts':'How many variants in the lot',
  'tb.inCart':'Add to shopping cart','tb.cardPaid':'Card payment','tb.variantBadge':'Variants in the lot'
});
Object.assign(I18N.ru, {
  'ed.category':'КАТЕГОРИЯ','ed.noCat':'Без категории','ed.combined':'Вместе с P&L',
  'bk.last':'Последний бэкап','bk.check':'проверка','bk.restore':'Восстановить',
  'ch.refreshCab':'↺ Обновить из кабинетов','ch.cookieTitle':'Cookie кабинетов',
  'ch.saveCookie':'Сохранить cookie','ch.fromBrowser':'Взять из браузера',
  'ch.howTo':'Как получить cookie / токены','ch.loading':'⏳ Загрузка...',
  'ch.marketsTitle':'🏦 Где продавать выгоднее','ch.sellPrice':'Цена продажи, USD',
  'ch.costUsd':'Себестоимость, USD','ch.feesNote':'Комиссии ориентировочны — уточняйте тарифы площадки',
  'ch.myOffers':'🏷 Мои лоты на ZeusX','ch.refreshOffers':'↻ Обновить',
  'tb.markCard':'Отметить/снять оплату картой','tb.markOpts':'Сколько вариантов в лоте',
  'tb.inCart':'В корзину покупок','tb.cardPaid':'Оплата картой','tb.variantBadge':'Вариантов в лоте'
});
const PLURAL = {
  uk: {products:["товар","товари","товарів"],records:["запис","записи","записів"],
       sales:["продаж","продажі","продажів"],lots:["лот","лоти","лотів"],
       emails:["лист","листи","листів"]},
  en: {products:["product","products","products"],records:["record","records","records"],
       sales:["sale","sales","sales"],lots:["lot","lots","lots"],
       emails:["email","emails","emails"]},
  ru: {products:["товар","товара","товаров"],records:["запись","записи","записей"],
       sales:["продажа","продажи","продаж"],lots:["лот","лота","лотов"],
       emails:["письмо","письма","писем"]}
};

Object.assign(I18N.uk, {
  'aud.time':'Час','aud.action':'Дія','aud.details':'Деталі','aud.none':'Ще немає подій',
  'aud.e.settings_save':'Налаштування','aud.e.deals_save':'Угоди','aud.e.eldorado_save':'Eldorado',
  'aud.e.inventory_add':'Склад +','aud.e.inventory_status':'Статус складу','aud.e.inventory_delete':'Склад −',
  'aud.e.auth_login':'Вхід','aud.e.auth_logout_all':'Вихід з усіх пристроїв',
  'aud.e.2fa_setup':'2FA секрет','aud.e.2fa_enabled':'2FA увімкнено','aud.e.2fa_disabled':'2FA вимкнено',
  'aud.e.2fa_recovery':'Recovery-коди'
});
Object.assign(I18N.en, {
  'aud.time':'Time','aud.action':'Action','aud.details':'Details','aud.none':'No events yet',
  'aud.e.settings_save':'Settings','aud.e.deals_save':'Deals','aud.e.eldorado_save':'Eldorado',
  'aud.e.inventory_add':'Stock +','aud.e.inventory_status':'Stock status','aud.e.inventory_delete':'Stock −',
  'aud.e.auth_login':'Login','aud.e.auth_logout_all':'Logout all devices',
  'aud.e.2fa_setup':'2FA setup','aud.e.2fa_enabled':'2FA enabled','aud.e.2fa_disabled':'2FA disabled',
  'aud.e.2fa_recovery':'Recovery codes'
});
Object.assign(I18N.ru, {
  'aud.time':'Время','aud.action':'Действие','aud.details':'Детали','aud.none':'Пока нет событий',
  'aud.e.settings_save':'Настройки','aud.e.deals_save':'Сделки','aud.e.eldorado_save':'Eldorado',
  'aud.e.inventory_add':'Склад +','aud.e.inventory_status':'Статус склада','aud.e.inventory_delete':'Склад −',
  'aud.e.auth_login':'Вход','aud.e.auth_logout_all':'Выход со всех устройств',
  'aud.e.2fa_setup':'2FA секрет','aud.e.2fa_enabled':'2FA включена','aud.e.2fa_disabled':'2FA отключена',
  'aud.e.2fa_recovery':'Recovery-коды'
});

// ═══ task-17 i18n: останні витоки UA у EN/RU + aria-підписи ─══
Object.assign(I18N.uk, {
  'nav.settings':'Налаштування','nav.more':'Ще','nav.sections':'Розділи','cmdk.title':'Пошук дії','common.close':'Закрити',
  'ed.add':'Додати','ed.importCsv':'Імпорт CSV','ed.noMatch':'Нічого не знайдено',
  'sup.refreshConfirm':'Оновити базу постачальників зараз?\n\nЦе витратить орієнтовно 10–15 кредитів ScraperAPI.',
  'sup.refreshing':'⏳ Оновлення запущено...','sup.refreshed':'✅ Базу оновлено','sup.error':'помилка',
  'sup.newsChecking':'⏳ Перевіряю новинки через sitemap...','sup.newsBaseline':'🔔 Базовий список магазинів збережено',
  'sup.newsNew':'🆕 Нових: %s','sup.newsTg':' — алерт у Telegram',
  'sup.name':'Назва магазину','sup.baseUrl':'Базова адреса магазину',
  'f.filterPlatform':'Фільтр платформи','f.filterPeriod':'Фільтр періоду','f.sort':'Сортування',
  'per.from':'Від','per.to':'До',
  'set.chatId':'Chat ID','set.tgEnabled':'Увімкнено','set.gmailUser':'Gmail-адреса','set.cert':'Сертифікат','set.key':'Ключ','set.https':'HTTPS',
  'imp.file':'Файл CSV','imp.platform':'Платформа імпорту',
  'pw.current':'Поточний пароль','pw.new':'Новий пароль','pw.repeat':'Повторіть новий пароль',
  'set.catLabel':'Категорія','set.catSecurity':'Акаунт і безпека','set.catConnections':'Підключення','set.catData':'Дані й бекапи',
  'set.catAppearance':'Вигляд','set.catDevices':'Застосунок і пристрої','set.catUpdates':'Оновлення й діагностика','set.catAll':'Усі',
  'set.catHint':'Показано лише потрібні розділи. Виберіть «Усі», щоб побачити всі.'
});
Object.assign(I18N.en, {
  'nav.settings':'Settings','nav.more':'More','nav.sections':'Sections','cmdk.title':'Search actions','common.close':'Close',
  'ed.add':'Add','ed.importCsv':'Import CSV','ed.noMatch':'Nothing found',
  'sup.refreshConfirm':'Refresh the supplier database now?\n\nThis spends roughly 10–15 ScraperAPI credits.',
  'sup.refreshing':'⏳ Refresh started...','sup.refreshed':'✅ Database refreshed','sup.error':'error',
  'sup.newsChecking':'⏳ Checking new items via sitemap...','sup.newsBaseline':'🔔 Baseline store list saved',
  'sup.newsNew':'🆕 New: %s','sup.newsTg':' — Telegram alert sent',
  'sup.name':'Store name','sup.baseUrl':'Store base URL',
  'f.filterPlatform':'Platform filter','f.filterPeriod':'Period filter','f.sort':'Sorting',
  'per.from':'From','per.to':'To',
  'set.chatId':'Chat ID','set.tgEnabled':'Enabled','set.gmailUser':'Gmail address','set.cert':'Certificate','set.key':'Key','set.https':'HTTPS',
  'imp.file':'CSV file','imp.platform':'Import platform',
  'pw.current':'Current password','pw.new':'New password','pw.repeat':'Repeat new password',
  'set.catLabel':'Category','set.catSecurity':'Account & security','set.catConnections':'Connections','set.catData':'Data & backups',
  'set.catAppearance':'Appearance','set.catDevices':'App & devices','set.catUpdates':'Updates & diagnostics','set.catAll':'All',
  'set.catHint':'Only the sections you need are shown. Pick “All” to see everything.'
});
Object.assign(I18N.ru, {
  'nav.settings':'Настройки','nav.more':'Ещё','nav.sections':'Разделы','cmdk.title':'Поиск действия','common.close':'Закрыть',
  'ed.add':'Добавить','ed.importCsv':'Импорт CSV','ed.noMatch':'Ничего не найдено',
  'sup.refreshConfirm':'Обновить базу поставщиков сейчас?\n\nЭто потратит ориентировочно 10–15 кредитов ScraperAPI.',
  'sup.refreshing':'⏳ Обновление запущено...','sup.refreshed':'✅ База обновлена','sup.error':'ошибка',
  'sup.newsChecking':'⏳ Проверяю новинки через sitemap...','sup.newsBaseline':'🔔 Базовый список магазинов сохранён',
  'sup.newsNew':'🆕 Новых: %s','sup.newsTg':' — алерт в Telegram',
  'sup.name':'Название магазина','sup.baseUrl':'Базовый адрес магазина',
  'f.filterPlatform':'Фильтр платформы','f.filterPeriod':'Фильтр периода','f.sort':'Сортировка',
  'per.from':'С','per.to':'По',
  'set.chatId':'Chat ID','set.tgEnabled':'Включено','set.gmailUser':'Gmail-адрес','set.cert':'Сертификат','set.key':'Ключ','set.https':'HTTPS',
  'imp.file':'Файл CSV','imp.platform':'Платформа импорта',
  'pw.current':'Текущий пароль','pw.new':'Новый пароль','pw.repeat':'Повторите новый пароль',
  'set.catLabel':'Категория','set.catSecurity':'Аккаунт и безопасность','set.catConnections':'Подключения','set.catData':'Данные и бэкапы',
  'set.catAppearance':'Вид','set.catDevices':'Приложение и устройства','set.catUpdates':'Обновления и диагностика','set.catAll':'Все',
  'set.catHint':'Показаны только нужные разделы. Выберите «Все», чтобы увидеть всё.'
});

Object.assign(I18N.uk, {
  'sched.title':'Розклад і ліміти','sched.intro':'Це автоматичні інтервали Ledger: як часто оновлювати ціни, шукати новинки та коли надсилати звіт. Менший інтервал = свіжіші дані, але більше запитів і кредитів.',
  'sched.sup.label':'Оновлення каталогу','sched.sup.desc':'Як часто перевіряти ціни та наявність у постачальників. 6 год = 4 рази на добу.',
  'sched.news.label':'Пошук новинок','sched.news.desc':'Як часто шукати нові товари та зміни на сайтах. 1 год = щогодини.',
  'sched.credits.label':'Ліміт кредитів','sched.credits.desc':'Скільки кредитів ScraperAPI можна витратити за добу. Не користуєшся — не змінюй.',
  'sched.credits.unit':'кр./день','sched.digest.label':'Час дайджесту','sched.digest.desc':'Година, коли надсилати підсумок дня в Telegram (0–23).',
  'sched.deal.label':'Поріг вигідного лоту','sched.deal.desc':'У скільки разів ціна має бути нижчою за твою, щоб прийшов алерт. 5× = ціна ≤ 20% твоєї.',
  'sched.hours':'год','sched.hour':'год','sched.save':'Зберегти розклад','sched.hint':'Не впевнений? Залиш значення як є — це безпечні дефолти.'
});
Object.assign(I18N.en, {
  'sched.title':'Schedule & limits','sched.intro':'These are automatic intervals: how often Ledger refreshes prices, looks for new items and when it sends the digest. Lower interval = fresher data, but more requests and credits.',
  'sched.sup.label':'Catalog refresh','sched.sup.desc':'How often to check supplier prices and availability. 6 h = 4 times a day.',
  'sched.news.label':'New items scan','sched.news.desc':'How often to look for new products and site changes. 1 h = hourly.',
  'sched.credits.label':'Credit limit','sched.credits.desc':'ScraperAPI credits allowed per day. If you do not use it, leave unchanged.',
  'sched.credits.unit':'credits/day','sched.digest.label':'Digest time','sched.digest.desc':'Hour when the daily summary is sent to Telegram (0–23).',
  'sched.deal.label':'Good-deal threshold','sched.deal.desc':'How many times cheaper than your price a lot must be to trigger an alert. 5× = price ≤ 20% of yours.',
  'sched.hours':'h','sched.hour':'h','sched.save':'Save schedule','sched.hint':'Not sure? Leave the defaults — they are safe.'
});
Object.assign(I18N.ru, {
  'sched.title':'Расписание и лимиты','sched.intro':'Это автоматические интервалы Ledger: как часто обновлять цены, искать новинки и когда отправлять отчёт. Меньше интервал — свежее данные, но больше запросов и кредитов.',
  'sched.sup.label':'Обновление каталога','sched.sup.desc':'Как часто проверять цены и наличие у поставщиков. 6 ч = 4 раза в сутки.',
  'sched.news.label':'Поиск новинок','sched.news.desc':'Как часто искать новые товары и изменения на сайтах. 1 ч = каждый час.',
  'sched.credits.label':'Лимит кредитов','sched.credits.desc':'Сколько кредитов ScraperAPI можно потратить за сутки. Не пользуешься — не меняй.',
  'sched.credits.unit':'кр./день','sched.digest.label':'Время дайджеста','sched.digest.desc':'Час, когда отправлять итоги дня в Telegram (0–23).',
  'sched.deal.label':'Порог выгодного лота','sched.deal.desc':'Во сколько раз цена должна быть ниже твоей, чтобы пришёл алерт. 5× = цена ≤ 20% твоей.',
  'sched.hours':'ч','sched.hour':'ч','sched.save':'Сохранить расписание','sched.hint':'Не уверен? Оставь значения как есть — это безопасные дефолты.'
});
Object.assign(I18N.uk, {'cur.auto':'Курс оновлюється автоматично раз на 6 годин. Кнопка ↻ — примусове оновлення.','cur.manualHint':'Можна вибрати будь-яку валюту вручну. Після цього зміна мови не змінюватиме валюту.'});
Object.assign(I18N.en, {'cur.auto':'The rate refreshes automatically every 6 hours. The ↻ button refreshes it now.','cur.manualHint':'You can choose any currency manually. After that, changing the language will not change the currency.'});
Object.assign(I18N.ru, {'cur.auto':'Курс обновляется автоматически раз в 6 часов. Кнопка ↻ — принудительное обновление.','cur.manualHint':'Можно выбрать любую валюту вручную. После этого смена языка не будет менять валюту.'});
Object.assign(I18N.uk, {
  'tb.heroBadge':'АВТОМАТИЗАЦІЯ TAOBAO','tb.heroTitle':'Вигідні акаунти з Taobao — до того, як їх розкуплять',
  'tb.heroSub':'Ledger сам збирає лоти, показує ціну в юанях і доларах та одразу рахує маржу. Вам залишається вибрати найкращий лот і купити.',
  'tb.stat1':'Економія часу','tb.stat1u':'год/день','tb.stat2':'Ціни','tb.stat3':'Оновлення','tb.stat3v':'у фоні','tb.stat4':'Маржа','tb.stat4v':'відразу',
  'tb.ben1t':'Збір на автопілоті','tb.ben1d':'Агент відкриває Taobao, оновлює лоти й чекає, поки ви пройдете капчу. Без ручного копіювання.',
  'tb.ben2t':'Маржа видна одразу','tb.ben2d':'Ціна в юанях, орієнтовний долар, ваша ціна продажу й прибуток — в одному рядку.',
  'tb.ben3t':'Від лоту до угоди — один клік','tb.ben3d':'Сподобався лот? Додайте його в P&L, і він одразу потрапить в облік.',
  'tb.how':'Як працює агент і що потрібно','tb.learnMore':'Як це працює',
  'taobao.demoTitle':'ЯК ЦЕ ВИГЛЯДАЄ В РОБОТІ','taobao.demoBadge':'ДЕМО-ПРИКЛАД','taobao.demoNote':'Демо-приклад у USD: реальні лоти, ціни й маржа з’являться після запуску агента.',
  'taobao.buy':'Купити','taobao.sell':'Продати','taobao.margin':'Маржа','taobao.hot':'ТОП','taobao.new':'НОВЕ','taobao.value':'ВИГІДНО'
});
Object.assign(I18N.en, {
  'tb.heroBadge':'TAOBAO AUTOMATION','tb.heroTitle':'Find underpriced Taobao accounts before they’re gone',
  'tb.heroSub':'Ledger collects lots for you, shows yuan and dollar prices, and calculates margin on the spot. All you do is pick the best lot and buy.',
  'tb.stat1':'Time saved','tb.stat1u':'h/day','tb.stat2':'Prices','tb.stat3':'Refresh','tb.stat3v':'in background','tb.stat4':'Margin','tb.stat4v':'instantly',
  'tb.ben1t':'Collection on autopilot','tb.ben1d':'The agent opens Taobao, refreshes lots and waits while you solve the captcha. No manual copying.',
  'tb.ben2t':'Margin at a glance','tb.ben2d':'Yuan price, estimated dollars, your sale price and profit — all in one row.',
  'tb.ben3t':'From lot to deal in one click','tb.ben3d':'Like a lot? Add it to P&L and it becomes part of your ledger.',
  'tb.how':'How the agent works and what you need','tb.learnMore':'How it works',
  'taobao.demoTitle':'WHAT IT LOOKS LIKE IN USE','taobao.demoBadge':'DEMO','taobao.demoNote':'Demo example in USD. Real lots, prices and margin appear once the agent starts.',
  'taobao.buy':'Buy','taobao.sell':'Sell','taobao.margin':'Margin','taobao.hot':'HOT','taobao.new':'NEW','taobao.value':'VALUE'
});
Object.assign(I18N.ru, {
  'tb.heroBadge':'АВТОМАТИЗАЦИЯ TAOBAO','tb.heroTitle':'Выгодные аккаунты с Taobao — раньше, чем их разберут',
  'tb.heroSub':'Ledger сам собирает лоты, показывает цену в юанях и долларах и сразу считает маржу. Вам остаётся выбрать лучший лот и купить.',
  'tb.stat1':'Экономия времени','tb.stat1u':'ч/день','tb.stat2':'Цены','tb.stat3':'Обновление','tb.stat3v':'в фоне','tb.stat4':'Маржа','tb.stat4v':'сразу',
  'tb.ben1t':'Сбор на автопилоте','tb.ben1d':'Агент открывает Taobao, обновляет лоты и ждёт, пока вы пройдёте капчу. Без ручного копирования.',
  'tb.ben2t':'Маржа видна сразу','tb.ben2d':'Цена в юанях, примерный доллар, ваша цена продажи и прибыль — в одной строке.',
  'tb.ben3t':'От лота до сделки — один клик','tb.ben3d':'Понравился лот? Добавьте его в P&L, и он сразу попадёт в учёт.',
  'tb.how':'Как работает агент и что нужно','tb.learnMore':'Как это работает',
  'taobao.demoTitle':'КАК ЭТО ВЫГЛЯДИТ В РАБОТЕ','taobao.demoBadge':'ДЕМО-ПРИМЕР','taobao.demoNote':'Демо-пример в USD: реальные лоты, цены и маржа появятся после запуска агента.',
  'taobao.buy':'Купить','taobao.sell':'Продать','taobao.margin':'Маржа','taobao.hot':'ТОП','taobao.new':'НОВОЕ','taobao.value':'ВЫГОДНО'
});
Object.assign(I18N.uk, {
  'app.title':'ЗАСТОСУНОК','app.desc':'Встанови Ledger як застосунок на телефон або комп’ютер: іконка на робочому столі, повноекранний режим, швидший запуск.','app.install':'Встановити Ledger','app.hint':'Android/Chrome: кнопка вище або меню ⋮ → «Встановити застосунок». iPhone/Safari: «Поділитися» → «На екран Домівки».',
  'target.title':'ЦІЛЬОВІ ЦІНИ','target.hint':'Напиши назву гри/лота й максимальну ціну в доларах. Ledger перевіряє кеш постачальників і надсилає Telegram-алерт, коли ціна досягає порогу. Один рядок = одна ціль.','target.save':'Зберегти цілі','target.needPrice':'Потрібно увімкнути Telegram-сповіщення «Падіння цін».'
});
Object.assign(I18N.en, {
  'app.title':'APP','app.desc':'Install Ledger as an app on your phone or computer: desktop icon, full-screen mode, faster launch.','app.install':'Install Ledger','app.hint':'Android/Chrome: button above or menu ⋮ → Install app. iPhone/Safari: Share → Add to Home Screen.',
  'target.title':'TARGET PRICES','target.hint':'Write a game/lot name and the maximum price in USD. Ledger checks the supplier cache and sends a Telegram alert when the price reaches the target. One line = one target.','target.save':'Save targets','target.needPrice':'Enable Telegram notifications for "Price drops".'
});
Object.assign(I18N.ru, {
  'app.title':'ПРИЛОЖЕНИЕ','app.desc':'Установи Ledger как приложение на телефон или компьютер: иконка на рабочем столе, полноэкранный режим, быстрый запуск.','app.install':'Установить Ledger','app.hint':'Android/Chrome: кнопка выше или меню ⋮ → «Установить приложение». iPhone/Safari: «Поделиться» → «На экран Домой».',
  'target.title':'ЦЕЛЕВЫЕ ЦЕНЫ','target.hint':'Напиши название игры/лота и максимальную цену в долларах. Ledger проверяет кеш поставщиков и отправляет Telegram-алерт, когда цена достигает порога. Одна строка = одна цель.','target.save':'Сохранить цели','target.needPrice':'Нужно включить Telegram-уведомления «Падение цен».'
});
Object.assign(I18N.uk, {
  'an.mergedTitle':'ЗВЕДЕНО — ВСІ ЦИФРИ В ОДНОМУ МІСЦІ','an.merged':'P&L + ELDORADO — разом',
  'an.revenueDays':'ВИТОРГ ПО ДНЯХ (30 днів)','an.gamesTitle':'АНАЛІТИКА','an.byGames':'ПО ІГРАХ','an.byMonths':'ПО МІСЯЦЯХ','an.refresh':'Оновити',
  'pl.profit':'ПРИБУТОК','pl.revenue':'ВИРУЧКА','pl.cost':'ВКЛАДЕНО','pl.margin':'МАРЖА','pl.deals':'УГОД','pl.fees':'КОМІСІЇ',
  'cf.title':'CASHFLOW / ВИПЛАТИ','cf.hold':'Холд','cf.available':'Доступно','cf.withdrawn':'Виведено','cf.total':'Всього',
  'cf.date':'Дата','cf.platform':'Платформа','cf.amount':'Сума','cf.status':'Статус','cf.availableDate':'Доступно з','cf.note':'Коментар',
  'mp.marketplace':'МАЙДАНЧИК','mp.fee':'КОМІСІЯ','mp.net':'НА РУКИ','mp.profit':'ПРИБУТОК','mp.margin':'МАРЖА',
  'cf.add':'Додати','cf.payoutCsv':'Виплати CSV','cf.empty':'Немає записів. Додай Hold, Available або Withdrawn.',
  'cf.rules':'Правила payout (днів до Available)','cf.priority':'Дата в полі «Доступно з» має пріоритет.','cf.save':'Зберегти',
  'cf.deleteConfirm':'Видалити запис?','cf.amountRequired':'Введи суму','cf.invalidPrice':'Некоректна ціна',
  'imp.title':'ІМПОРТ ПРОДАЖІВ','imp.hint':'CSV з G2G / Gameflip / PlayerAuctions. Колонки: date, title/item, price/amount, fee (необов’язково), order id (необов’язково). Собівартість підтягується зі складу, якщо є збіг.',
  'imp.createHold':'створити Hold','imp.import':'Імпортувати','imp.emptyCsv':'CSV порожній','imp.noColumns':'Не знайдено колонок title/price',
  'imp.noRows':'Немає рядків з ціною','imp.foundCost':'знайдено собівартість','imp.imported':'Імпортовано','imp.skipped':'пропущено дублів',
  'imp.price':'Ціна','imp.fee':'Комісія','imp.cost':'Собівартість','imp.stock':'Склад','imp.titleCol':'Дата','imp.name':'Назва',
  'taobao.demoTitle':'ЯК ЦЕ ВИГЛЯДАЄ В РОБОТІ','taobao.demoBadge':'ДЕМО-ПРИКЛАД','taobao.demoNote':'Демо-приклад у USD: реальні лоти, ціни й маржа з’являться після запуску агента.',
  'roi.title':'ROI ПОСТАЧАЛЬНИКІВ','roi.hint':'Прибуток, ROI і sell-through по постачальниках — на основі складу та прив’язаних продажів.',
  'roi.empty':'Немає даних: додай товар на склад із постачальником.','roi.supplier':'Постачальник','roi.items':'Товари','roi.sold':'Продано',
  'roi.stock':'Склад','roi.cost':'Витрати','roi.revenue':'Виручка','roi.profit':'Прибуток','roi.roi':'ROI','roi.st':'ST%','roi.days':'Днів',
  'order.new':'Нове замовлення','order.open':'Відкрити','order.notify':'Сповіщення','order.clear':'Очистити всі','mail.desc':'Листи від FunPay / ZeusX / Eldorado, які трекер уже розпізнав. Нічого не додається автоматично: перенесіть одним кліком у ELDORADO або P&L, або проігноруйте.','order.enabled':'Увімкнено','order.blocked':'Заблоковано',
  'order.demo':'Демо','order.sound':'звук','order.testSound':'Перевірити звук','order.permissionDenied':'Сповіщення не дозволено',
  'order.granted':'Сповіщення увімкнено','order.demoCreated':'Демо-замовлення створено',
  'rep.title':'Місячний звіт','rep.tax':'Податок %','rep.show':'Показати','rep.choose':'Виберіть місяць','rep.deals':'Угоди за місяць','rep.cashTax':'Cashflow / податок','rep.taxBase':'Податкова база (net profit)','rep.taxRate':'Ставка податку','rep.taxEst':'Оцінка податку'
});
Object.assign(I18N.en, {
  'an.mergedTitle':'COMBINED — ALL NUMBERS IN ONE PLACE','an.merged':'P&L + ELDORADO — combined',
  'an.revenueDays':'REVENUE BY DAY (30 days)','an.gamesTitle':'ANALYTICS','an.byGames':'BY GAME','an.byMonths':'BY MONTH','an.refresh':'Refresh',
  'pl.profit':'PROFIT','pl.revenue':'REVENUE','pl.cost':'INVESTED','pl.margin':'MARGIN','pl.deals':'DEALS','pl.fees':'FEES',
  'cf.title':'CASHFLOW / PAYOUTS','cf.hold':'Hold','cf.available':'Available','cf.withdrawn':'Withdrawn','cf.total':'Total',
  'cf.date':'Date','cf.platform':'Platform','cf.amount':'Amount','cf.status':'Status','cf.availableDate':'Available from','cf.note':'Note',
  'mp.marketplace':'MARKETPLACE','mp.fee':'FEE','mp.net':'NET','mp.profit':'PROFIT','mp.margin':'MARGIN',
  'cf.add':'Add','cf.payoutCsv':'Payout CSV','cf.empty':'No entries. Add Hold, Available or Withdrawn.',
  'cf.rules':'Payout rules (days to Available)','cf.priority':'The date in "Available from" overrides the rule.','cf.save':'Save',
  'cf.deleteConfirm':'Delete this entry?','cf.amountRequired':'Enter an amount','cf.invalidPrice':'Invalid price',
  'imp.title':'SALES IMPORT','imp.hint':'CSV from G2G / Gameflip / PlayerAuctions. Columns: date, title/item, price/amount, fee (optional), order id (optional). Cost is matched from stock when possible.',
  'imp.createHold':'create Hold','imp.import':'Import','imp.emptyCsv':'CSV is empty','imp.noColumns':'No title/price columns found',
  'imp.noRows':'No rows with a price','imp.foundCost':'cost matched','imp.imported':'Imported','imp.skipped':'duplicates skipped',
  'imp.price':'Price','imp.fee':'Fee','imp.cost':'Cost','imp.stock':'Stock','imp.titleCol':'Date','imp.name':'Name',
  'taobao.demoTitle':'WHAT IT LOOKS LIKE IN USE','taobao.demoBadge':'DEMO','taobao.demoNote':'Demo example in USD. Real lots, prices and margin appear once the agent starts.',
  'roi.title':'SUPPLIER ROI','roi.hint':'Profit, ROI and sell-through by supplier, based on stock and linked sales.',
  'roi.empty':'No data: add stock with a supplier.','roi.supplier':'Supplier','roi.items':'Items','roi.sold':'Sold',
  'roi.stock':'Stock','roi.cost':'Cost','roi.revenue':'Revenue','roi.profit':'Profit','roi.roi':'ROI','roi.st':'ST%','roi.days':'Days',
  'order.new':'New order','order.open':'Open','order.notify':'Notifications','order.clear':'Clear all','mail.desc':'Emails from FunPay / ZeusX / Eldorado that the tracker recognized. Nothing is added automatically: move one to ELDORADO or P&L, or ignore it.','order.enabled':'Enabled','order.blocked':'Blocked',
  'order.demo':'Demo','order.sound':'sound','order.testSound':'Test sound','order.permissionDenied':'Notifications not allowed',
  'order.granted':'Notifications enabled','order.demoCreated':'Demo order created',
  'rep.title':'Monthly report','rep.tax':'Tax %','rep.show':'Show','rep.choose':'Choose a month','rep.deals':'Deals this month','rep.cashTax':'Cashflow / tax','rep.taxBase':'Tax base (net profit)','rep.taxRate':'Tax rate','rep.taxEst':'Estimated tax'
});
Object.assign(I18N.ru, {
  'an.mergedTitle':'СВЕДЕНО — ВСЕ ЦИФРЫ В ОДНОМ МЕСТЕ','an.merged':'P&L + ELDORADO — вместе',
  'an.revenueDays':'ВЫРУЧКА ПО ДНЯМ (30 дней)','an.gamesTitle':'АНАЛИТИКА','an.byGames':'ПО ИГРАМ','an.byMonths':'ПО МЕСЯЦАМ','an.refresh':'Обновить',
  'pl.profit':'ПРИБЫЛЬ','pl.revenue':'ВЫРУЧКА','pl.cost':'ВЛОЖЕНО','pl.margin':'МАРЖА','pl.deals':'СДЕЛОК','pl.fees':'КОМИССИИ',
  'cf.title':'CASHFLOW / ВЫПЛАТЫ','cf.hold':'Холд','cf.available':'Доступно','cf.withdrawn':'Выведено','cf.total':'Всего',
  'cf.date':'Дата','cf.platform':'Платформа','cf.amount':'Сумма','cf.status':'Статус','cf.availableDate':'Доступно с','cf.note':'Комментарий',
  'mp.marketplace':'ПЛОЩАДКА','mp.fee':'КОМИССИЯ','mp.net':'НА РУКИ','mp.profit':'ПРИБЫЛЬ','mp.margin':'МАРЖА',
  'cf.add':'Добавить','cf.payoutCsv':'Выплаты CSV','cf.empty':'Нет записей. Добавь Hold, Available или Withdrawn.',
  'cf.rules':'Правила payout (дней до Available)','cf.priority':'Дата в поле «Доступно с» имеет приоритет.','cf.save':'Сохранить',
  'cf.deleteConfirm':'Удалить запись?','cf.amountRequired':'Введи сумму','cf.invalidPrice':'Неверная цена',
  'imp.title':'ИМПОРТ ПРОДАЖ','imp.hint':'CSV из G2G / Gameflip / PlayerAuctions. Колонки: date, title/item, price/amount, fee (необязательно), order id (необязательно). Себестоимость подтягивается со склада при совпадении.',
  'imp.createHold':'создать Hold','imp.import':'Импортировать','imp.emptyCsv':'CSV пустой','imp.noColumns':'Не найдены колонки title/price',
  'imp.noRows':'Нет строк с ценой','imp.foundCost':'найдена себестоимость','imp.imported':'Импортировано','imp.skipped':'пропущено дублей',
  'imp.price':'Цена','imp.fee':'Комиссия','imp.cost':'Себестоимость','imp.stock':'Склад','imp.titleCol':'Дата','imp.name':'Название',
  'taobao.demoTitle':'КАК ЭТО ВЫГЛЯДИТ В РАБОТЕ','taobao.demoBadge':'ДЕМО-ПРИМЕР','taobao.demoNote':'Демо-пример в USD: реальные лоты, цены и маржа появятся после запуска агента.',
  'roi.title':'ROI ПОСТАВЩИКОВ','roi.hint':'Прибыль, ROI и sell-through по поставщикам — на основе склада и связанных продаж.',
  'roi.empty':'Нет данных: добавь товар на склад с поставщиком.','roi.supplier':'Поставщик','roi.items':'Товары','roi.sold':'Продано',
  'roi.stock':'Склад','roi.cost':'Затраты','roi.revenue':'Выручка','roi.profit':'Прибыль','roi.roi':'ROI','roi.st':'ST%','roi.days':'Дней',
  'order.new':'Новый заказ','order.open':'Открыть','order.notify':'Уведомления','order.clear':'Очистить все','mail.desc':'Письма от FunPay / ZeusX / Eldorado, которые трекер распознал. Ничего не добавляется автоматически: перенесите одним кликом в ELDORADO или P&L, либо проигнорируйте.','order.enabled':'Включено','order.blocked':'Заблокировано',
  'order.demo':'Демо','order.sound':'звук','order.testSound':'Проверить звук','order.permissionDenied':'Уведомления не разрешены',
  'order.granted':'Уведомления включены','order.demoCreated':'Демо-заказ создан',
  'rep.title':'Месячный отчёт','rep.tax':'Налог %','rep.show':'Показать','rep.choose':'Выберите месяц','rep.deals':'Сделки за месяц','rep.cashTax':'Cashflow / налог','rep.taxBase':'Налоговая база (net profit)','rep.taxRate':'Ставка налога','rep.taxEst':'Оценка налога'
});
Object.assign(I18N.uk, {
  'f.title':'НАЗВА (необов.)','f.platform':'ПЛАТФОРМА','f.zeusRank':'РАНГ ZEUSX','f.currency':'ВАЛЮТА УГОДИ','f.rate':'КУРС / USD',
  'f.feePct':'КОМІСІЯ %','f.expenses':'ІНШІ ВИТРАТИ','f.buy':'КУПЛЕНО','f.sell':'ПРОДАНО','f.after':'ПІСЛЯ КОМІСІЇ','f.net':'ЧИСТИЙ ПРИБУТОК','f.date':'ДАТА',
  'f.currencyHint':'Суми — у валюті угоди. Курс — скільки одиниць цієї валюти за 1 USD; він зберігається для історії.',
  'b.add':'+ ДОДАТИ','b.sync':'СИНХРОНІЗУВАТИ','b.bulk':'МАСОВО','b.bulkFee':'КОМІСІЯ'
});
Object.assign(I18N.en, {
  'f.title':'TITLE (optional)','f.platform':'PLATFORM','f.zeusRank':'ZEUSX TIER','f.currency':'DEAL CURRENCY','f.rate':'RATE / USD',
  'f.feePct':'FEE %','f.expenses':'OTHER EXPENSES','f.buy':'BOUGHT','f.sell':'SOLD','f.after':'AFTER FEE','f.net':'NET PROFIT','f.date':'DATE',
  'f.currencyHint':'Amounts are in the deal currency. The rate is units of that currency per 1 USD and is saved for history.',
  'b.add':'+ ADD','b.sync':'SYNC','b.bulk':'BULK','b.bulkFee':'COMMISSION'
});
Object.assign(I18N.ru, {
  'f.title':'НАЗВАНИЕ (необяз.)','f.platform':'ПЛАТФОРМА','f.zeusRank':'РАНГ ZEUSX','f.currency':'ВАЛЮТА СДЕЛКИ','f.rate':'КУРС / USD',
  'f.feePct':'КОМИССИЯ %','f.expenses':'ДРУГИЕ РАСХОДЫ','f.buy':'КУПЛЕНО','f.sell':'ПРОДАНО','f.after':'ПОСЛЕ КОМИССИИ','f.net':'ЧИСТАЯ ПРИБЫЛЬ','f.date':'ДАТА',
  'f.currencyHint':'Суммы — в валюте сделки. Курс — сколько единиц этой валюты за 1 USD; он сохраняется для истории.',
  'b.add':'+ ДОБАВИТЬ','b.sync':'СИНХРОНИЗИРОВАТЬ','b.bulk':'МАССОВО','b.bulkFee':'КОМИССИЯ'
});
Object.assign(I18N.uk, {
  'upd.title':'ОНОВЛЕННЯ','upd.check':'Перевірити','upd.hint':'Натисни «Перевірити», щоб дізнатися останню версію.',
  'bk.panelTitle':'БЕКАП P&L','bk.runNow':'Зробити зараз','bk.hint':'Авто-бекап раз на день у папку gt_backups/ поруч з трекером. Зберігаються останні 30 файлів (P&L, ELDORADO, ціль).','bk.loading':'⏳ Завантаження...',
  'bk.exportZip':'Експорт усіх даних (zip)','bk.exportEnc':'Експорт зашифрований','bk.import':'Імпорт zip / .enc','bk.note':'P&L + ELDORADO + ціль + налаштування · без паролів і токенів · sha256-перевірка',
  'ph.cloud':'ХМАРНИЙ БЕКАП','set.cloudHint':'Копія бекапів у OneDrive (або будь-яка папка). Порожнє поле = авто: OneDrive/GameTrackerBackups.','set.folder':'ПАПКА',
  'cloud.save':'Зберегти','cloud.every':'Кожні','cloud.hours':'год','cloud.keep':'Тримати','cloud.copies':'копій','cloud.now':'Бекап зараз','cloud.verify':'Перевірити','cloud.restoreTest':'Тест відновлення',
  'cloud.encrypt':'Шифрувати автоматичні бекапи','cloud.password':'Пароль шифрування','cloud.passwordHint':'Пароль зберігається в secrets; без нього бекап не відкрити.'
});
Object.assign(I18N.en, {
  'upd.title':'UPDATES','upd.check':'Check','upd.hint':'Press Check to see the latest version.',
  'bk.panelTitle':'P&L BACKUP','bk.runNow':'Run now','bk.hint':'Auto-backup once a day to gt_backups/ next to the tracker. The latest 30 files are kept (P&L, ELDORADO, goal).','bk.loading':'⏳ Loading...',
  'bk.exportZip':'Export all data (zip)','bk.exportEnc':'Export encrypted','bk.import':'Import zip / .enc','bk.note':'P&L + ELDORADO + goal + settings · no passwords or tokens · sha256 verification',
  'ph.cloud':'CLOUD BACKUP','set.cloudHint':'Copy backups to OneDrive (or any folder). Empty field = auto: OneDrive/GameTrackerBackups.','set.folder':'FOLDER',
  'cloud.save':'Save','cloud.every':'Every','cloud.hours':'h','cloud.keep':'Keep','cloud.copies':'copies','cloud.now':'Backup now','cloud.verify':'Check','cloud.restoreTest':'Restore test',
  'cloud.encrypt':'Encrypt automatic backups','cloud.password':'Encryption password','cloud.passwordHint':'The password is stored in secrets; without it the backup cannot be opened.'
});
Object.assign(I18N.ru, {
  'upd.title':'ОБНОВЛЕНИЯ','upd.check':'Проверить','upd.hint':'Нажми «Проверить», чтобы узнать последнюю версию.',
  'bk.panelTitle':'БЭКАП P&L','bk.runNow':'Сделать сейчас','bk.hint':'Авто-бэкап раз в день в папку gt_backups/ рядом с трекером. Хранятся последние 30 файлов (P&L, ELDORADO, цель).','bk.loading':'⏳ Загрузка...',
  'bk.exportZip':'Экспорт всех данных (zip)','bk.exportEnc':'Экспорт зашифрованный','bk.import':'Импорт zip / .enc','bk.note':'P&L + ELDORADO + цель + настройки · без паролей и токенов · sha256-проверка',
  'ph.cloud':'ОБЛАЧНЫЙ БЭКАП','set.cloudHint':'Копия бэкапов в OneDrive (или любая папка). Пустое поле = авто: OneDrive/GameTrackerBackups.','set.folder':'ПАПКА',
  'cloud.save':'Сохранить','cloud.every':'Каждые','cloud.hours':'ч','cloud.keep':'Хранить','cloud.copies':'копий','cloud.now':'Бэкап сейчас','cloud.verify':'Проверить','cloud.restoreTest':'Тест восстановления',
  'cloud.encrypt':'Шифровать автоматические бэкапы','cloud.password':'Пароль шифрования','cloud.passwordHint':'Пароль хранится в secrets; без него бэкап не открыть.'
});
Object.assign(I18N.uk, {
  'reply.title':'ГЕНЕРАТОР ВІДПОВІДІ','reply.hint':'Три готові варіанти — обери мову, скопіюй і встав у чат. Кнопка «Інший варіант» змінює формулювання.','reply.copy':'Копіювати','reply.copied':'Скопійовано','reply.regen':'Інший варіант','reply.notFound':'Замовлення не знайдено','reply.copyFail':'Не вдалося скопіювати'
});
Object.assign(I18N.en, {
  'reply.title':'REPLY GENERATOR','reply.hint':'Three ready-to-use variants — pick a language, copy and paste into the chat. “Another variant” changes the wording.','reply.copy':'Copy','reply.copied':'Copied','reply.regen':'Another variant','reply.notFound':'Order not found','reply.copyFail':'Could not copy'
});
Object.assign(I18N.ru, {
  'reply.title':'ГЕНЕРАТОР ОТВЕТА','reply.hint':'Три готовых варианта — выбери язык, скопируй и вставь в чат. Кнопка «Другой вариант» меняет формулировку.','reply.copy':'Копировать','reply.copied':'Скопировано','reply.regen':'Другой вариант','reply.notFound':'Заказ не найден','reply.copyFail':'Не удалось скопировать'
});
Object.assign(I18N.uk, {
'mobile.title':'Мобільний доступ','mobile.refresh':'Оновити','desk.title':'Вікно застосунку',
'desk.tray':'Закривати у трей, а не виходити','desk.hint':'Хрестик ховає вікно в трей; вийти повністю можна через меню трея.',
'desk.save':'Зберегти','desk.compact':'Компактний режим (більше рядків на екрані)',
'qs.title':'Швидкий старт','qs.hint':'Ще немає угод. Почни з однієї з дій — дані одразу з’являться в огляді.',
'qs.deal':'Додати угоду','qs.channels':'Підключити канал','qs.orders':'Імпорт замовлень','qs.demo':'Демо-замовлення'
});
Object.assign(I18N.en, {
'mobile.title':'Mobile access','mobile.refresh':'Refresh','desk.title':'App window',
'desk.tray':'Close to tray instead of exiting','desk.hint':'X hides the window to the tray; use the tray menu to exit completely.',
'desk.save':'Save','desk.compact':'Compact mode (more rows on screen)',
'qs.title':'Quick start','qs.hint':'No deals yet. Start with one of these actions — the overview will fill in.',
'qs.deal':'Add deal','qs.channels':'Connect channel','qs.orders':'Import orders','qs.demo':'Demo order'
});
Object.assign(I18N.ru, {
'mobile.title':'Мобильный доступ','mobile.refresh':'Обновить','desk.title':'Окно приложения',
'desk.tray':'Сворачивать в трей, а не выходить','desk.hint':'Крестик скрывает окно в трей; выйти полностью можно через меню трея.',
'desk.save':'Сохранить','desk.compact':'Компактный режим (больше строк на экране)',
'qs.title':'Быстрый старт','qs.hint':'Пока нет сделок. Начни с одного из действий — данные сразу появятся в обзоре.',
'qs.deal':'Добавить сделку','qs.channels':'Подключить канал','qs.orders':'Импорт заказов','qs.demo':'Демо-заказ'
});

Object.assign(I18N.uk, {
  'set.communityLine':'Автоматизація, гайди та оновлення',
  'set.hintApp':'Встановлення застосунку, іконка та повноекранний режим',
  'set.hintMobile':'Як відкрити Ledger на телефоні',
  'set.hintDesktop':'Трей і компактний режим вікна',
  'set.hintPw':'Пароль, що захищає доступ до обліку',
  'set.hintAudit':'Останні зміни угод, комісій, складу й налаштувань',
  'set.hint2fa':'Двофакторний вхід і recovery-коди',
  'set.hintUpdate':'Остання версія та що змінилося',
  'set.hintData':'Діагностика, демо-дані й постачальник',
  'set.hintTheme':'Тема, розмір шрифту й контраст',
  'set.hintBackup':'Ручний бекап і експорт усіх даних',
  'set.hintCurrency':'Валюта показу та курс USD',
  'set.hintFee':'Комісії за замовчуванням для нових угод',
  'set.hintTelegram':'Бот, чат і типи сповіщень',
  'set.hintGmail':'Читання пошти та пересилання замовлень у Telegram',
  'set.hintCloud':'Автоматичні зашифровані копії в папку',
  'set.hintSecurity':'Зміна пароля, HTTPS і тунель',
  'set.hintGeneric':'Налаштування розділу'
});
Object.assign(I18N.en, {
  'set.communityLine':'Automation, guides and updates',
  'set.hintApp':'Install the app, icon and fullscreen mode',
  'set.hintMobile':'How to open Ledger on your phone',
  'set.hintDesktop':'Tray and compact window mode',
  'set.hintPw':'Password that protects access to the ledger',
  'set.hintAudit':'Recent changes to deals, fees, stock and settings',
  'set.hint2fa':'Two-factor sign-in and recovery codes',
  'set.hintUpdate':'Latest version and what changed',
  'set.hintData':'Diagnostics, demo data and supplier',
  'set.hintTheme':'Theme, font size and contrast',
  'set.hintBackup':'Manual backup and full data export',
  'set.hintCurrency':'Display currency and USD rate',
  'set.hintFee':'Default fees for new deals',
  'set.hintTelegram':'Bot, chat and notification types',
  'set.hintGmail':'Read email and forward orders to Telegram',
  'set.hintCloud':'Automatic encrypted copies to a folder',
  'set.hintSecurity':'Password change, HTTPS and tunnel',
  'set.hintGeneric':'Section settings'
});
Object.assign(I18N.ru, {
  'set.communityLine':'Автоматизация, гайды и обновления',
  'set.hintApp':'Установка приложения, иконка и полноэкранный режим',
  'set.hintMobile':'Как открыть Ledger на телефоне',
  'set.hintDesktop':'Трей и компактный режим окна',
  'set.hintPw':'Пароль, защищающий доступ к учёту',
  'set.hintAudit':'Последние изменения сделок, комиссий, склада и настроек',
  'set.hint2fa':'Двухфакторный вход и recovery-коды',
  'set.hintUpdate':'Последняя версия и что изменилось',
  'set.hintData':'Диагностика, демо-данные и поставщик',
  'set.hintTheme':'Тема, размер шрифта и контраст',
  'set.hintBackup':'Ручной бэкап и экспорт всех данных',
  'set.hintCurrency':'Валюта отображения и курс USD',
  'set.hintFee':'Комиссии по умолчанию для новых сделок',
  'set.hintTelegram':'Бот, чат и типы уведомлений',
  'set.hintGmail':'Чтение почты и пересылка заказов в Telegram',
  'set.hintCloud':'Автоматические зашифрованные копии в папку',
  'set.hintSecurity':'Смена пароля, HTTPS и туннель',
  'set.hintGeneric':'Настройки раздела'
});

// ═══ task-29: перший продаж, підказки, незалежність валюти ═══
Object.assign(I18N.uk, {
  'f.moreOptions':'Більше опцій','f.lessOptions':'Менше опцій',
  'f.helper':'Заповніть гру, ціну купівлі й продажу — цього достатньо. Комісія застосується автоматично.',
  'f.needBuy':'Вкажіть ціну купівлі — поле «Купив».',
  'f.needSell':'Вкажіть ціну продажу — поле «Продав», інакше угода покаже збиток.',
  'f.needNum':'Введіть число у виділеному полі.',
  'deal.negConfirm':'Увага: ця угода виходить зі збитком (чистий мінус). Додати все одно?'
});
Object.assign(I18N.en, {
  'f.moreOptions':'More options','f.lessOptions':'Fewer options',
  'f.helper':'Fill in the game, purchase price and sale price — that’s enough. The fee is applied automatically.',
  'f.needBuy':'Enter the purchase price in “Bought”.',
  'f.needSell':'Enter the sale price in “Sold” — otherwise the deal will show a loss.',
  'f.needNum':'Enter a number in the highlighted field.',
  'deal.negConfirm':'Warning: this deal is at a loss (negative net). Add it anyway?'
});
Object.assign(I18N.ru, {
  'f.moreOptions':'Больше опций','f.lessOptions':'Меньше опций',
  'f.helper':'Заполните игру, цену покупки и цену продажи — этого достаточно. Комиссия применится автоматически.',
  'f.needBuy':'Укажите цену покупки — поле «Купил».',
  'f.needSell':'Укажите цену продажи — поле «Продал», иначе сделка покажет убыток.',
  'f.needNum':'Введите число в выделенном поле.',
  'deal.negConfirm':'Внимание: эта сделка убыточная (минус). Всё равно добавить?'
});

function plural(n, key){
  const forms = (PLURAL[LANG] || PLURAL.uk)[key] || ["","",""];
  n = Math.abs(Number(n) || 0);
  if(LANG === 'en') return n === 1 ? forms[0] : forms[1];
  const n10 = n % 10, n100 = n % 100;
  if(n10 === 1 && n100 !== 11) return forms[0];
  if(n10 >= 2 && n10 <= 4 && (n100 < 10 || n100 >= 20)) return forms[1];
  return forms[2];
}
let LANG = localStorage.getItem('gt_lang') || window.__GT_LANG__ || 'en';
function t(k){ return (I18N[LANG] && I18N[LANG][k]) || (I18N.uk[k] || k); }
const CT_BY_LANG = {
  uk:{online:'✓ підключено',accounting:'✓ облік',zconn:'ZeusX не підключено — вставте access_token у Канали → поле ZeusX',zcookie:'Потрібен свіжий cookie: увійдіть на zeusx.com і оновіть токен.',fconn:'FunPay не підключено — вставте golden_key у Канали → поле FunPay',fcookie:'Cookie FunPay живе недовго — увійдіть на funpay.com і оновіть.',noorders:'Замовлень у списку немає',eldnote:'Eldorado — через офіційний Seller API.',sales:'Продажів усього',revenue:'Виторг',profit:'Прибуток',month:'Цей місяць',source:'Джерело',lot:'ЛОТ',game:'ГРА',price:'ЦІНА',supplier:'У ПОСТАЧАЛЬНИКА',diff:'РІЗНИЦЯ',qty:'К-СТЬ',median:'медіана',over:'дорожче за постачальника',under:'дешевше за постачальника',loading:'⏳ Читаю лоти...',empty:'Активних лотів не знайдено',nodata:'немає даних',connNote:'✓ Підключено = Ledger має доступ до кабінету. Це не публічний статус «онлайн» на сайті.',imported:'📥 Нові продажі в черзі: ZeusX {z} · FunPay {f} — відкрийте «ЗАМОВЛЕННЯ».'},
  en:{online:'✓ connected',accounting:'✓ books',zconn:'ZeusX is not connected — paste access_token in Channels → ZeusX field',zcookie:'Fresh cookie required: sign in at zeusx.com and update the token.',fconn:'FunPay is not connected — paste golden_key in Channels → FunPay field',fcookie:'FunPay cookie expires quickly — sign in at funpay.com and update it.',noorders:'No orders in the list',eldnote:'Eldorado — via the official Seller API.',sales:'Total sales',revenue:'Revenue',profit:'Profit',month:'This month',source:'Source',lot:'LOT',game:'GAME',price:'PRICE',supplier:'SUPPLIER',diff:'DIFF',qty:'QTY',median:'median',over:'above supplier',under:'below supplier',loading:'⏳ Loading offers...',empty:'No active offers found',nodata:'no data',connNote:'✓ Connected = Ledger can access the cabinet. This is not your public “online” status on the marketplace.',imported:'📥 New sales queued: ZeusX {z} · FunPay {f} — open Orders.'},
  ru:{online:'✓ подключено',accounting:'✓ учёт',zconn:'ZeusX не подключён — вставьте access_token в Каналы → поле ZeusX',zcookie:'Нужен свежий cookie: войдите на zeusx.com и обновите токен.',fconn:'FunPay не подключён — вставьте golden_key в Каналы → поле FunPay',fcookie:'Cookie FunPay живёт недолго — войдите на funpay.com и обновите.',noorders:'Заказов в списке нет',eldnote:'Eldorado — через официальный Seller API.',sales:'Продаж всего',revenue:'Выручка',profit:'Прибыль',month:'Этот месяц',source:'Источник',lot:'ЛОТ',game:'ИГРА',price:'ЦЕНА',supplier:'У ПОСТАВЩИКА',diff:'РАЗНИЦА',qty:'КОЛ-ВО',median:'медиана',over:'дороже поставщика',under:'дешевле поставщика',loading:'⏳ Читаю лоты...',empty:'Активных лотов не найдено',nodata:'нет данных',connNote:'✓ Подключено = Ledger имеет доступ к кабинету. Это не публичный статус «онлайн» на сайте.',imported:'📥 В очередь добавлены продажи: ZeusX {z} · FunPay {f} — откройте «ЗАКАЗЫ».'}
};
const CT = new Proxy({}, {get:(_,k)=> (CT_BY_LANG[LANG] || CT_BY_LANG.uk)[k] || ''});

function dateLocale(){ return LANG==='ru' ? 'ru-RU' : LANG==='en' ? 'en-GB' : 'uk-UA'; }
function fmtNum(v,d=2){ return Number(v||0).toLocaleString(dateLocale(),{minimumFractionDigits:d,maximumFractionDigits:d}); }
function fmtDate(v){
  const s=String(v||''); if(!s) return '';
  const dt=new Date(s.length<=10 ? s+'T00:00:00' : s);
  if(isNaN(dt.getTime())) return s;
  return dt.toLocaleDateString(dateLocale());
}

// ── Переклад діалогів/тостів: точні рядки + шаблони ──
const DIALOG_EXACT = {
  "Введи ціни!":"deal.enterPrices",
  "✅ Запис додано!":"deal.added",
  "✅ Додано в Eldorado":"deal.addedED",
  "✅ Запис оновлено!":"deal.updated",
  "✅ Запис оновлено":"deal.updated",
  "✅ Всі записи вже мають назви!":"deal.bulkNoTitles",
  "Нічого не змінено — введи хоча б одну назву":"deal.bulkNeedName",
  "✅ CSV завантажено!":"deal.csvDone",
  "✅ CSV ELDORADO завантажено!":"ed.csvDone",
  "✅ Додано на склад":"inv.added",
  "✅ Позначено як продано":"inv.soldToast",
  "🚫 Списано":"inv.offToast",
  "↩ Повернуто на склад":"inv.returnToast",
  "🗑 Видалено":"inv.deleted",
  "Видалити запис зі складу?":"inv.deleteConfirm",
  "Введіть назву":"inv.enterName",
  "📋 Скопійовано":"lot.copied",
  "📋 Скопійовано для лоту!":"lot.copied",
  "Очистити всі записи?":"deal.clearConfirm",
  "Очистити кошик (зняти мітки 🛒 з усіх лотів)?":"tb.clearCartConfirm",
  "Видалити цей запис?":"deal.deleteConfirm",
  "Видалити цей запис Eldorado?":"ed.deleteConfirm",
  "Скільки коштував цей акаунт (собівартість), $?\n0 — якщо купували не ви":"mail.costPrompt",
  "Гра (для статистики):\nнапр. Identity V, Zenless Zone Zero, Genshin":"mail.gamePrompt",
  "У листі немає суми. Введіть суму замовлення, $?":"mail.amountPrompt",
  "Скільки варіантів акаунтів у лоті? (0 — невідомо)":"tb.optionsQuestion",
  "Оплата карткою доступна в цьому лоті?":"tb.cardQuestion",
  "Очистити всю чергу?\n\nВидалені замовлення більше не зявляться.":"mail.clearConfirm",
  "Перевірити оплату карткою та кількість варіантів у топ-25 лотів?\n\nКолектор відкриє кожен лот у браузері (~2 хв). Потрібен вхід у Taobao.":"tb.checkConfirm",
  "Запустити збір з Taobao зараз?\n\nЯкщо вікно браузера закрите — агент відкриє його сам (start_cf_debug.bat). Увійдіть у Taobao і пройдіть капчу, збір почнеться автоматично.":"tb.collectConfirm",
  "✅ Лот додано":"tb.added",
  "💳 Позначено: оплата карткою":"tb.markedCard",
  "💳 Мітку знято":"tb.cardRemoved",
  "✅ Telegram збережено":"set.telegramSaved",
  "✅ Папку хмари збережено":"set.cloudSaved",
  "✅ Збережено":"save",
  "✅ Gmail підключено — сповіщення активні":"set.gmailOk",
  "✅ HTTPS-налаштування збережено. Перезапусти трекер.":"set.httpsSaved",
  "🔑 Сертифікат створено. Натисни «Зберегти» і перезапусти.":"set.certCreated",
  "✅ Sale додано!":"deal.addedED",
  "⚠ Порожній файл":"csv.empty",
  "⚠ Введи Gmail-адресу":"set.gmailNeed",
  "⚠ Невірна Gmail-адреса":"set.gmailBad",
  "⚠ Вставте хоча б один cookie":"set.cookieNeed",
  "⚠ Сума має бути більшою за 0":"mail.amountPositive",
  "⚠ Ціна має бути > 0":"tb.pricePositive",
  "⚠ Новий пароль — мінімум 6 символів":"pw.short",
  "⚠ Паролі не співпадають":"pw.mismatch",
  "⚠ Сума має бути більшою за 0 ":"mail.amountPositive"
};
const DIALOG_PATTERNS = [
  [/^✅ Заповнено (\d+) записів!$/, m => t('deal.bulkDone').replace('%s', m[1])],
  [/^☁ Синхронізовано (\d+) записів!$/, m => t('deal.synced').replace('%s', m[1])],
  [/^✅ Cookie збережено: (.+)$/, m => LANG==='ru' ? ('Cookie сохранены: '+m[1]) : (LANG==='en' ? ('Cookies saved: '+m[1]) : m[0])],
  [/^✅ Cookie скопійовано з браузера$/, () => LANG==='ru' ? 'Cookie скопированы из браузера' : (LANG==='en' ? 'Cookies copied from browser' : '✅ Cookie скопійовано з браузера')],
  [/^⏳ Прошу агента скопіювати cookie з браузера…$/, () => LANG==='ru' ? 'Прошу агента скопировать cookie из браузера…' : (LANG==='en' ? 'Asking the agent to copy cookies from the browser…' : '⏳ Прошу агента скопіювати cookie з браузера…')],
  [/^⚠ Не вдалось: відкрийте funpay\.com і zeusx\.com у вікні агента$/, () => LANG==='ru' ? 'Не удалось: откройте funpay.com и zeusx.com в окне агента' : (LANG==='en' ? 'Failed: open funpay.com and zeusx.com in the agent window' : '⚠ Не вдалось: відкрийте funpay.com і zeusx.com у вікні агента')],
  [/^⚠ Помилка: (.*)$/, m => LANG==='ru' ? ('Ошибка: '+m[1]) : (LANG==='en' ? ('Error: '+m[1]) : m[0])],
  [/^⚠ Помилка синхронізації: (.*)$/, m => LANG==='ru' ? ('Ошибка синхронизации: '+m[1]) : (LANG==='en' ? ('Sync error: '+m[1]) : m[0])],
  [/^💾 Бекап збережено! Файлів: (\d+)(.*)$/, m => LANG==='ru' ? ('Бэкап сохранён! Файлов: '+m[1]+m[2]) : (LANG==='en' ? ('Backup saved! Files: '+m[1]+m[2]) : m[0])],
  [/^⚠ Помилка бекапу: (.*)$/, m => LANG==='ru' ? ('Ошибка бэкапа: '+m[1]) : (LANG==='en' ? ('Backup error: '+m[1]) : m[0])],
  [/^✅ Відновлено: (.+?) · (\d+) записів$/, m => LANG==='ru' ? ('Восстановлено: '+m[1]+' · '+m[2]+' записей') : (LANG==='en' ? ('Restored: '+m[1]+' · '+m[2]+' records') : m[0])],
  [/^✅ Імпортовано: (.*)$/, m => LANG==='ru' ? ('Импортировано: '+m[1]) : (LANG==='en' ? ('Imported: '+m[1]) : m[0])],
  [/^✅ Excel завантажено! 4 аркуші: (.*)$/, m => LANG==='ru' ? ('Excel загружен! 4 листа: '+m[1]) : (LANG==='en' ? ('Excel downloaded: 4 sheets: '+m[1]) : m[0])],
  [/^⬇ CSV лотів \((.+), націнка (\d+)%\)$/, m => LANG==='ru' ? ('⬇ CSV лотов ('+m[1]+', наценка '+m[2]+'%)') : (LANG==='en' ? ('⬇ CSV lots ('+m[1]+', markup '+m[2]+'%)') : m[0])],
  [/^🎛 Варіантів: (\d+)$/, m => LANG==='ru' ? ('Вариантов: '+m[1]) : (LANG==='en' ? ('Variants: '+m[1]) : m[0])],
  [/^✅ Мінімальна ціна ¥([\d.]+) — нові лоти нижче не зберігаються$/, m => LANG==='ru' ? ('Минимальная цена ¥'+m[1]+' — новые лоты ниже не сохраняются') : (LANG==='en' ? ('Minimum price ¥'+m[1]+' — new lots below are not saved') : m[0])],
  [/^💱 Курс: ([\d.]+) ₴$/, m => LANG==='ru' ? ('Курс: '+m[1]+' ₴') : (LANG==='en' ? ('Rate: '+m[1]+' ₴') : m[0])],
  [/^📧 Листів: (\d+) · надіслано: (\d+)$/, m => LANG==='ru' ? ('Писем: '+m[1]+' · отправлено: '+m[2]) : (LANG==='en' ? ('Emails: '+m[1]+' · sent: '+m[2]) : m[0])],
  [/^✅ Сповіщення: увімкнено (\d+) з 9$/, m => LANG==='ru' ? ('Уведомления: включено '+m[1]+' из 9') : (LANG==='en' ? ('Notifications: '+m[1]+' of 9 enabled') : m[0])],
  [/^✅ Додано в (.+)$/, m => LANG==='ru' ? ('Добавлено в '+m[1]) : (LANG==='en' ? ('Added to '+m[1]) : m[0])],
  [/^Відновити «(.+)»\?\n\n.*$/, m => t('bk.restoreConfirm').replace('%s', m[1])],
  [/^Імпортувати «(.+)»\?\n\n.*$/, m => t('csv.importConfirm').replace('%s', m[1])],
  [/^Збір уже був (\d+) хв тому.*$/, m => t('tb.collectCooldown').replace('%s', m[1])],
  [/^Посилання на лот Taobao.*$/, () => t('tb.manualLink')],
  [/^Назва лота \(коротко\).*$/, () => t('tb.manualTitle')],
  [/^Ціна в юанях \(¥\).*$/, () => t('tb.manualPrice')],
  [/^На складі: (.+) — \$([\d.]+)\nСобівартість для обліку, \$\? \(Enter = взяти зі складу\)$/, m => t('mail.inStock').replace('%s', m[1]).replace('%s', m[2])],
  [/^Схожий запис уже є:\n(.+)$/, m => LANG==='ru' ? ('Похожая запись уже есть:\n'+m[1]) : (LANG==='en' ? ('A similar record already exists:\n'+m[1]) : m[0])]
];
function trDialog(msg){
  if(LANG === 'uk') return msg;
  const key = DIALOG_EXACT[msg];
  if(key) return t(key);
  for(const pair of DIALOG_PATTERNS){
    const m = String(msg).match(pair[0]);
    if(m) return pair[1](m);
  }
  try{ return _trText(String(msg)); }catch(e){ return msg; }
}
const _nativeConfirm = window.confirm.bind(window);
const _nativePrompt = window.prompt.bind(window);
const _nativeAlert = window.alert.bind(window);
window.confirm = function(m){ return _nativeConfirm(trDialog(m)); };
window.prompt = function(m, d){ return _nativePrompt(trDialog(m), d); };
window.alert = function(m){ return _nativeAlert(trDialog(m)); };

function _brandName(){
  return String(window._appName || 'Ledger').replace(/\+$/,'');
}
function _brandTitle(){
  const nm=_brandName();
  return (typeof GT_PAID!=='undefined' && GT_PAID) ? nm+'+' : nm;
}
function applyAppName(){
  const nm = _brandName();
  const nameEl = g('hdrName');
  if(nameEl) nameEl.textContent = nm;
  const badge = g('planBadge');
  if(badge) badge.style.display = (typeof GT_PAID!=='undefined' && GT_PAID) ? 'inline-flex' : 'none';
  document.title = _brandTitle();
  try{ setDefaultFavicon(); }catch(e){}
}

function syncDemoLink(){
  const a = g('demoBtn'); if(a) a.href = '/demo?lang=' + LANG;
}
// Cookie-довідка: один HTML-шаблон на мову, щоб у EN/RU не лишалося UA тексту.
const COOKIE_HELP = {
  uk: '<b>FunPay:</b> funpay.com → F12 → Application → Cookies → https://funpay.com → <code>golden_key</code> → скопіюйте <b>Value</b> (без назви).<br>'
    + '<b>ZeusX:</b> zeusx.com → F12 → Application → Cookies → <code>access_token</code> → <b>Value</b>.<br>'
    + '<b>Eldorado:</b> Dashboard → Seller API → Generate credentials → <b>Client ID</b> + <b>Client Secret</b>.<br>'
    + '<span style="color:var(--rd)">Не передавайте ці значення нікому.</span> Вони зберігаються лише на сервері; cookie періодично прострочуються — оновіть.',
  en: '<b>FunPay:</b> funpay.com → F12 → Application → Cookies → https://funpay.com → <code>golden_key</code> → copy <b>Value</b> (without the name).<br>'
    + '<b>ZeusX:</b> zeusx.com → F12 → Application → Cookies → <code>access_token</code> → <b>Value</b>.<br>'
    + '<b>Eldorado:</b> Dashboard → Seller API → Generate credentials → <b>Client ID</b> + <b>Client Secret</b>.<br>'
    + '<span style="color:var(--rd)">Never share these values with anyone.</span> They are stored on the server only; cookies expire periodically — refresh them.',
  ru: '<b>FunPay:</b> funpay.com → F12 → Application → Cookies → https://funpay.com → <code>golden_key</code> → скопируйте <b>Value</b> (без названия).<br>'
    + '<b>ZeusX:</b> zeusx.com → F12 → Application → Cookies → <code>access_token</code> → <b>Value</b>.<br>'
    + '<b>Eldorado:</b> Dashboard → Seller API → Generate credentials → <b>Client ID</b> + <b>Client Secret</b>.<br>'
    + '<span style="color:var(--rd)">Никому не передавайте эти значения.</span> Они хранятся только на сервере; cookie периодически истекают — обновите.'
};
function applyCookieHelp(){
  const el = g('cookieHelpBody');
  if(el) el.innerHTML = COOKIE_HELP[LANG] || COOKIE_HELP.uk;
}
function applyLang(){
  document.documentElement.lang = LANG;
  const _mg = document.getElementById('plMonthGroup');
  if(_mg) _mg.setAttribute('label', t('per.months'));
  document.querySelectorAll('[data-i18n]').forEach(el=>{ const _k = (el.dataset.i18n === 'hdr.sub' && typeof GT_PAID !== 'undefined' && GT_PAID) ? 'hdr.sub.plus' : el.dataset.i18n; el.textContent = t(_k); });
  document.querySelectorAll('[data-i18n-ph]').forEach(el=>{ el.placeholder = t(el.dataset.i18nPh); });
  document.querySelectorAll('[data-i18n-aria]').forEach(el=>{ el.setAttribute('aria-label', t(el.dataset.i18nAria)); });
  document.querySelectorAll('[data-i18n-title]').forEach(el=>{ el.setAttribute('title', t(el.dataset.i18nTitle)); });
  if(g('langUk')) g('langUk').classList.toggle('on', LANG==='uk');
  if(g('langEn')) g('langEn').classList.toggle('on', LANG==='en');
  if(g('langRu')) g('langRu').classList.toggle('on', LANG==='ru');
  document.title = _brandTitle();
  try{ syncDemoLink(); }catch(e){}
  try{ applyCookieHelp(); }catch(e){}
}
async function refreshActiveTab(){
  const act = document.querySelector('.tc.on');
  const id = act ? act.id.replace('tab-','') : '';
  try{
    if(id==='tracker'){ renderPurchases(); if(typeof renderRevenueChart==='function') renderRevenueChart(); }
    else if(id==='mail'){ await loadMailQueue(true); }
    else if(id==='channels'){ await loadPlatforms(); await renderChAll(); renderEldorado(); }
    else if(id==='supply'){ await loadSupply(1, true); }
    else if(id==='buy'){ await loadBuyList(true); }
    else if(id==='taobao'){ await loadTaobao(); }
    else if(id==='inventory'){ await loadInventory(); }
    else if(id==='stats'){ renderStats(); if(typeof renderRevenueChart==='function') renderRevenueChart(); }
    else if(id==='setup'){ await loadSettings(); loadBackupList(); }
    else if(id==='overview'){ renderOverview(); }
    try{ translateAll(); }catch(e){}
  }catch(e){}
}
async function setLang(l){
  LANG = (l==='en') ? 'en' : (l==='ru' ? 'ru' : 'uk');
  try{ localStorage.setItem('gt_lang', LANG); }catch(e){}
  // Мова й валюта — незалежні: зміна мови не чіпає вибрану валюту.
  // Повне перезавантаження: динамічні рендери й кеш перекладів більше не
  // змішують мови (раніше після UA→RU лишалися англійські/українські рядки).
  try{ await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({lang: LANG, currency: _cur, currency_manual: _currencyManual})}); }catch(e){}
  try{ localStorage.setItem('gt_cur', _cur); localStorage.setItem('gt_cur_manual', _currencyManual ? '1' : '0'); }catch(e){}
  location.reload();
}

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
  const pw = prompt('Пароль для зашифрованого бекапу (мін. 4 символи)');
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
      (d.url?'<div style="margin-top:8px"><a class="btn" style="text-decoration:none" href="'+esc(safeLinkUrl(d.url))+'" target="_blank" rel="noopener">'+t('upd.open')+'</a></div>':'')+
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
  const code=prompt(t('twofa.regenPrompt'));
  if(!code) return;
  try{
    const d=await fetch('/api/2fa/recovery',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code})}).then(r=>r.json());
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
    const inv=(d.invites||[]).map(i=>'<div style="font-size:11px;color:var(--mu);padding:4px 0">'+esc(i.name)+' · '+esc(i.role)+' · <a style="color:var(--gr)" target="_blank" href="'+location.origin+'/join?token='+encodeURIComponent(i.token)+'">'+L('посилання','link','ссылка')+'</a></div>').join('');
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
        ? '🌐 '+(LANG==='ru'?'Туннель: ':LANG==='en'?'Tunnel: ':'Тунель: ')+'<a href="'+esc(safeLinkUrl(t.url))+'" target="_blank" style="color:var(--a1)">'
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
  };
  try{
    const d = await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({notify: val})}).then(r => r.json());
    if(!d.ok){ toast('⚠ ' + (d.error || 'помилка'), false); return; }
    const on = Object.keys(val).filter(k => val[k]).length;
    toast('✅ Сповіщення: увімкнено ' + on + ' з 9');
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
    await fetch('/api/settings/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({cloud_dir:(g('cloudDir').value||'').trim()})});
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
      _plRev = res.rev || _plRev;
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
    afterFee: Number(s.profit||0), fee: Number(s.fee||0), expenses: 0,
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
  else if(srt==='profit_d') plFilt=[...plFilt].sort((a,b)=>(b.afterFee||0)-(a.afterFee||0));
  else if(srt==='sell_d') plFilt=[...plFilt].sort((a,b)=>(b.sell||0)-(a.sell||0));

  // Stats
  const totalSell   = plFilt.reduce((s,p)=>s+(p.sell||0),0);
  const totalBuy    = plFilt.reduce((s,p)=>s+(p.buy||0),0);
  const totalExpenses = plFilt.reduce((s,p)=>s+Number(p.expenses||0),0);
  const totalProfit = plFilt.reduce((s,p)=>s+(p.afterFee||0)-Number(p.expenses||0),0);
  const totalFees   = plFilt.reduce((s,p)=>s+(p.sell||0)*feePctOf(p),0);
  const margin      = totalBuy>0?(totalProfit/totalBuy*100).toFixed(1):0;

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
  const pp=50, page=plFilt.slice((plPg-1)*pp, plPg*pp);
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
          body:JSON.stringify({platform:plat,amount:Math.max(0,rec.after),status:'hold',date:rec.x.date,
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
  const edProfit = ed.reduce((s,x)=>s+Number(x.profit||0),0);
  const rev = plRev + edRev, cost = plBuy + edBuy;
  const profit = plProfit + edProfit;
  const margin = cost > 0 ? (profit / cost * 100) : 0;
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
    .map(([key,s])=>({name: s.displayName||key, ...s, margin: s.buy>0?(s.profit/s.buy*100):0}))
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
      const fee=Number(p.sell||0)*feePctOf(p);
      addP(p.srcName || p.src || '—', Number(p.sell||0), fee, Number(p.expenses||0),
           (Number(p.afterFee)||0) - Number(p.expenses||0));
    });
    if(!platform || platform==='eldorado'){
      edSales.filter(s=>{
        const d=(s.date||'').slice(0,7);
        if(period==='month' && d!==moStart) return false;
        if(period.startsWith('m:') && d!==period.slice(2)) return false;
        return true;
      }).forEach(s=>addP('Eldorado', Number(s.price||0), Number(s.fee||0), 0, Number(s.profit||0)));
    }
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
  try{
    const r = await fetch('/api/eldorado/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({sales:edSales, rev:_edRev, force: edSales.length === 0})});
    const res = await r.json().catch(()=>({}));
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
  s.fee = fch === '' ? parseFloat((s.price * 0.1).toFixed(2)) : Math.max(0, num(fch, 0));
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
  const totalProfit = edFilt.reduce((a,s)=>a+(s.profit||0),0);
  const totalFee    = edFilt.reduce((a,s)=>a+(s.fee||0),0);
  const totalBuy    = edFilt.reduce((a,s)=>a+(s.buy||0),0);
  const plProfit    = purchases.reduce((a,p)=>a+(p.afterFee||0),0);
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
    map[k].profit += s.profit||0;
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
      return `<div style="background:var(--card2);border:1px solid var(--brd);border-left:3px solid ${p.gone?'var(--rd)':'transparent'};border-radius:12px;padding:14px;margin-bottom:10px">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:8px">
          <a href="${esc(safeLinkUrl(p.url))}" target="_blank" style="color:var(--tx);text-decoration:none;font-weight:700;font-size:15px;flex:1">${esc((p.title||'').substring(0,70))}</a>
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
            <a href="${esc(safeLinkUrl(p.url))}" target="_blank" class="ilnk" style="padding:6px 10px;gap:5px;display:inline-flex;align-items:center" title="Відкрити в магазині"><svg class="ic"><use href="#ic-ext"/></svg>${t('cb.shop')}</a>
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
      return`<tr${p.gone?' style="opacity:.62"':''}><td style="max-width:300px"><a href="${esc(safeLinkUrl(p.url))}" target="_blank" style="text-decoration:none;font-weight:600">${esc(p.title)}</a></td>
        <td><span style="display:inline-flex;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:700;border:1px solid;${bc}">${esc(p.sourceEmoji||'')} ${esc(p.sourceName)}</span></td>
        <td><span style="font-size:14px;font-weight:800;color:${p.gone?'var(--mu)':'var(--gr)'}">$${(p.price||0).toFixed(2)}</span>${p.comparePrice>0?`<span style="font-size:11px;color:var(--mu);text-decoration:line-through;display:block">$${p.comparePrice.toFixed(2)}</span>`:''}${cheap}</td>
        <td>${disc}</td>
        <td>${p.gone?'<span style="color:var(--mu)">—</span>':(p.available?'<span style="color:var(--gr)">✓</span>':'<span style="color:var(--rd)">✗</span>')}</td>
        <td>${supAgeBadge(p, now, DAY)}</td>
        <td style="white-space:nowrap;text-align:right"><div style="display:inline-flex;gap:5px;align-items:center;justify-content:flex-end"><a href="${esc(safeLinkUrl(p.url))}" target="_blank" class="ilnk" style="padding:6px 10px;gap:5px;display:inline-flex;align-items:center" title="Відкрити в магазині"><svg class="ic"><use href="#ic-ext"/></svg>${t('cb.shop')}</a><button class="btn" style="padding:6px 10px" ${actAttr("addTargetFromSup",[_supItems[i]])} title="Цільова ціна">🎯</button><button class="btn" style="padding:6px 10px;gap:5px" data-hist="${esc(p.id)}" title="Історія ціни за 30 днів"><svg class="ic"><use href="#ic-chart"/></svg>${t('cb.history')}</button><button class="btn" style="padding:6px 10px;gap:5px" data-cmp="${esc(p.id)}" title="Порівняти ціну в інших магазинах"><svg class="ic"><use href="#ic-scale"/></svg>${t('cb.compare')}</button><button class="btn" style="padding:6px 10px;gap:5px;white-space:nowrap" ${actAttr("openLotModal",[_supItems[i]])} title="Калькулятор ціни лота"><svg class="ic"><use href="#ic-calc"/></svg>${t('cb.lot')}</button></div></td></tr>`;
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
    '<div style="background:var(--card2);border:1px solid var(--brd);border-left:3px solid '+(s.color||'var(--mu)')+';border-radius:10px;padding:10px 14px;min-width:130px">'
    + '<div style="font-size:11px;color:var(--mu)">'+(s.emoji||'')+' '+esc(s.name)+'</div>'
    + '<div style="font-size:18px;font-weight:700;color:'+(s.color||'var(--tx)')+'">'+(s.count||0)+'</div></div>'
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
    + '<select id="onbCur" '+actAttr("onbSetCurrency",[{tok:"@value"}],"change")+' style="width:100%;font-size:15px">'+currencyOptions(_cur)+'</select></div>'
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

// ═══════════════════════════════════════════════
// ⚖ ПОРІВНЯННЯ ЦІН МІЖ МАГАЗИНАМИ
// ═══════════════════════════════════════════════
async function openCompare(id){
  const modal=g('cmpModal'), box=g('cmpBody');
  if(!modal||!box) return;
  modal.style.display='flex';
  box.innerHTML='<div class="none">'+t('loading')+'</div>';
  try{
    const d=await fetch('/api/suppliers/compare?id='+encodeURIComponent(id)).then(r=>r.json());
    if(!d.ok){ box.innerHTML='<div class="none">'+esc(d.error||t('sup.notFound'))+'</div>'; return; }
    const p=d.product||{}, ms=d.matches||[];
    const shopH = LANG==='ru'?'МАГАЗИН':LANG==='en'?'SHOP':'МАГАЗИН';
    const prodH = LANG==='ru'?'ТОВАР':LANG==='en'?'PRODUCT':'ТОВАР';
    const priceH = LANG==='ru'?'ЦЕНА':LANG==='en'?'PRICE':CT.price;
    const diffH = LANG==='ru'?'РАЗНИЦА':LANG==='en'?'DIFF':CT.diff;
    let html=`<div style="font-size:13px;font-weight:700;line-height:1.35">${esc(p.title||'')}</div>
      <div style="font-size:11px;color:var(--mu);margin:4px 0 12px">${t('sup.compareBase')}: ${esc(p.sourceName||'')} · $${(p.price||0).toFixed(2)}</div>`;
    if(!ms.length){
      html+='<div class="none">'+t('sup.compareNone')+'</div>';
    } else {
      html+='<table class="sup-table"><thead><tr><th>'+shopH+'</th><th>'+prodH+'</th><th style="text-align:right">'+priceH+'</th><th style="text-align:right">'+diffH+'</th></tr></thead><tbody>';
      ms.forEach(m=>{
        const diff=Number(m.diff||0);
        const cls=diff<0?'pr-cheaper':diff>0?'pr-expensive':'pr-same';
        html+=`<tr><td style="white-space:nowrap">${esc(m.sourceEmoji||'')} ${esc(m.sourceName||'')}</td>
          <td style="max-width:260px"><a href="${esc(safeLinkUrl(m.url))}" target="_blank" style="color:var(--tx);text-decoration:none">${esc((m.title||'').substring(0,80))}</a><span style="color:var(--mu);font-size:9px"> · ${m.match}%</span></td>
          <td style="text-align:right;font-family:var(--font)">$${(m.price||0).toFixed(2)}</td>
          <td style="text-align:right" class="cmp-pr ${cls}">${diff>0?'+':''}${diff.toFixed(2)}$</td></tr>`;
      });
      html+='</tbody></table>';
      if(d.best){
        const bestTxt = LANG==='ru'?'✅ Дешевле всего:':LANG==='en'?'✅ Cheapest:':'✅ Найдешевше:';
        html+=`<div style="margin-top:12px;font-size:12px;color:var(--gr)">${bestTxt} <b>${esc(d.best.sourceName||'')}</b> — $${(d.best.price||0).toFixed(2)}</div>`;
      }
    }
    box.innerHTML=html;
  }catch(e){ box.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}
function closeCmp(){ const m=g('cmpModal'); if(m) m.style.display='none'; }

// ═══════════════════════════════════════════════
// 📈 ІСТОРІЯ ЦІНИ
// ═══════════════════════════════════════════════
async function openHistory(id){
  const m=g('histModal'), box=g('histBody');
  if(!m||!box) return;
  m.style.display='flex';
  box.innerHTML='<div class="none">'+t('loading')+'</div>';
  try{
    const d=await fetch('/api/suppliers/history?id='+encodeURIComponent(id)).then(r=>r.json());
    if(!d.ok){ box.innerHTML='<div class="none">'+esc(d.error||t('sup.notFound'))+'</div>'; return; }
    const h=d.history||[];
    const nowTxt = LANG==='ru'?'сейчас':LANG==='en'?'now':'зараз';
    let html=`<div style="font-size:15px;font-weight:700;line-height:1.35;margin-bottom:4px">${esc(d.title||'')}</div>
      <div style="font-size:13px;color:var(--mu);margin-bottom:14px">${esc(d.sourceName||'')} · ${nowTxt} $${(d.price||0).toFixed(2)}</div>`;
    if(h.length<2){
      html+='<div class="none">'+t('sup.historyEmpty')+'</div>';
    } else {
      const vals=h.map(x=>Number(x[1]));
      const mn=Math.min(...vals), mx=Math.max(...vals);
      const W=540,H=150,pad=10,span=(mx-mn)||1;
      const pt=(x,i)=>{
        const px=pad+(W-2*pad)*(i/(h.length-1));
        const py=H-pad-(H-2*pad)*((Number(x[1])-mn)/span);
        return [px,py];
      };
      const pts=h.map(pt).map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ');
      const dots=h.map(pt).map(p=>`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.2" fill="var(--a1)"/>`).join('');
      const first=Number(h[0][1]), last=Number(h[h.length-1][1]);
      const diff=last-first, pct=first?((last/first-1)*100):0;
      const color=diff<0?'var(--gr)':diff>0?'var(--rd)':'var(--mu)';
      html+=`<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;background:var(--bg2);border:1px solid var(--brd);border-radius:12px">
        <polyline points="${pts}" fill="none" stroke="var(--a1)" stroke-width="2.5" stroke-linejoin="round"/>${dots}
      </svg>
      <div style="display:flex;justify-content:space-between;margin-top:10px;font-size:13px">
        <span style="color:var(--mu)">${LANG==='ru'?'мин':LANG==='en'?'min':'мін'} $${mn.toFixed(2)} · ${LANG==='ru'?'макс':LANG==='en'?'max':'макс'} $${mx.toFixed(2)}</span>
        <span style="color:${color};font-weight:700">${diff>=0?'+':''}${diff.toFixed(2)}$ (${pct>=0?'+':''}${pct.toFixed(1)}%)</span>
      </div>
      <div style="margin-top:8px;font-size:12px;color:var(--mu)">${LANG==='ru'?'Точек':LANG==='en'?'Points':'Точок'}: ${h.length} · ${LANG==='ru'?'последнее изменение':LANG==='en'?'last change':'остання зміна'} ${new Date(Number(h[h.length-1][0])*1000).toLocaleString(dateLocale())}</div>`;
    }
    box.innerHTML=html;
  }catch(e){ box.innerHTML='<div class="none">⚠ '+esc(String(e))+'</div>'; }
}
function closeHist(){ const m=g('histModal'); if(m) m.style.display='none'; }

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
    const ratio = (minCny>0 && sup>0) ? (sup/minCny) : (sm && sm.tb_min>0 ? sm.sup_min/sm.tb_min : 0);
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
    el.addEventListener('click', function(ev){ ev.preventDefault(); ev.stopPropagation(); tbRemoveGame(el.getAttribute('data-tbrm2')); });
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
  const rate = d && d.rate ? '¥'+Number(d.rate).toFixed(4) : '—';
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
    try{ tbRenderGames(d.games || []); }catch(e){}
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
      '<style>body{font-family:Arial,sans-serif;color:#111;margin:34px}h1{font-size:22px;margin:0 0 4px}'+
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
      const el=g('pd_'+k); if(el) el.value=(d.payout_days&&d.payout_days[k]!=null)?d.payout_days[k]:3;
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
  g('plSell').value=item.price!=null?String(item.price):'';
  g('plDate').value=todayLocal();
  g('plExpenses').value='0';
  g('plCur').value=_cur;
  g('plFx').value=(_cur==='USD'?1:(_rate||''));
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
      if(match){
        try{
          await fetch('/api/inventory/status', {method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify({id: match.id, status: 'sold', sale_id: id})});
        }catch(e){}
      }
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

function calcLotPrice(){
  const buy = parseFloat(g('lmBuyPrice').value)||0;
  const markup = parseFloat(g('lmMarkup').value)||0;
  const sell = buy*(1+markup/100);
  g('lmSellPrice').value = sell.toFixed(2);
  if(buy>0){
    const fee = PLATFORM_FEES[_lotPlatform]||0;
    const afterFee = sell*(1-fee);
    const profit = afterFee-buy;
    g('lmSummary').style.display='block';
    g('lmProfit').textContent=(profit>=0?'+':'')+profit.toFixed(2)+'$';
    g('lmProfit').style.color=profit>=0?'var(--gr)':'var(--rd)';
    g('lmAfterFee').textContent=afterFee.toFixed(2)+'$';
  } else {
    g('lmSummary').style.display='none';
  }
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
      const secure = location.origin + '/';   // ніколи не підміняємо домен користувача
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
        try{ localStorage.setItem('eldorado_sales', JSON.stringify(edSales)); }catch(e){}
        renderEldorado();
        console.log('ELDORADO авто-оновлено:', srv.length, 'записів');
      }
    }catch(e){}
  }, 60000);
})();
