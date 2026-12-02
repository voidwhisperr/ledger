# План: UI-01 — прибрати 'unsafe-inline' з CSP

Статус: **заплановано окремою сесією**. Поточний стан: script-src 'self' 'unsafe-inline' (без unsafe-eval), зовнішні CDN прибрані.

## Інвентаризація (ui.py, 2026-12-02)

| Що | Кількість |
|---|---|
| Inline-обробники on* | **283** |
| — onclick | 229 |
| — onchange | 37 |
| — oninput | 15 |
| — onkeydown / onblur | 1 + 1 |
| Inline script-блоків | 5 |
| javascript: URL | 1 |
| Динамічні обробники (шаблони) | ~90 |

## Мета

CSP: script-src 'self' 'nonce-<random>' без unsafe-inline та unsafe-eval.
style-src 'unsafe-inline' лишається — inline-стилі не є XSS-вектором.

## Архітектура

1. **Делегування подій замість inline-атрибутів**

   було:
   ```html
   <button onclick="startEdit('123')">edit</button>
   ```

   стане:
   ```html
   <button data-act="startEdit" data-args='["123"]'>edit</button>
   ```

   Диспетчер:
   ```js
   const ACTS = { startEdit, editEdSale, invStatus, mailAct, /* ... */ };
   document.addEventListener('click', e => {
     const el = e.target.closest('[data-act]');
     if (!el) return;
     const fn = ACTS[el.dataset.act];
     if (typeof fn !== 'function') return;
     e.preventDefault();
     fn.apply(el, JSON.parse(el.dataset.args || '[]'));
   });
   ```

   Аналогічно для change, input, keydown, blur.

2. **Умовні inline-вирази** (onclick="if(x) f()", 4 шт.) — переносяться у функції.

3. **Nonce для 5 inline script-блоків**
   - _render_html() кешує HTML із плейсхолдером __CSP_NONCE__;
   - сервер генерує nonce, підставляє у <script nonce="..."> і в заголовок CSP;
   - так само для /login, /admin, /hosting, /demo.

## Порядок роботи (7 фаз)

| Фаза | Дія | Перевірка |
|---|---|---|
| 0 | Гілка csp-nonce, бекап ui.py, скріншоти 12 вкладок | еталон DOM |
| 1 | Диспетчер data-act + слухачі (ще з unsafe-inline) | старі обробники працюють паралельно |
| 2 | Конвертація по вкладках: overview, tracker, mail, inventory, stats, channels, supply, buy, taobao, plus, setup | Playwright: клік по кожній кнопці, 0 pageerror, 0 CSP-порушень |
| 3 | Динамічні списки (startEdit, invStatus, mailAct, tbPick) — data-args JSON | повторні тести дій |
| 4 | javascript: URL -> data-act | клік |
| 5 | Nonce для script-блоків | сторінка відкривається, JS виконується |
| 6 | Прибрати unsafe-inline зі script-src; повний смоук + API-тести | 35/35 + 0 порушень |
| 7 | Деплой VPS -> білд -> інстал -> git push | прод-смоук |

## Критерії приймання

- CSP не містить unsafe-inline у script-src (перевірка заголовків).
- Playwright: жодного 'Refused to execute inline event handler/script' на 12 вкладках.
- Кожна кнопка з інвентаризації (283) відпрацьовує без винятку.
- tests/test_all_smoke.py: 35/35.
- Візуальна рівність скріншотів до/після (допустимі лише динамічні дані).

## Ризики та запобіжники

| Ризик | Запобіжник |
|---|---|
| Забутий обробник -> кнопка мертва | чекліст 283 позицій; грep: не має лишитися жодного on\w+= |
| data-args з лапками | JSON + HTML-escape; тести з id ed-12345 |
| Динамічний HTML перезаписує делегування | слухач на document |
| Nonce зламає кешований HTML | плейсхолдер + no-store для / |
| Регрес у проді | фаза 6 лише після смоуку; бекап ui.py + попередній білд |