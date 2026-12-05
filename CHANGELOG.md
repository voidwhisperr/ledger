# Changelog

## v1.66.79 — ре-аудит Раунд 3: закрито 39/39 знахідок (2 часткові), регресії виправлено
- **CRIT-01 бекапи:** порожній `{"files": {}}` більше не вимикає SHA-256; `_clean_settings_import`
  не імпортує `cloud_dir`/cert/key; restore мержить settings під локом, оновлює html/кеші.
- **CRIT-02 ліцензії:** строгий allowlist префіксів (`LDG`/`TRIAL`) і канонічний base64url;
  `_key_id()` хешує payload, а не сирий рядок (плюс міграція legacy-id) — підміна префікса
  чи зайвих символів більше не створює новий ключ і не обходить revoke/1-пристрій.
- **CRIT-03 Gmail:** `IMAP4_SSL` з `ssl.create_default_context()` у всіх 3 місцях —
  сертифікат і hostname перевіряються (раніше imaplib використовував CERT_NONE).
- **CRIT-04 RBAC:** менеджер не може додавати/видаляти/міняти account у складі,
  занулювати поля чи масово видаляти угоди; ковзний годинний бюджет мутацій
  (`_rbac_budget`) + `_deal_damage`; viewer не тригерить `refresh=1`.
- **CRIT-05 Host:** provisioning-юніт отримує `GT_ALLOWED_HOSTS=<domain>` і `GT_TRUST_PROXY=1` —
  клієнти за Caddy більше не отримують 403 forbidden host.
- **CRIT-06 місячний звіт:** purchases знову рахуються по вибраному місяцю (один read файлу).
- **HIGH-01:** `_safe_untar` (без symlink/hardlink/..), `chown(..., follow_symlinks=False)`,
  `.env` через `os.open(0o600)`, `_PROV_LOCK`, відкат systemd/.env при збої Caddy.
- **HIGH-02:** `const res` більше не затінює `let res` (stale-гілка жива), `_plRev`
  ініціалізується при старті, mailAct оновлює `_plRev/_edRev`.
- **HIGH-03:** усунено AB-BA deadlock `_WRITE_LOCK`↔`_inv_lock` (міграція Vault поза локом);
  `_totp_verify` і `_recovery_consume` під локом (TOCTOU replay).
- **HIGH-04:** `GT_ORIGIN_SECRET` обов'язковий для Cloudflare (fail closed); `REQUIRE_ACCESS`
  діє при `AUTH=off`; rate-limit на адмін-вході й `/api/license/admin/*`; безпечне
  порівняння токена (без 500 на не-ASCII).
- **HIGH-05 SSRF:** `_smart_get` не відправляє небезпечний URL у ScraperAPI, read(10 МБ),
  `ProxyHandler({})` (env-проксі не обходять pinning), конект пробує всі перевірені IP.
- **HIGH-06 Taobao:** строга перевірка `https://item.taobao.com/item.htm?id=<digits>` і в
  колекторі перед `page.goto` — file://, 127.0.0.1 і javascript: відхиляються.
- **HIGH-07 токен агента:** `X-GT-TOKEN` може зберігати лише funpay/zeusx cookie; clear,
  scraper keys та eldorado-ключі заборонені.
- **HIGH-08:** viewer не мутує стан через `GET ?refresh=1`.
- **HIGH-09:** mailAct передає `inventoryId`, бекенд робить `_inv_load()` і позначає склад.
- **HIGH-10:** expenses враховано в Excel/огляді/каналах/ELDORADO/аналітиці/бот-статистиці/дайджесті.
- **HIGH-11 Stars:** fail-closed для chat_id, дубль `charge_id` під локом із строгим читанням,
  `days==30` у pre-checkout і fulfillment.
- **HIGH-12 recovery:** ліміт перевіряється ДО коду, весь confirm під `_RECOVERY_LOCK`;
  `recovery_tries` не скидається при паркуванні чинного коду.
- **HIGH-13 client:** `urlsplit().hostname` замість substring; віджет скидає прапорець.
- **HIGH-14 deploy:** компіляція завантажених копій ДО заміни, атомарний своп каталогів,
  tree-SHA-256 для тек, `LEDGER_VPS_HOST` замість хардкоду IP.
- **MED/LOW:** logout під CSRF; escape в admin/hosting; cloud_dir UNC/Windows/Linux-заборонені
  теки; `_file_rev` у наносекундах; `.enc` через tmp+0600; TLS `TLSv1_2`+;
  `server.key` 0600; пароль бекапу через DPAPI під локом; без redirect у `_client_health`;
  telegram/mailparse екранування+домен+валюта; proxy read-limit/Host/Max-Age=0/header strip;
  `/join` через POST-підтвердження (GET не палить інвайт); `safeColor` і `rel=noopener`;
  Discord health у to_thread; канал-пости ігноруються; sign timestamp https; Docker non-root.
- **Регресії:** 15 тестів у `tests/test_audit_regressions.py` (манифест/префікс/base64/ROI/RBAC/
  сніпшоти/NaN/TOTP), admin 79/79, local 132/132, CSP/actions/login — зелені.
- **Лишилось (не безпекове):** частина RMW поза локом (MED-03), пароль PFX у argv signtool,
  автентифікація CDP-порту 9222, дублікати ключів legacy `i18n.js`.

## v1.66.78 — повне закриття аудиту: бекапи, Cloudflare, адмін-вхід, паролі клієнтів, SSRF, Taobao, Stars
- **Бекапи (HIGH-02):** `_read_backup_members()` читає zip потоково з реальним
  лічильником байтів (заголовок `ZipInfo.file_size` більше не можна підробити),
  вимагає `manifest.json` + SHA-256 для КОЖНОГО файлу і відхиляє файли поза
  маніфестом; `/api/backup/import` перезавантажує кеші складу/пошти, `/api/backup/restore`
  чистить налаштування і кеші.
- **Cloudflare Access (CRIT-03):** `_cf_access_ok()` — loopback-peer + email + JWT
  (+`X-Origin-Secret` за наявності); `_role()` owner лише після перевірки.
- **Адмін-панель (HIGH-05):** токен приймається лише POST-формою (GET `?token=` → 400),
  паролі клієнтів більше не зберігаються в `.gt_clients.json` (показ один раз,
  старі записи вичищаються), `cloud_dir` через `realpath` (symlink не обходить заборону).
- **SSRF (HIGH-04):** pinned HTTP/HTTPS з'єднання (резолв один раз, усі IP публічні,
  коннект на перевірений IP); `_probe_direct()` через safe opener; `Host`
  перевіряється для loopback завжди; `GT_TRUST_PROXY` типово 0.
- **Права/RBAC (HIGH-03):** manager може видалити не більше 10% (мін. 3) записів
  PL/ELDORADO за запит; `/api/rate` owner-only; `/join` під локом.
- **Провіжинінг (HIGH-06):** monitor/check лише `127.0.0.1:<port>`, `chown` після
  restore, purge видаляє `.env`, перевірка колізії порту.
- **Taobao (HIGH-07/10):** агент сканує обрані ігри (`scan` з сервера), один потік
  на cookie, динамічний `usd_cny` замість 7.2, minCny→USD у таблиці.
- **Гроші (HIGH-08/09):** `expenses` у 6 місцях UI + схема Eldorado; Hold =
  `sell*(1-fee)`; `supplier_roi` рахує склад лише `in_stock`; mail/action
  зберігає `inventoryId` і позначає склад проданим.
- **Locking (HIGH-12):** `_plRev/_edRev` заповнюються при старті й автосинку;
  PL/ED/mail/auto-add пишуть під `_WRITE_LOCK`.
- **Telegram Stars (HIGH-15):** /buy лише власнику, pre-checkout перевіряє суму/валюту/чат,
  чужий чат і дубль `charge_id` ігноруються, `days` обмежено 1..3650.
- **MED/LOW:** rate-limit ліцензій; `compare`-індекс по всіх словах; безпечний
  `install_taobao_agent.bat`; `start.bat`; escape color/emoji; `rel=noopener`;
  `hmac.compare_digest` для токенів; `account_hint` завжди маскований;
  `lmSellPrice` перераховує націнку; єдина маржа; валюта з листа.
- **Тести:** 11 регресій у `tests/test_audit_regressions.py` (zip/manifest, SSRF,
  account_hint, NaN, fee, RUB→USD, TOTP-replay); admin-security 79/79.
- **MED-11:** 19 точних дублів CSS-правил у однаковому @media-контексті видалено
  (браузерний смоук + скріншоти підтвердили вигляд). Незакритий лишився тільки
  LOW-03 (дублікати ключів у legacy `i18n.js`) — косметика без впливу на безпеку/дані.

## v1.66.77 — друга ревізія Gemini: Cloudflare Access, 2FA, строгий JSON, валюти, UI
- **Cloudflare Access (CRIT-03):** новий `_cf_access_ok()` вимагає loopback-peer
  (лише cloudflared) + `Cf-Access-Authenticated-User-Email` + `Cf-Access-Jwt-Assertion`
  (+`X-Origin-Secret`, якщо заданий) — підроблений заголовок більше не дає owner;
  `_role()` повертає owner лише після цієї перевірки.
- **2FA (CRIT-01):** `/api/2fa/recovery` спершу перевіряє, що 2FA увімкнена (400),
  лише потім `_step_up_ok()`; `regenRecovery()` надсилає поточний пароль.
- **Vault (CRIT-04):** міграція запускається лише коли `vault_enabled` реально змінився.
- **JSON (CRIT-10):** `_atomic_dump()` і `_json()` пишуть строго з
  `allow_nan=False` (NaN/Infinity відхиляються, а не тихо замінюються);
  `_inv_clean()` перевіряє дату; Taobao відкидає не-скінченні ціни.
- **Валюти (CRIT-06):** авто-додане замовлення зберігає `origPrice`/`origCurrency`
  (1000 ₽ → sell 10 USD + оригінал).
- **Сніпшоти (CRIT-09):** прибрано повторні ручні `_snapshot_before_save()` —
  файл пише лише `_atomic_dump()` (без дублів).
- **Права (HIGH-01):** приватні файли (`.gt_secrets`, TG, клієнти, склад) створюються
  одразу з `0o600` через `os.open` — без вікна TOCTOU.
- **UI (HIGH-14):** `mnavGo()` просто клікає кнопку вкладки (єдиний завантажувач);
  комісія Eldorado в «Прибуток по платформах» береться із запису (`p.fee`).
- **Десктоп (HIGH-13):** `nav_js()` санітизує id вкладки; міні-віджет віднімає
  `expenses` і розуміє `purchases`/`items`.
- **Тести:** доданий `tests/test_audit_regressions.py` (7 регресій: сніпшоти, NaN,
  fee 100 %, живий кеш постачальників, RUB→USD + origCurrency, TOTP-replay, склад)
  і крок у CI; CI також ставить `pytest` для цього кроку.

## v1.66.76 — HIGH з ревізії Gemini: SSRF, права, бекапи, auth, десктоп, Gmail, CI
- **SSRF (HIGH-04):** `_probe_direct()` ходить через `_safe_opener` (захист від
  редиректу на 127.0.0.1/metadata).
- **Провіжинінг (HIGH-06):** усі шляхи клієнтів уніфіковані на
  `/var/lib/ledger-clients` (бекап/відновлення/диск більше не дивляться в /root/clients);
  `_backup_root()` — підкаталог `_backups` від того ж кореня.
- **Taobao-агент (HIGH-07):** `/api/secrets/save` дозволений із валідним
  `X-GT-TOKEN` (кнопка «Взяти з браузера» більше не отримує 401).
- **Auth:** `/api/auth/password` має rate-limit, невдалий пароль/OTP → 401 і
  зараховується в лічильник; `_step_up_ok()` рахує невдалий TOTP;
  `/api/auth/toggle` хешує пароль один раз (диск і пам'ять збігаються) і
  ротує сесії.
- **Бекапи (HIGH-01):** незашифрований `tar.gz` більше не створюється, коли
  увімкнене шифрування; повідомлення про мінімум пароля — 8 символів.
- **Курс:** ручний курс (`currency_manual`) не перетирається авто-оновленням;
  зміна валюти скидає `rate_currency`.
- **Звіти:** касовий потік віднімає `expenses`; `INVENTORY_FILE` читається один раз.
- **Десктоп (HIGH-13):** `nav_js()` клікає `#tab-btn-*` (onclick видалено CSP);
  `summary()` читає `purchases`; віджет скидає `_WIDGET_SHOWN`; `badge_loop`
  отримує `api.auth`; `_local_page` перевіряє hostname, а не підрядок.
- **Мобільний UI (HIGH-14):** `mnavGo()` вантажить канали/закупівлю/plus/setup;
  `loadAnalytics()` бере `payout_days` із налаштувань; `saveNotify()` зберігає
  `deadstock` (10 із 10).
- **Gmail (HIGH-15):** `seen` — впорядкований список (свіжі листи не випадають),
  IMAP-дата з фіксованими англійськими місяцями, перевірка пошти працює без
  Telegram (листи йдуть у чергу).
- **Реліз/CI (HIGH-16):** `SHA256SUMS.txt` генерується після `BUILD-INFO.txt` і після
  видалення `_build/`; `deploy_vps.ps1` за замовчуванням деплоїть усі `*.py`
  та `assets/`, бекапить/відкочує весь набір; CI додає `test_admin_security`,
  `test_license_signer`, `ruff F601` і перевірку дублікатів `i18n.js`.
- **Дрібне:** дубль ключа `usd_cny` у Taobao API; KPI курсу читає `d.usd_cny`;
  `#plDateFilter` без `<span>` в `<option>`; підписи калькулятора без хибних %;
  видалення гри Taobao — з підтвердженням; `pwaInstall()` веде на `https://`-хост.

## v1.66.75 — P0 з ревізії Gemini: 2FA, logout, cloudflare, vault, статистика, валюти, NaN
- **2FA (CRIT-01):** прибрано повторний `_totp_verify()` після `_step_up_ok()` у
  `/api/2fa/disable` і `/api/2fa/recovery` (код відхилявся як replay у тому ж вікні).
- **Logout (CRIT-02):** `_send()` тепер розгортає list/tuple значень у окремі заголовки
  (`Set-Cookie` більше не один битий рядок) і додає `; Secure` на HTTPS.
- **Cloudflare Access (CRIT-03):** GET-шлюз більше не відсікає режим до `_require_auth()`,
  а `_role()` повертає owner після перевірки `X-Origin-Secret`.
- **Vault (CRIT-04):** локальний прапорець замість `globals().pop("_vault_changed")` —
  увімкнення шифрування реально мігрує пароли складу.
- **Статистика (CRIT-05):** прибрано повторний цикл по `edSales` у `platformStats`
  (Eldorado більше не ×2; `recs` уже містить `edAsPL()`).
- **Валюти (CRIT-06):** `_maybe_auto_add_order()` конвертує €/₽→USD через
  `_usd_per_unit()` (1000 ₽ більше не = $1000); `mailDraft()` конвертує суму
  замовлення у USD, `invSell()` більше не лишає локальну валюту; `/api/settings`
  віддає `fx`-курси.
- **ReferenceError (CRIT-07):** `let res` перед `try` у `savePL()`/`saveED()`;
  `syncPLToServer()` звертається до `result.rev`.
- **Провіжинінг/Docker (CRIT-08):** `ledger_api_post/get/http` у списку копіювання; Dockerfile
  копіює всі `*.py` і ставить `requirements.txt` (cryptography, qrcode, Pillow).
- **Сніпшоти (CRIT-09):** теги `_SNAP_TAGS` без префікса `snap_`, прямі виклики
  `"pl"`/`"ed"` — авто-сніпшоти знову відновлюються.
- **NaN/Infinity (CRIT-10):** `_atomic_dump` і `_json` пишуть з `allow_nan=False` та
  санитайзером; `_inv_clean`, `/api/cashflow/add`, `price_targets` валідують скінченність.
- **RBAC (HIGH-03):** manager не може зменшити склад одним збереженням; `/api/rate/refresh` —
  owner-only; `/join` споживає інвайт під `_WRITE_LOCK` (без дублів учасників);
  `/docs/demo/..` нормалізується до realpath.
- **Інше:** `_atomic_write` ставить 0o600; `_fee_pct_of(1.0)` = 100% (не 1%);
  CSV-імпорт знімає BOM і приймає `;`; `_lots_csv` бере живий `_supplier_cache`;
  повідомлення про пароль бекапу — «мін. 8»; `build_release.ps1` `Replace('\','/')`;
  `check_i18n_duplicates.py` сканує `assets/web/app-20-lang.js`.
- Перевірено: API 35/35, admin 77/77, local 132/132, CSP-смоук, actions 20/20,
  login 10/10, mail 19/19, price 15/15, icons 21/21.

## v1.66.74 — виправлення з повного аудиту UI/API (саб-агенти)
- **P&L: пошук/фільтр скидають пагінацію.** Раніше після звуження списку на стор. 2+
  показувалось «Записів не знайдено» і пагінація ховалась — знайдений запис був
  недоступний. Тепер зміна пошуку/фільтра/сортування повертає на стор. 1, а
  `plPg` завжди затискається в межі наявних сторінок.
  Регресія: `tests/test_pl_pagination.py`.
- **Аудит (Налаштування → Аудит):** додано 16 ключів `aud.e.*` для uk/en/ru
  (раніше 16 типів подій показувались сирими ключами: `license.activate`,
  `team.invite`, `hosting.provision` тощо).
- **Команда:** `/api/team/remove` і `/api/team/revoke` з невідомим id/токеном
  тепер `404` замість тихого `200 {"ok":true}`.
- **Хостинг:** `/hosting/provision` на Windows/без systemd віддає `400`
  «Provision unavailable» замість HTML-сторінки 500.
- **QR мобільного доступу:** модуль `qrcode` встановлено (був у requirements,
  але відсутній у середовищі) — `/api/mobile/qr` більше не 503.
- Аудит: 836/836 взаємодій на 11 вкладках, 156 маршрутів, 853 ключі × 3 мови,
  70 перевірок бекапів/ліцензій — без інших дефектів.

## v1.66.73 — решта бекенду в модулях; game_tracker 4 715 рядків
- `ledger_auth.py` — пароль (PBKDF2), 2FA/TOTP, recovery-коди, сесії,
  `_csrf_key`/`_revoke_sessions`, команда (`_team_*`) — 22 функції.
- `ledger_gmail.py` — `check_gmail`, IMAP-теки, логін-тест, фоновий цикл.
- `ledger_suppliers.py` — `fetch_supplier`, кеш/оновлення, порівняння цін,
  сповіщення про новинки й падіння цін — 18 функцій.
- `ledger_main.py` — `main()` (запуск сервера, потоки, оновлення).
- `ledger_net.py` — `_dpapi_*`, `_lan_ips`, `_url_public_ok`, `_sitemap_handles`,
  `_smart_get`.
- Усі перенесення — в режимі `--live`: глобальні імена читаються/пишуться через
  `_G().name`, тому кеші, лічильники й `AUTH_*` завжди актуальні (жодних копій).
- `game_tracker.py`: 10 512 → **4 715** рядків (лишились стан, константи,
  `Handler` (66), реєстрація та дрібні хелпери).
- Тести, що імпортують копію застосунку через `importlib`, тепер реєструють модуль
  у `sys.modules` — інакше `_G()` не знаходив застосунок під час імпорту.
- Provisioning/CI: усі `ledger_*.py` додано у список копіювання.

## v1.66.72 — Handler розбито на mixin-модулі; game_tracker 10 512 → 5 933 рядків
- `ledger_api_get.py` (**GetRoutes**, 859) — усі GET-маршрути.
- `ledger_api_post.py` (**PostRoutes**, 1 576) — усі POST-маршрути.
- `ledger_http.py` (**HttpMixin**, 710) — `_send`/`_json`/`send_error`, CSRF, сесії,
  ролі, rate-limit, admin actions, recovery, `do_HEAD`.
- `Handler` у `game_tracker.py`: **66 рядків** (атрибути + `do_GET`/`do_POST`).
- Глобальні імена в mixin-ах читаються «живо» через `_G()` (`sys.modules`), а записи
  `AUTH_*` — через `setattr(_G(), ...)`: єдине джерело стану авторизації лишилось
  у game_tracker (жодних застарілих копій пароля/режиму).
- `scripts/split_methods.py` — перенос методів у mixin із трансформацією глобалів;
  усі 34 перенесені методи звірено **побайтово** після зворотної трансформації.
- Тести, що працюють на тимчасовій копії (`test_admin_security`, `local_test`,
  `verify_auth`), тепер копіюють `ledger_*.py` та `assets/` — інакше нові
  модулі/шаблон не знаходились.
- Перевірено: admin security **77/77**, local **14/14**, API **35/35**, actions **20/20**,
  login **10/10**, funpay **10/10**, fx **19/19**, price **15/15**, icons **21/21**.

## v1.66.71 — game_tracker: звіти, бекапи, Telegram, provisioning у модулях
- `ledger_reports.py` — валідація записів (`_clean_pl`, `_clean_ed`, `_clean_team`,
  `_clean_cashflow`, `_inv_clean`, `_clean_settings_import`), CSV (`_csv_cell`,
  `_lots_csv`, `_report_csv`) і місячний звіт `_month_report`.
- `ledger_backup.py` — `_build_backup_zip`, `_decrypt_backup`, `_verify_backup_zip`,
  `_inspect_backup_zip`, `_restore_test_backup`, `_apply_backup_import`, `_backup_team_export`.
- `ledger_telegram.py` — `_tg_cfg`, `_tg_send`, `_tg_flag`, `_tg_short`, `_strip_urls`,
  `_mail_details`, `_mail_who`, `_mail_notification`.
- `ledger_provision.py` — `_provision_instance`, `_deprovision_instance`, `_restore_client`,
  `_backup_client`, `_monitor_clients`, `_client_*`, `_run`, `_validate_instance_params`.
- Механізм: `bind(globals(), [імена])` підставляє потрібні глобальні імена, тіла
  функцій перенесені дослівно; список імен генерується статичним аналізом
  (`scripts/split_module.py`).
- `game_tracker.py`: 10 512 → **9 009** рядків. Новий `docs/ARCHITECTURE.md` —
  карта модулів і план для `Handler`/auth.
- `tests/test_reports_module.py` (13 перевірок), модулі додані в provisioning і CI.

## v1.66.70 — game_tracker: модуль розбору листів
- `ledger_mailparse.py`: `html_to_text()`, `mail_body()`, `classify_mail()`,
  `parse_order_fields()` — витягнуто з `game_tracker.py`; функції чисті (без глобалів
  сервера), тому тестуються окремо.
- `game_tracker.py`: 10 512 → 9 450 рядків; старі імена (`_mail_body`,
  `_classify_mail`, `_parse_order_fields`, `_html_to_text`) — аліаси імпорту,
  виклики не змінювались.
- `tests/test_mailparse.py`: 11 перевірок (українські/англійські листи, статуси,
  HTML→текст, поля замовлення).
- `ledger_mailparse.py` додано в provisioning-копіювання та CI.

## v1.66.69 — game_tracker: перший модуль (курси валют)
- Курси й конвертація винесені в `ledger_fx.py`: `get_rate()` (USD→UAH, НБУ),
  `usd_per_unit()` (`€`/`₽`→USD, er-api/frankfurter), `fx_rates()`, `currency_rate_loop()`,
  `FX_SYMBOLS`, `RATE_TTL`. Доступ до `.gt_settings.json` інжектується через `init()`,
  тому модуль тестується без сервера (без мережі).
- `game_tracker.py`: 10 512 → 9 583 рядки; старі імена (`_get_rate`, `_usd_per_unit`,
  `_fx_rates`, `_currency_rate_loop`) лишились як аліаси — виклики не змінювались.
- `tests/test_fx_module.py`: 11 перевірок кешу/конвертації без мережі.
- `ledger_fx.py` додано в provisioning-копіювання та CI.
- Ledger-Plus синхронізовано; `.exe` потребує перебілду.

## v1.66.68 — app.js (6 500 рядків) розбито на 10 модулів за секціями
- `assets/web/app-10-core.js` (стан, теми, хелпери), `app-20-lang.js` (мова),
  `app-30-views.js` (огляд, канали, P&L), `app-40-settings.js`, `app-50-mail.js`
  (Gmail→Telegram), `app-60-stats.js`, `app-70-supply.js` (закупівля),
  `app-80-prices.js` (порівняння/історія цін), `app-90-platforms.js` (ZeusX/FunPay),
  `app-95-calc.js` (калькулятор).
- Кожен файл парситься окремо (`node --check`), а конкатенація **побайтово** збігається
  зі старим `app.js` — поведінка гарантовано ідентична.
- `index.html` підключає їх у порядку: dispatcher → app-10…app-95 → i18n → registry.
- Прибрано одноразовий `scripts/extract_ui.py` (поділ уже в репозиторії).

## v1.66.67 — ui.py розділено: шаблон, стилі та JS в assets/web
- Розмітку винесено у `assets/web/index.html`, стилі — `assets/web/app.css`, JS —
  `assets/web/{dispatcher,app,i18n,registry}.js`. `ui.py`: **10 266 → 49 рядків**;
  лишився `render_html()` (конфіг, мова, режим оплати, бренд-іконка, cache-busting `__ASSET_V__`).
- `game_tracker.py` віддає `/assets/web/*.js|*.css` (whitelist + `realpath`-перевірка
  проти traversal). Конфіг комісій передається крихітним inline-скриптом із nonce;
  зовнішні скрипти дозволені `script-src 'self'`.
- `scripts/csp`: `csplib.load()` читає шаблон + усі JS-модулі; `inventory`, `lint_csp`,
  `gen_registry` оновлені під нову розкладку; кодмод `convert.py` прибрано (inline-обробників 0).
- CI: `node --check` для `assets/web/*.js`.
- Ledger-Plus синхронізовано; `.exe` потребує перебілду.

## v1.66.66 — аудит безпеки: SheetJS, підпис, CI, гігієна
- `assets/xlsx.full.min.js`: SheetJS 0.18.5 → **0.20.3** (офіційний CDN SheetJS) у Ledger і Ledger+; закриває CVE-2023-30533 (prototype pollution через `XLSX.read`) і CVE-2024-22363 (ReDoS). Ledger і раніше не викликав `XLSX.read` на користувацьких файлах, тепер і залежність безпечна. `tests/test_assets.py` пінить SHA-256 обох вендорних бандлів.
- Підпис: прибрано `docs/ledger-codesign.cer` і всі рекомендації додавати самопідписаний корінь у Trusted Root (переписано `docs/SIGNING.md`, `docs/DEPLOY.md`) — самопідпис дає лише «Unknown publisher», для публікації потрібен OV/EV.
- `scripts/build_release.ps1`: `SHA256SUMS.txt` тепер генерується для **всіх** файлів каталогу релізу (exe, zip, BUILD-INFO, файли в підтеках), а не лише для двох бінарників.
- CI: додано `ruff` (E9/F63/F7/F82), `bandit -lll`, `pip-audit` для обох requirements, `lint_csp.py`, перевірку i18n, `test_assets`, `test_recovery_codes`, `test_all_smoke`.
- Виправлено реальні знахідки з ruff: `_secrets` → `secrets` у генерації 2FA recovery-кодів (було `NameError` — генерація падала), `u32` використовувався до присвоєння в `desktop.py`/`ledger_client.py`, зайвий `globals()`-guard у `_bot_taobao`; SHA-1 для ETag/дедупу листів позначено `usedforsecurity=False`.
- Гігієна: прибрано 36 байт-дублікатів демо-скріншотів (аліаси), `.dockerignore` розширено, CSP smoke-JSON і `shots/` — у `.gitignore`.
- `Ledger-Plus`: дерево синхронізовано з `Ledger` (код, доки, ассети, тести, scripts/csp — ідентичні); `LedgerPlus.exe` потребує перебілду.

## v1.66.65 — актуальні демо-скріншоти, лого й текст
- Перегенеровано скріншоти демо з поточного UI: `docs/demo/{uk,en,ru}` (25 файлів × 3 мови) і `docs/img` (8 файлів для TUTORIAL.md; додано відсутній `05-platform-select.png`).
- Сторінка `/demo`: актуальний логотип Ledger замість старого трикутника; FunPay описано як імпорт за cookie (а не «токен»); додано рядок про автоматичну конвертацію €/$/₽ → USD.
- `tests/test_icons.py`: перевіряє, що сервер віддає іконки/лого з `assets/` (19 URL, manifest, посилання з UI) — 21/21.
- `scripts/demo_shots.py`: генератор демо-скріншотів (3 мови) і скріншотів туторіалу.

## v1.66.64 — FunPay: валюти €/$/₽ і статус «Оплачен»
- Замовлення FunPay зі статусом «Оплачен»/«Оплачено» більше не відкидаються при імпорті через cookie (раніше мовчки губились — фільтр знав лише «сплач/paid/заверш/викон/выполн»).
- Валюта замовлення тепер зберігається в черзі; у P&L/ELDORADO сума конвертується в USD за курсом (кеш 6 год: open.er-api.com → frankfurter.app), оригінал лишається в `origPrice`/`origCurrency`.
- Черга замовлень і картка каналу показують суму в рідній валюті (₽ / € / $), а не завжди `$`.
- Якщо курсу немає (немає інтернету) — застосунок просить ввести суму в USD замість збереження неправильних даних.
- Тести: `tests/test_funpay_import.py` (10 перевірок), `tests/test_mail_fx.py` (19: API + UI, ₽/€/$).

## v1.66.63 — сторінки помилок на Python 3.12
- `send_error` пише відповідь напряму в `wfile`: на Python 3.12 (прод) попередня версія через `_send`/`send_response` втрачала заголовки й віддавала саме лише тіло (перевірено на VPS: `GARBAGE` → 30 байт без статус-рядка). Тепер 400/505/501 — один статус-рядок + security-заголовки, перевірено там же.

## v1.66.62 — хотфікс після незалежного ревʼю
- `send_error`: запити, які не розпарсились (400/414/431/505), більше не дають подвійної відповіді — `_is_https()` не падає, коли `self.headers` ще не існує.
- Імпорт бекапу: ліміти (80 МБ сумарно, 40 МБ на файл) перевіряються **до** читання `manifest.json`; 45 МБ manifest у 46 КБ файлі раніше розпаковувався (1.15 ГБ RSS), тепер відмова за 0.00 с.
- Ліміт зʼєднань: 128 загальних + 24 на IP (`GT_MAX_CONN`, `GT_MAX_CONN_IP`), замість тихого закриття — `503` JSON. Раніше 48 idle-конектів давали повний простій.
- CSRF: запит із валідним токеном, але без `Sec-Fetch-Site`, більше не відхиляється (старі WebView/проксі).
- Cross-site guard: додано `same-site` (сусідні піддомени); `/api/health` у винятках, щоб не ламати uptime-монітори.
- `/api/backup/inspect`: якщо розмір порахувати не вдалось — відмова (fail-closed), а не «0 і пропускаємо».
- UI: «Експорт усіх даних» спершу робить бекап (створює ключ), потім віддає файл — замість сирого 409 у свіжій інсталяції.
- CSRF: `_origin_ok()` тепер відхиляє `Sec-Fetch-Site: cross-site/same-site`, а запит із cookie-сесією без `Origin` мусить нести токен (раніше такий запит проходив без перевірки).
- Будь-який `GET /api/*` із чужого сайту → 403: закриває GET-мутації (`?refresh=1` для курсу/каналів/офферів, `/api/backup/export`, `/api/taobao/agent-config`).
- `/api/logout`: глобальний відклик сесій лише власнику; учасник команди очищає тільки свою cookie (раніше viewer міг викинути власника з усіх пристроїв).
- `/api/backup/inspect`: ліміт 80 МБ на РОЗПАКОВАНИЙ розмір (zip-бомба).
- Стандартні сторінки помилок (501 unsupported method, 400 malformed) тепер ідуть через `_send` і несуть security-заголовки.
- `do_HEAD` перевіряє Host (як GET/POST) і логує винятки; прибрано подвійний лог із хибною міткою `POST`.
- `/api/report/export`: `Content-Disposition` санітизує `month`.
- `ui.py`: рядок, що збігається з токеном (`@el`, `@event`, `@value`, `@checked`), більше не інтерпретується як токен — явний маркер `{tok:"@value"}`; дані користувача (назва гри `@checked`) доходять як рядок.
- `smoke_csp.py`: типовий порт 18880 замість 18766; тести не пишуть у OneDrive-бекапи (`GT_CLOUD_DIR`/`GT_NO_BACKUP`).
- Додано перевірки в `test_nav_csp.py`: літеральні токени, `{tok:@el}`, стан навігації.
- Навігація: шість місць шукали вкладку через `getAttribute('onclick')` — після CSP-рефакторингу атрибута немає, тому мобільна навігація, банер «Нове замовлення», палітра команд, «продати зі складу», чернетка з пошти й стан кнопки 2FA тихо не працювали.
- `data-<event>-args`: аргументи на кожну подію; `cmdkInput` більше не має дубльованого `data-args` — Enter у палітрі знову запускає команду.
- `mobileSel` отримав `data-change` (QR перемальовується при зміні посилання).
- `_send()`: nonce підставляється лише для `text/html` — раніше рядок `__CSP_NONCE__` у назві угоди, CSV чи `.md` переписувався на nonce і зберігався назад у файли.
- Захист: `src` у P&L проходить whitelist `[A-Za-z0-9_-]{1,32}` (HTML-інʼєкція через `data-key`), `safeColor()` для кольорів постачальників, `safeLinkUrl()` для посилань каталогу.
- `_BoundedHTTPServer`: стеля одночасних зʼєднань (`GT_MAX_CONN`, типово 48) — раніше 40 idle-конектів давали 55 потоків.
- `GET /api/backup/export` більше не створює `backup_password`; cross-site запит (`Sec-Fetch-Site`) → 403.
- `GT_CLOUD_DIR` / `GT_NO_BACKUP`: тестові інстанси не пишуть у реальну OneDrive-папку бекапів; startup-guard на відсутній nonce-плейсхолдер.
- Кнопка «Друк / PDF» у попапі звіту знову працює (обробник підписується з opener-а).
- Тест `scripts/csp/test_nav_csp.py`: перевіряє стан (активна вкладка, палітра, QR), а не лише відсутність винятків.
- `script-src 'self' 'nonce-<random>'`: 283 inline-обробники `on*` прибрано, події делегуються через `data-act` + реєстр `ACTS` (0 inline лишилось).
- Динамічні списки будують атрибути через `actAttr()` (JSON + HTML-екранування) — жодного `eval`/`new Function`.
- Nonce на кожну HTML-відповідь: 6 inline-скриптів дашборда, сторінка входу і `docs/DEMO.html`; inline-обробники входу переведено на `addEventListener`.
- `style-src 'unsafe-inline'` лишається (inline-стилі — не XSS-вектор).
- Додано guard-скрипти: `scripts/csp/lint_csp.py`, `smoke_csp.py`, `test_login_csp.py`, `test_actions_csp.py`.

## v1.66.57 — slower supplier scans
- Direct supplier requests slowed from 13s to 25s+ jitter; page delay 4–5.5s; 15s between suppliers.
- Designed to stay under Shopify rate limits and preserve ScraperAPI daily quota.

## v1.66.56 — supplier completeness fix
- A failed later supplier page (HTTP 429 / ScraperAPI limit) no longer marks the rest of that supplier's catalogue as gone.
- Restored 254 GenshinAccount products wrongly marked gone on 2026-11-28.
- Supplier totals now include stale/gone items correctly; partial scans keep the last good cache.

## v1.66.55 — deep links and desktop integrations
- ledger:// protocol registration and deep links (new deal, orders, channels, settings).
- Native File/View/Help menu and mini Today widget.
- Tray actions, hotkeys, drag-and-drop, update check.

## v1.66.53 — desktop shell polish
- Drag-and-drop .zip/.enc backup or .csv onto the window.
- Tray actions, native-title/tray order count, launch-with-Windows toggle, update check.
- Ctrl+Alt+L opens window; Ctrl+Alt+N starts a new deal.

## v1.66.51 — desktop shell
- Tray menu actions: add deal, orders, channels, check updates, start with Windows.
- New-order count in the native title and tray tooltip.
- Ctrl+Alt+L opens the window; Ctrl+Alt+N starts a new deal.
- Clean-start launcher for first-run testing.

## v1.66.50 — UX polish and localization
- First deal form simplified: advanced fields behind "More options", inline validation, no silent negative-profit save.
- Language no longer changes currency; stale Settings pointers fixed; Always online gets a short explanation.
- Channel/login errors return stable error codes and are localized in UA/EN/RU.
- Mobile bottom-nav "Orders" label no longer clipped.

## v1.66.49 — demo screenshots and back navigation
- Public demo/screenshot gallery rebuilt from the new Settings islands, three languages.
- Added a visible localized Back button (works on mobile).
- Updated cookie-guide logo and demo descriptions.

## v1.66.48 — final QA fixes
- Recovery email field in Settings → Security; backup restore keeps Always-online/price targets.
- SSRF redirect guard, 2FA/logout-all session revocation.
- Desktop window geometry clamped; no off-screen launch.
- Localized login page (forgot password, 2FA/recovery placeholder).
- Updated public demo/docs, cookie-guide logo.

## v1.66.47 — post-audit fixes
- Recovery email can be configured in Settings → Security; recovery no longer requires hand-editing secrets.
- Backup restore keeps Always-online configuration and price targets.
- SSRF redirect guard uses the safe opener; enabling 2FA and logout-all revoke sessions correctly.
- Desktop windows clamp off-screen/minimized geometry; no more invisible window at -32000.
- Updated public docs/demo and fixed the cookie-guide logo.

## v1.66.45 — expressive settings links
- Replaced plain community links with larger colour-coded buttons: Telegram, Discord, Email and Screenshots.

## v1.66.44 — settings cleanup
- Removed the unscannable QR/community island from Settings; replaced it with a compact always-visible link row (Telegram, Discord, email, screenshots).
- Removed legacy duplicate contact panel; settings keep the collapsible islands.

## v1.66.43 — settings islands and one-click Always online
- Settings are grouped into six visible sections of collapsible "island" cards with short hints; nothing is hidden behind one category dropdown.
- The community/contact strip is compact and always visible at the top of Settings.
- Always online is a one-click 24/7 toggle with status and last check; UTC/time fields removed.
- Keyboard-accessible tabs, dialogs and island headers; mobile More navigation.

## v1.66.42 — reproducible builds, accessibility and documented residual risks
- Windows release builds are reproducible: `scripts/build_release.ps1` pins Python 3.14.2 + PyInstaller 6.22.3 and the exact dependency versions from `scripts/build-requirements.txt`, builds both exes with a fixed PyInstaller command, refuses to build when `APP_VERSION` and `version_info*.txt` disagree, asserts that no Qt payload is inside the archives, signs when `LEDGER_SIGN_PFX`/`LEDGER_SIGN_PASS` are set, and emits `SHA256SUMS.txt` + `BUILD-INFO.txt`.
- PyQt5, PySide6 and Qt are no longer bundled. They were pulled in by pywebview's optional Qt backend; the app never imports PyQt5 and uses WebView2 on Windows. Local test builds shrank from 77.6 MB to 44.8 MB (Ledger.exe) and from 68.6 MB to 34.7 MB (LedgerPlus.exe).
- `THIRD-PARTY-NOTICES.md` documents the version and licence of every bundled component, the CDN scripts and the font, and records that PyQt5/Qt are excluded. v1.66.41 and older exes still contain them — do not redistribute those binaries, rebuild instead.
- Dashboard: Chart.js 4.4.1 and SheetJS 0.18.5 are pinned with SHA-384 SRI, both hashes verified against cdnjs on 2026-11-27. The Manrope font is still loaded from Google Fonts and cannot be SRI-pinned.
- Accessibility: navigation tabs are keyboard-operable tab/tablist controls (Enter/Space activate, arrow keys and Home/End move, `aria-selected`, tabindex, labels, visible focus rings); dialogs get `role=dialog`, `aria-modal` and title references, move focus to the first control, trap Tab, close on Escape and restore focus; settings and deal inputs have programmatic labels; the mobile bottom bar has a More menu for secondary sections.
- Email recovery code is now 8 digits instead of 6 (10^8 space). The 10-minute TTL and rate limits are unchanged, and confirm attempts are counted separately so a valid code is never locked by earlier failures.
- Backup export strips team invite tokens from `.gt_team.json` and omits `.gt_audit.json` (client IPs); the export response states what is not included, so a backup cannot be reused as live invite links.
- Carried from v1.66.41 (no behaviour changes in this release): post-audit security fixes, including the Ledger+ proxy CSRF/cookie/config validation fixes.
- Docs: README / DEPLOY / VERSIONS / CHANGELOG and `docs/update-16642-*.md` refreshed; residual risks documented honestly (CDN runtime dependency, versions-not-hashes build pins, PyInstaller onefile extraction, self-signed certificate, EOL SheetJS 0.18.5).

## v1.66.41 — post-audit security and reliability fixes
- Fixed cold-start auth silently disabling on fresh installs.
- Fixed team roles (manager/viewer business access), backup export/restore completeness and atomicity, recovery lockout, update-version check, cache paths.
- Closed SSRF via supplier URLs, Taobao stored XSS, P&L CSV formula injection, NaN/Infinity persistence, license activation race.
- Hardened Ledger+ proxy CSRF/cookie handling and config URL validation; paid mode no longer granted by exe filename/env.
- Ops: stale signing-key/secret copies purged, local PC backup task fixed, R2 offsite run and monitor checks added.

## v1.66.29 — translations and mobile money columns
- Channels cards, supplier comparison and Eldorado notes are localized in UA/EN/RU.
- Mobile tables keep date/amount/profit columns and scroll horizontally instead of hiding money.

## v1.66.28 — security hardening
- Fixed `/docs/` path traversal (realpath containment + extension allowlist).
- Owner-only gate for auth, secrets, demo, Gmail/Telegram, supplier add, agent config, diagnostics and backups.
- Removed the default password; local no-auth mode still starts, public auth mode fails closed without a password.
- Escaped supplier names in catalog cards.

## v1.66.27 — Eldorado always online
- Eldorado is included in always-online via official Seller API credentials (client ID/secret), with token refresh every 5 minutes and honest status.

## v1.66.26 — polished always-online widgets
- Always-online blocks use a switch, compact time inputs, status dot and refresh pill instead of the raw checkbox/fields.

## v1.66.25 — always online for ZeusX and FunPay
- Channels cards get an “Always online” toggle with a daily time window, server-side activity keepalive, and a real status (online / scheduled / off / error + last check).
- Eldorado has no public API, so it stays accounting-only.

## v1.66.23 — contact email
- Contact panel and pricing page use ledgeros.gg@gmail.com; docs and tests updated.

## v1.66.22 — catalog tab and supplier cache fixes
- Settings panels are now inside the Setup tab again; they no longer appear under Catalog/other tabs.
- Supplier refresh refuses to wipe the cache when no suppliers are configured (restores the lost list from cache/settings).

## v1.66.21 — community links in the app
- Header now has branded Telegram and Discord buttons (icons + labels; icons only on phones).
- Contact panel, login page and pricing CTA link to both the Telegram channel and Discord server.
- Discord server hardened: verification level Medium, explicit content filter All Members, Server Hub removed.

## v1.66.20 — pricing Telegram link fix
- Fixed `/pricing` 500 after replacing the personal Telegram handle with the channel; CTA now points to https://t.me/ledger_os.
- Ledger OS channel links in dashboard header, contact panel, login page and docs.

## v1.66.19 — Telegram channel links
- Added Ledger OS Telegram channel (https://t.me/ledger_os) to the dashboard header, login page and pricing CTA.
- Replaced the old personal Telegram contact with the channel in app, pricing, demo and docs.

## v1.66.18 — per-IP login limit behind proxy
- Rate limiting and auth logs use `X-Forwarded-For` when behind Caddy, so one client cannot block everyone.
- Infra: 8765 collector endpoint restricted by UFW to the agent IP; Caddy access logging disabled for 8765 (collector token no longer written to disk); prior log truncated.

## v1.66.17 — tablet table scroll
- Tables now scroll horizontally on ≤860px too, so the hosted Channels “recent sales” table is fully reachable at 768px.

## v1.66.16 — responsive tables and catalog cards
- Catalog card action buttons wrap instead of overflowing on phones.
- Tables scroll horizontally inside panels on ≤640px (Channels/ZeusX tables no longer clip).
- Tabs wrap on tablets ≤860px so Inventory/Analytics/Ledger+/Settings stay visible.

## v1.66.15 — security fixes from multi-agent audit
- Fixed reflected XSS in `/admin/revoke` (invalid token now 403; redirect token URL-encoded).
- Login form now honours rate limiting; removed `GT_AUTH_NO_LIMIT` on the VPS.
- `HEAD` supported; single `charset` in Content-Type; settings PII masked for non-owner roles; hosted `/api/license/status` reports plan `plus` consistently; license activation preserves server error text; startup banner no longer says “no password” when auth is on.
- CI runs `tests/verify_auth.py`; `tests/test_license.py` standalone.

## v1.66.14 — collector token auth fix
- Fixed `_role_gate` blocking `X-GT-TOKEN` requests with 401 on password-protected instances; Taobao collector now works on hosted Ledger+ again (verify_auth 14/14).
- CI runs `tests/verify_auth.py`; `tests/test_license.py` runs standalone without pytest.

## v1.66.13 — orders header wraps on mobile
- Panel header controls now wrap (`flex-wrap`) so “звук”, “авто в P&L”, Demo and Refresh stay visible on narrow screens.

## v1.66.12 — clean console in free edition
- `/api/team` returns 200 with `ok:false` when the team plan is missing, instead of 402, so the free dashboard no longer logs a failed network request.

## v1.66.11 — mobile layout fixes
- No horizontal page scroll on phones (body/wrapper overflow guard).
- Mobile navigation tabs wrap into rows instead of a clipped horizontal strip; all labels visible.
- Tested at 360/390/768 px across all 11 tabs.

## v1.66.10 — icon fills the tile
- Shield mark enlarged to ~70% of the tile (like other iOS apps) and the green plus badge reduced to r8.5.
- iOS 96% scale, maskable 68%; validated 0 clipped pixels against iOS squircle and Android circle masks.

## v1.66.9 — balanced plus badge
- Badge radius set to 10.5 (between the clipped 14 and the too-small 8.5), moved to (46,46); iOS 180 at 86% scale, maskable at 72%.
- Validated: 0 clipped pixels against iOS squircle and Android circle masks.

## v1.66.8 — smaller Ledger+ badge
- Redesigned Ledger+ mark: the green plus badge is smaller and moved inward; content stays within 80% of the canvas on iOS and inside the Android maskable safe circle.
- New full-bleed SVG/PNG/ICO assets; iOS 180 at 85%, PWA any 85%, maskable 70%.

## v1.66.7 — icon safe areas
- iOS apple-touch icon at 75% logo size (no clipping under the squircle mask).
- PWA manifest now has separate `any` (80%) and `maskable` (55%, inside the Android 80% safe circle) icons.
- Removed the residual outer border from generated icons; validated against iOS squircle and Android circle masks.

## v1.66.6 — QR visibly regenerates
- Mobile access refresh now adds a version parameter to the encoded URL, so the QR image itself changes on every click (previously the same URL produced an identical QR).

## v1.66.5 — visible mobile QR refresh
- Mobile access refresh now reloads the QR image (cache-busted), shows “Updated HH:MM:SS” and a toast, so it is obvious the button works.
- LedgerPlus rebuilt with the same UI translations.

## v1.66.4 — missing translations for mobile/desktop panels
- Added UA/EN/RU strings for Mobile access, App window and Quick start; the refresh button no longer shows the raw `mobile.refresh` key and still regenerates the QR.

## v1.66.3 — single instance and login favicon
- Desktop app is single-instance: a second launch focuses the existing window instead of opening another copy (important when the first is hidden in the tray).
- Login page now declares PNG favicons and apple-touch-icon (Safari does not use SVG favicons, so the tab showed a globe before login).

## v1.66.2 — desktop startup fix
- Fixed `create_window() got an unexpected keyword argument 'win_x'`: width/height are passed at creation, x/y are applied after the GUI starts.

## v1.66.1 — stable icon URLs
- Favicons/PWA icons now use versioned paths (`/app-icon-32-v5.png`, `/app-icon-180-v5.png`, `/app-icon-v5.svg`, `/favicon-v5.ico`) so Safari/Chrome fetch a fresh URL instead of a cached failure.
- Versioned SVG served as `image/svg+xml`.

## v1.66.0 — desktop quick wins and Safari icons
- Safari/favicon aliases (`/favicon-32x32.png`, `/favicon-16x16.png`, `/apple-touch-icon-precomposed.png`, `/apple-touch-icon-180x180.png`) are public and served for the current edition.
- Overview shows a quick-start card when there are no deals (add deal / connect channel / import orders / demo order).
- Compact mode in Settings → Window (denser panels and tables).
- Ctrl/Cmd+K command palette to jump to any tab.
- Window size/position is remembered between launches for both editions.

## v1.65.0 — close to tray for both editions
- Free Ledger now has a tray icon and the same close-to-tray behavior as Ledger+.
- New desktop setting “Close to tray instead of exiting” (Settings → Window), persisted in `desktop.json` next to the exe.
- Closing via X hides the window when the setting is on; full exit is available from the tray menu. If the tray failed to start, closing exits normally.

## v1.64.0 — full-bleed iOS/Android icons
- Apple touch icon and PWA icons are now full-bleed 180/192/512 with the logo scaled up; no transparent corners or empty padding.
- Icon/manifest URLs bumped to `?v=4`.

## v1.63.0 — language and currency are independent
- Changing the interface language no longer resets the display currency (UA + USD is now possible).
- Onboarding language buttons no longer overwrite the chosen currency.
- The currency selector keeps all 29 currencies in Settings; `currency_manual` stays set across language switches.

## v1.62.2 — mobile hint scope
- `GT_BIND` hint is shown only when the dashboard's own origin is localhost.

## v1.62.1 — LAN hint
- Mobile access shows LAN links only when the server is actually bound beyond 127.0.0.1 and explains `GT_BIND=0.0.0.0` otherwise.

## v1.62.0 — mobile access link and QR
- Settings → Mobile access: current public link and LAN links, copy button and a generated QR code.
- `/api/mobile/info` returns origin/LAN URLs and auth state; `/api/mobile/qr?url=...` renders a PNG QR (qrcode + Pillow).
- QR is generated locally, no external service.

## v1.61.0 — green icons everywhere
- Ledger+ badge recolored from blue to the green UI accent across SVG, PNG (32/180/192/512/master) and ICO.
- Rebuilt Ledger and LedgerPlus so the exe, window and tray icons use the new asset.
- Favicon/manifest links cache-busted with `?v=3` and icon cache shortened to 60s.

## v1.60.1 — pricing polish
- Pricing page: separate “Plans” heading (no duplicate), “on request” defaults for empty payment fields.
- Demo screenshots refreshed for v1.60 (13 per language incl. pricing), CI workflow and license unit tests, audit update.

## v1.60.0 — client monitor
- Provisioned clients are checked every 5 minutes; Telegram alerts on down/recovered transitions.
- Hosting page shows down count and a “check all” action.

## v1.59.0 — client backups and public pricing
- Per-client backups to `/root/backups/<id>` (latest 7), daily loop and restore-latest with a safety copy of the current data dir.
- Public `/pricing?lang=uk|en|ru` landing with plans and payment details from settings.

## v1.58.0 — one-click client provisioning
- Provision a real client instance: app copy, data dir, random password, systemd unit, optional Caddy subdomain with validate/rollback, health check.
- Delete stops/removes the unit, Caddy block and optionally data.

## v1.57.0 — hosting clients panel
- `/hosting?token=...` client registry with plan, paid-until, health, days-left and expiring-in-7-days summary.

## v1.56.0 — team seats
- One-time invite links `/join?token=...` with owner/manager/viewer roles; team API and panel in the Ledger+ tab.

## v1.55.0 — Telegram Stars and admin panel
- `/buy` and `/buy team` Stars invoices; successful payment auto-generates a one-device key.
- `/admin?token=...` keys, bindings, revocations and payments.

## v1.54.0 — one key, one instance
- Offline claim keys are bound to a single instance by the license server; second device gets 409; release/transfer and admin revoke.

## v1.53.0 — Ledger+ licenses
- Ed25519 license keys (`LDG.`/`TRIAL.`), activation page, plans ($7 Solo, $29 Team, $29 setup), auto-add gated to Ledger+.

## v1.52.0 — automation, vault, restock
- Auto-add priced orders to P&L/Eldorado (toggle), encrypted account vault with masked credentials, restock suggestions.
## v1.51.4 — polish pass

- Action log no longer shows raw `id=… title=… cost=…`: labels are localized and prices are formatted.
- Percentages, chart axes and thousands separators follow the selected locale (comma in UK/RU).
- Channels month total now uses the same conversion as Overview (no cent drift).
- Catalog empty state is shown once instead of four times.
- Theme picker shows the new split mark instead of the old letter L.
- Supplier status shows hours/days instead of “1659 min ago”.
- Inventory form fits on one row in RU; RU filter no longer wraps alone.
- Desktop launcher supports `GT_DESKTOP_MODE=local` for portable/offline launch without attaching to a running 8766.
- Release ZIP now contains only runtime files (no tests, Docker files or internal audit report).

## v1.51.3 — currency, RU and polish

- Currency is now consistent everywhere: overview, P&L totals, analytics cards/charts/table, inventory, balances and report use the selected currency and its own rate; USD no longer multiplies by the UAH rate.
- Catalog and Plan no longer can stay on “loading” forever: the supplier request aborts the previous one and always renders a result.
- RU localization closed: 294 missing TR_RU entries (server/token labels, status texts, toasts), plus demo orders, 2FA, diagnostics and update-check are localized for EN/RU.
- Demo order body is generated in the current UI language instead of always Ukrainian.
- Money formatting adds thousands separators; long stat values no longer wrap the sign onto a second line.
- exe now carries a Windows version resource (FileVersion 1.51.3.0, ProductName Ledger).
- Screenshots refreshed for all 3 languages (10 screens + appearance block).

## v1.51.2 — audit fixes

- Currency: no more repeated conversion for $-symbol currencies (C$ / A$ / NZ$ …); text stays stable instead of C$ → CC$ → CCC$.
- Security: a public bind without a password now refuses to expose the dashboard and listens on 127.0.0.1 only; GT_ALLOW_OPEN=1 overrides for a trusted LAN. Docker publishes on 127.0.0.1 by default.
- Branding: legacy /favicon.ico, /favicon-32.png, /apple-touch-icon.png, /icon-192.png, /icon-512.png, /icon.svg and /ledger.svg now serve the new mark; the desktop window icon uses ledger-plus.ico; ICO files contain 16–256 px frames; unreferenced AcctTrack/old-icon assets removed.
- Ledger+: the header uses the plain mark and a text “+”, so the icon badge and the wordmark no longer show two pluses.
- i18n: 2FA panel, diagnostics block and update-check are translated to EN/RU; inventory cost labels say USD instead of $.
- Analytics: chart legend, axis, tooltips and the platform table use the selected currency and symbol.
- Tests: verify_auth and api_smoke updated for the Ledger brand and 1.51.2.

## v1.51.1 — readable Ledger+ badge

- The green dot was the plus badge: its arms were too thin and disappeared at 32–53 px.
- It is now a larger badge with a bold plus, in the app accent gradient (indigo → cyan).
- The “+” next to the wordmark is now a plain accent character that follows the theme, so it does not duplicate the badge inside the icon.

## v1.51.0 — new mark and cleaner header

- New monochrome mark: a metal tile split by a diagonal blade (no letter, no gold, no LoL resemblance).
- Ledger+ uses the same mark with a green plus badge.
- The mark is larger in the header (50 px instead of 36 px) and the wordmark is bigger.
- Font size controls moved out of every page header into Settings → Interface theme → Font size (with a reset button).
- New favicon, PWA icons, tray icon and exe icon built from the same geometry.

## v1.50.0 — full free-version audit

- Audited the free Ledger UI end to end: 201 visible controls clicked, all links checked, downloads verified.
- Fixed the “Вставити cookie” button on the mail page: the inline handler had a broken quote and threw “Invalid or unexpected token”.
- 2FA setup is disabled with a hint when no login password is set (instead of returning 400).
- Encrypted backup export now works out of the box: the cryptography package is bundled into the desktop build; export/import round-trip verified.
- Verified imports: P&L CSV, Eldorado CSV, payout CSV, generic CSV, ZIP backup and encrypted .enc backup — all add or restore records.
- Verified destructive actions: clear deals, clear mail queue, disconnect cookies, erase data.
- Release notes and audit report updated with the exact results.

## v1.49.1 — working demo link and honest token checks

- “Screenshots” button in the desktop app no longer opens a 404: the docs are bundled into the exe, and a missing demo page falls back to the GitHub gallery.
- Demo gallery images now match the v1.49 screenshot names (9/9 load, 0 broken).
- New “Check tokens” button performs a real FunPay / ZeusX / Gmail check and shows **active / expired / not set / check failed** instead of a green tick for a non-empty cookie.
- The diagnostics line no longer claims tokens are valid just because a value is stored.

## v1.49.0 — language, currency and desktop pass

- Language switching reloads the page, so no UA/EN/RU text is left over from the previous language.
- Replaced word-by-word translation (which produced “because of”, “with папки”, “Done к установке”) with exact string translation plus numeric patterns.
- Currency now follows the interface language: Ukrainian → ₴, English → $, Russian → ₽.
- The exchange-rate cache is stored per currency, so balances are no longer converted with the previous currency's rate.
- Fixed Russian plurals (“записей”), Sell-through / Hold / Payout CSV labels and the raw “keys=…” line in the audit log.
- Header no longer shows the stale “v5” next to the real version.
- New gold L monogram for Ledger and L+ badge for Ledger+; sharper 32–512 px icons and SVG.
- Ledger.exe attaches to a running local server or a remote one; LedgerPlus.exe connects to the hosted account without a login form (Basic auth proxy) and keeps the tray/notifications.
- README: Ledger vs Ledger+, desktop apps, current screenshots in Ukrainian, English and Russian.
- MIT copyright line now says “Ledger contributors”.

## v1.48.0 — icon content-type fix

- Fixed `/app-icon-*.png` UnboundLocalError when the icon exists.
- Rebuilt public desktop app.

## v1.47.0 — larger logo

- L mark fills more of the icon tile.
- Header mark 30px instead of 22px.
- Ledger+ plus badge larger and high-contrast.

## v1.46.0 — chosen Ledger mark

- Base Ledger icon: L monogram (variant 1).
- Ledger+ icon: same L with green plus badge.
- Updated header, favicon, PWA icons, desktop EXE and tray.

## v1.45.0 — Ledger and Ledger+ apps

- `Ledger.exe` — public app, no paid automation.
- `LedgerPlus.exe` — automation edition with Ledger+ badge.
- Both are native WebView2 apps with embedded server.

## v1.44.0 — one brand: Ledger and Ledger+

- Public product renamed to **Ledger** everywhere.
- Paid/automation instance shows **Ledger+** badge and window title.
- GitHub repository renamed to `ledger`; old links redirect.
- Desktop app rebuilt as Ledger+.

## v1.43.0 — desktop application

- Native Windows app `Ledger.exe` (WebView2 + embedded Python server).
- No browser tab and no PWA installation; data stored next to the exe.
- Fluid full-width layout.

## v1.42.0 — fluid layout

- Removed fixed 1560px content width; UI fills the window.
- Uses dynamic viewport height; no horizontal overflow.
- PWA window still uses browser-controlled size, but content adapts to any window.

## v1.41.0 — closable install dialog

- Fixed modal close: global close handler, backdrop click and Escape.
- Copy-link and download-shortcut handlers exposed globally for inline buttons.

## v1.40.0 — Opera install help

- Opera detected: install button opens a clear help dialog instead of a silent no-op.
- Fallback offers link copy and a Windows `.url` shortcut.
- PWA icons made public; early install prompt capture.

## v1.39.0 — reliable PWA prompt

- Early `beforeinstallprompt` capture in the page head.
- Install button uses the captured prompt even if it fired before app scripts.
- Public app icons so the manifest passes installability checks.

## v1.38.0 — working install button

- Install button explains the HTTPS requirement and opens the secure URL on HTTP.
- Added valid HTTPS endpoint `ledger.70-34-243-50.sslip.io`.
- PWA status shows installability and HTTPS hint.

## v1.37.0 — updated screenshots and demo fix

- `/demo?lang=...` is public and no longer returns 404 behind auth.
- Screenshots refreshed for all main screens in UA/EN/RU.
- Demo gallery adds Orders, Taobao and Backups/settings.
- `docs/` is included in release builds.

## v1.36.0 — more reply variants

- Ten reply variants per language.
- Removed platform names from replies and the generator hint.
- Regenerate cycles through different wording.

## v1.35.0 — reply generator

- Orders tab: three-language reply generator based on the order.
- Three rotating variants per language; copy button; regenerate without reload.
- Generated text is excluded from the global UI translator.

## v1.34.0 — update and backup translations

- Update panel, P&L backup and cloud backup fully localized UA/EN/RU.
- Removed English buttons (`Check`, `Run now`, `Restore-test`, `Save`) from translated UI.
- Auto-backup status follows the selected language.

## v1.33.1 — launcher paths

- Agent setup path updated to `launchers/install_taobao_agent.bat`.
- Launcher folder documented.

## v1.33.0 — organized repo

- Icons moved to `assets/`.
- Optional launchers moved to `launchers/`; root `start.bat` remains.
- Release and repository root no longer filled with icon and batch files.

## v1.32.0 — free/paid Taobao, form labels, console language

- Free Taobao page hides automation controls, data list and agent setup; paid keeps them.
- Marketplace calculator and deal form labels localized; amount labels no longer say $ when a deal currency is chosen.
- Console startup/status text follows the selected UI language (uk/en/ru).

## v1.31.0 — free/paid Taobao split and form labels

- Free Taobao page hides automation buttons, filters, data list and agent setup; paid keeps them.
- Marketplace table headers, names and notes localized UA/EN/RU.
- Deal form labels localized; removed misleading $ from amount labels; added currency/rate hint.

## v1.30.0 — human Taobao copy

- Rewritten Taobao hero and benefit copy in UA/EN/RU.
- Demo lot labels and badges localized.
- Demo stays in USD and is excluded from display conversion.

## v1.29.0 — demo currency and brand polish

- Taobao demo lots stay in USD and are excluded from the display-currency converter.
- Demo heading and note translated UA/EN/RU.
- Dynamic A/L icon and manifest; alert state clears when Orders opens.

## v1.28.0 — brand icons

- Dynamic app icon: L monogram for Ledger, L+ badge for Ledger+.
- Manifest, favicon, Apple touch icon and PWA icons use the active brand.
- Windows shortcut icon updated to the A mark.

## v1.27.0 — localization and alert cleanup

- Three-language labels for cashflow, import, supplier ROI, report, order banner and buttons.
- Dynamic tables re-render on language change.
- Opening Orders clears the alert banner and favicon/title animation.

## v1.26.0 — animated tab and custom app name

- All favicon links switch to the pulsing alert icon (32/svg/192).
- Tab title alternates `(N) 🔔 name`.
- Notification title uses configured app name; live instance set to Ledger.

## v1.25.0 — louder alert and animated tab

- Three-tone louder order sound with AudioContext resume.
- Animated favicon (pulsing green/amber ring) and alternating 🔔 title.
- Banner remains visible until Orders opened.

## v1.24.0 — visible order alert

- New-order banner with "Open" button; cannot be missed.
- Browser notification shows even when the tab is visible.
- Sound test button; demo plays a sound immediately on click.

## v1.23.0 — demo order

- Test order button in Orders; creates a clearly labelled demo order and triggers the new-order alert.
- Endpoint `/api/mail/demo` for testing notification flow.

## v1.22.0 — background order notifications

- Browser notification on new order when the tab is in background.
- Two-tone sound alert with a toggle.
- Enable-notifications button in Orders; permission status.

## v1.21.0 — unified totals and new-order alert

- P&L cards now show P&L + Eldorado combined; separate Eldorado row removed.
- New orders animate the header mark, show a favicon badge and title count.
- Mail queue auto-refreshes every 45 seconds.

## v1.20.0 — DPAPI backup password

- On Windows, the backup encryption password is protected with user DPAPI instead of plaintext.
- Existing backups and verification/restore use the protected secret transparently.
- Settings shows DPAPI protection status.

## v1.19.0 — restore test

- Encrypted backup is restored into a temp folder and parsed after creation.
- Status shows restore-test result and P&L count.
- Restore-test button in backup settings.

## v1.18.0 — backup integrity verification

- Encrypted backup is verified (manifest + sha256) immediately after creation.
- Settings shows last verification status and a "Verify" button.
- Verification endpoint checks the latest encrypted backup.

## v1.17.0 — backup restore preview

- Backup import validates the zip/encrypted archive before writing.
- Shows manifest created date, file count and P&L/Eldorado counts.
- Restore requires explicit confirmation after preview.

## v1.16.0 — encrypted automatic backups

- Optional AES-GCM encrypted backup on each scheduled run.
- Password stored in `.gt_secrets.json` (or `GT_BACKUP_PASSWORD`); never returned by API.
- Encrypted `.ledger.enc` files are copied to the cloud folder and pruned with retention.

## v1.15.0 — scheduled cloud backups

- Configurable backup interval (hours) and retention count.
- Automatic backup loop checks the schedule every 5 minutes.
- Settings shows last backup time/status and a "Backup now" button.
- Google Drive for desktop: set its folder as the cloud backup path.

## v1.14.0 — tax and cashflow in report

- Configurable tax rate in the monthly report.
- PDF shows cashflow hold/available/withdrawn, net profit tax base and estimated tax.
- Report loads automatically when Analytics opens.

## v1.13.0 — payout rules

- Configurable payout hold days per platform (G2G, Gameflip, PlayerAuctions, ZeusX, FunPay, Eldorado, other).
- New Hold gets an automatic Available date from the sale date + platform rule.
- Manual available date still overrides the rule.

## v1.12.0 — payout reconciliation

- Payout CSV matches open Hold/Available entries by order, then by platform + amount.
- Matched entries are marked withdrawn instead of creating duplicates.
- Unmatched payout rows are added as withdrawn.

## v1.11.0 — payout automation

- Cashflow entries support an available date; Hold auto-promotes to Available when the date arrives.
- Payout CSV import into cashflow.
- Cashflow table shows the available date.

## v1.10.0 — auto cashflow and PDF line items

- Imported sales create a linked cashflow Hold (saleId/order dedupe).
- Cashflow entries store saleId/order; repeated imports do not duplicate holds.
- PDF monthly report includes the deal list with date, title, platform, sale, fee, cost and profit.

## v1.9.1 — automatic cost matching on import

- CSV preview matches rows to in-stock inventory by title.
- Matched cost is used for profit; matched stock is marked sold after import.
- Unmatched rows are flagged with needsCost.

## v1.9.0 — sales import, cashflow, one-click targets

- CSV import for G2G/Gameflip/PlayerAuctions with preview and duplicate order filtering.
- Cashflow ledger: hold / available / withdrawn with totals and status controls.
- One-click target price from catalog rows.

## v1.8.0 — PDF report and marketplace fees

- Monthly report PDF via print dialog (no extra dependency).
- Gameflip added to marketplace fee calculator; G2G/PlayerAuctions fees wired into defaults.

## v1.7.0 — supplier ROI and agent setup

- Supplier ROI table: items, sold, cost, revenue, profit, ROI, sell-through, days.
- Taobao agent setup panel with server + token copy.
- One-click Windows installer `install_taobao_agent.bat` (Python check, Playwright, Chromium, config).

## v1.6.0 — PWA install and target prices

- Install Ledger as an app from Settings (Chrome/Android prompt, iOS instructions).
- Target prices: game/lot name + max USD, checked against supplier cache.
- Daily Telegram alert when a target is reached; enable Price-drop notifications.
- Paid Ledger hides the Taobao sales page; free release keeps it.

## v1.5.2 — Taobao sales page

- Taobao tab redesigned as an automation showcase.
- Benefit cards, demo lots with margin, CTA and collapsible technical setup.
- Demo preview labelled clearly; real lots appear after agent connection.

## v1.5.1 — order-to-draft

- Orders from mail have a "Draft" button.
- Draft pre-fills platform, title, price and matching stock cost.
- Saving the draft removes the order from the mail queue and marks linked stock sold.

## v1.5.0 — deal currency and stock aging

- Each deal now has its own currency and historical USD rate.
- Amounts are entered in the deal currency; storage/reporting normalize to USD.
- Deal rows show the original currency and amount.
- Inventory aging buckets: 7/30/60/90 days, frozen value, sell-through and average days to sell.
- Sold inventory records `sold_at`.

## v1.4.7 — currency hints

- Onboarding says both language and currency can be changed later.
- Settings explains that manual currency choice is not overridden by language.

## v1.4.6 — automatic exchange-rate refresh

- Selected-currency rate refreshes every 6 hours in the background.
- Stale rate is refreshed automatically on page load.
- Settings explains the 6-hour schedule and the manual refresh button.
- Manual currency choice is preserved when the UI language changes.

## v1.4.5 — currency follows language

- Switching UI language maps UA→UAH, EN→USD, RU→RUB when currency was not manually chosen.
- Manual currency selection now persists via `currency_manual` and is not overridden.
- Live backend now stores and returns currency.

## v1.4.4 — readable schedule settings

- Each schedule field now explains what it controls and what a safe value means.
- Added recommended defaults and units.
- Translated UA/EN/RU.

## v1.4.3 — audit log localization

- Action log headers, event names and empty state now follow UA/EN/RU.
- Switching language re-renders the audit table immediately.
- Added translations for login, logout-all and 2FA recovery events.

## v1.4.2 — onboarding language picks currency

- Ukrainian → UAH, English → USD, Russian → RUB.
- Manual currency choice wins over later language clicks.

## v1.4.1 — currency applied to displayed amounts

### Fixed
- Selecting a currency now converts displayed amounts across the dashboard, deals, analytics, inventory and channels.
- Currency switch reloads the page, so values are not double-converted.
- Form inputs remain in USD; a note explains that display is in the selected currency.

## v1.4.0 — recovery, devices, updates, encryption

### Added
- 2FA recovery codes (one-time, hashed at rest).
- Logout from all devices (device token version bump).
- In-app update checker against the latest GitHub release.
- Password-encrypted backup export (.ledger.enc, AES-GCM + PBKDF2).
- Encrypted backup import with password.
- Currency selection on the first onboarding screen with 29 popular currencies.
- Currency changes are applied everywhere and can be changed later in Settings.

### Changed
- Exchange-rate fallback: Frankfurter, then open.er-api; NBU for UAH.

## v1.3.2 — Ledger icon and PWA branding

### Changed
- New **Ledger** icon: white L, green ledger lines and underline.
- Manifest name: **Ledger — Game Account Tracker**, short name **Ledger**.
- New cache-busted icon URLs: `ledger-192.png`, `ledger-512.png`, `ledger.svg`, `ledger-touch.png`.
- Browser title and iOS app title: **Ledger**.
- PWA notifications use the Ledger icon.

### Note
- Android/iPhone cache the home-screen icon. Remove the old shortcut and add the site again to see the new icon.

## v1.3.1 — mobile view

### Added
- Mobile bottom navigation: Overview, Deals, Orders, Inventory, Analytics.
- Sticky horizontal tab strip on phones; active tab stays in sync.
- Touch-friendly controls: 40–42 px inputs and buttons, 36 px row actions.
- Responsive forms, fee/discount panels and tables.
- Safe-area padding for iPhone/Android.

### Fixed
- Mobile tables no longer force the whole page wider than the screen.

## v1.3.0 — audit log, 2FA, dead-stock alerts

### Added
- **Action log**: last 500 changes to deals, Eldorado, stock, settings and 2FA, visible in Settings.
- **Two-factor login (TOTP)**: 6-digit code from Google Authenticator / Aegis / 1Password.
- 2FA setup, enable and disable in Settings; Basic auth cannot bypass it.
- **Dead-stock alert**: Telegram notification for in-stock items older than 30 days, with 60/90-day counts and frozen value.
- New Telegram switch: "Мертвий склад (30+ днів)".

## v1.2.0 — platform profitability

### Added
- Analytics now shows **profit by platform**: deals, revenue, fees, expenses, net profit and net %.
- Platform totals respect the current platform and period filter.
- Eldorado is included from its own ledger.

### Fixed
- Analytics, game table and month-over-month comparison now use **net profit** (after other expenses), not after-fee profit.
- Summary totals no longer overstate profit when a deal has other expenses.

## v1.1.2 — bulk commission

### Added
- **Bulk commission**: apply one percentage to every deal in the current filter.
- Works for both P&L deals and Eldorado sales.
- Recalculates fee, after-fee and net profit; other expenses are untouched.
- Confirmation shows the percentage and the number of deals.

## v1.1.1 — default fee profiles

### Added
- Settings → **Default marketplace fees**: FunPay, Eldorado, Other.
- **Game overrides**: one line per game, e.g. "GTA 5 | eldorado | 30".
- New deals use the saved profile automatically; a title match applies the game override.
- Custom commission still overrides the profile for a specific deal.
- Profiles are saved in settings and survive restart.

## v1.1.0 — stock-linked sales and net profit

### Added
- **Sell from stock**: the 💰 button on an inventory item opens the deal form with the title and cost pre-filled.
- After saving the deal, the inventory item is marked **sold** automatically.
- **Other expenses** field on every deal: withdrawals, refunds, promotion, intermediaries.
- **Net profit** = after-fee profit minus other expenses.
- A separate **Expenses** summary card and per-deal expense row.
- Expenses are included in analytics, monthly report, CSV and Excel exports.

### Fixed
- Totals, margin, report and exports no longer stop at the marketplace fee; they show the real net result.

## v1.0.4 — persisted ZeusX tier

### Fixed
- The selected ZeusX seller tier is now saved and restored after a page refresh.
- It is stored in `gt_settings.json` as `zeusx_tier` and mirrored in localStorage for instant restore.
- Gold, Silver, Platinum and Vibranium no longer fall back to Iron 10% after reload.
- The custom fee field still overrides the tier preset for a specific deal.

## v1.0.3 — exact ZeusX tier table

### Changed
- ZeusX tiers are now the official six-step table: Iron 10%, Bronze 9%, Silver 8%, Gold 7%, Platinum 6%, Vibranium 5%.
- Tier criteria are shown in the selector: $300 / $1,000 / $10,000 / $100,000 / invitation.
- ZeusX withdrawal cost is reflected as 1.5% + $3 in the marketplace comparison note; the sales fee remains 5–10% by tier.
- The old approximate "Diamond" tier was removed; the correct top tier is **Vibranium**.

## v1.0.2 — real marketplace fees and ZeusX tiers

### Added
- **Real defaults**: FunPay 10% (section-dependent), ZeusX 10% on the starting Iron tier, Eldorado 10% for accounts.
- **ZeusX seller tier selector**: Iron 10%, Bronze 9%, Silver 8%, Gold 7%, Platinum 6%, Diamond 5%.
- The exact ZeusX rate can differ by account; the tier preset is only a starting point, and the custom fee field still overrides it.
- Per-deal `feePct` and custom "Other" fees remain from v1.0.1.

### Changed
- Plan/calculator hints now say ZeusX is 5–10% by tier, not a fixed 9.5%.
- Market comparison notes explain that FunPay depends on the section and ZeusX depends on the seller tier.

### Fixed
- Existing records keep their historical fee; only new records use the updated defaults.

## v1.0.1 — custom marketplace fees

### Added
- **Per-deal commission**: every P&L record stores its own fee percentage, so historical deals keep the rate they were entered with.
- **Editable fee in the add form**: changing the marketplace pre-fills its default, but the user can override it before saving.
- **Editable fee when editing a deal**: existing deals can be corrected without deleting and re-adding them.
- **Custom "Other" fee**: any percentage from 0% to 100% for non-standard marketplaces.
- **CSV import**: optional `fee` / `feePct` / `afterFee` columns are recognised; `9.5` and `9.5%` are both accepted.
- Defaults still come from `PLATFORM_FEES`, but they are no longer hard-coded into reports or totals.

### Fixed
- Marketplace fees are now read from the record instead of the global default, so changing a default no longer rewrites history.
- Old records without `feePct` recover their rate from `afterFee` on save.
- P&L totals, monthly report, analytics, CSV/Excel exports, and row cards all use the per-record fee.

## v1.0.0 — first public release

First stable public release of Ledger: manual bookkeeping by default, tokens optional.

### Added
- **Deals / P&L**: buy and sell prices, marketplace fee, net profit, filters, search, bulk rename, CSV and Excel export.
- **Inventory**: purchased accounts, statuses (in stock / sold / written off), account data, dead-stock warning, CSV.
- **Channels**: Eldorado manual ledger, FunPay (`golden_key`), ZeusX (`access_token`), fee comparison and balances.
- **Orders from mail**: Gmail IMAP → queue → one-click P&L or Eldorado entry.
- **Analytics**: monthly profit, top games, margin, 30-day chart, month-over-month comparison, monthly report and CSV.
- **Catalog**: Shopify `products.json`, price history, cheaper-elsewhere comparison, lot calculator.
- **Buy plan**: supplier price vs. the median of your own sales.
- **Backups**: snapshots before writes, ZIP export/import, optional cloud copy, restore for all supported snapshot types.
- **Diagnostics**: version, uptime, record counts, file sizes, token status.
- **Demo data**: 20 deals + 4 inventory items with one click.
- **Onboarding**: language → name/theme → optional channel tokens.
- **3 languages** (Ukrainian, English, Russian), **5 themes**.
- **Docker** and Windows launcher.
- **Admin login** with optional password, CSRF protection, HTTPS certificate fields.
- **English README** with installation, configuration, and troubleshooting.

### Fixed in this release
- Monthly report no longer counts the purchase cost as a marketplace fee or subtracts it twice.
- All Settings actions work: diagnostics, demo load/clear, CSV import, supplier add, password enable/disable.
- Password status and validation are consistent (minimum 8 characters).
- CSRF token is refreshed after a password change or restart.
- Cookies and Telegram/Gmail credentials can be disconnected.
- Backup types are labeled correctly and restore works for settings, P&L, Eldorado, mail, and inventory snapshots.
- Catalog no longer shows "no suppliers" when cached products exist; sale discount no longer renders as `undefined`.
- Deal/Eldorado deletion asks for confirmation; editing a deal no longer duplicates the channel icon.
- Full English/Russian localization for dynamic UI, toasts, dialogs, reports, and CSV/Excel exports.
- Mobile layout for Channels, Taobao status, and navigation.

### Known limitations
- FunPay/ZeusX/Gmail/Telegram require your own credentials and were validated without live tokens.
- Eldorado has no public API; use manual entry or mail.
- Taobao live collection needs the optional Playwright collector and may be blocked by Taobao.
- Chart.js and SheetJS are loaded from cdnjs for charts and Excel export.

### License
MIT.
