# Ре-аудит Раунд 3 — статус (v1.66.79)

Примітка: «partial» = безпекову частину закрито, лишився вузький залишок, вказаний у рядку.

| ID | Статус | Доказ |
|---|---|---|
| R3-CRIT-01 | fixed | порожній manifest заборонено; settings import без шляхів; restore merge+html |
| R3-CRIT-02 | fixed | строгий префікс/base64; _key_id по payload + міграція legacy |
| R3-CRIT-03 | fixed | IMAP4_SSL(ssl_context=create_default_context()) ×3 |
| R3-CRIT-04 | fixed | _rbac_budget, _deal_damage, незмінний набір ID/account, viewer без refresh |
| R3-CRIT-05 | fixed | GT_ALLOWED_HOSTS+GT_TRUST_PROXY у systemd-юніті |
| R3-CRIT-06 | fixed | _month_report: purchases по inv (місяць), один read |
| R3-HIGH-01 | fixed | _safe_untar, chown no-follow, os.open 0600, _PROV_LOCK, rollback |
| R3-HIGH-02 | fixed | res без const, _plRev при старті, mailAct rev |
| R3-HIGH-03 | fixed | порядок локів Vault, _totp_verify/_recovery_consume під локом |
| R3-HIGH-04 | fixed | cf-секрет fail-closed, REQUIRE_ACCESS у _role, rate-limit адміна/ліцензій |
| R3-HIGH-05 | fixed | _smart_get без fallback, ProxyHandler({}), всі IP, read 10MB |
| R3-HIGH-06 | fixed | строгий URL-парсер у taobao.py і collector |
| R3-HIGH-07 | fixed | X-GT-TOKEN: лише cookies, без clear/scraper/eldorado |
| R3-HIGH-08 | fixed | viewer ?refresh=1 ігнорується |
| R3-HIGH-09 | fixed | inventoryId у mailAct + _inv_load на сервері |
| R3-HIGH-10 | fixed | expenses у Excel/огляді/каналах/ED/аналітиці/боті/дайджесті |
| R3-HIGH-11 | fixed | Stars fail-closed, дубль під локом, days==30 |
| R3-HIGH-12 | fixed | recovery: ліміт до коду, confirm під локом, tries не скидається |
| R3-HIGH-13 | fixed | urlsplit hostname; віджет скидає прапорець |
| R3-HIGH-14 | fixed | deploy: compile-before, атомарний своп, tree-hash, env-хост |
| R3-MED-01 | fixed | /api/logout перевіряє origin |
| R3-MED-02 | fixed | escape admin/hosting; cloud_dir UNC/Windows/Linux |
| R3-MED-03 | **partial** | file_rev ns, .enc 0600, team-lock; частина RMW ще поза локом |
| R3-MED-04 | fixed | import/restore кеші+html; decrypt після size; settings merge |
| R3-MED-05 | fixed | GT_TRUST_PROXY=0; agent-config під локом і _is_https |
| R3-MED-06 | fixed | Telegram escape+валюта; обмежені TG-ретраї |
| R3-MED-07 | fixed | parseaddr-домен; \b для RUB/EUR/USD |
| R3-MED-08 | fixed | маржа profit/revenue; CSV >1.0; ED_FEE |
| R3-MED-09 | fixed | safeColor, rel=noopener (усі), CSRF лише same-origin |
| R3-MED-10 | fixed | proxy read-limit/Host/delete-cookie/header strip/no inline JS |
| R3-MED-11 | fixed | TLS 1.2+, server.key 0600, DPAPI+lock для пароля бекапу |
| R3-MED-12 | fixed | inventory add public; sale_id sanitize; /join POST-confirm |
| R3-MED-13 | **partial** | Docker USER, CI path, rollback, timestamp https, markers; PFX у argv лишився |
| R3-LOW-01 | fixed | дубль _log_error прибрано |
| R3-LOW-02 | fixed | pw>=8, abs(profit), markup reset, saveCloud error |
| R3-LOW-03 | **partial** | open_release allowlist; CDP 9222 без auth (потребує ізольованого профілю) |
| R3-LOW-04 | **partial** | claim plans=plus/team/trial; POSIX peer лишився |
| R3-LOW-05 | fixed | VPS-IP в env, Discord to_thread, channel_post ігнор |
| R3-LOW-06 | fixed | DEPLOY.md, launchers/start.bat, дубль display:none |
| LOW-03 (known) | open | дублікати ключів legacy i18n.js (косметика) |

Підсумок: 35 fixed, 4 partial (MED-03, MED-13, LOW-03 CDP, LOW-04 POSIX) + відомий косметичний LOW-03 (i18n).
