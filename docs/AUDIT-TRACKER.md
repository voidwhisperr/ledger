# Аудит Gemini v1.66.74 — трекер (v1.66.78)

Правило: «fixed» = є тест або перевірка/код, що закриває дефект.

| ID | Статус | Доказ |
|---|---|---|
| CRIT-01..10 | **fixed** | P0-патчі + tests/test_audit_regressions.py |
| HIGH-01 | fixed | 0o600 через os.open; архів бекапу лише без шифрування |
| HIGH-02 | fixed | `_read_backup_members`: реальний лічильник байтів, обов'язковий manifest+SHA-256, кеші після restore |
| HIGH-03 | fixed | manager: максимум 10% (або 3) видалень за запит; `/api/rate` owner-only; `/join` під локом; docs-route з realpath |
| HIGH-04 | fixed | pinned HTTP/HTTPS connections (IP після перевірки), `_probe_direct` на safe opener, Host-перевірка для loopback завжди, GT_TRUST_PROXY=0 |
| HIGH-05 | fixed | POST-вхід адміна (токен у тілі, GET?token= → 400), паролі клієнтів не зберігаються (показ один раз), cloud_dir через realpath |
| HIGH-06 | fixed | єдиний корінь клієнтів, monitor/check лише 127.0.0.1, chown після restore, purge видаляє .env, перевірка колізії порту |
| HIGH-07 | fixed | `/api/secrets/save` для агента, scan-список з сервера, один потік на cookie |
| HIGH-08 | fixed | expenses у Огляді/Каналах/сортуванні/Excel/ELDORADO-зведенні/касі; схема Eldorado |
| HIGH-09 | fixed | Hold = sell*(1-fee); supplier_roi лише in_stock; inventoryId у mail/action + позначення складу |
| HIGH-10 | fixed | feePct>1.0, ручний курс, динамічний usd_cny у Taobao, minCny→USD |
| HIGH-11 | fixed | BOM/;/кавички, живий кеш, io прибрано |
| HIGH-12 | fixed | _plRev/_edRev при старті/автосинку; RMW під _WRITE_LOCK (PL/ED/mail/auto-add) |
| HIGH-13 | fixed | навігація/віджет/badge/auth |
| HIGH-14 | fixed | mnavGo/клік, payout_days, deadstock |
| HIGH-15 | fixed | Stars: сума, валюта, allowed chat, дубль charge_id, /buy лише власнику |
| HIGH-16 | fixed | маніфести, deploy усіх модулів, CI |
| MED-01 | fixed | rate-limit/401/step_up/один хеш |
| MED-02 | fixed | rate-limit register/release; сортування admin/list; signer валідація вже була |
| MED-03 | fixed | повідомлення про 8 символів |
| MED-04 | fixed | маржа = profit/revenue всюди; валюта з листа (RUB/EUR/USD) |
| MED-05 | fixed | без подвійної конверсії ₴ у вузлі |
| MED-06 | fixed | lmSellPrice перераховує націнку/прибуток |
| MED-07 | fixed | escape color/emoji, rel=noopener, xlsx вендорений локально |
| MED-08 | fixed | rev складу з INVENTORY_FILE, verify_status при помилці шифрування |
| MED-09 | fixed | точна перевірка hostname (не prefix), total без подвійного додавання |
| MED-10 | fixed | compare-індекс по всіх словах |
| MED-11 | fixed | 19 точних дублів правил у однаковому @media-контексті видалено; CSP-смоук + скріншоти OK |
| MED-12 | fixed | batch без %VAR% ін'єкцій, start.bat доданий, CI розширено |
| LOW-01 | fixed | hmac.compare_digest для токенів, revoke при toggle |
| LOW-02 | fixed | account_hint завжди маскований |
| LOW-03 | **open (cosmetic)** | 58 дублікатів ключів у legacy i18n.js (працює, але дублює) |
| LOW-04 | fixed | склад читається один раз, маржа/locMoney |
| LOW-05 | fixed | один timeout, без подвійного _log_error |

Підсумок: 42/43 закрито; відкритий лише LOW-03 (дублікати ключів у legacy i18n.js) — косметика без впливу на безпеку/дані.
