# Архітектура Ledger

Оновлено: 2026-12-03. Мета — щоб нові функції не додавались у файл на тисячі рядків.

## Фронтенд

| Шлях | Призначення |
|---|---|
| `assets/web/index.html` | розмітка дашборда |
| `assets/web/app.css` | стилі |
| `assets/web/app-10-core.js` … `app-95-calc.js` | 10 модулів UI за секціями |
| `assets/web/i18n.js` | переклади |
| `assets/web/registry.js` | реєстр `data-act` (генерується `scripts/csp/gen_registry.py`) |
| `assets/web/dispatcher.js` | делегування подій (CSP, без inline `on*`) |
| `ui.py` | тонкий рендерер: плейсхолдери, мова, бренд-іконка (39 рядків) |

## Бекенд

| Модуль | Що всередині | Рядків |
|---|---|---|
| `game_tracker.py` | стан застосунку, `Handler` (66: `do_GET`/`do_POST`), `main()`, Gmail, постачальники | ~5 900 |
| `ledger_api_get.py` | `GetRoutes` — GET-маршрути | 859 |
| `ledger_api_post.py` | `PostRoutes` — POST-маршрути | 1 576 |
| `ledger_http.py` | `HttpMixin` — send/json, CSRF, сесії, ролі, admin, recovery | 710 |
| `ledger_reports.py` | валідація записів, CSV, місячні звіти | 705 |
| `ledger_provision.py` | хостинг клієнтів | 329 |
| `ledger_backup.py` | zip-бекапи, шифрування, імпорт | 238 |
| `ledger_fx.py` · `ledger_mailparse.py` · `ledger_telegram.py` | курси · розбір листів · Telegram | 136 · 144 · 133 |
| `platforms.py`, `taobao*.py`, `remote_proxy.py`, `license*.py` | інтеграції | — |

### Як влаштований поділ

**Функції** виносяться як є: `scripts/split_module.py` переносить тіла дослівно,
а потрібні глобальні імена підставляє `bind(globals(), [...])` (список
генерується статичним аналізом; у модулі є `None`-плейсхолдери, щоб ruff
не сварився).

**Методи Handler** виносяться як mixin-класи: `scripts/split_methods.py`
переносить метод дослівно, а кожне глобальне ім'я замінює на `_G().name`
(`_G()` повертає `sys.modules["game_tracker"]` або `__main__`) — тому
mixin завжди бачить **актуальний** стан, а не копію на момент імпорту.
Записи в глобали (`AUTH_HASH` тощо) перетворюються на `setattr(_G(), ...)`.
Після переносу текст методу перевіряється зворотною трансформацією: він
мусить бути **побайтово** ідентичний оригіналу.

```python
class Handler(PostRoutes, GetRoutes, HttpMixin, http.server.BaseHTTPRequestHandler):
    ...
```

## Що ще можна винести (не обов'язково)

1. Gmail (`check_gmail` 121 рядок + `_gmail_*`) → `ledger_gmail.py`.
2. Постачальники (`fetch_supplier` 143, `_refresh_suppliers*`,
   `_build_compare_index`) → `ledger_suppliers.py` (мають `global _supplier_cache`).
3. Auth-стан (`AUTH_HASH`/`AUTH_PASS`/`AUTH_MODE`) → `ledger_auth_state.py`,
   щоб прибрати `_G().AUTH_*` зовсім.
4. `main()` (182) — винести в окремий запускач.
