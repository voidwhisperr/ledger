# План: UI-01 — прибрати 'unsafe-inline' з CSP

> **2026-12-03 (оновлення розкладки):** моноліт `ui.py` розділено — розмітка
> `assets/web/index.html`, стилі `assets/web/app.css`, JS
> `assets/web/{dispatcher,app,i18n,registry}.js`; `ui.py` — тонкий рендерер
> (плейсхолдери, бренд-іконка). Кроки нижче виконувались у старій розкладці;
> `scripts/csp` оновлені під нову (див. `scripts/csp/README.md`).

Статус: **виконано 2026-12-02**. Поточний стан: `script-src 'self' 'nonce-<random>'`
(без unsafe-inline і без unsafe-eval); `style-src 'unsafe-inline'` лишається —
inline-стилі не є XSS-вектором.

Фаза 7 (деплой VPS → білд → інстал → git push) **не виконувалась**: у робочій копії
немає git (бінарника немає в PATH) і немає доступу до VPS. Кроки для неї — в кінці файлу.

## Результат

| Що | Було | Стало |
|---|---|---|
| Inline-обробники `on*` у ui.py | **283** | **0** |
| — onclick 229 / onchange 37 / oninput 15 / onkeydown 1 / onblur 1 | | 0 |
| Inline `<script>` без nonce | 6 | 0 |
| `data-act`-елементів у DOM | 0 | 260–324 (залежить від вкладки) |
| Обробників у реєстрі `ACTS` | — | 204 |
| CSP `script-src` | `'self' 'unsafe-inline'` | `'self' 'nonce-…'` |
| `tests/test_all_smoke.py` | 35/35 | 35/35 |

## Що саме зроблено

1. **Диспетчер `data-act`** (ui.py, у `<head>`, щоб був доступний рендерерам):
   `ACTS` + `actArgs`/`actRun` + делегування `click/change/input/keydown/blur` на
   `document`. Аргументи — JSON у `data-args`, токени `@el`, `@event`, `@value`,
   `@checked`. Виклик — `ACTS[name].apply(el, args)`, тому `this` = елемент, як в
   inline-обробника. Жодного `eval`/`new Function`.
2. **283 обробники сконвертовано**: 220 статичних (у т.ч. 16 багатовикликових і
   19 складених виразів → іменовані функції-обгортки) + 63 динамічних, які
   генеруються в JS — через хелпер `actAttr(name, args, ev)` з HTML/JSON-екрануванням.
3. **Nonce**: сервер генерує `os.urandom(16).hex()` на кожну HTML-відповідь,
   підставляє його в `__CSP_NONCE__` і надсилає `Content-Security-Policy` з nonce
   (статичний заголовок для не-HTML лишається без nonce).
   Nonce отримали 6 inline-скриптів ui.py, сторінка входу (`LOGIN_HTML`) і
   статичний докс-демо `docs/DEMO.html`.
4. **`javascript:` URL** — у поточній версії не залишилось (лишився лише коментар
   в ui.py про те, що схема не рендериться клікабельною). Фаза 4 закрита як «нічого робити».
5. **Inline-обробники на сторінці входу** (не входили в інвентар ui.py, але ламалися б
   без unsafe-inline) переведено на `addEventListener` у тому ж nonce-скрипті.
6. **`unsafe-inline` прибрано** зі `script-src` у `game_tracker.py`.

## Архітектура (як у плані)

```html
<!-- було -->
<button onclick="startEdit('123')">edit</button>
<!-- стало -->
<button data-act="startEdit" data-args='["123"]'>edit</button>
```

Диспетчер (фактичний код — ui.py, блок «CSP: делеговані обробники»):

```js
const ACTS = Object.create(null);
function actRun(el, ev, attr){
  const name = el.getAttribute(attr);
  const fn = ACTS[name];
  if(typeof fn !== "function") return;
  try{ fn.apply(el, actArgs(el, ev)); }catch(err){ console.error("act «" + name + "»:", err); }
}
```

## Перевірки (як повторити)

```powershell
cd <Ledger>
python scripts/csp/lint_csp.py            # 0 inline-обробників, CSP без unsafe-inline
python scripts/csp/inventory.py           # інвентар (зараз 0) -> docs/CSP-INVENTORY.md
python scripts/csp/smoke_csp.py --sweep --strict-inline   # 11 вкладок + клік по всіх data-act
python scripts/csp/test_login_csp.py      # вхід: nonce-CSP, мова, невдалий/успішний логін
python scripts/csp/test_actions_csp.py    # функціональні дії (17+ перевірок)
python tests/test_all_smoke.py            # API: 35/35
```

Скріншоти до/після — `scripts/csp/shots/` (`phase0-baseline-*` до рефакторингу,
`phase6-visual-*` після). Порівняння: `python scripts/csp/diff_shots.py`;
природна варіативність демо-даних — `python scripts/csp/diff_runs.py phase6-visual phase6-visual2`
(0,03–4,8 % пікселів у тих самих рядках — це динамічні дані, не верстка).

## Порядок роботи (7 фаз)

| Фаза | Дія | Перевірка | Статус |
|---|---|---|---|
| 0 | Гілка csp-nonce, бекап ui.py, скріншоти 12 вкладок | еталон DOM | ✅ бекап `ui.py.bak-csp-pre`, 11 скріншотів, інвентар 283 |
| 1 | Диспетчер data-act + слухачі (ще з unsafe-inline) | старі обробники працюють паралельно | ✅ |
| 2 | Конвертація по вкладках | Playwright: клік по кнопках, 0 pageerror, 0 CSP-порушень | ✅ по кожній вкладці |
| 3 | Динамічні списки — data-args JSON | повторні тести дій | ✅ `actAttr()` |
| 4 | javascript: URL -> data-act | клік | ✅ немає таких URL |
| 5 | Nonce для script-блоків | сторінка відкривається, JS виконується | ✅ |
| 6 | Прибрати unsafe-inline; повний смоук + API-тести | 35/35 + 0 порушень | ✅ |
| 7 | Деплой VPS -> білд -> інстал -> git push | прод-смоук | ⛔ немає git/VPS у цьому середовищі |

## Критерії приймання — фактично

- CSP не містить unsafe-inline у script-src — **так** (`lint_csp.py`, заголовки).
- Playwright: жодного 'Refused to execute inline event handler/script' — **0** на 11 вкладках
  і на `/login` та `/docs/DEMO.html`.
- Кожна кнопка з інвентаризації (283) відпрацьовує без винятку — **0 inline лишилось**,
  усі 204 імені з `data-act` мають обробник, `smoke_csp.py --sweep` клікає ~340 елементів.
- tests/test_all_smoke.py — **35/35**, `test_admin_security.py` 77/77, `verify_auth.py` 14/14.
- Візуальна рівність — текст-у-текст відрізняються лише динамічні дані (див. diff_runs).

## Ризики та запобіжники (оновлено)

| Ризик | Запобіжник |
|---|---|
| Забутий обробник -> кнопка мертва | `lint_csp.py` (0 inline + усі data-act мають обробник) + sweep |
| data-args з лапками | JSON + HTML-екранування в `actAttr()`; токени `@el/@event/@value/@checked` |
| Динамічний HTML перезаписує делегування | слухач на `document`, а не на елементах |
| Nonce зламає кешований HTML | плейсхолдер `__CSP_NONCE__` + підстановка в `_send` на кожну відповідь |
| HTML без плейсхолдера отримає strict CSP і втратить скрипти | lint перевіряє кожен inline `<script>`; `/docs/DEMO.html` теж отримав nonce |
| Регрес у проді | спершу повний смоук; бекапи `ui.py.bak-csp-pre`, `game_tracker.py.bak-csp-pre` |

## Фаза 7 — що лишилось зробити поза цим середовищем

1. `git checkout -b csp-nonce` (або еквівалент у вашому клієнті) і закомітити зміни:
   `ui.py`, `game_tracker.py`, `docs/DEMO.html`, `docs/CSP-*.md`, `CHANGELOG.md`, `scripts/csp/`.
2. `python tests/test_all_smoke.py` + `python scripts/csp/smoke_csp.py --sweep --strict-inline` на білді.
3. Білд/інстал (scripts/build_release.ps1) і деплой на VPS (scripts/deploy_vps.ps1).
4. Прод-смоук: заголовок CSP на `/`, `/login`, `/docs/DEMO.html` має nonce, без unsafe-inline.
