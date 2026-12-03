# scripts/csp — інструменти CSP-рефакторингу (UI-01)

Обслуговують перехід `script-src 'self' 'unsafe-inline'` → `'self' 'nonce-…'`.
Деталі — `docs/CSP-REFACTOR-PLAN.md`.

**Розкладка після 2026-12-03:** розмітка — `assets/web/index.html`, стилі —
`assets/web/app.css`, JS — `assets/web/{dispatcher,app-*,i18n,registry}.js` (10 модулів `app-*`, порізані за секціями).
`ui.py` лишився тонким рендерером (49 рядків) і лише підставляє плейсхолдери.
`csplib.load()` читає шаблон + усі JS-модулі й працює з ними як з одним текстом.

| Скрипт | Що робить |
|---|---|
| `lint_csp.py` | Guard: 0 inline `on*` у `assets/web`/login/docs, усі `data-act` мають обробник, у CSP немає `unsafe-inline` у `script-src`, кожен inline `<script>` має `nonce`. |
| `inventory.py` | Інвентар inline-обробників -> `docs/CSP-INVENTORY.md` + `inventory.json`. Зараз 0. |
| `csplib.py` | Спільний парсер: `load()` (шаблон + JS), `find_handlers()`, поділ на секції, класифікація. |
| `gen_registry.py` | Перегенеровує блок `CSP:ACTS-START…END` у `assets/web/registry.js` з усіх `data-act`/`actAttr()`-імен; падає, якщо імені немає визначення. |
| `smoke_csp.py` | Головний смоук: піднімає тимчасовий сервер, відкриває 11 вкладок, ловить pageerror/CSP-порушення, рахує inline/data-act, `--sweep` клікає всі `data-act`. |
| `test_login_csp.py` | Сторінка входу: nonce-CSP, 0 inline-обробників, перемикання мови, невдалий і успішний вхід. |
| `test_actions_csp.py` | Функціональні дії: комісія, додавання угоди, пагінація, статус інвентарю, taobao-фільтр, cmdk, тема, `docs/DEMO.html`. |
| `diff_shots.py` / `diff_runs.py` | Порівняння скріншотів до/після і вимір природної варіативності демо-даних. |

## Швидкий прогін

```powershell
cd <Ledger>
python scripts/csp/lint_csp.py
python scripts/csp/smoke_csp.py --sweep --strict-inline --no-shots
python scripts/csp/test_login_csp.py
python scripts/csp/test_actions_csp.py
python tests/test_all_smoke.py
```

## Без вікон консолі

Скрипти цієї теки запускають сервер із `creationflags=CREATE_NO_WINDOW` — жодне вікно
консолі не створюється (правило: `AGENTS.md` у корені робочого простору).
Не замінюйте це на `.bat`-лаунчери: вони відкривають консоль.

Потрібен `playwright` (`python -m pip install playwright`), браузер — вбудований Chromium Playwright.
Сервер піднімається на тимчасовій копії даних (`GT_DATA_DIR=<temp>`, `GT_AUTH=off`),
порт 18766–18769; реальні дані не зачіпаються.