#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Методи HTTP-обробника. Витягнуто з game_tracker.py."""
import sys
import posixpath
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets


def _G():
    """Модуль game_tracker.py (живий стан застосунку).

    Скрипт може бути запущений як __main__, тести імпортують його як
    game_tracker — обидва варіанти мають повертати один і той самий модуль.
    """
    mod = sys.modules.get("game_tracker")
    if mod is not None:
        return mod
    mod = sys.modules.get("__main__")
    if mod is not None and getattr(mod, "APP_VERSION", None):
        return mod
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", "") or ""
        if f.endswith("game_tracker.py"):
            return m
    return mod


class GetRoutes:
    def _route_get(self):
        p = self.path.split("?")[0]
        # GET не має змінювати стан: ?refresh=1 ходить у мережу й пише кеші,
        # /api/backup/export створював backup_password, /api/taobao/agent-config —
        # collector_token. Посилання з чужого сайту (SameSite=Lax шле cookie при
        # топ-навігації) не повинно це запускати (Bug 2026-12-02).
        if p.startswith("/api/") and p != "/api/health" and self._cross_site():
            self._json({"ok": False, "error": "cross-site запит відхилено"}, code=403)
            return
        # health — без пароля: для uptime-моніторингу (жодних даних не віддає)
        if p == "/api/health":
            self._json({"ok": True, "version": _G().APP_VERSION,
                        "uptime": int(time.time() - _G()._START_TS)})
            return
        if p.startswith("/assets/"):
            _name = p[len("/assets/"):].split("?")[0]
            if _name in ("chart.umd.min.js", "xlsx.full.min.js"):
                _fp = os.path.join(str(_G()._ASSETS_DIR), _name)
                try:
                    with open(_fp, "rb") as _fh:
                        _data = _fh.read()
                    self._send(200, "application/javascript; charset=utf-8", _data,
                               extra={"Cache-Control": "public, max-age=86400"})
                except OSError:
                    self._send(404, "text/plain", b"404")
                return
            # Статичні ресурси дашборда: assets/web/{index.html?,app.css,*.js}.
            # Лише ця тека, лише .js/.css — реальний шлях перевіряємо після realpath.
            if _name.startswith("web/"):
                _base = os.path.realpath(os.path.join(str(_G()._ASSETS_DIR), "web"))
                _fp = os.path.realpath(os.path.join(str(_G()._ASSETS_DIR), _name))
                if _fp.startswith(_base + os.sep) and _fp.lower().endswith((".js", ".css")):
                    try:
                        with open(_fp, "rb") as _fh:
                            _data = _fh.read()
                        _ct = ("text/css; charset=utf-8" if _fp.lower().endswith(".css")
                               else "application/javascript; charset=utf-8")
                        self._send(200, _ct, _data,
                                   extra={"Cache-Control": "public, max-age=300"})
                    except OSError:
                        self._send(404, "text/plain", b"404")
                    return
            self._send(404, "text/plain", b"404")
            return

        if p in ("/api/license/register", "/api/license/release",
                 "/api/auth/recovery/request", "/api/auth/recovery/confirm"):
            pass  # public endpoints: public, protected by the key signature
        elif (p in ("/manifest.json", "/favicon.ico", "/favicon-32.png",
                  "/apple-touch-icon.png", "/sw.js", "/icon.svg", "/icon.png", "/ledger.svg")
                or p.lstrip("/") in _G()._ICON_ALIASES or p.lstrip("/") in _G()._ICON_VERSIONED
                or p.split("?")[0].lstrip("/") in _G()._ICONS_B64
                or p.startswith("/logo/") or p.startswith("/assets/") or p.startswith("/app-icon")):
            pass  # публічні статичні файли (без них PWA/іконки ламаються)
        elif (_G().AUTH_MODE != "off"
                and (p.startswith("/api/taobao")
                     or p in ("/api/secrets/request", "/api/secrets/status"))
                and "X-GT-TOKEN" in self.headers and self._collector_ok()):
            pass  # колектор з валідним токеном
        elif (p.startswith("/admin") or p == "/join" or p.startswith("/hosting")
              or p == "/pricing"
              or p in ("/docs/cookie-block-ua.html", "/docs/cookie-block-ru.html",
                       "/docs/cookie-block.png", "/docs/DEMO.html")
              or posixpath.normpath(p).startswith("/docs/demo/")
              or p == "/demo"
              or p.startswith("/app-icon") or p.startswith("/assets/") or p == "/manifest.json"
              or p in _G()._ICON_ALIASES):
            pass  # admin token / public icons and manifest
        elif _G().AUTH_MODE != "off" and not self._device_ok() and self._rate_limited():
            self._send(429, "text/plain", b"429 Too Many Requests")
            return
        elif _G().AUTH_MODE not in ("off", "cloudflare") and not self._device_ok() and not self._basic_ok_quiet():
            if (self.headers.get("Authorization") or "").strip():
                self._note_auth_fail()
                if self._rate_limited():
                    self._send(429, "text/plain", b"429 Too Many Requests")
                    return
            if p == "/login":
                self._send(200, "text/html", _G()._login_html().encode("utf-8"),
                           extra={"Cache-Control": "no-store, max-age=0"})
                return
            if not p.startswith("/api/"):
                self._send(200, "text/html", _G()._login_html().encode("utf-8"),
                           extra={"Cache-Control": "no-store, max-age=0"})
                return
            # API без входу → 401 (JS на сторінці входу його не викликає)
            self._send(401, "application/json", b'{"ok":false,"error":"auth required"}')
            return
        if not self._require_auth():
            return
        if not self._role_gate():
            return
        if p == "/":
            token = self._cookie("gt_csrf")
            if not token or not self._csrf_token_ok(token):
                token = _G()._csrf_token()
            cookie = f"gt_csrf={token}; Path=/; SameSite=Strict"
            if self._is_https():
                cookie += "; Secure"
            self._send(200, "text/html", _G().Handler.html_bytes,
                       extra={"Set-Cookie": cookie, "Cache-Control": "no-store, max-age=0"})
        elif p == "/manifest.json":
            _nm, _letter, _tag = _G()._app_brand()
            manifest = {
                "name": _nm + " — Game Account Tracker",
                "short_name": _nm,
                "description": _nm + ": deals, stock, fees and profit for game-account resale",
                "start_url": "/?source=pwa",
                "scope": "/",
                "display": "standalone",
                "background_color": "#0d1017",
                "theme_color": "#0d1017",
                "icons": [
                    {"src": "/app-icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                    {"src": "/app-icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                    {"src": "/app-icon-maskable-192-v6.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
                    {"src": "/app-icon-maskable-512-v6.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                    {"src": "/app-icon.svg", "sizes": "any", "type": "image/svg+xml"},
                ],
            }
            self._send(200, "application/json", json.dumps(manifest))
        elif p == "/sw.js":
            sw = """
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
// без кешу: локальний трекер має завжди віддавати свіжий UI
self.addEventListener('fetch', e => {});
self.addEventListener('push', e => {
  const d = e.data ? e.data.json() : {};
  e.waitUntil(self.registration.showNotification(d.title||'GameTracker', {
    body: d.body||'', icon: '/app-icon-192.png', badge: '/app-icon-32.png', vibrate: [200,100,200]
  }));
});
self.addEventListener('notificationclick', e => { e.notification.close(); clients.openWindow('/'); });
"""
            self._send(200, "application/javascript", sw)
        elif p == "/brand-icon.png":
            _f = os.path.join(str(_G()._ASSETS_DIR), _G()._brand_stem() + "-192.png")
            if not os.path.exists(_f):
                self._send(404, "text/plain", b"404"); return
            with open(_f, "rb") as _fh:
                _data = _fh.read()
            self._send(200, "image/png", _data, extra={"Cache-Control": "no-store"})
        elif p in ("/app-icon.svg", "/app-icon-32.png", "/app-icon-180.png",
                     "/app-icon-192.png", "/app-icon-512.png"):
            _nm, _letter, _tag = _G()._app_brand()
            _stem = _G()._brand_stem()
            if p == "/app-icon.svg":
                _f = os.path.join(str(_G()._ASSETS_DIR), f"{_stem}.svg")
                _ct = "image/svg+xml"
            else:
                _sz = p.rsplit("-", 1)[1].split(".")[0]
                _f = os.path.join(str(_G()._ASSETS_DIR), f"{_stem}-{_sz}.png")
                _ct = "image/png"
            if not os.path.exists(_f):
                _alt = os.path.join(_G()._BASE_DIR, os.path.basename(_f))
                if os.path.exists(_alt):
                    _f = _alt
            if not os.path.exists(_f):
                self._send(404, "text/plain", b"404"); return
            with open(_f, "rb") as _fh:
                _data = _fh.read()
            self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=60"})
        elif p in ("/app-icon-maskable-192-v6.png", "/app-icon-maskable-512-v6.png"):
            _sz = "512" if "512" in p else "192"
            _mf = os.path.join(str(_G()._ASSETS_DIR), _G()._brand_stem() + "-maskable-" + _sz + ".png")
            try:
                with open(_mf, "rb") as _fh:
                    _data = _fh.read()
                self._send(200, "image/png", _data,
                           extra={"Cache-Control": "public, max-age=300"})
            except Exception:
                self._send(404, "text/plain", b"404")
        elif p.split("?")[0].lstrip("/") in _G()._ICON_VERSIONED:
            _n = _G()._ICON_VERSIONED[p.split("?")[0].lstrip("/")]
            if _n.endswith(".svg"):
                _sf = os.path.join(str(_G()._ASSETS_DIR), _G()._brand_stem() + ".svg")
                try:
                    with open(_sf, "rb") as _fh:
                        _data = _fh.read()
                    self._send(200, "image/svg+xml", _data,
                               extra={"Cache-Control": "public, max-age=300"})
                except Exception:
                    self._send(404, "text/plain", b"404")
            else:
                _ct, _data = _G()._icon_bytes(_n)
                self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=300"})
        elif p.split("?")[0].lstrip("/") in _G()._ICONS_B64 or p.split("?")[0].lstrip("/") in _G()._ICON_ALIASES:
            _n = p.split("?")[0].lstrip("/")
            _n = _G()._ICON_ALIASES.get(_n, _n)
            ct, data = _G()._icon_bytes(_n)
            # короткий кеш: іконки оновлюються разом з релізом
            self._send(200, ct, data, extra={"Cache-Control": "public, max-age=300"})
        elif p == "/demo" or p.startswith("/docs/"):
            _base = os.path.realpath(str(_G()._DOCS_DIR))
            if p == "/demo":
                _f = os.path.join(_base, "DEMO.html")
            else:
                _rel = urllib.parse.unquote(p.split("?")[0][len("/docs/"):])
                if "\x00" in _rel or _rel.startswith(("/", "\\")):
                    self._send(404, "text/plain", b"404")
                    return
                _f = os.path.realpath(os.path.join(_base, _rel))
                if _f != _base and not _f.startswith(_base + os.sep):
                    self._send(404, "text/plain", b"404")
                    return
                if os.path.splitext(_f)[1].lower() not in (".html", ".md", ".png", ".jpg", ".jpeg", ".svg", ".pdf", ".txt", ".cer"):
                    self._send(404, "text/plain", b"404")
                    return
            if not os.path.isfile(_f):
                if p == "/demo":
                    # Демо-сторінки немає в цій збірці — не віддаємо 404,
                    # а показуємо посилання на актуальні скріншоти.
                    _page = ("<!doctype html><meta charset=utf-8><title>Ledger — screenshots</title>"
                             "<body style='font:16px Manrope,system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                             "<h2>Скріншоти функцій</h2><p style='color:#8b95a9'>У цій збірці немає локальної демо-сторінки.</p>"
                             "<p><a style='color:#d9a05b' href='https://github.com/voidwhisperr/ledger#screenshots'>"
                             "Відкрити скріншоти на GitHub</a></p></body>")
                    self._send(200, "text/html; charset=utf-8", _page.encode("utf-8"))
                else:
                    self._send(404, "text/plain", b"404")
            else:
                with open(_f, "rb") as _fh:
                    _data = _fh.read()
                _ext = _f.lower().rsplit(".", 1)[-1] if "." in _f else ""
                _ct = {
                    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "svg": "image/svg+xml", "pdf": "application/pdf",
                    "md": "text/markdown; charset=utf-8", "txt": "text/plain; charset=utf-8",
                    "html": "text/html; charset=utf-8", "cer": "application/x-x509-ca-cert",
                }.get(_ext, "application/octet-stream")
                self._send(200, _ct, _data)
        elif p.startswith("/logo/") and p.endswith(".png"):
            nm = p[6:-4]
            data = _G()._LOGOS.get(nm)
            if not data:
                self._send(404, "text/plain", b"404")
            else:
                self._send(200, "image/png", __import__("base64").b64decode(data),
                           extra={"Cache-Control": "max-age=86400"})
        elif p in ("/icon.png", "/icon.svg", "/ledger.svg"):
            if p == "/icon.png":
                _f = os.path.join(str(_G()._ASSETS_DIR), "ledger-192.png"); _ct = "image/png"
            else:
                _f = os.path.join(str(_G()._ASSETS_DIR), "ledger.svg"); _ct = "image/svg+xml"
            if os.path.exists(_f):
                with open(_f, "rb") as _fh:
                    _data = _fh.read()
            else:
                _data = (_G()._LEDGER_SVG if p != "/icon.png" else b"")
            if not _data:
                self._send(404, "text/plain", b"404"); return
            self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=604800"})
        elif p == "/api/backup/run":
            # мутація через GET = CSRF без перевірки Origin → тільки POST
            self._json({"ok": False, "error": "use POST /api/backup/run"}, code=405)
        elif p == "/api/export/csv":
            what = "ed" if "what=ed" in self.path else "pl"
            rows = []
            if what == "pl":
                data = _G()._read_json(_G().PL_FILE, []) or []
                head = ["date", "title", "platform", "buy", "sell", "qty", "afterFee", "profit"]
                for r in (data if isinstance(data, list) else []):
                    try:
                        sell = float(r.get("sell") or 0)
                        buy = float(r.get("buy") or 0)
                        aft = r.get("afterFee")
                        exp = float(r.get("expenses") or 0)
                        pr = ((float(aft) if aft not in (None, "")
                               else round(sell * (1 - _G()._fee_pct_of(r)) - buy, 2)) - exp)
                    except Exception:
                        sell = buy = 0
                        pr = 0
                    # CSV formula injection: title/platform/date приходять від
                    # користувача (або з імпорту) — кожну комірку екрануємо.
                    rows.append([_G()._csv_cell(r.get("date", "")),
                                 _G()._csv_cell(r.get("title", "")),
                                 _G()._csv_cell(r.get("srcName") or r.get("platform") or ""),
                                 _G()._csv_cell(r.get("buy", 0)), _G()._csv_cell(r.get("sell", 0)),
                                 _G()._csv_cell(r.get("qty", 1)),
                                 _G()._csv_cell(r.get("afterFee", 0)), _G()._csv_cell(round(pr, 2))])
            else:
                data = _G()._read_json(_G().ED_FILE, []) or []
                head = ["date", "title", "price", "buy", "fee", "profit", "orderId"]
                for r in (data if isinstance(data, list) else []):
                    rows.append([_G()._csv_cell(r.get("date", "")), _G()._csv_cell(r.get("title", "")),
                                 r.get("price", 0), r.get("buy", 0), r.get("fee", 0),
                                 r.get("profit", 0), _G()._csv_cell(r.get("orderId", ""))])
            buf = io.StringIO()
            w = csv.writer(buf, delimiter=";")
            w.writerow(head)
            w.writerows(rows)
            self._send(200, "text/csv",
                       ("\ufeff" + buf.getvalue()).encode("utf-8"),
                       extra={"Content-Disposition":
                              'attachment; filename="tracker_%s_%s.csv"'
                              % (what, datetime.date.today())})
        elif p == "/api/offers":
            now = time.time()
            if (_G()._offers_cache["data"] is None or now - _G()._offers_cache["ts"] > 300
                    or "refresh=1" in self.path):
                res = _G().my_offers()
                if res.get("ok"):
                    idx = _G()._taobao_sup_index()
                    for o in res.get("items") or []:
                        sup = _G()._supplier_match(o.get("title"), o.get("game")) or {}
                        o["supplier"] = sup or None
                        if sup and o.get("price"):
                            base = sup.get("median") or sup.get("min") or 0
                            o["diff_usd"] = round(o["price"] - base, 2)
                            o["diff_x"] = round(o["price"] / base, 1) if base else None
                    res["supplier_games"] = len(idx)
                _G()._offers_cache.update({"ts": now, "data": res})
            self._json(_G()._offers_cache["data"] or {"ok": False, "error_code": "no_data",
                                                 "error": "No data"})
        elif p == "/api/inventory":
            self._json(_G().inventory_data())
        elif p == "/api/inventory/secret":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            iid = (qs.get("id") or [""])[0]
            _G()._inv_load()
            it = next((x for x in _G()._inventory if x.get("id") == iid), None)
            if not it:
                self._json({"ok": False, "error": "запис не знайдено"}, code=404)
                return
            if _G()._vault_enabled():
                _G()._audit("vault.reveal", id=iid)
            self._json({"ok": True, "id": iid, "title": it.get("title"),
                        "game": it.get("game"), "account": it.get("account") or ""})
        elif p == "/api/inventory/match":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json({"ok": True, "matches": _G()._inv_match((qs.get("title") or [""])[0])})
        elif p == "/api/lots/export":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _src = (qs.get("source") or ["inventory"])[0]
            if _src not in ("inventory", "suppliers", "taobao"):
                _src = "inventory"
            data, n = _G()._lots_csv((qs.get("markup") or ["30"])[0],
                                _src,
                                (qs.get("limit") or ["50"])[0],
                                (qs.get("game") or [""])[0])
            self._send(200, "text/csv", data.encode("utf-8"), extra={
                "Content-Disposition": 'attachment; filename="lots_%s.csv"' % _src})
        elif p == "/api/insights/restock":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                _d = int((qs.get("days") or ["30"])[0])
            except ValueError:
                _d = 30
            self._json(_G()._restock_insights(_d))
        elif p == "/api/buy-list":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_G()._buy_list((qs.get("limit") or ["20"])[0],
                                 int((qs.get("days") or ["90"])[0] or 90)))
        elif p == "/api/report":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_G()._month_report((qs.get("month") or [""])[0]))
        elif p == "/api/report/export":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            rep = _G()._month_report((qs.get("month") or [""])[0])
            data = _G()._report_csv(rep, (qs.get("lang") or ["uk"])[0]).encode("utf-8")
            self._send(200, "text/csv", data, extra={
                "Content-Disposition":
                'attachment; filename="report_%s.csv"'
                % re.sub(r"[^0-9A-Za-z_-]", "", str(rep.get("month") or ""))[:20]})
        elif p == "/api/taobao/agent-config":
            _sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            tok = os.environ.get("GT_COLLECTOR_TOKEN") or str(_sec.get("collector_token") or "")
            if not tok:
                tok = os.urandom(16).hex()
                with _G()._WRITE_LOCK:
                    _sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
                    if not _sec.get("collector_token"):
                        _sec["collector_token"] = tok
                        _G()._save_secrets({"collector_token": tok})
                    else:
                        tok = str(_sec["collector_token"])
            host = str(self.headers.get("Host") or "localhost:8766")
            # X-Forwarded-Proto довіряємо лише через self._is_https()
            proto = "https" if self._is_https() else "http"
            self._json({"ok": True, "server": f"{proto}://{host}", "token": tok})
        elif p == "/api/supplier_roi":
            self._json(_G().supplier_roi())
        elif p == "/api/cashflow":
            self._json(_G()._cashflow_data())
        elif p == "/api/analytics":
            self._json(_G()._analytics())
        elif p == "/api/backup/export":
            # GET не має створювати секретів: інакше будь-яке посилання з чужого
            # сайту (SameSite=Lax шле cookie при топ-навігації) генерує новий
            # backup_password у .gt_secrets.json (Bug 2026-12-02).
            if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                self._json({"ok": False, "error": "cross-site запит відхилено"}, code=403)
                return
            try:
                data, _manifest = _G()._build_backup_zip()
                _st_exp = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                _ext = ".zip"
                if bool(_st_exp.get("backup_encrypt", True)):
                    _pw_exp = _G()._backup_password()
                    if not _pw_exp:
                        self._json({"ok": False, "error":
                                    "бекап-пароль ще не створено — зроби бекап у "
                                    "Налаштуваннях (експорт по GET його не створює)"}, code=409)
                        return
                    data = _G()._encrypt_backup(data, _pw_exp)
                    _ext = ".zip.enc"
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500); return
            name = ("game_tracker_backup_%s%s"
                    % (datetime.datetime.now().strftime('%Y-%m-%d_%H%M'), locals().get("_ext", ".zip")))
            self._send(200, "application/zip", data,
                       extra={"Content-Disposition": f'attachment; filename="{name}"',
                              # явна відповідь-попередження: чутливі дані не вивезено
                              "X-Backup-Excluded":
                                  ".gt_audit.json; .gt_team.json invite tokens"})
        elif p == "/api/backup/list":
            files = sorted(os.listdir(_G().BACKUP_DIR), reverse=True) if os.path.exists(_G().BACKUP_DIR) else []
            self._json({"ok": True, "files": files[:15]})
        elif p == "/api/pl":
            try:
                data = _G()._read_json_strict(_G().PL_FILE, [])
            except Exception as e:
                _G()._log_error("read " + _G().PL_FILE, e)
                _G()._quarantine(_G().PL_FILE)
                self._json({"ok": False,
                            "error": "Файл P&L пошкоджено — його збережено як .corrupt, "
                                     "дані не перезаписані. Відновіть з gt_backups.",
                            "purchases": [], "corrupt": True}, code=500)
                return
            if not isinstance(data, list):
                self._json({"ok": False, "error": "P&L має бути списком", "purchases": []},
                           code=500)
                return
            self._json({"ok": True, "purchases": data, "rev": _G()._file_rev(_G().PL_FILE)})
        elif p == "/api/eldorado":
            try:
                data = _G()._read_json_strict(_G().ED_FILE, [])
            except Exception as e:
                _G()._log_error("read " + _G().ED_FILE, e)
                _G()._quarantine(_G().ED_FILE)
                self._json({"ok": False, "sales": [], "corrupt": True,
                            "error": "Файл ELDORADO пошкоджено — збережено як .corrupt"}, code=500)
                return
            sales = data if isinstance(data, list) else []
            # нові — зверху (історичний імпорт ішов у зворотному порядку)
            sales = sorted(sales, key=lambda r: (str(r.get("date") or ""),
                                                 str(r.get("id") or "")), reverse=True)
            self._json({"ok": True, "sales": sales, "rev": _G()._file_rev(_G().ED_FILE)})
        elif p == "/api/update/check":
            try:
                req = urllib.request.Request(
                    "https://api.github.com/repos/voidwhisperr/ledger/releases/latest",
                    headers={"User-Agent": "Ledger-update-check",
                             "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    rel = json.loads(r.read().decode("utf-8", "replace"))
                self._json({"ok": True, "current": _G().APP_VERSION,
                            "latest": rel.get("tag_name") or "",
                            "name": rel.get("name") or "",
                            "url": rel.get("html_url") or "",
                            "body": rel.get("body") or "",
                            "published_at": rel.get("published_at") or ""})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:300]}, code=502)
        elif p == "/api/audit":
            rows = _G()._read_json(_G().AUDIT_FILE, []) or []
            if not isinstance(rows, list):
                rows = []
            self._json({"ok": True, "rows": list(reversed(rows[-200:]))})
        elif p == "/api/2fa/status":
            self._json({"ok": True, "enabled": _G()._totp_enabled(),
                        "available": _G().AUTH_MODE != "off"})
        elif p == "/join":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _token = (qs.get("token") or [""])[0]
            valid = False
            if _token:
                d = _G()._team_load()
                for x in d.get("invites") or []:
                    if (not x.get("used_at")
                            and hmac.compare_digest(str(x.get("token") or "").encode("utf-8"),
                                                    _token.encode("utf-8"))):
                        exp = int(x.get("expires") or 0)
                        valid = (not exp) or exp >= int(time.time())
                        break
            if not valid:
                self._send(400, "text/html; charset=utf-8",
                           b"<h3>Invite is invalid or already used</h3>")
                return
            page = ("<!doctype html><meta charset='utf-8'><title>Join Ledger</title>"
                    "<body style='font:15px system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                    "<h2>Join Ledger</h2>"
                    "<p>Confirm that you want to join this Ledger team.</p>"
                    "<form method='post' action='/join'>"
                    "<input type='hidden' name='token' value='%s'>"
                    "<button style='padding:10px 18px;font-size:15px;border-radius:8px;"
                    "background:#7ad3a1;color:#08110b;border:0;font-weight:700'>Join</button>"
                    "</form></body>" % _html_mod.escape(_token))
            self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))
        elif p in _G()._ADMIN_ACTION_PATHS:
            # State-changing admin/hosting endpoints are POST-only (cookie+CSRF).
            self._send(405, "text/plain", b"405 Method Not Allowed - use POST",
                       extra={"Allow": "POST"})
        elif p == "/pricing":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _lang = (qs.get("lang") or [""])[0] or str((_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("lang") or "uk")
            self._send(200, "text/html; charset=utf-8", _G()._pricing_page(_lang).encode("utf-8"))
        elif p == "/hosting":
            # токен у URL заборонений: він осідає в логах проксі та історії браузера
            if "token=" in self.path:
                self._send(400, "text/plain",
                           b"400 send the admin token via POST /hosting, not in the URL")
                return
            _csrf = self._admin_cookie_raw()
            if not _csrf:
                self._send(200, "text/html; charset=utf-8",
                           _G()._admin_login_page("/hosting").encode("utf-8"))
                return
            self._send(200, "text/html; charset=utf-8",
                       _G()._hosting_page(_csrf).encode("utf-8"))
        elif p == "/admin":
            if "token=" in self.path:
                self._send(400, "text/plain",
                           b"400 send the admin token via POST /admin, not in the URL")
                return
            _csrf = self._admin_cookie_raw()
            if not _csrf:
                self._send(200, "text/html; charset=utf-8",
                           _G()._admin_login_page("/admin").encode("utf-8"))
                return
            self._send(200, "text/html; charset=utf-8",
                       _G()._admin_page(_csrf).encode("utf-8"))
        elif p == "/api/team":
            if self._role() != "owner":
                self._json({"ok": False, "error": "owner only"}, code=403)
            elif not (_G()._license_has("team") or _G()._license_has("hosted")):
                self._json({"ok": False, "error": "team plan required"})
            else:
                d = _G()._team_load()
                self._json({"ok": True, "members": d["members"],
                            "invites": [x for x in d["invites"] if not x.get("used_at")]})
        elif p == "/api/mobile/info":
            self._json(_G()._mobile_info(self))
        elif p == "/api/mobile/qr":
            try:
                import qrcode
                import io as _io
                _qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
                _url = (_qs.get("url") or [""])[0]
                if not _url.startswith(("http://", "https://")) or len(_url) > 300:
                    self._json({"ok": False, "error": "bad url"}, code=400)
                else:
                    _img = qrcode.make(_url)
                    _buf = _io.BytesIO()
                    _img.save(_buf, format="PNG")
                    self._send(200, "image/png", _buf.getvalue(),
                               extra={"Cache-Control": "no-store"})
            except Exception as e:
                self._json({"ok": False, "error": "QR unavailable: " + str(e)[:120]}, code=503)
        elif p == "/api/license/status":
            _inf = _G()._license_info()
            _pm = bool((_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("paid_mode")) or os.environ.get("GT_PAID") == "1"
            self._json({"ok": True, "paid": _G()._license_paid(), "license": _inf,
                        "features": (_inf or {}).get("features") or (["hosted", "auto_orders", "taobao"] if _pm else []),
                        "plan": (_inf or {}).get("plan") or ("plus" if _pm else "free"),
                        "days_left": (_inf or {}).get("days_left")})
        elif p == "/api/settings":
            st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
            tg = _G()._tg_cfg()
            rate = float(st.get("usd_uah") or 0)
            ts   = float(st.get("rate_ts") or 0)
            src  = st.get("rate_source") or ("cache" if rate else "none")
            cloud = _G()._cloud_dir()
            g_user, g_pwd = _G()._gmail_cfg()
            _is_owner = self._role() == "owner"
            self._json({
                "ok": True,
                "fx": _G()._fx_rates(),
                "taobao_min_cny": float(st.get("taobao_min_cny") or 5),
                "digest_hour": int(st.get("digest_hour") if st.get("digest_hour") is not None else 9),
                "deal_x": float(st.get("deal_x") or 5),
                "price_targets": st.get("price_targets") or [],
                "payout_days": {**_G().PAYOUT_DAYS_DEFAULT, **(st.get("payout_days") or {})},
                "tax_rate": float(st.get("tax_rate") if st.get("tax_rate") is not None else 5),
                "backup_hours": float(st.get("backup_hours") or 24),
                "backup_keep": int(st.get("backup_keep") or 30),
                "backup_last_ts": int(st.get("backup_last_ts") or 0),
                "backup_last_status": str(st.get("backup_last_status") or ""),
                "backup_encrypt": bool(st.get("backup_encrypt", True)),
                "backup_last_verify": str(st.get("backup_last_verify") or ""),
                "backup_last_restore_test": str(st.get("backup_last_restore_test") or ""),
                "backup_password_protected": bool((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("backup_password_dpapi")),
                "digest_last": str(st.get("digest_last") or ""),
                "alerts_only_my_games": bool(st.get("alerts_only_my_games", True)),
                "notify": {k: bool(st.get("notify_" + k, v))
                           for k, v in _G()._TG_DEFAULTS.items()},
                "lang": str(st.get("lang") or "en")[:2],
                "onboarded": bool(st.get("onboarded", bool(st.get("lang") and st.get("currency")))),
                "app_name": str(st.get("app_name") or "Ledger")[:32],
                "zeusx_tier": str(st.get("zeusx_tier") or "iron")[:16],
                "fee_profiles": {
                    "funpay": round(float(st.get("fee_profiles", {}).get("funpay", _G().PLATFORM_FEES["funpay"])), 6),
                    "eldorado": round(float(st.get("fee_profiles", {}).get("eldorado", _G().PLATFORM_FEES["eldorado"])), 6),
                    "other": round(float(st.get("fee_profiles", {}).get("other", _G().PLATFORM_FEES["other"])), 6),
                    "games": st.get("fee_profiles", {}).get("games", {}) or {},
                },
                "auth_enabled": _G().AUTH_MODE != "off",
                "sup_hours": float(st.get("sup_hours") or _G()._sup_hours()),
                "news_hours": float(st.get("news_hours") or 1),
                "scraper_limit": int(st.get("scraper_limit") or _G()._scraper_state.get("limit") or 30),
                "scraper_keys_count": len((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("scraper_api_keys") or []),
                "usd_uah": rate,
                "currency": str((_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("currency") or "USD").upper()[:3],
                "currency_manual": bool(st.get("currency_manual")),
                "auto_add_orders": bool(st.get("auto_add_orders")),
                "vault_enabled": bool(st.get("vault_enabled")),
                "pay_usdt": st.get("pay_usdt") or "",
                "pay_binance": st.get("pay_binance") or "",
                "pay_payoneer": st.get("pay_payoneer") or "",
                "pay_tg": st.get("pay_tg") or "",
                "pay_note": st.get("pay_note") or "",
                "vault_available": _G()._vault_available(),
                "rate_ts": ts,
                "rate_source": src,
                "cloud_dir": (st.get("cloud_dir") or "") if _is_owner else "",
                "cloud_effective": cloud if _is_owner else "",
                "cloud_exists": bool(cloud) and os.path.isdir(cloud) if _is_owner else False,
                "auth": {"mode": _G().AUTH_MODE, "access_required": _G().REQUIRE_ACCESS,
                         "bind": _G().BIND},
                "https": {
                    "enabled": bool(st.get("https_enabled")),
                    "cert": st.get("https_cert", "") if _is_owner else "",
                    "key": st.get("https_key", "") if _is_owner else "",
                    "active": bool(_G()._https_opts()),
                },
                "tg": {
                    "configured": bool(tg.get("token") and tg.get("chat_id")),
                    "has_token": bool(tg.get("token")),
                    "chat_id": tg.get("chat_id", "") if _is_owner else "",
                    "enabled": bool(tg.get("enabled")),
                    "notify_mail": bool(tg.get("notify_mail", True)),
                    "notify_price": bool(tg.get("notify_price", True)),
                    "notify_new": bool(tg.get("notify_new", True)),
                },
                "recovery_email": (str((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("recovery_email") or st.get("recovery_email") or "") if _is_owner else ""),
                "gmail": {
                    "configured": bool(g_user and g_pwd),
                    "user": g_user if _is_owner else ("***" if g_user else ""),
                    "has_pass": bool(g_pwd),
                    "last_check": int(_G()._gmail_state.get("last_check") or 0),
                    "last_ok": int(_G()._gmail_state.get("last_ok") or 0),
                    "last_error": _G()._gmail_state.get("last_error") or "",
                    "last_found": int(_G()._gmail_state.get("last_found") or 0),
                    "last_sent": int(_G()._gmail_state.get("last_sent") or 0),
                    "seen": len(_G()._gmail_state.get("seen") or []),
                    "interval": _G().GMAIL_CHECK_INTERVAL,
                },
            })
        elif p == "/api/gmail/status":
            g_user, g_pwd = _G()._gmail_cfg()
            self._json({
                "ok": True,
                "configured": bool(g_user and g_pwd),
                "user": g_user,
                "has_pass": bool(g_pwd),
                "last_check": int(_G()._gmail_state.get("last_check") or 0),
                "last_ok": int(_G()._gmail_state.get("last_ok") or 0),
                "last_error": _G()._gmail_state.get("last_error") or "",
                "last_found": int(_G()._gmail_state.get("last_found") or 0),
                "last_sent": int(_G()._gmail_state.get("last_sent") or 0),
                "seen": len(_G()._gmail_state.get("seen") or []),
                "interval": _G().GMAIL_CHECK_INTERVAL,
            })
        elif p == "/api/rate":
            rate, ts, src = _G()._get_rate("refresh=1" in self.path)
            self._json({"ok": bool(rate), "usd_uah": rate, "rate_ts": ts, "source": src})
        elif p == "/api/suppliers/compare":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_G()._compare_products((qs.get("id") or [""])[0]))
        elif p == "/api/suppliers/history":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            pid = (qs.get("id") or [""])[0]
            pr = next((x for x in _G()._supplier_cache if x.get("id") == pid), None)
            if not pr:
                self._json({"ok": False, "error": "товар не знайдено"}, code=404)
            else:
                self._json({"ok": True, "id": pid, "title": pr.get("title"),
                            "price": pr.get("price"), "sourceName": pr.get("sourceName"),
                            "url": pr.get("url"),
                            "history": ((_G()._supplier_seen.get(pid) or {}).get("history") or [])})
        elif p == "/api/tokens/check":
            self._json(_G()._tokens_check())
        elif p == "/api/diag":
            _sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            def fsize(path):
                try:
                    return os.path.getsize(path)
                except Exception:
                    return 0
            self._json({"ok": True, "version": _G().APP_VERSION,
                        "uptime": int(time.time() - _G()._START_TS),
                        "counts": {"purchases": len(_G()._read_json(_G().PL_FILE, []) or []),
                                   "eldorado": len(_G()._read_json(_G().ED_FILE, []) or []),
                                   "inventory": len(_G()._read_json(_G().INVENTORY_FILE, []) or []),
                                   "suppliers": len(_G()._supplier_cache),
                                   "suppliers_configured": len(_G().SUPPLIERS)},
                        "files_kb": {"pl": round(fsize(_G().PL_FILE) / 1024, 1),
                                     "ed": round(fsize(_G().ED_FILE) / 1024, 1),
                                     "inv": round(fsize(_G().INVENTORY_FILE) / 1024, 1),
                                     "settings": round(fsize(_G().SETTINGS_FILE) / 1024, 1)},
                        "tokens": {"funpay": bool(_sec.get("funpay_cookie")),
                                   "zeusx": bool(_sec.get("zeusx_cookie")),
                                   "gmail": bool(_sec.get("gmail_user"))},
                        "lang": (_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("lang", "en"),
                        "theme": "—"})
        elif p == "/api/secrets/status":
            _s = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            self._json({"ok": True,
                        "funpay_cookie": bool(_s.get("funpay_cookie")),
                        "zeusx_cookie": bool(_s.get("zeusx_cookie")),
                        "eldorado_client_id": bool(_s.get("eldorado_client_id")),
                        "eldorado_client_secret": bool(_s.get("eldorado_client_secret"))})
        elif p == "/api/mail/queue":
            _G()._mailq_load()
            items = [x for x in _G()._mail_queue if (x.get("kind") or "order") == "order"][-100:]
            out = []
            for x in items:
                y = dict(x)
                if str(y.get("game") or "") in ("", "Other"):
                    g = _G()._game_of((y.get("subject") or "") + " " + (y.get("body") or ""))
                    if g and g != "Other":
                        y["game"] = g
                out.append(y)
            self._json({"ok": True, "items": out,
                        "new": sum(1 for x in out if x.get("status") == "new")})
        elif p == "/api/taobao":
            if "agent=1" in self.path:
                # колектор на ПК смикає цей endpoint — так бачимо, що він живий
                now_ts = time.time()
                if now_ts - int(_G()._taobao.get("agent_seen") or 0) > 10:
                    _G()._taobao["agent_seen"] = now_ts
                    _G()._taobao_save()
            _td = _G().taobao_data()
            _td["games"] = _G()._taobao_games_list()
            _td["scan_games"] = list(_G()._taobao.get("scan_games") or [])
            _td["scan"] = list(_G()._taobao.get("scan") or [])
            _cr = _G()._taobao.get("cookie_request") or {}
            if _cr and time.time() - int(_cr.get("ts") or 0) < 180:
                _td["cookie_request"] = _cr
            elif _cr:
                _G()._taobao.pop("cookie_request", None)
                _G()._taobao_save()
            self._json(_td)
        elif p == "/api/platforms":
            if self._role() == "viewer":
                _q = self.path.split("?", 1)[1] if "?" in self.path else ""
                if "refresh=1" in _q:
                    # viewer read-only: не провокує мережеві запити токенами власника
                    self.path = self.path.split("?")[0]
            self._json({"ok": True, **_G().platforms_data(force=("refresh=1" in self.path))})
        elif p == "/api/tunnel":
            self._json({"ok": True, "url": _G()._tunnel_url(), "log": _G()._tunnel_log_path()})
        elif p == "/api/online":
            self._json(_G()._online_payload())
        elif p == "/api/suppliers/status":
            st = _G()._sup_status()
            now = time.time()
            hrs = _G()._sup_hours()
            self._json({"ok": True, "count": len(_G()._supplier_cache),
                "suppliers": [{"key": _k, "name": _v["name"],
                  "color": _v.get("color", ""), "emoji": _v.get("emoji", ""),
                  "count": _G()._supplier_counts().get(_k, 0)}
                for _k, _v in _G().SUPPLIERS.items()],
                        "last_ok": st["ts"], "last_attempt": st["attempt"],
                        "next_in": max(0, int(st["attempt"] + hrs * 3600 - now)),
                        "hours": hrs, "busy": _G()._refresh_lock.locked(),
                        "scraper": {"used": int(_G()._scraper_state.get("used") or 0),
                                    "limit": int(_G()._scraper_state.get("limit") or 30),
                                    "day": _G()._scraper_state.get("day") or "",
                                    "keys": [dict({"tail": k[-6:]}, **_G()._scraper_quota(k),
                                                  banned=int((_G()._scraper_state.get("keys", {})
                                                              .get(k[-6:], {}) or {}).get("until") or 0))
                                             for k in _G()._scraper_keys()]},
                        "blocked": [k for k in _G().SUPPLIERS if _G()._direct_blocked(k)],
                        "news": {"checked": int(_G()._news_state.get("checked") or 0),
                                 "last_new": int(_G()._news_state.get("last_new") or 0),
                                 "suppliers": len(_G()._news_state.get("by_supplier") or {})}})
        elif p == "/api/suppliers":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            def q1(k, d=""):
                v = (qs.get(k) or [d])[0]
                return v if isinstance(v, str) else d
            counts = _G()._supplier_counts()
            if not _G()._cmp_index and _G()._supplier_cache:      # кеш із диска — індекс ще не збудовано
                try:
                    _G()._build_compare_index()
                except Exception as e:
                    print(f"  ⚠ Compare index: {e}", flush=True)
            sale = sum(1 for x in _G()._supplier_cache if x.get("isOnSale") and not x.get("gone"))
            gone_total = sum(1 for x in _G()._supplier_cache if x.get("gone"))
            if not q1("page"):
                # legacy: повний список (для скриптів), тепер стиснутий gzip+ETag
                self._json({"products": _G()._supplier_cache, "counts": counts,
                            "sale": sale, "gone": gone_total, "cheaper": len(_G()._cheaper_map)})
                return
            try:
                page = max(1, int(q1("page", "1")))
                per = min(200, max(1, int(q1("per", "50"))))
            except ValueError:
                page, per = 1, 50
            q = q1("q").strip().lower()
            src = q1("src")
            only_avail = q1("avail") in ("1", "true", "on")
            show_gone = q1("gone") in ("1", "true", "on")
            only_cheaper = q1("cheaper") in ("1", "true", "on")
            items = [x for x in _G()._supplier_cache
                     if (not src or x.get("source") == src)
                     and (bool(x.get("gone")) if show_gone else not x.get("gone"))
                     and (not only_avail or x.get("available"))
                     and (not only_cheaper or x.get("id") in _G()._cheaper_map)
                     and (not q or q in (x.get("title") or "").lower())]
            items = _G()._supplier_sort(items, q1("sort"))
            total = len(items)
            start = (page - 1) * per
            page_items = []
            for x in items[start:start + per]:
                y = dict(x)
                c = _G()._cheaper_map.get(x.get("id"))
                if c:
                    y["cheaper"] = c
                page_items.append(y)
            self._json({"ok": True, "items": page_items, "total": total,
                        "page": page, "per": per, "counts": counts,
                        "sale": sale, "gone": gone_total,
                        "cheaper": len(_G()._cheaper_map)})
        else:
            self._send(404, "text/plain", b"404")
