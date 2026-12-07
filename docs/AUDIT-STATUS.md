# Audit status (Ревізія безпеки та коду Ledger)

Станом на 2026-12-02.

| ID | Статус | Примітка |
|---|---|---|
| AUTH-01 | fixed | /api/inventory/match → _inv_public |
| AUTH-02 | fixed | IP key unify, XFF trust flag, step-up limit, recovery tries |
| AUTH-03 | fixed | logout/all owner-only, member cookie cleared |
| AUTH-04 | fixed | settings owner-only paths, mass-delete guard |
| AUTH-05 | fixed | GT_AUTH=cloudflare enforced |
| AUTH-06 | fixed | collector token scope, compare_digest |
| AUTH-07 | fixed | X-Forwarded-Proto trusted only behind proxy flag |
| AUTH-08 | fixed | TOTP replay protection |
| AUTH-09 | fixed | uniform recovery response |
| HOST-01 | fixed | non-root systemd, 0600 EnvironmentFile, hardening, /var/lib/ledger-clients |
| HOST-02 | fixed | strict purge parsing |
| HOST-03 | fixed | constant-time admin token, no token hint |
| HOST-04 | fixed | Stars currency/amount/dedupe |
| HOST-05 | partial | signature verified on register; release gated by instance |
| HOST-06 | fixed | signer: umask, SO_PEERCRED, 8 threads, strict payload |
| HOST-07 | fixed | health loopback-only |
| HOST-08 | open | infrastructure: replace sslip.io with own domain (PSL) |
| HOST-09 | fixed | atomic .gt_license.json |
| DESK-01 | fixed | proxy path guard + origin check |
| DESK-02 | fixed | escape/limits/HEAD, session cookie |
| DESK-03 | fixed | collector https |
| DESK-04 | fixed | widget flag, duplicate tray item |
| DESK-05 | fixed | proxy base URL + gt_proxy cookie |
| DESK-06 | fixed | js_api only for local page |
| DESK-07 | partial | beep/total/close/CDP lock; minor loops remain |
| DATA-01 | fixed | archive excludes audit |
| DATA-02 | fixed | cloud_dir validation |
| DATA-03 | fixed | SSRF nets incl. 64:ff9b, 2002:: |
| DATA-04 | fixed | zip limits verify/restore |
| DATA-05 | fixed | docs MIME |
| DATA-06 | fixed | backup password ≥8, TLS SAN/397d |
| UI-01 | partial | unsafe-eval removed, CDN vendored; unsafe-inline needs onclick refactor |
| UI-02 | fixed | _invSellId declared, id sorting/quoting |
| UI-03 | fixed | CSV formula guard |
| UI-04 | fixed | Chart.js/xlsx local + /assets route |
| UI-05 | fixed | PWA keeps user origin |
| UI-06 | fixed | money-node leak guard |
| UI-07 | fixed | 18 accidental same-layer dup keys removed; checker added |
| FIN-01 | fixed | digest/stats profit = afterFee − expenses |
| FIN-02 | fixed | KPI honour filter |
| FIN-03 | fixed | fee>=1 percent |
| FIN-04 | fixed | FunPay locale/currency |
| FIN-05 | fixed | inv/cashflow/team locking/throttle |
| FIN-06 | fixed | tg send checks + HTML escape |
| FIN-07 | fixed | local month, saveRate restore |
| FIN-08 | fixed | handler timeout, POST query, generic 500 |

Разом: 46 пунктів; fixed/partial/open — див. вище.