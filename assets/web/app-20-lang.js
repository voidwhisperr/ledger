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
    "cur.refreshed":"Курс:","nt.saved":"Сповіщення: увімкнено %s з 10",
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
    "cur.refreshed":"Rate:","nt.saved":"Notifications: %s of 10 enabled",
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
    "cur.refreshed":"Курс:","nt.saved":"Уведомления: включено %s из 10",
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
  [/^✅ Сповіщення: увімкнено (\d+) з (?:9|10)$/, m => LANG==='ru' ? ('Уведомления: включено '+m[1]+' из 10') : (LANG==='en' ? ('Notifications: '+m[1]+' of 10 enabled') : m[0])],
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

