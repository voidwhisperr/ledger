# Архітектура Ledger

Оновлено: 2026-12-03. Мета — щоб нові функції не додавались у файл на тисячі рядків.

## Фронтенд

| Шлях | Призначення |
|---|---|
| `assets/web/index.html` | розмітка дашборда (1 332 рядки) |
| `assets/web/app.css` | стилі (566) |
| `assets/web/app-10-core.js` … `app-95-calc.js` | 10 модулів UI за секціями (найбільший ~1 456) |
| `assets/web/i18n.js` | переклади |
| `assets/web/registry.js` | реєстр `data-act` (генерується `scripts/csp/gen_registry.py`) |
| `assets/web/dispatcher.js` | делегування подій (CSP, без inline `on*`) |
| `ui.py` | тонкий рендерер: плейсхолдери, мова, бренд-іконка (39 рядків) |

Порядок підключення: config (nonce) → dispatcher → app-10…95 → i18n → registry.

## Бекенд

| Модуль | Що всередині | Тести |
|---|---|---|
| `game_tracker.py` | HTTP-сервер, `Handler` (маршрути), стан застосунку, `main()` | `tests/test_all_smoke.py` (35) |
| `ledger_fx.py` | курси USD→UAH (НБУ), €/₽→USD, кеш у налаштуваннях | `tests/test_fx_module.py` (11) |
| `ledger_mailparse.py` | HTML→текст, класифікація листів, поля замовлення | `tests/test_mailparse.py` (11) |
| `ledger_reports.py` | валідація записів, CSV, місячні звіти | `tests/test_reports_module.py` (13) |
| `ledger_backup.py` | zip-бекапи, шифрування, перевірка, імпорт | покрито API-смоуком |
| `ledger_telegram.py` | Telegram-сповіщення, форматування листів | покрито API-смоуком |
| `ledger_provision.py` | хостинг клієнтів: provisioning, бекапи, моніторинг | покрито API-смоуком |
| `platforms.py`, `taobao*.py`, `remote_proxy.py`, `license*.py` | інтеграції | окремі тести |

### Як влаштований поділ

Витягнуті модулі не тягнуть за собою весь стан. `game_tracker.py` у кінці
викликає:

```python
import ledger_reports
ledger_reports.bind(globals(), ["SETTINGS_FILE", "_read_json", ...])
```

`bind()` підставляє у namespace модуля лише ті глобальні імена, які реально
використовує переміщений код (список згенеровано статичним аналізом). Тіла
функцій перенесені дослівно, тому поведінка не змінюється; список імен видно
у `game_tracker.py` біля `def main():`.

Новий модуль додається так: `python scripts/split_module.py --module ledger_x.py
--names a,b,c`, потім перевірки (`ruff`, `py_compile`, смоук).

## Що ще лишилось (наступні кроки)

1. **`Handler` (≈3 150 рядків)** — розбити на mixin-модулі (`ledger_http.py`,
   `ledger_auth.py`, `ledger_api_get.py`, `ledger_api_post.py`). Перед цим треба
   винести стан авторизації (`AUTH_HASH`/`AUTH_PASS`/`AUTH_MODE`) в окремий
   модуль, бо маршрути змінюють його, а перевірки читають.
2. **Auth/2FA/сесії** — `_recovery_*`, `_totp_*`, `_team_*`, `_csrf_*` у
   `ledger_auth.py` (після кроку 1).
3. **Дрібні хелпери** — `_dpapi_*`, `_lan_ips`, `_sitemap_*` у `ledger_net.py`.
4. Розширити CI: ESLint для `assets/web/*.js`, coverage для модулів.
