# Архітектура Ledger

Оновлено: 2026-12-03. Мета — щоб нові функції не додавались у файл на тисячі рядків.

## Фронтенд

| Шлях | Призначення |
|---|---|
| `assets/web/index.html` | розмітка дашборда |
| `assets/web/app.css` | стилі |
| `assets/web/app-10-core.js` … `app-95-calc.js` | 10 модулів UI за секціями |
| `assets/web/i18n.js` · `registry.js` · `dispatcher.js` | переклади · реєстр дій · делегування подій |
| `ui.py` | тонкий рендерер (39 рядків) |

## Бекенд

| Модуль | Що всередині | Рядків |
|---|---|---|
| `game_tracker.py` | стан/константи, `Handler` (66: `do_GET`/`do_POST`), дрібні хелпери | 4 715 |
| `ledger_api_post.py` | `PostRoutes` — POST-маршрути | 1 576 |
| `ledger_api_get.py` | `GetRoutes` — GET-маршрути | 859 |
| `ledger_http.py` | `HttpMixin` — send/json, CSRF, сесії, ролі, admin, recovery | 710 |
| `ledger_reports.py` | валідація, CSV, звіти | 705 |
| `ledger_suppliers.py` | скрейпінг, кеш, порівняння цін, сповіщення | ~700 |
| `ledger_provision.py` | хостинг клієнтів | 329 |
| `ledger_auth.py` | пароль, TOTP, recovery, сесії, команда | ~330 |
| `ledger_backup.py` | zip/шифрування/імпорт | 238 |
| `ledger_gmail.py` | Gmail IMAP, класифікація, цикл | ~250 |
| `ledger_mailparse.py` · `ledger_telegram.py` · `ledger_fx.py` | листи · Telegram · курси | 144 · 133 · 136 |
| `ledger_main.py` | `main()` — запуск сервера, потоки, оновлення | ~180 |
| `ledger_net.py` | DPAPI, LAN-IP, sitemap, smart_get | ~120 |

`game_tracker.py` лишається єдиним місцем, де живуть **стан і константи**
(шляхи до файлів, кеші, `AUTH_*`, `PL_FILE`, `SETTINGS_FILE`...). Нові модулі їх не
копіюють — див. нижче.

### Як влаштований поділ

**Функції** (`scripts/split_module.py`):
- `--live` (типово для нових модулів): кожне глобальне ім'я → `_G().name`,
  записи `global X` → `_G().X = ...`; модуль завжди бачить актуальний стан;
- без `--live`: `bind(globals(), [...])` — копії на момент імпорту (для
  чистих функцій, які не залежать від змінюваного стану).

**Методи Handler** (`scripts/split_methods.py`): перенос дослівний, глобали →
`_G().name`, `globals()["X"] = v` → `setattr(_G(), "X", v)`. Після переносу текст
звіряється зворотною трансформацією — мусить бути **побайтово** ідентичний.

```python
class Handler(PostRoutes, GetRoutes, HttpMixin, http.server.BaseHTTPRequestHandler):
    ...
```

### Додати новий модуль

```powershell
python scripts/split_module.py --module ledger_x.py --names a,b,c --live
python -m py_compile game_tracker.py ledger_x.py
python -m ruff check --select E9,F63,F7,F82 ledger_x.py
python tests/test_all_smoke.py
```

І додати файл у список копіювання в `ledger_provision.py` (хостинг клієнтів).

## Що лишилось у game_tracker.py

Стан, константи, `Handler` (66 рядків), реєстрація потоків і дрібні
хелпери (`_file_rev`, `_cloud_dir`, `_audit` тощо). Далі дробити не обов'язково:
нові фічі додаються в `ledger_api_*` (маршрути) або новий `ledger_*` модуль.
