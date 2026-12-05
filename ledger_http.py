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


def _path_under(path, prefix):
    """True when path is the prefix itself or sits below it on a segment boundary.

    Plain startswith() made /api/authentication look like /api/auth, and would
    let any new route that merely shares a string prefix inherit a rule it was
    never meant for.
    """
    if not prefix:
        return False
    if path == prefix:
        return True
    if prefix.endswith("/"):
        return path.startswith(prefix)
    return path.startswith(prefix + "/")


class HttpMixin:
    def _cookie(self, name):
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k.strip() == name:
                return v.strip()
        return ""


    def _is_https(self):
        if _G()._SCHEME == "https":
            return True
        try:
            peer = self.client_address[0] if self.client_address else ""
        except Exception:
            peer = ""
        # Same trust model as _client_ip: only a configured reverse proxy may
        # assert the scheme, otherwise any local peer could claim https and
        # influence Secure-cookie and HSTS decisions.
        trusted = (os.environ.get("GT_TRUSTED_PROXIES")
                   or "127.0.0.1,::1").strip()
        trusted_set = {p.strip() for p in trusted.split(",") if p.strip()}
        if peer in trusted_set and os.environ.get("GT_TRUST_PROXY", "0") == "1":
            # send_error() може викликатись до parse_request() — тоді self.headers
            # ще не існує (інакше AttributeError + подвійна відповідь, Bug 2026-12-02).
            hdrs = getattr(self, "headers", None) or {}
            try:
                proto = (hdrs.get("X-Forwarded-Proto") or "").strip().lower()
            except Exception:
                proto = ""
            return proto == "https"
        return False


    def _csrf_token_ok(self, token):
        """Чи підписаний токен поточним ключем (пароль/секрет процесу)."""
        token = str(token or "")
        raw, _, sig = token.partition(".")
        if not raw or not sig:
            return False
        want = hmac.new(_G()._csrf_key(), raw.encode("utf-8"), "sha256").hexdigest()[:16]
        return hmac.compare_digest(sig, want)


    def _csrf_check(self):
        """Подвійна відправка токена: cookie + X-GT-CSRF, підпис HMAC на паролі.

        Працює за будь-яким доменом/проксі (на відміну від allowlist Host, який
        ламав усі POST на Vultr за доменом). Підпис не дає підробити cookie.
        """
        cookie = self._cookie("gt_csrf")
        header = (self.headers.get("X-GT-CSRF") or "").strip()
        if not cookie or not header:
            return False
        if not hmac.compare_digest(cookie.encode("utf-8"), header.encode("utf-8")):
            return False
        return self._csrf_token_ok(cookie)


    def _admin_cookie_raw(self):
        return _G()._admin_cookie_parse(self._cookie(_G()._ADMIN_COOKIE))


    def _admin_csrf_ok(self, csrf):
        """CSRF value must be the random nonce signed inside the admin cookie."""
        raw = self._admin_cookie_raw()
        if not raw:
            return False
        try:
            return hmac.compare_digest(str(csrf).encode("utf-8"),
                                       raw.encode("utf-8"))
        except Exception:
            return False


    def _send_admin_cookie(self, location):
        hdr = ("%s=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Strict"
               % (_G()._ADMIN_COOKIE, _G()._admin_cookie_value(), _G()._ADMIN_COOKIE_TTL))
        if self._is_https():
            hdr += "; Secure"
        self._send(302, "text/html", b"",
                   extra={"Location": location, "Set-Cookie": hdr})


    def _admin_action_error(self, code, title, detail=""):
        back = "/hosting" if self.path.split("?")[0].startswith("/hosting") else "/admin"
        body = ("<!doctype html><meta charset='utf-8'><title>%s</title>"
                "<body style='font:14px system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                "<h2>%s</h2><pre style='white-space:pre-wrap'>%s</pre>"
                "<p><a style='color:#7ad3a1' href='%s'>back</a></p></body>"
                % (_html_mod.escape(title), _html_mod.escape(title),
                   _html_mod.escape(str(detail)[:800]), back))
        self._send(code, "text/html; charset=utf-8", body.encode("utf-8"))


    def _join_post(self):
        """POST-підтвердження інвайту: GET лише показує форму.

        GET не має змінювати стан, інакше прев'ю посилання в месенджері
        автоматично "спалює" одноразовий інвайт до кліку людини.
        """
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n <= 0 or n > 8192:
            self._send(400, "text/html; charset=utf-8",
                       b"<h3>Invalid invite request</h3>")
            return
        if not self._origin_ok():
            self._send(403, "text/html; charset=utf-8",
                       b"<h3>CSRF check failed - open the invite link again</h3>")
            return
        try:
            form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"),
                                         keep_blank_values=True)
        except Exception:
            form = {}
        token = str((form.get("token") or [""])[0])
        with _G()._WRITE_LOCK:
            d = _G()._team_load()
            inv = None
            for x in d.get("invites") or []:
                if (not x.get("used_at")
                        and hmac.compare_digest(str(x.get("token") or "").encode("utf-8"),
                                                token.encode("utf-8"))):
                    inv = x
                    break
            if inv and int(inv.get("expires") or 0) and int(inv["expires"]) < int(time.time()):
                inv = None
            if not inv:
                self._send(400, "text/html; charset=utf-8",
                           b"<h3>Invite is invalid or already used</h3>")
                return
            mid = os.urandom(8).hex()
            role = inv.get("role") if inv.get("role") in ("manager", "viewer") else "viewer"
            d["members"].append({"id": mid, "name": str(inv.get("name") or "Team member")[:60],
                                 "role": role, "created": int(time.time()),
                                 "last_seen": int(time.time()), "active": True})
            inv["used_at"] = int(time.time())
            inv["used_by"] = mid
            _G()._team_save(d)
        cookie = ("gt_member=" + _G()._team_cookie_for(mid) +
                  "; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax")
        if self._is_https():
            cookie += "; Secure"
        _G()._audit("team.join", member=mid, role=role)
        self._send(302, "text/html", b"", extra={"Location": "/", "Set-Cookie": cookie})


    def _admin_login(self, path):
        """POST-форма адмін-входу: токен у тілі, не в URL."""
        if self._rate_limited():
            self._send(429, "text/plain", b"429 Too Many Requests")
            return
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                netloc = urllib.parse.urlsplit(origin).netloc.lower()
            except Exception:
                netloc = ""
            host = (self.headers.get("Host") or "").strip().lower()
            if not host or netloc != host:
                self._send(403, "text/plain", b"403 forbidden")
                return
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n <= 0 or n > 8192:
            self._send(400, "text/plain", b"400 empty or oversized login form")
            return
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype not in ("", "application/x-www-form-urlencoded"):
            self._send(415, "text/plain", b"415 unsupported media type")
            return
        try:
            form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"),
                                         keep_blank_values=True)
        except Exception:
            form = {}
        tok = str((form.get("token") or [""])[0])
        if not _G()._admin_token_ok(tok):
            self._note_auth_fail()
            self._send(403, "text/plain", b"403 forbidden")
            return
        ip = self._client_ip()
        with _G().Handler._auth_lock:
            _G().Handler._auth_fails.pop(ip, None)
        self._send_admin_cookie(path)


    def _admin_action(self, p):
        """POST-only admin/hosting action: cookie required, URL token ignored.

        The CSRF value is the nonce embedded in the signed, HttpOnly cookie, so
        it cannot be guessed or replayed without that cookie. SameSite=Strict and
        the Origin/Host check defend the browser-reachable endpoints as well.
        """
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                netloc = urllib.parse.urlsplit(origin).netloc.lower()
            except Exception:
                netloc = ""
            host = (self.headers.get("Host") or "").strip().lower()
            if not host or netloc != host:
                self._send(403, "text/plain", b"403 forbidden")
                return
        csrf = self._admin_cookie_raw()
        if not csrf:
            self._send(403, "text/plain",
                       b"403 forbidden - admin login required (open /admin or /hosting with the token once)")
            return
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n < 0 or n > 64 * 1024:
            self._send(413, "text/plain", b"413 payload too large")
            return
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype not in ("", "application/x-www-form-urlencoded"):
            self._send(415, "text/plain", b"415 unsupported media type")
            return
        raw_body = self.rfile.read(n) if n else b""
        try:
            form = urllib.parse.parse_qs(raw_body.decode("utf-8", "replace"),
                                         keep_blank_values=True)
        except Exception:
            form = {}
        got = str((form.get("csrf") or [""])[0])
        if not self._admin_csrf_ok(got):
            self._send(403, "text/plain", b"403 invalid CSRF token")
            return

        def _f(name, default=""):
            return str((form.get(name) or [default])[0])

        try:
            if p == "/admin/revoke":
                kid = _f("key_id").strip()[:64]
                if kid:
                    d = _G()._lic_registry()
                    rec = d["keys"].get(kid)
                    if rec:
                        rec["revoked"] = True
                        rec["instance"] = ""
                        _G()._lic_registry_save(d)
                        _G()._audit("license.revoke", key_id=kid)
                self._send(303, "text/html", b"", extra={"Location": "/admin"})
                return
            if p == "/hosting/monitor":
                try:
                    _G()._monitor_clients(alert=False)
                except Exception as e:
                    print("  ⚠ monitor: %s" % e, flush=True)
                self._send(303, "text/html", b"", extra={"Location": "/hosting"})
                return
            clients = _G()._clients_load()
            cid = _f("id").strip()
            if p in ("/hosting/check", "/hosting/backup", "/hosting/restore",
                     "/hosting/delete"):
                if not _G()._valid_client_id(cid):
                    self._admin_action_error(400, "Invalid client id")
                    return
            if p in ("/hosting/backup", "/hosting/restore"):
                try:
                    if p.endswith("backup"):
                        bk = _G()._backup_client(cid)
                        _G()._audit("hosting.backup", client=cid, file=bk.get("name"))
                    else:
                        rs = _G()._restore_client(cid)
                        _G()._audit("hosting.restore", client=cid, file=rs)
                except Exception as e:
                    self._admin_action_error(500, "Operation failed", str(e))
                    return
            elif p == "/hosting/save":
                if cid and not _G()._valid_client_id(cid):
                    self._admin_action_error(400, "Invalid client id")
                    return
                rec = next((c for c in clients if c.get("id") == cid), None)
                if not rec:
                    rec = {"id": os.urandom(6).hex(), "created": int(time.time())}
                    clients.append(rec)
                for k in ("name", "contact", "plan", "url", "paid_until", "notes"):
                    if _f(k):
                        rec[k] = _f(k)[:300]
                _G()._clients_save(clients)
                _G()._audit("hosting.save", client=rec.get("id"))
            elif p == "/hosting/provision":
                try:
                    name, port, sub = _G()._validate_instance_params(
                        _f("name").strip() or "Client", _f("port"), _f("subdomain"))
                except ValueError as e:
                    self._admin_action_error(400, "Invalid provisioning data", str(e))
                    return
                plan = (_f("plan").strip() or "solo")[:40]
                try:
                    rec = _G()._provision_instance(name, port, sub, plan,
                                              _f("paid_until"))
                except ValueError as e:
                    # Windows/без systemd — це не 500, а неможливість функції тут
                    self._admin_action_error(400, "Provision unavailable", str(e))
                    return
                except Exception as e:
                    self._admin_action_error(500, "Provision failed", str(e))
                    return
                _pw = str(rec.pop("password", "") or "")
                rec["password_shown_once"] = bool(_pw)
                clients.append(rec)
                _G()._clients_save(clients)
                _G()._audit("hosting.provision", client=rec.get("id"),
                       port=rec.get("port"))
                # пароль показуємо РІВНО ОДИН РАЗ: у .gt_clients.json він не пишеться
                page = ("<!doctype html><meta charset='utf-8'><title>Client created</title>"
                        "<body style='font:14px system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                        "<h2>Client created</h2><p>client: <b>%s</b> · id: <code>%s</code> · port: %s</p>"
                        "<p>password (shown once, save it now): <code style='font-size:16px'>%s</code></p>"
                        "<p><a style='color:#7ad3a1' href='/hosting'>back to hosting</a></p></body>"
                        % (_html_mod.escape(str(rec.get("name") or "")),
                           _html_mod.escape(str(rec.get("id") or "")),
                           _html_mod.escape(str(rec.get("port") or "")),
                           _html_mod.escape(_pw)))
                self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))
                return
            elif p == "/hosting/delete":
                rec = next((c for c in clients if c.get("id") == cid), None)
                if rec and rec.get("service"):
                    try:
                        _G()._deprovision_instance(cid, purge=str(_f("purge")).strip().lower() in ("1", "true", "yes", "on"))
                    except Exception as e:
                        print("  ⚠ deprovision: %s" % e, flush=True)
                _G()._clients_save([c for c in clients if c.get("id") != cid])
                _G()._audit("hosting.delete", client=cid)
            else:  # /hosting/check
                for c in clients:
                    if c.get("id") == cid:
                        _u = ("http://127.0.0.1:%s" % c.get("port")) if c.get("port") else (c.get("url") or "")
                        ok, ver = _G()._client_health(_u)
                        c["last_ok"] = ok
                        c["last_check"] = int(time.time())
                        c["version"] = ver
                        c["status"] = "active" if ok else "down"
                _G()._clients_save(clients)
            self._send(303, "text/html", b"", extra={"Location": "/hosting"})
        except Exception as e:
            _G()._log_error("POST " + p, e)
            self._admin_action_error(500, "Admin action failed",
                                     "%s: %s" % (type(e).__name__, e))


    def _origin_ok(self):
        """CSRF-захист: мутація з браузера мусить нести токен із cookie.

        Запити без Origin (curl, скрипти, старі клієнти з Basic-auth) лишаються
        дозволеними — вони не підпадають під CSRF.
        """
        origin = (self.headers.get("Origin") or "").strip()
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if not origin:
            # Браузер завжди додає Origin до POST і Sec-Fetch-Site до кожного
            # запиту. Тому: cross-site/same-site -> відмова; запит із cookie-
            # сесією, але без Origin -> мусить мати CSRF-токен і бути same-origin
            # (адресний рядок). Без cookie (curl, Basic, CLI) CSRF не застосовний.
            if site in ("cross-site", "same-site"):
                return False
            if (self._cookie("gt_device") or self._cookie("gt_member")
                    or self._cookie("gt_admin")):
                return bool(self._csrf_check()) and site in ("same-origin", "none", "")
            return True
        if not self._csrf_check():
            return False
        try:
            netloc = urllib.parse.urlsplit(origin).netloc.lower()
        except Exception:
            return False
        host = (self.headers.get("Host") or "").strip().lower()
        return bool(host) and netloc == host


    def _cross_site(self):
        """True, якщо запит ініційовано з іншого сайту (браузер сам це каже)."""
        return (self.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site")


    def _device_token(self):
        """Signed device token bound to a server-side device record.

        Format: ts.device_id.signature, where the signature covers the device
        version, the timestamp and the id. The id is registered in the secrets
        file, so a single device can be revoked without logging everyone out.
        """
        ts = str(int(time.time()))
        ver = _G()._device_version()
        did = os.urandom(8).hex()
        _G()._device_register(did)
        sig = hmac.new(_G()._csrf_key(),
                       ("v2|" + ver + "|" + ts + "|" + did).encode("utf-8"),
                       "sha256").hexdigest()[:24]
        return ts + "." + did + "." + sig


    def _device_ok_owner(self):
        c = (self._cookie("gt_device") or "").strip()
        parts = c.split(".")
        if len(parts) != 3:
            # Legacy two-part tokens carried no device identity and could not be
            # revoked individually; they are no longer accepted (one-time
            # re-login after the upgrade).
            return False
        ts, did, sig = parts
        if not ts.isdigit() or not did:
            return False
        try:
            age = time.time() - int(ts)
        except Exception:
            return False
        if age < 0 or age > 90 * 86400:
            return False
        want = hmac.new(_G()._csrf_key(),
                        ("v2|" + _G()._device_version() + "|" + ts + "|" + did).encode("utf-8"),
                        "sha256").hexdigest()[:24]
        if not hmac.compare_digest(sig, want):
            return False
        return _G()._device_known(did)


    def _device_ok(self):
        if self._device_ok_owner():
            return True
        return _G()._team_member_from_cookie(self) is not None


    def _member(self):
        return _G()._team_member_from_cookie(self)


    def _cf_access_ok(self):
        """Cloudflare Access: запит має прийти від cloudflared на loopback.

        Cf-Access-* заголовки можна підробити, якщо порт доступний в обхід
        тунелю, тому вимагаємо loopback-peer + email + JWT-заголовок
        (повну перевірку підпису JWT робить cloudflared). Якщо заданий
        GT_ORIGIN_SECRET — додатково вимагаємо збіг X-Origin-Secret.
        """
        try:
            peer = str(self.client_address[0] or "")
        except Exception:
            peer = ""
        if peer not in ("127.0.0.1", "::1"):
            return False
        email = (self.headers.get("Cf-Access-Authenticated-User-Email") or "").strip()
        jwt = (self.headers.get("Cf-Access-Jwt-Assertion") or "").strip()
        if not email or not jwt:
            return False
        secret = (os.environ.get("GT_ORIGIN_SECRET") or "").strip()
        if not secret:
            # Fail closed: підпис Cf-Access-Jwt-Assertion тут не перевіряється
            # (це робить cloudflared), тому без спільного секрету будь-який
            # локальний процес міг підробити заголовки й отримати owner.
            if not getattr(_G(), "_cf_secret_warned", False):
                setattr(_G(), "_cf_secret_warned", True)
                print("  ⚠ Cloudflare Access: GT_ORIGIN_SECRET не задано — "
                      "режим вимкнено (fail closed)", flush=True)
            return False
        got = (self.headers.get("X-Origin-Secret") or "").strip()
        if not got or not hmac.compare_digest(got.encode("utf-8"),
                                              secret.encode("utf-8")):
            return False
        allow = (os.environ.get("GT_ACCESS_EMAILS") or "").strip()
        if allow:
            allowed = {e.strip().lower() for e in allow.split(",") if e.strip()}
            if email.lower() not in allowed:
                return False
        if email not in _G()._access_seen:
            _G()._access_seen.add(email)
            print(f"  🌐 Cloudflare Access: login {email}", flush=True)
        return True


    def _role(self):
        if _G().AUTH_MODE == "off":
            if _G().REQUIRE_ACCESS and not self._cf_access_ok():
                return "guest"      # REQUIRE_ACCESS має діяти і при AUTH=off
            return "owner"
        if _G().AUTH_MODE == "cloudflare":
            return "owner" if self._cf_access_ok() else "guest"
        if self._device_ok_owner() or self._auth_ok():
            return "owner"
        m = self._member()
        return str(m.get("role")) if m else "guest"


    def _role_gate(self):
        _p0 = self.path.split("?")[0]
        if _p0.startswith("/api/license/admin/") and _G()._admin_token_ok(self.headers.get("X-Admin-Token")):
            return True
        p = self.path.split("?")[0]
        # Collector agent authenticates with X-GT-TOKEN only (no browser session).
        if ((p.startswith("/api/taobao")
             or p in ("/api/secrets/request", "/api/secrets/status", "/api/secrets/save"))
                and "X-GT-TOKEN" in self.headers and self._collector_ok()):
            return True
        if (p in ("/join", "/pricing", "/api/license/register", "/api/license/release",
                 "/api/auth/recovery/request", "/api/auth/recovery/confirm",
                 "/manifest.json", "/favicon.ico", "/favicon-32.png", "/apple-touch-icon.png",
                 "/sw.js", "/icon.svg", "/icon.png", "/ledger.svg", "/demo", *_G()._ICON_ALIASES)
                or p.startswith("/admin") or p.startswith("/hosting")
                or p.startswith("/app-icon") or p.startswith("/assets/") or p.startswith("/logo/")
                or p.startswith("/docs/") or p.lstrip("/") in _G()._ICONS_B64
                or p.lstrip("/") in _G()._ICON_ALIASES or p.lstrip("/") in _G()._ICON_VERSIONED):
            return True
        role = self._role()
        if role == "owner":
            return True
        if role not in ("manager", "viewer"):
            self._json({"ok": False, "error": "auth required"}, code=401)
            return False
        # auth/секрети/запис налаштувань/експорти/бекапи/команда/ліцензія/імпорт
        if any(_path_under(p, x) for x in _G()._ROLE_OWNER_ONLY):
            self._json({"ok": False, "error": "owner only"}, code=403)
            return False
        # масове очищення/видалення — лише owner
        if any(_path_under(p, x) for x in _G()._ROLE_DESTRUCTIVE):
            self._json({"ok": False, "error": "owner only (destructive action)"},
                       code=403)
            return False
        # reader бачить налаштування, але змінювати їх може лише owner
        if p.startswith("/api/settings") and self.command not in ("GET", "HEAD"):
            self._json({"ok": False, "error": "owner only"}, code=403)
            return False
        if role == "viewer":
            if self.command not in ("GET", "HEAD"):
                self._json({"ok": False, "error": "read-only access"}, code=403)
                return False
            # налаштування — не бізнес-дані: viewer їх не читає
            if p.startswith("/api/settings"):
                self._json({"ok": False, "error": "read-only access"}, code=403)
                return False
            return True
        # manager: читання/запис бізнес-даних; руйнівні дії відсічені вище
        # і в хендлерах (force-clear, mail remove, очищення складу).
        return True


    def _step_up_ok(self, body, otp_key="otp"):
        """Require the current password and (if enabled) a current TOTP code."""
        if self._rate_limited():
            return False
        cur = str((body or {}).get("current") or "")
        if not _G()._verify_password(cur):
            self._note_auth_fail()
            return False
        if _G()._totp_enabled():
            code = str((body or {}).get(otp_key) or (body or {}).get("otp") or "")
            if not _G()._totp_verify(code):
                self._note_auth_fail()
                return False
        return True


    def _auth_ok(self):
        """Basic-auth: без пароля дашборд не віддається навіть у локальній мережі."""
        if _G()._totp_enabled():
            return False        # 2FA: тільки форма входу з кодом, Basic не обходить
        if not _G().AUTH_PASS and not _G().AUTH_HASH:
            return False          # порожній пароль = застосунок не працює (див. main)
        hdr = self.headers.get("Authorization", "")
        if not hdr.startswith("Basic "):
            return False
        try:
            raw = base64.b64decode(hdr[6:].strip(), validate=True)
            decoded = raw.decode("utf-8", "replace")
            user, _, pwd = decoded.partition(":")
            # compare_digest працює з bytes: str з не-ASCII кидав TypeError
            return (hmac.compare_digest(user.encode("utf-8"), _G().AUTH_USER.encode("utf-8"))
                    and _G()._verify_password(pwd))
        except Exception:
            return False


    def _client_ip(self):
        """Real client IP behind a trusted reverse proxy, else socket peer.

        Only a peer listed in GT_TRUSTED_PROXIES (default: loopback, where the
        desktop proxy and Caddy live) may supply X-Forwarded-For. The header is
        walked right-to-left and the first non-trusted hop wins, so a client
        cannot forge its address by prepending entries.
        """
        try:
            peer = self.client_address[0] if self.client_address else "?"
            trusted = (os.environ.get("GT_TRUSTED_PROXIES")
                       or "127.0.0.1,::1").strip()
            trusted_set = {p.strip() for p in trusted.split(",") if p.strip()}
            if peer in trusted_set and os.environ.get("GT_TRUST_PROXY", "0") == "1":
                xff = [v.strip() for v in
                       (self.headers.get("X-Forwarded-For") or "").split(",")
                       if v.strip()]
                for value in reversed(xff):
                    if value not in trusted_set:
                        return value
            return peer
        except Exception:
            return "?"


    def _rate_limited(self):
        """Блокування IP після багатьох невдалих спроб Basic-auth.

        GT_AUTH_NO_LIMIT=1 — вимкнути (коли браузер надсилає старий пароль
        і людина не може достукатись).
        """
        if os.environ.get("GT_AUTH_NO_LIMIT") == "1":
            return False
        ip = self._client_ip()
        now = time.time()
        with _G().Handler._auth_lock:
            fails, until = _G().Handler._auth_fails.get(ip, (0, 0.0))
            if until > now:
                return True
            if fails >= 20 and until <= now:
                _G().Handler._auth_fails[ip] = (0, now + 120)
                return True
            return False


    def _note_auth_fail(self):
        ip = self._client_ip()
        with _G().Handler._auth_lock:
            fails, until = _G().Handler._auth_fails.get(ip, (0, 0.0))
            _G().Handler._auth_fails[ip] = (fails + 1, until if until > time.time() else 0.0)


    def _collector_ok(self):
        """Колектор на ПК автентифікується токеном, а не паролем/сесією."""
        try:
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(self.headers.get("X-GT-TOKEN") or "")
            return bool(tok) and bool(got) and hmac.compare_digest(got, tok)
        except Exception:
            return False


    def _basic_ok_quiet(self):
        """Чи прийшли валідні Basic-дані (без відправки 401)."""
        if _G().AUTH_MODE == "off":
            return False
        if self._device_ok():
            return True
        return self._auth_ok()


    def _require_auth(self):
        if (self.path in ("/manifest.json", "/favicon.ico", "/favicon-32.png",
                          "/apple-touch-icon.png", "/sw.js",
                          "/icon.svg", "/icon.png", "/ledger.svg")
                or self.path.split("?")[0].lstrip("/") in _G()._ICONS_B64
                or self.path.split("?")[0] in ("/icon.svg", "/icon.png", "/ledger.svg")
                or self.path.startswith("/logo/") or self.path.startswith("/app-icon") or self.path.split("?")[0] == "/demo"
                or self.path.split("?")[0] in ("/docs/cookie-block-ua.html",
                                                  "/docs/cookie-block-ru.html",
                                                  "/docs/cookie-block.png", "/docs/DEMO.html")
                or posixpath.normpath(self.path.split("?")[0]).startswith("/docs/demo/")
                or self.path.split("?")[0].startswith("/app-icon")
                or self.path.split("?")[0] in ("/manifest.json", "/favicon.ico", "/favicon-32.png")
                or self.path.split("?")[0].lstrip("/") in _G()._ICON_ALIASES
                or self.path.split("?")[0].lstrip("/") in _G()._ICON_VERSIONED
                or self.path.split("?")[0] in ("/api/license/register", "/api/license/release",
                                                 "/api/auth/recovery/request", "/api/auth/recovery/confirm",
                                                "/admin", "/admin/revoke", "/join", "/hosting",
                                                "/hosting/save", "/hosting/check", "/hosting/delete",
                                                "/hosting/provision", "/hosting/backup", "/hosting/restore",
                                                "/hosting/monitor",
                                                "/pricing",
                                                "/api/license/admin/list", "/api/license/admin/revoke")):
            return True      # публічні статичні файли
        if (self.path.startswith("/api/taobao")
                or self.path.split("?")[0] in ("/api/secrets/request", "/api/secrets/status",
                                                 "/api/secrets/save")) and self._collector_ok():
            return True
        if _G().AUTH_MODE != "off" and self._device_ok():
            return True          # вже входили з цього пристрою
        # AUTH=off без REQUIRE_ACCESS — локальний режим без пароля.
        if _G().AUTH_MODE == "off" and not _G().REQUIRE_ACCESS:
            return True
        # Режим «за Cloudflare Access»: пароль не питаємо, але запит має
        # прийти від cloudflared на loopback із Cf-Access-* (див. _cf_access_ok).
        if _G().AUTH_MODE == "cloudflare" or _G().REQUIRE_ACCESS:
            if not self._cf_access_ok():
                self._send(403, "text/plain",
                           b"403 Forbidden - only via Cloudflare Access")
                return False
            return True
        if self._rate_limited():
            ip = self._client_ip()
            with _G().Handler._auth_lock:
                until = _G().Handler._auth_fails.get(ip, (0, 0.0))[1]
            left = max(1, int(until - time.time()))
            self._send(429, "text/plain",
                       ("429 Too Many Requests — забагато спроб пароля. "
                        "Спробуйте через %d с." % left).encode("utf-8"))
            return False
        if self._auth_ok():
            self._device_cookie = True       # запам'ятати пристрій
            ip = self._client_ip()
            with _G().Handler._auth_lock:
                _G().Handler._auth_fails.pop(ip, None)   # успішний вхід скидає лічильник
            return True
        # рахуємо ЛИШЕ реальні спроби з паролем (браузерний запит пароля — ні)
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        if auth_hdr:
            self._note_auth_fail()
            try:
                import base64 as _b64
                _u = _b64.b64decode(auth_hdr[6:] or "").decode("utf-8", "replace").split(":")[0]
                _u = "".join(c for c in _u if c.isprintable())[:32]
                print(f"  🔐 failed login: user «{_u[:32]}» · IP {self.client_address[0]}",
                      flush=True)
            except Exception:
                pass
        self._send(401, "text/plain", b"401 Unauthorized",
                   extra={"WWW-Authenticate": 'Basic realm="Game Tracker"'})
        return False


    def _desktop_host_ok(self):
        host = (self.headers.get("Host") or "").strip().lower()
        allowed_env = (os.environ.get("GT_ALLOWED_HOSTS") or "").strip()
        if allowed_env:
            allowed = {h.strip().lower() for h in allowed_env.split(",") if h.strip()}
            allowed |= {"127.0.0.1:%d" % _G().PORT, "localhost:%d" % _G().PORT,
                        "[::1]:%d" % _G().PORT}
            if not host or host not in allowed:
                self._send(403, "text/plain", b"403 forbidden host")
                return False
            return True
        _bind = str(getattr(_G(), "BIND", "127.0.0.1") or "").strip()
        if os.environ.get("GT_DESKTOP") != "1" and _bind not in ("127.0.0.1", "localhost", "::1", "::"):
            return True
        # loopback-порт доступний будь-якому локальному процесу: Host
        # перевіряємо завжди (DNS-rebinding на 127.0.0.1), не лише в десктопі
        ok = {"127.0.0.1:%d" % _G().PORT, "localhost:%d" % _G().PORT, "[::1]:%d" % _G().PORT}
        if host not in ok:
            self._send(403, "text/plain", b"403 forbidden host")
            return False
        return True


    def do_HEAD(self):
        self._head_only = True
        if not self._desktop_host_ok():
            return
        try:
            self._route_get()
        except Exception as e:
            _G()._log_error("HEAD " + self.path, e)


    def _recovery_handler(self):
        import secrets as _secrets, smtplib, ssl
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n < 0 or n > 64 * 1024:
            self._json({"ok": False, "error": "request too large"}, code=413); return
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self._json({"ok": False, "error": "invalid JSON"}, code=400); return
        email = str(body.get("email") or "").strip().lower()[:200]
        sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
        configured = str(sec.get("recovery_email") or (_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("recovery_email") or "").strip().lower()
        if not configured:
            self._json({"ok": False, "error_code": "recovery_not_configured",
                        "error": "Recovery email is not configured"}, code=400); return
        if email != configured:
            # не розкриваємо, чи існує такий recovery-email
            self._json({"ok": True, "sent": True}); return
        ip = self._client_ip()
        now = time.time()
        if self.path.split("?")[0].endswith("/request"):
            # ліміт 3/15 хв — ТІЛЬКИ для /request; /confirm має власний лічильник
            with _G()._RECOVERY_LOCK:
                rows = [t for t in _G()._RECOVERY_REQUESTS.get(ip, []) if now - t < 900]
                if len(rows) >= 3:
                    self._json({"ok": False, "error_code": "too_many_requests",
                                "error": "Too many recovery requests"}, code=429); return
                rows.append(now); _G()._RECOVERY_REQUESTS[ip] = rows
            # 8-значний код (простір 10^8) замість 6-значного: TTL 10 хв і
            # ліміти спроб ті самі, але перебір дорожчий у 100 разів.
            code = "%08d" % _secrets.randbelow(100000000)
            exp = int(now + 600)
            sig = hmac.new(_G()._csrf_key(), ("recovery|" + email + "|" + code + "|" + str(exp)).encode("utf-8"), "sha256").hexdigest()
            prev_hash = str(sec.get("recovery_code_hash") or "")
            try:
                prev_exp = int(sec.get("recovery_exp") or 0)
            except (TypeError, ValueError):
                prev_exp = 0
            # Park a still-valid code in the previous slot: an unauthenticated
            # /request must not invalidate the code the owner already received.
            keep_prev = bool(prev_hash) and prev_exp > int(now)
            try:
                _tries_old = int(sec.get("recovery_tries") or 0)
            except (TypeError, ValueError):
                _tries_old = 0
            _G()._save_secrets({
                "recovery_code_hash": sig, "recovery_exp": exp,
                "recovery_code_prev_hash": prev_hash if keep_prev else "",
                "recovery_code_prev_exp": prev_exp if keep_prev else 0,
                # не скидаємо лічильник, поки чинний код лишається в prev-слоті
                "recovery_tries": _tries_old if keep_prev else 0})
            user = str(sec.get("smtp_user") or sec.get("gmail_user") or configured)
            pw = str(sec.get("smtp_pass") or sec.get("gmail_pass") or "")
            try:
                msg = ("From: " + user + "\r\nTo: " + email + "\r\nSubject: Ledger recovery code\r\n\r\n"
                       + "Your Ledger recovery code: " + code + "\r\nIt expires in 10 minutes.")
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context()) as sm:
                    sm.login(user, pw)
                    sm.sendmail(user, [email], msg)
            except Exception:
                self._json({"ok": False, "error_code": "email_send_failed",
                            "error": "Failed to send the recovery email"}, code=502); return
            self._json({"ok": True, "sent": True}); return
        # confirm: ліміт перевіряємо ДО коду, а весь read-check-write —
        # під _RECOVERY_LOCK (паралельні /confirm з одним кодом проходили обидва)
        with _G()._RECOVERY_LOCK:
            fails = [t for t in _G()._RECOVERY_CONFIRMS.get(ip, []) if now - t < 900]
            if len(fails) >= 10:
                self._json({"ok": False, "error_code": "too_many_attempts",
                            "error": "Too many recovery attempts"}, code=429)
                return
            sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            code = str(body.get("code") or "").strip()[:12]
            new = str(body.get("new_password") or "")
            try:
                exp = int(sec.get("recovery_exp") or 0)
                tries = int(sec.get("recovery_tries") or 0)
            except Exception:
                exp, tries = 0, 99
            if tries >= 10:
                self._json({"ok": False, "error_code": "too_many_attempts",
                            "error": "Too many recovery attempts"}, code=429)
                return
            code_ok = False
            for _h, _e in ((str(sec.get("recovery_code_hash") or ""),
                            int(sec.get("recovery_exp") or 0)),
                           (str(sec.get("recovery_code_prev_hash") or ""),
                            int(sec.get("recovery_code_prev_exp") or 0))):
                if not _h or _e < now:
                    continue
                want = hmac.new(_G()._csrf_key(),
                                ("recovery|" + email + "|" + code + "|" + str(_e)).encode("utf-8"),
                                "sha256").hexdigest()
                if hmac.compare_digest(want, _h):
                    code_ok = True
                    break
            if not code_ok:
                fails.append(now)
                _G()._RECOVERY_CONFIRMS[ip] = fails
                _G()._save_secrets({"recovery_tries": tries + 1})
                self._json({"ok": False, "error_code": "invalid_code",
                            "error": "Invalid or expired code"}, code=401)
                return
            if len(new) < 8:
                self._json({"ok": False, "error_code": "password_too_short",
                            "error": "Password must be at least 8 characters"}, code=400)
                return
            _G()._RECOVERY_CONFIRMS.pop(ip, None)
            _new_hash = _G()._hash_password(new)
            # інвалідуємо всі старі сесії (+1 device_version + новий session_key)
            _G()._revoke_sessions({"auth_hash": _new_hash, "auth_pass": "",
                              "totp_secret": "", "totp_enabled": False, "totp_pending": "",
                              "totp_recovery": [], "recovery_code_hash": "", "recovery_exp": 0,
                              "recovery_code_prev_hash": "", "recovery_code_prev_exp": 0,
                              "recovery_tries": 0})
            setattr(_G(), "AUTH_HASH", _new_hash)
            setattr(_G(), "AUTH_PASS", "")
            setattr(_G(), "AUTH_MODE", "basic")
        self._json({"ok": True, "reset": True})


    def _send(self, code, ct, data, extra=None):
        if isinstance(data, str): data = data.encode()
        nonce = ""
        # Підстановка nonce — ТІЛЬКИ для HTML: інакше випадковий рядок
        # __CSP_NONCE__ у даних (назва угоди, .md у /docs, CSV) переписувався б
        # у кожній відповіді й зберігався б назад у файли (Bug 2026-12-02).
        if "text/html" in (ct or "").lower() and b"__CSP_NONCE__" in data:
            nonce = _G()._csp_nonce()
            data = data.replace(b"__CSP_NONCE__", nonce.encode("ascii"))
            extra = dict(extra or {})
            extra["Content-Security-Policy"] = _G()._csp_header(nonce)
        dev_cookie = None
        if getattr(self, "_device_cookie", False) and code == 200:
            self._device_cookie = False
            dev_cookie = ("gt_device=" + self._device_token()
                          + "; Path=/; Max-Age=7776000; HttpOnly; SameSite=Lax")
            if self._is_https():
                dev_cookie += "; Secure"
        try:
            self.send_response(code)
            if code != 304:
                # для бінарних типів charset не потрібен
                bin_type = ct.startswith(("image/", "font/", "application/zip",
                                          "application/octet-stream", "application/x-icon",
                                          "application/pdf", "application/x-x509-ca-cert"))
                if bin_type or "charset=" in ct.lower():
                    self.send_header("Content-Type", ct)
                else:
                    self.send_header("Content-Type", ct + "; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
            self.send_header("Connection", "close")
            if dev_cookie:
                self.send_header("Set-Cookie", dev_cookie)
            for k, v in _G()._SECURITY_HEADERS.items():
                if k == "Cache-Control" and extra and "Cache-Control" in extra:
                    continue          # іконкам дозволяємо кеш
                if k == "Content-Security-Policy" and extra and "Content-Security-Policy" in extra:
                    continue          # HTML-відповідь несе власний CSP із nonce
                self.send_header(k, v)
            if self._is_https():
                self.send_header("Strict-Transport-Security", "max-age=31536000")
            for k, vals in (extra or {}).items():
                # кілька Set-Cookie (logout чистить gt_device і gt_member) — це
                # список, і кожен елемент треба відправити окремим заголовком:
                # send_header(k, list) робив один битий рядок "['...', '...']".
                items = vals if isinstance(vals, (list, tuple)) else [vals]
                for v in items:
                    if "\r" in str(v) or "\n" in str(v) or "\r" in str(k) or "\n" in str(k):
                        continue
                    if str(k).lower() == "set-cookie" and self._is_https() and "; secure" not in str(v).lower():
                        v = str(v) + "; Secure"
                    self.send_header(k, v)
            self.end_headers()
            if data and not getattr(self, "_head_only", False):
                self.wfile.write(data)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass


    def send_error(self, code, message=None, explain=None):
        """Стандартні сторінки помилок (501 unsupported method, 400 malformed,
        414/431 від parse_request) теж мусять нести security-заголовки.

        Пишемо відповідь руками: на етапі помилки розбору запиту частина
        атрибутів BaseHTTPRequestHandler ще не існує, а stdlib-шлях через
        send_response()/log_request() падає або дублює заголовки (Bug 2026-12-02).
        """
        try:
            code_i = int(code)
        except Exception:
            code_i = 500
        try:
            reason = self.responses.get(code_i, ("Error",))[0]
        except Exception:
            reason = "Error"
        body = (message or ("HTTP %d %s" % (code_i, reason))).encode("utf-8", "replace")
        if getattr(self, "_head_only", False):
            body = b""
        try:
            head = ("HTTP/1.1 %d %s\r\n" % (code_i, reason)).encode("latin-1", "replace")
            head += b"Content-Type: text/plain; charset=utf-8\r\n"
            head += ("Content-Length: %d\r\n" % len(body)).encode("latin-1")
            head += b"Connection: close\r\n"
            for _k, _v in _G()._SECURITY_HEADERS.items():
                try:
                    head += ("%s: %s\r\n" % (_k, _v)).encode("latin-1", "replace")
                except Exception:
                    continue
            self.wfile.write(head + b"\r\n" + body)
            self.wfile.flush()
        except Exception:
            try:
                super().send_error(code, message, explain)
            except Exception:
                pass


    def _json(self, obj, code=200, extra=None):
        """JSON + gzip + ETag: 970 КБ відповіді стискаються в ~8 разів,
        а повторні запити без змін отримують 304."""
        # allow_nan=False: NaN/Infinity не є валідним JSON і ламають JSON.parse
        raw = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        etag = '"' + hashlib.sha1(raw, usedforsecurity=False).hexdigest()[:20] + '"'
        inm = (self.headers.get("If-None-Match") or "").strip()
        if code == 200 and inm and etag in [t.strip() for t in inm.split(",")]:
            self._send(304, "application/json", b"", extra={"ETag": etag})
            return
        extra = dict(extra or {})
        extra.update({"ETag": etag, "Vary": "Accept-Encoding"})
        if len(raw) > 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
            raw = gzip.compress(raw, 5)
            extra["Content-Encoding"] = "gzip"
        self._send(code, "application/json", raw, extra=extra)


    def log_message(self, *a): pass
