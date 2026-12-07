#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Методи HTTP-обробника. Витягнуто з game_tracker.py."""
import sys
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


class PostRoutes:
    def _route_post(self):
        # маршрути в POST порівнюються з чистим шляхом: ?query більше не дає 404
        if "?" in self.path:
            self.path = self.path.split("?", 1)[0]
        if self.path in ("/api/auth/recovery/request", "/api/auth/recovery/confirm"):
            self._recovery_handler(); return
        # вхід/вихід — публічні (без пароля й без CSRF-токена)
        if self.path in ("/api/login", "/api/logout"):
            try:
                n = int(self.headers.get("Content-Length", 0) or 0)
            except Exception:
                n = 0
            raw = self.rfile.read(n) if 0 < n <= 64 * 1024 else b""
            try:
                body = json.loads(raw) if raw else {}
            except Exception:
                body = {}
            if self.path == "/api/logout":
                if not self._origin_ok():
                    self._json({"ok": False, "error_code": "csrf_token_missing",
                                "error": "CSRF: reload the page (Ctrl+F5)"}, code=403)
                    return
                # Hapus cookie selalu; revoke global HANYA jika pemanggil punya sesi
                # yang valid. Endpoint ini publik, jadi tanpa cek ini siapa pun bisa
                # melogout semua perangkat (nuisance/DoS).
                # Глобальний відклик — лише власник. Учасник команди (viewer)
                # інакше міг викинути власника з усіх пристроїв (Bug 2026-12-02).
                _is_owner = False
                try:
                    _is_owner = (bool(self._device_ok() or self._auth_ok())
                                 and self._role() == "owner")
                except Exception:
                    _is_owner = False
                if _is_owner:
                    try:
                        _G()._revoke_sessions()
                        _G()._audit("auth.logout", revoke_all=True)
                    except Exception as _le:
                        print(f"  ⚠ logout revoke: {_le}", flush=True)
                self._json({"ok": True}, extra={"Set-Cookie": [
                    "gt_device=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
                    "gt_member=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"]})
                return
            if self._rate_limited():
                self._json({"ok": False, "error_code": "too_many_attempts",
                            "error": "Too many attempts - try again later"}, code=429)
                return
            pw = str((body or {}).get("password") or "")
            if not ((_G().AUTH_PASS or _G().AUTH_HASH) and _G()._verify_password(pw)):
                self._note_auth_fail()
                print(f"  🔐 failed login (form) · IP {self._client_ip()}", flush=True)
                self._json({"ok": False, "error_code": "invalid_password",
                            "error": "Invalid password"}, code=401)
                return
            otp = str((body or {}).get("otp") or "").strip()
            if _G()._totp_enabled() and not _G()._totp_verify(otp) and not _G()._recovery_consume(otp):
                self._note_auth_fail()
                self._json({"ok": False,
                            "error_code": "invalid_otp" if otp else "otp_required",
                            "error": "Invalid 2FA code" if otp else "Enter the 2FA code"},
                           code=401)
                return
            ip = self._client_ip()
            with _G().Handler._auth_lock:
                _G().Handler._auth_fails.pop(ip, None)
            cookie = ("gt_device=" + self._device_token()
                      + "; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
            if self._is_https():
                cookie += "; Secure"
            self._json({"ok": True}, extra={"Set-Cookie": cookie})
            _G()._audit("auth.login", ip=ip)
            print(f"  🔑 device login · IP {ip}", flush=True)
            return
        _admin_p = self.path.split("?")[0]
        if _admin_p == "/join":
            self._join_post()
            return
        if _admin_p in ("/admin", "/hosting"):
            self._admin_login(_admin_p)
            return
        if _admin_p in _G()._ADMIN_ACTION_PATHS:
            # Separate cookie session: do not fall through to dashboard CSRF.
            self._admin_action(_admin_p)
            return
        if not self._require_auth():
            return
        if not self._role_gate():
            return
        if not self._origin_ok():
            self._json({"ok": False, "error_code": "csrf_token_missing",
                        "error": "CSRF: reload the page (Ctrl+F5) - the browser did not send the token"},
                       code=403); return
        _auth_change_paths = ("/api/auth/toggle", "/api/auth/password",
                              "/api/2fa/setup", "/api/2fa/enable",
                              "/api/2fa/disable", "/api/2fa/recovery")
        if (os.environ.get("GT_ALLOW_AUTH_CHANGES") == "0"
                and self.path.split("?")[0] in _auth_change_paths):
            self._json({"ok": False,
                        "error": "auth changes are disabled on this hosted instance"},
                       code=403)
            return
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        body_limit = 60 * 1024 * 1024 if self.path in ("/api/backup/import", "/api/backup/inspect") else self.MAX_BODY
        if n < 0 or n > body_limit:
            self._json({"ok": False, "error": "request body too large"}, code=413); return
        raw_body = self.rfile.read(n) if n else b""
        if self.path == "/api/backup/inspect":
            try:
                self._json(_G()._inspect_backup_zip(raw_body, self.headers.get("X-Backup-Password", "")))
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/import":
            try:
                _res = _G()._import_backup_zip(raw_body, self.headers.get("X-Backup-Password", ""))
                if _res.get("ok"):
                    # кеші/UI не мають лишатися зі старими даними після імпорту
                    try:
                        _G()._inv_load(); _G()._mailq_load()
                    except Exception:
                        pass
                    try:
                        _G().Handler.html_bytes = _G()._render_html().encode("utf-8")
                    except Exception:
                        pass
                    try:
                        _G()._taobao_load()
                    except Exception:
                        pass
                self._json(_res)
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                _G()._log_error("POST " + self.path, e)
                self._json({"ok": False, "error": "internal error"}, code=500)
            return
        try:
            body = json.loads(raw_body) if raw_body else {}
        except Exception as ex:
            self._json({"ok": False, "error": f"invalid JSON: {ex}"}, code=400); return
        if not isinstance(body, dict):
            self._json({"ok": False, "error": "JSON must be an object"}, code=400); return
        if self.path == "/api/auth/toggle":
            try:
                enabled = bool(body.get("enabled"))
                if not (enabled and _G().AUTH_MODE == "off") and not self._step_up_ok(body):
                    self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403)
                    return
                st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                if enabled:
                    new = str(body.get("new") or "")
                    if len(new) < 8:
                        self._json({"ok": False, "error_code": "password_too_short",
                            "error": "Password must be at least 8 characters"}, code=400)
                        return
                    _h = _G()._hash_password(new)     # один хеш для диска й пам'яті
                    _G()._save_secrets({"auth_hash": _h, "auth_pass": ""})
                    _G()._revoke_sessions({"auth_hash": _h, "auth_pass": ""})
                    setattr(_G(), "AUTH_HASH", _h)
                    setattr(_G(), "AUTH_PASS", "")
                    setattr(_G(), "AUTH_MODE", "basic")
                else:
                    setattr(_G(), "AUTH_MODE", "off")
                st["auth_enabled"] = enabled
                _G()._atomic_dump(_G().SETTINGS_FILE, st)
                self._json({"ok": True, "auth_enabled": enabled})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/auth/password":
            if _G().AUTH_MODE == "off":
                self._json({"ok": False, "reason": "auth_off", "error_code": "password_disabled",
                            "error": "Password sign-in is disabled (GT_AUTH=off). Use Cloudflare Access."},
                           code=400)
                return
            if self._rate_limited():
                self._json({"ok": False, "error_code": "too_many_attempts",
                            "error": "Too many attempts - try again later"}, code=429)
                return
            old = str(body.get("old") or "")
            new = str(body.get("new") or "")
            if not _G()._verify_password(old):
                self._note_auth_fail()
                self._json({"ok": False, "error_code": "invalid_password",
                        "error": "Invalid current password"}, code=401); return
            if _G()._totp_enabled() and not _G()._totp_verify(str(body.get("otp") or "")):
                self._note_auth_fail()
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401); return
            if len(new) < 8:
                self._json({"ok": False, "error_code": "password_too_short",
                        "error": "New password must be at least 8 characters"}); return
            if _G()._verify_password(new):
                self._json({"ok": False, "error_code": "password_same",
                        "error": "New password is the same as the current one"}); return
            try:
                _new_hash = _G()._hash_password(new)
                # ротація ключа сесії + +1 device_version: інші пристрої/вкрадені
                # cookies розлогінюються, а поточний пристрій отримує свіжий gt_device.
                _G()._revoke_sessions({"auth_hash": _new_hash, "auth_pass": ""})
                _G().AUTH_HASH = _new_hash
                _G().AUTH_PASS = ""
                # поточний пристрій лишається залогіненим: _send() додасть
                # свіжий gt_device (новий device_version + session_key).
                self._device_cookie = True
                _G()._audit("auth.password_change", revoke_other_devices=True)
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/https/save":
            try:
                with _G()._WRITE_LOCK:
                    st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                    if "enabled" in body:
                        st["https_enabled"] = bool(body.get("enabled"))
                    if "cert" in body:
                        st["https_cert"] = str(body.get("cert") or "").strip()
                    if "key" in body:
                        st["https_key"] = str(body.get("key") or "").strip()
                    _G()._atomic_dump(_G().SETTINGS_FILE, st)
                self._json({"ok": True, "active": bool(_G()._https_opts()), "restart": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/https/generate":
            self._json(_G()._https_gen())
            return
        if self.path == "/api/backup/restore":
            try:
                raw = str(body.get("file") or "")
                name = os.path.basename(raw)
                if not raw or name != raw:
                    raise ValueError("invalid file name")
                prefix_map = (
                    ("gt_pl_", _G().PL_FILE, "pl"), ("gt_eldorado_", _G().ED_FILE, "ed"),
                    ("gt_goal_", _G().GOAL_FILE, "goal"),
                    ("snap_pl_", _G().PL_FILE, "pl"), ("snap_ed_", _G().ED_FILE, "ed"),
                    ("snap_settings_", _G().SETTINGS_FILE, "settings"),
                    ("snap_inv_", _G().INVENTORY_FILE, "inv"),
                    ("snap_mail_", _G().MAIL_QUEUE_FILE, "mail"),
                )
                found = next(((t, k) for pref, t, k in prefix_map
                              if name.startswith(pref)), None)
                if not found:
                    raise ValueError("unknown backup type")
                target, kind = found
                src = os.path.join(_G().BACKUP_DIR, name)
                if not os.path.isfile(src):
                    raise ValueError("backup not found")
                with open(src, encoding="utf-8") as f:
                    data = json.load(f)
                # страховка: копія поточного стану перед відновленням
                if os.path.exists(target):
                    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                    pref = {"pl": "gt_pl", "ed": "gt_eldorado", "goal": "gt_goal",
                            "settings": "gt_settings", "inv": "gt_inventory",
                            "mail": "gt_mail"}.get(kind, "gt_backup")
                    shutil.copy2(target, os.path.join(_G().BACKUP_DIR, f"{pref}_before_restore_{ts}.json"))
                if kind == "pl":
                    data = _G()._clean_pl(data)
                elif kind == "ed":
                    data = _G()._clean_ed(data)
                elif kind == "inv":
                    data = _G()._inv_clean(data)
                elif kind == "settings":
                    data = _G()._clean_settings_import(data)
                elif kind == "goal":
                    if not isinstance(data, dict):
                        raise ValueError("backup must be an object")
                elif kind == "mail":
                    if not isinstance(data, list):
                        raise ValueError("mail backup must be a list")
                if kind == "settings":
                    # НЕ перезаписуємо файл цілком: instance_id/paid/license-поля
                    # не мають зникати через snap_settings
                    with _G()._WRITE_LOCK:
                        cur = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                        if not isinstance(cur, dict):
                            cur = {}
                        cur.update(data)
                        try:
                            _G()._apply_fee_profiles(cur)
                        except Exception:
                            pass
                        _G()._atomic_write(
                            target, json.dumps(cur, ensure_ascii=False, indent=2,
                                               allow_nan=False))
                    try:
                        _G().Handler.html_bytes = _G()._render_html().encode("utf-8")
                    except Exception:
                        pass
                else:
                    with _G()._WRITE_LOCK:
                        _G()._atomic_write(target, json.dumps(data, ensure_ascii=False,
                                                              indent=2, allow_nan=False))
                try:
                    if kind == "inv":
                        _G()._inv_load()
                    elif kind == "mail":
                        _G()._mailq_load()
                except Exception:
                    pass
                self._json({"ok": True, "file": name, "kind": kind,
                            "count": len(data) if isinstance(data, list) else None})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/backup/export/encrypted":
            try:
                pw = str(body.get("password") or "")
                raw, _m = _G()._build_backup_zip()
                enc = _G()._encrypt_backup(raw, pw)
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
                return
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
                return
            name = "ledger_backup_%s.ledger.enc" % datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
            self._send(200, "application/octet-stream", enc,
                       extra={"Content-Disposition": f'attachment; filename="{name}"',
                              # те саме для зашифрованого експорту
                              "X-Backup-Excluded":
                                  ".gt_audit.json; .gt_team.json invite tokens"})
            return
        if self.path == "/api/backup/restore-test":
            try:
                names = sorted(f for f in os.listdir(_G().BACKUP_DIR) if f.startswith("gt_enc_") and f.endswith(".ledger.enc"))
                if not names:
                    self._json({"ok": True, "encrypted": False, "note": "немає encrypted-бекапів"}); return
                pw = _G()._backup_password()
                if not pw:
                    self._json({"ok": False, "error": "немає пароля шифрування"}); return
                with open(os.path.join(_G().BACKUP_DIR, names[-1]), "rb") as f:
                    data = f.read()
                v = _G()._restore_test_backup(data, pw)
                v["encrypted"] = True; v["file"] = names[-1]
                self._json(v)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/verify":
            try:
                names = sorted(f for f in os.listdir(_G().BACKUP_DIR) if f.startswith("gt_enc_") and f.endswith(".ledger.enc"))
                if not names:
                    self._json({"ok": True, "encrypted": False, "note": "немає encrypted-бекапів"}); return
                pw = _G()._backup_password()
                if not pw:
                    self._json({"ok": False, "error": "немає пароля шифрування"}); return
                with open(os.path.join(_G().BACKUP_DIR, names[-1]), "rb") as f:
                    data = f.read()
                v = _G()._verify_backup_zip(data, pw)
                v["encrypted"] = True
                v["file"] = names[-1]
                self._json(v)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/encrypt":
            try:
                enable = bool(body.get("enabled"))
                pw = str(body.get("password") or "")
                with _G()._WRITE_LOCK:
                    st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                    st["backup_encrypt"] = enable
                    _G()._atomic_dump(_G().SETTINGS_FILE, st)
                    sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
                    if enable and pw:
                        protected = _G()._dpapi_protect(pw)
                        if protected:
                            sec["backup_password_dpapi"] = protected
                            sec.pop("backup_password", None)
                        else:
                            sec["backup_password"] = pw
                            sec.pop("backup_password_dpapi", None)
                    elif not enable:
                        sec.pop("backup_password", None)
                        sec.pop("backup_password_dpapi", None)
                    _G()._atomic_dump(_G().SECRETS_FILE, sec)
                self._json({"ok": True, "enabled": enable,
                            "has_password": bool(os.environ.get("GT_BACKUP_PASSWORD") or pw),
                            "protected": bool(_G()._dpapi_protect(pw)) if (enable and pw) else False})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/backup/run":
            res = _G().do_backup()
            files = sorted(os.listdir(_G().BACKUP_DIR)) if os.path.exists(_G().BACKUP_DIR) else []
            self._json({"ok": True, "files": files[-10:], "cloud": res.get("cloud")})
            return
        if self.path == "/api/logout/all":
            if self._role() != "owner":
                self._json({"ok": False, "error": "лише власник може скинути всі сесії"}, code=403)
                return
            _G()._revoke_sessions()
            _G()._audit("auth.logout_all")
            self._json({"ok": True}, extra={"Set-Cookie":
                       "gt_device=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"})
            return
        if self.path == "/api/2fa/setup":
            if not self._step_up_ok(body):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            if _G().AUTH_MODE == "off":
                self._json({"ok": False, "error_code": "enable_password_first",
                            "error": "Enable a login password first"}, code=400)
                return
            secret = _G()._totp_new_secret()
            _G()._save_secrets({"totp_pending": secret})
            _G()._audit("2fa.setup")
            self._json({"ok": True, "secret": secret, "uri": _G()._totp_uri(secret)})
            return
        if self.path == "/api/2fa/enable":
            if not self._step_up_ok(body):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            secret = str((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("totp_pending") or "")
            if not secret:
                self._json({"ok": False, "error_code": "setup_secret_first",
                            "error": "Generate the 2FA secret first"}, code=400)
                return
            if not _G()._totp_verify_secret(secret, body.get("code")):
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401)
                return
            _G()._save_secrets({"totp_secret": secret, "totp_enabled": True, "totp_pending": ""})
            _G()._revoke_sessions()
            self._device_cookie = True
            codes = _G()._recovery_generate()
            _G()._audit("2fa.enabled")
            self._json({"ok": True, "enabled": True, "recovery": codes})
            return
        if self.path == "/api/2fa/recovery":
            if not _G()._totp_enabled():
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "2FA is not enabled"}, code=400)
                return
            if not self._step_up_ok(body, otp_key="code"):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            # код уже перевірено в _step_up_ok(); повторний _totp_verify()
            # відхиляв його як replay (st <= used) у тому ж 30-секундному вікні
            codes = _G()._recovery_generate()
            _G()._audit("2fa.recovery")
            self._json({"ok": True, "recovery": codes})
            return
        if self.path == "/api/2fa/disable":
            if not self._step_up_ok(body, otp_key="code"):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            # код уже перевірено в _step_up_ok() (повторна перевірка = replay)
            _G()._save_secrets({"totp_secret": "", "totp_enabled": False, "totp_pending": "", "totp_recovery": []})
            _G()._audit("2fa.disabled")
            self._json({"ok": True, "enabled": False})
            return
        if self.path == "/api/license/activate":
            try:
                # read-check-write під локом: інакше два одночасні activate
                # одного ключа могли обидва пройти перевірку "not bound" (TOCTOU).
                with _G()._LICENSE_LOCK:
                    _key = str(body.get("code") or "").strip()
                    _iid = _G()._instance_id()
                    if _G()._license_server_mode() or _G()._license_server_url() == "local":
                        _res = _G()._license_register_local(_key, _iid)
                    else:
                        _res = _G()._license_register_remote(_key, _iid)
                    if not _res.get("ok"):
                        raise ValueError(_res.get("error") or "activation failed")
                    _bound = _res["license"]["code"]
                    _inf = _G().lic.verify(_bound, _iid) if _G().lic else None
                    if not _inf:
                        raise ValueError("license server returned an invalid token")
                    _G()._license_store(_bound, _key)
                try:
                    _G().Handler.html_bytes = _G()._render_html().encode("utf-8")
                except Exception:
                    pass
                _G()._audit("license.activate", plan=_inf.get("plan"), exp=_inf.get("exp"),
                       instance=_iid[:8], features=",".join(_inf.get("features") or []))
                self._json({"ok": True, "license": _inf, "paid": _G()._license_paid()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/license/deactivate":
            try:
                _claim = _G()._license_claim()
                _iid = _G()._instance_id()
                if _claim:
                    try:
                        if _G()._license_server_mode() or _G()._license_server_url() == "local":
                            _G()._license_release_local(_claim, _iid)
                        else:
                            _G()._license_release_remote(_claim, _iid)
                    except Exception as _re:
                        print(f"  ⚠ license release: {_re}", flush=True)
                if _G().lic:
                    _G().lic.clear(_G()._BASE_DIR)
                try:
                    _G().Handler.html_bytes = _G()._render_html().encode("utf-8")
                except Exception:
                    pass
                _G()._audit("license.deactivate")
                self._json({"ok": True, "paid": _G()._license_paid()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path in ("/api/license/register", "/api/license/release"):
            try:
                if self._rate_limited():
                    self._json({"ok": False, "error": "too many attempts"}, code=429)
                    return
                if not _G()._license_server_mode():
                    self._json({"ok": False, "error": "not a license server"}, code=404)
                    return
                _key = str(body.get("key") or body.get("code") or "").strip()
                _iid = str(body.get("instance_id") or "").strip()[:64]
                if not _key or not _iid:
                    self._json({"ok": False, "error": "key and instance_id required"}, code=400)
                    return
                if self.path.endswith("/register"):
                    _res = _G()._license_register_local(_key, _iid)
                else:
                    _res = _G()._license_release_local(_key, _iid)
                if not _res.get("ok"):
                    self._note_auth_fail()      # rate-limit підбору ключів
                self._json(_res)
            except ValueError as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=409)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=500)
            return
        if self.path in ("/api/license/admin/list", "/api/license/admin/revoke"):
            try:
                if self._rate_limited():
                    self._json({"ok": False, "error": "too many attempts"}, code=429)
                    return
                if not _G()._admin_token_ok(self.headers.get("X-Admin-Token")):
                    self._note_auth_fail()
                    self._json({"ok": False, "error": "admin token required"}, code=401)
                    return
                _d = _G()._lic_registry()
                if self.path.endswith("/revoke"):
                    _key = str(body.get("key") or "").strip()
                    _kid = str(body.get("key_id") or _G()._key_id(_key))
                    _rec = _d["keys"].get(_kid)
                    if not _rec and _key:
                        for _cand in _G()._key_ids(_key):
                            if _cand in _d["keys"]:
                                _kid, _rec = _cand, _d["keys"][_cand]
                                break
                    if not _rec:
                        self._json({"ok": False, "error": "key not found"}, code=404)
                        return
                    _rec["revoked"] = True
                    _rec["instance"] = ""
                    _G()._lic_registry_save(_d)
                    _G()._audit("license.revoke", key_id=_kid)
                    self._json({"ok": True, "revoked": _kid})
                    return
                _rows = [dict(k=v, key_id=k) for k, v in _d["keys"].items()]
                _rows.sort(key=lambda x: x.get("activated_at") or 0, reverse=True)
                self._json({"ok": True, "count": len(_rows), "keys": _rows,
                            "admin_token_hint": ""})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=500)
            return
        if self.path in ("/api/team/invite", "/api/team/remove", "/api/team/revoke"):
            try:
                if self._role() != "owner":
                    self._json({"ok": False, "error": "owner only"}, code=403)
                    return
                if not (_G()._license_has("team") or _G()._license_has("hosted")):
                    self._json({"ok": False, "error": "team plan required"}, code=402)
                    return
                d = _G()._team_load()
                if self.path.endswith("/invite"):
                    _role = str(body.get("role") or "viewer")
                    _role = _role if _role in ("manager", "viewer") else "viewer"
                    _name = str(body.get("name") or "Team member")[:60]
                    _days = max(1, min(365, int(body.get("days") or 30)))
                    _tok = os.urandom(16).hex()
                    d["invites"].append({"token": _tok, "role": _role, "name": _name,
                                         "created": int(time.time()),
                                         "expires": int(time.time()) + _days * 86400})
                    _G()._team_save(d)
                    _host = (self.headers.get("Host") or "127.0.0.1:8766").strip()
                    _scheme = "https" if self._is_https() else "http"
                    _link = "%s://%s/join?token=%s" % (_scheme, _host, _tok)
                    _G()._audit("team.invite", role=_role, name=_name)
                    self._json({"ok": True, "link": _link, "token": _tok, "role": _role})
                elif self.path.endswith("/remove"):
                    _mid = str(body.get("id") or "").strip()
                    _hit = False
                    for m in d["members"]:
                        if m.get("id") == _mid:
                            m["active"] = False
                            _hit = True
                    if not _hit:
                        self._json({"ok": False, "error": "member not found"}, code=404)
                        return
                    _G()._team_save(d)
                    _G()._audit("team.remove", member=_mid)
                    self._json({"ok": True})
                else:
                    _tok = str(body.get("token") or "").strip()
                    _hit = False
                    for inv in d["invites"]:
                        if inv.get("token") == _tok:
                            inv["used_at"] = int(time.time())
                            _hit = True
                    if not _hit:
                        self._json({"ok": False, "error": "invite not found"}, code=404)
                        return
                    _G()._team_save(d)
                    _G()._audit("team.revoke_invite", token=_tok[:8])
                    self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/online/config":
            try:
                _key = str(body.get("platform") or "").lower()
                if _key not in ("zeusx", "funpay", "eldorado"):
                    self._json({"ok": False, "error_code": "unknown_platform",
                                "error": "Unknown platform"}, code=400)
                    return
                _st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                _ko = _st.get("keep_online") or {}
                _ko[_key] = {
                    "enabled": bool(body.get("enabled")),
                    "start": str(body.get("start") or "")[:5],
                    "end": str(body.get("end") or "")[:5],
                    "tz": int(body.get("tz") if body.get("tz") is not None else 120),
                }
                _st["keep_online"] = _ko
                with _G()._WRITE_LOCK:
                    _G()._atomic_dump(_G().SETTINGS_FILE, _st)
                threading.Thread(target=_G()._online_check_once,
                                 kwargs={"force": True}, daemon=True).start()
                self._json({"ok": True, "online": _G()._online_payload()})
            except Exception as e:
                self._json({"ok": False, "error_code": "bad_request",
                            "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/settings/save":
            try:
                _vault_changed = False
                _SENSITIVE = ("cloud_dir", "https_cert", "https_key", "data_dir", "backup_dir", "license_private")
                if self._role() != "owner" and any(k in body for k in _SENSITIVE):
                    self._json({"ok": False, "error": "лише власник може змінювати шляхи/сертифікати"}, code=403)
                    return
                usd = body.get("usd_uah")
                cloud_dir = body.get("cloud_dir")
                with _G()._WRITE_LOCK:
                    st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                    if "sup_hours" in body:
                        st["sup_hours"] = max(1, min(48, _G()._fnum(body.get("sup_hours"), "sup_hours", 1, 48)))
                    if "news_hours" in body:
                        st["news_hours"] = max(0.25, min(24, _G()._fnum(body.get("news_hours"), "news_hours", 0.25, 24)))
                    if "digest_hour" in body:
                        st["digest_hour"] = int(_G()._fnum(body.get("digest_hour"), "digest_hour", 0, 23))
                    if "onboarded" in body:
                        st["onboarded"] = bool(body.get("onboarded"))
                    if "auto_add_orders" in body:
                        st["auto_add_orders"] = bool(body.get("auto_add_orders"))
                    if "recovery_email" in body:
                        _rem = str(body.get("recovery_email") or "").strip().lower()[:200]
                        if _rem and ("@" not in _rem or "." not in _rem.split("@")[-1]):
                            self._json({"ok": False, "error": "invalid recovery email"}, code=400); return
                        st["recovery_email"] = _rem
                        _G()._save_secrets({"recovery_email": _rem})
                    for _pk in ("pay_usdt", "pay_binance", "pay_payoneer", "pay_tg", "pay_note"):
                        if _pk in body:
                            st[_pk] = str(body.get(_pk) or "").strip()[:300]
                    if "vault_enabled" in body:
                        _want_vault = bool(body.get("vault_enabled"))
                        _new_vault = bool(_want_vault and _G()._vault_available())
                        if _new_vault != bool(st.get("vault_enabled")):
                            _vault_changed = True
                        st["vault_enabled"] = _new_vault
                    if "currency" in body:
                        _c = str(body.get("currency") or "USD").upper()[:3]
                        if _c.isalpha():
                            if _c != str(st.get("currency") or "").upper()[:3]:
                                st["rate_ts"] = 0   # курс іншої валюти не використовувати
                                st["rate_currency"] = ""
                            st["currency"] = _c
                    if "currency_manual" in body:
                        st["currency_manual"] = bool(body.get("currency_manual"))
                    if "app_name" in body:
                        st["app_name"] = (str(body.get("app_name") or "").strip()[:32] or "Ledger")
                    if "zeusx_tier" in body:
                        _zt = str(body.get("zeusx_tier") or "iron").lower()[:16]
                        st["zeusx_tier"] = _zt if _zt in {t["id"] for t in _G().ZEUSX_TIERS} else "iron"
                    if isinstance(body.get("fee_profiles"), dict):
                        _fp = body["fee_profiles"]
                        _clean = {}
                        for _k in ("funpay", "eldorado", "other"):
                            try:
                                _v = float(_fp.get(_k))
                                if 0.0 <= _v <= 1.0:
                                    _clean[_k] = round(_v, 6)
                            except (TypeError, ValueError):
                                pass
                        _games = {}
                        if isinstance(_fp.get("games"), dict):
                            for _g, _pv in list(_fp["games"].items())[:200]:
                                if not isinstance(_pv, dict):
                                    continue
                                _row = {}
                                for _pk in ("funpay", "eldorado", "other"):
                                    try:
                                        _v = float(_pv.get(_pk))
                                        if 0.0 <= _v <= 1.0:
                                            _row[_pk] = round(_v, 6)
                                    except (TypeError, ValueError):
                                        pass
                                if _row:
                                    _games[str(_g)[:80]] = _row
                        if _clean:
                            st["fee_profiles"] = {**_clean, "games": _games}
                            _G()._apply_fee_profiles(st)
                    if "lang" in body:
                        _l = str(body.get("lang")).lower()
                        st["lang"] = "en" if _l.startswith("en") else ("ru" if _l.startswith("ru") else "uk")
                    if isinstance(body.get("notify"), dict):
                        for _k, _v in body["notify"].items():
                            if _k in _G()._TG_DEFAULTS:
                                st["notify_" + _k] = bool(_v)
                    if "taobao_min_cny" in body:
                        st["taobao_min_cny"] = round(_G()._fnum(body.get("taobao_min_cny"), "taobao_min_cny", 0, 10000), 2)
                    if "deal_x" in body:
                        st["deal_x"] = round(_G()._fnum(body.get("deal_x"), "deal_x", 1, 100), 1)
                    if "backup_hours" in body:
                        st["backup_hours"] = round(max(1, min(168, _G()._fnum(body.get("backup_hours"), "backup_hours", 1, 168, 24))), 1)
                    if "backup_keep" in body:
                        st["backup_keep"] = int(max(1, min(365, _G()._fnum(body.get("backup_keep"), "backup_keep", 1, 365, 30))))
                    if "tax_rate" in body:
                        st["tax_rate"] = round(max(0, min(50, _G()._fnum(body.get("tax_rate"), "tax_rate", 0, 50, 5))), 2)
                    if isinstance(body.get("payout_days"), dict):
                        pd = {}
                        for k in _G().PAYOUT_DAYS_DEFAULT:
                            try:
                                pd[k] = max(0, min(90, int(body["payout_days"].get(k, _G().PAYOUT_DAYS_DEFAULT[k]))))
                            except (TypeError, ValueError):
                                pd[k] = _G().PAYOUT_DAYS_DEFAULT[k]
                        st["payout_days"] = pd
                    if isinstance(body.get("price_targets"), list):
                        old_last = {str(t.get("q")): t.get("last") for t in (st.get("price_targets") or [])
                                    if isinstance(t, dict)}
                        clean = []
                        for item in body["price_targets"][:50]:
                            if not isinstance(item, dict):
                                continue
                            q = str(item.get("q") or "").strip()[:80]
                            try:
                                mx = float(item.get("max") or 0)
                                if not math.isfinite(mx):
                                    continue
                                mx = round(mx, 2)
                            except (TypeError, ValueError):
                                continue
                            if q and mx > 0:
                                clean.append({"q": q, "max": mx, "last": old_last.get(q, "")})
                        st["price_targets"] = clean
                    if "scraper_limit" in body:
                        st["scraper_limit"] = int(_G()._fnum(body.get("scraper_limit"), "scraper_limit", 1, 5000))
                    if "usd_uah" in body:
                        r = _G()._fnum(usd, "usd_uah", 0, 1e6)
                        st["usd_uah"] = round(r, 4)
                        st["rate_ts"] = time.time() if r else 0
                        st["rate_source"] = "manual" if r else "none"
                    if "cloud_dir" in body:
                        _cd = str(cloud_dir or "").strip()[:500]
                        if _cd:
                            _bad = False
                            if not os.path.isabs(_cd):
                                _bad = True
                            else:
                                # realpath обов'язковий: symlink міг вести в /etc або інший том
                                _real = os.path.realpath(_cd)
                                if os.path.dirname(_real) == _real:      # корінь диска/ФС
                                    _bad = True
                                else:
                                    for _pfx in ("/etc", "/root", "/usr", "/bin", "/sbin", "/boot",
                                                 "/dev", "/proc", "/sys", "/lib", "/var/run"):
                                        if _real == _pfx or _real.startswith(_pfx + os.sep):
                                            _bad = True
                                            break
                                if not _bad:
                                    _cd = _real
                            if _bad:
                                self._json({"ok": False, "error": "неприпустимий cloud_dir"}, code=400)
                                return
                        st["cloud_dir"] = _cd
                    _G()._atomic_dump(_G().SETTINGS_FILE, st)
                    _G()._audit("settings.save", keys=",".join(sorted(str(k) for k in body.keys()))[:400])
                # Міграцію Vault робимо ПОЗА _WRITE_LOCK: _inv_save() бере
                # _inv_lock -> _WRITE_LOCK, і зворотний порядок давав AB-BA deadlock.
                if _vault_changed:
                    try:
                        _G()._inv_load()
                        _G()._inv_save()
                    except Exception as _ve:
                        print(f"  ⚠ Vault migrate: {_ve}", flush=True)
                self._json({"ok": True, "cloud_effective": _G()._cloud_dir()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/rate/refresh":
            rate, ts, src = _G()._get_rate(True)
            self._json({"ok": bool(rate), "usd_uah": rate, "rate_ts": ts, "source": src})
            return
        if self.path == "/api/tg/save":
            try:
                cfg = _G()._tg_cfg()
                if body.get("clear"):
                    cfg["token"] = ""
                    cfg["chat_id"] = ""
                    cfg["enabled"] = False
                    _G()._atomic_dump(_G().TG_FILE, cfg)
                    self._json({"ok": True, "configured": False, "cleared": True})
                    return
                token = str(body.get("token") or "").strip()
                if token:
                    cfg["token"] = token          # порожнє поле = не змінювати токен
                if "chat_id" in body:
                    cfg["chat_id"] = str(body.get("chat_id") or "").strip()
                for k in ("enabled", "notify_mail", "notify_price", "notify_new"):
                    if k in body:
                        cfg[k] = bool(body.get(k))
                _G()._atomic_dump(_G().TG_FILE, cfg)
                self._json({"ok": True,
                            "configured": bool(cfg.get("token") and cfg.get("chat_id"))})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/tg/test":
            self._json(_G()._tg_send("🎮 <b>Game Tracker</b>\nТестове сповіщення — все працює!", force=True))
            return
        if self.path == "/api/gmail/save":
            try:
                if body.get("clear"):
                    _G()._save_secrets({"gmail_user": "", "gmail_pass": ""})
                    self._json({"ok": True, "configured": False, "cleared": True})
                    return
                user = str(body.get("user") or "").strip()
                pwd  = "".join(str(body.get("password") or "").split())
                if user and ("@" not in user or " " in user):
                    self._json({"ok": False, "error_code": "gmail_invalid_address",
                                "error": "Invalid Gmail address"}, code=400); return
                if not user and not pwd:
                    self._json({"ok": False, "error_code": "gmail_nothing_to_save",
                                "error": "Nothing to save"}, code=400); return
                old_user, old_pwd = _G()._gmail_cfg()
                cand_user = user or old_user
                cand_pwd  = pwd or old_pwd
                if not cand_user or not cand_pwd:
                    self._json({"ok": False, "error_code": "gmail_credentials_required",
                                "error": "Enter both the address and the 16-character App Password"},
                               code=400)
                    return
                # перевіряємо кандидата ДО запису, щоб не зберігати «мертвий» пароль
                test = _G()._gmail_login_test(cand_user, cand_pwd)
                if not test.get("ok"):
                    self._json({"ok": False, "test": test, "error_code": "gmail_login_failed",
                                "error": test.get("error") or "Gmail did not connect"},
                               code=400)
                    return
                updates = {}
                if user:
                    updates["gmail_user"] = user
                if pwd:
                    updates["gmail_pass"] = pwd
                _G()._save_secrets(updates)
                self._json({"ok": True, "test": test,
                            "configured": _G()._gmail_configured(), "error": None})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/gmail/test":
            self._json(_G()._gmail_login_test())
            return
        if self.path == "/api/gmail/check":
            self._json(_G().check_gmail())
            return
        if self.path == "/api/suppliers/news":
            self._json({"ok": True, **_G().news_check(force=True)})
            return
        if self.path == "/api/suppliers/refresh":
            if _G()._refresh_lock.locked():
                self._json({"ok": False, "error": "оновлення вже виконується"}, code=409)
                return
            threading.Thread(target=_G()._refresh_suppliers,
                             kwargs={"reason": "manual"}, daemon=True).start()
            self._json({"ok": True, "started": True})
            return
        if self.path == "/api/platforms/refresh":
            self._json({"ok": True, **_G().platforms_data(force=True)})
            return
        if self.path == "/api/taobao/games":
            try:
                act = str((body or {}).get("action") or "add")
                name = str((body or {}).get("name") or "").strip()[:60]
                query = str((body or {}).get("query") or "").strip()[:120]
                cur = _G()._taobao_custom_games()
                if act == "add":
                    if not name or not query:
                        self._json({"ok": False, "error": "потрібні name і query"}, code=400)
                        return
                    cur = [x for x in cur if str((x or {}).get("name") or "") != name]
                    cur.append({"name": name, "query": query})
                elif act in ("remove", "delete"):
                    cur = [x for x in cur if str((x or {}).get("name") or "") != name]
                else:
                    self._json({"ok": False, "error": "невідома дія"}, code=400)
                    return
                _G()._atomic_dump(_G().GAMES_FILE, cur)
                self._json({"ok": True, "games": _G()._taobao_games_list()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]}, code=500)
            return
        if self.path == "/api/taobao/request":
            now = time.time()
            last = int(_G()._taobao.get("last_run") or 0)
            left = int(last + _G().TAOBAO_COOLDOWN - now)
            if left > 0 and not body.get("force"):
                self._json({"ok": False, "error": "зарано", "next_in": left,
                            "message": "наступний збір через %d хв" % (left // 60)},
                           code=429)
                return
            _sel = body.get("games")
            _scan, _used = _G()._taobao_scan(_sel if isinstance(_sel, list) else None)
            _G()._taobao["scan"] = _scan
            _G()._taobao["scan_games"] = _used
            _G()._taobao["request"] = int(now)
            _G()._taobao_save()
            seen = int(_G()._taobao.get("agent_seen") or 0)
            online = bool(seen and (now - seen) < 45)
            if online:
                msg = "запит надіслано (%d категорій, %d ігор) — агент онлайн, почне за ~20 с" % (len(_scan), len(_used))
            else:
                msg = ("⚠ агент не підключений (немає звʼязку). "
                       "Запустіть taobao_agent.bat і натисніть ще раз")
            self._json({"ok": True, "queued": True, "agent_online": online,
                        "agent_ago": (int(now - seen) if seen else None),
                        "message": msg})
            return
        if self.path == "/api/import/csv":
            try:
                import csv as _csv, io as _io
                raw = str(body.get("csv") or "")
                if raw.startswith("\ufeff"):
                    raw = raw[1:]
                if not raw.strip():
                    self._json({"ok": False, "error": "порожній файл"}, code=400)
                    return
                # власні експорти Ledger: UTF-8 BOM + ';'; приймаємо і ','
                _head = raw.splitlines()[0] if raw.splitlines() else ""
                _delim = ";" if _head.count(";") >= _head.count(",") else ","
                rows = list(_csv.DictReader(_io.StringIO(raw), delimiter=_delim))
                cur = _G()._read_json(_G().PL_FILE, []) or []
                added, skipped, errs = 0, 0, []
                alias = {"date": ("date", "дата", "день"),
                         "title": ("title", "назва", "название", "name", "гра", "игра"),
                         "buy": ("buy", "купів", "купил", "закупка", "cost"),
                         "sell": ("sell", "продав", "продал", "price", "ціна", "цена"),
                         "platform": ("platform", "платформа", "src", "канал"),
                         "feePct": ("feepct", "fee_pct", "fee%", "fee", "комісія", "комиссия", "ставка"),
                         "afterFee": ("afterfee", "after_fee", "після комісії", "после комиссии")}
                def pick(row, key):
                    for k, v in row.items():
                        if not k:
                            continue
                        if str(k).strip().lower() in alias[key]:
                            return (v or "").strip()
                    return ""
                for i, row in enumerate(rows, start=2):
                    try:
                        d_ = pick(row, "date").replace(".", "-").replace("/", "-")
                        parts = [x for x in d_.split("-") if x]
                        if len(parts) == 3 and len(parts[0]) <= 2:
                            d_ = "%s-%02d-%02d" % (parts[2], int(parts[1]), int(parts[0]))
                        if not _G()._is_date(d_):
                            skipped += 1
                            continue
                        buy = float(str(pick(row, "buy")).replace(",", ".").replace("$", "") or 0)
                        sell = float(str(pick(row, "sell")).replace(",", ".").replace("$", "") or 0)
                        if sell <= 0 and buy <= 0:
                            skipped += 1
                            continue
                        plat_raw = pick(row, "platform").lower()
                        plat = ("zeusx" if "zeus" in plat_raw else
                                "funpay" if "fun" in plat_raw else
                                "eldorado" if "eld" in plat_raw or "ель" in plat_raw else "other")
                        src_name = {"zeusx": "ZeusX", "funpay": "FunPay",
                                    "eldorado": "Eldorado", "other": "Інше"}[plat]
                        fee_pct = None
                        fee_raw = pick(row, "feePct").replace("%", "").replace(",", ".").strip()
                        if fee_raw:
                            try:
                                fee_pct = float(fee_raw)
                                if fee_pct > 1.0:
                                    fee_pct /= 100.0
                                fee_pct = max(0.0, min(1.0, fee_pct))
                            except ValueError:
                                fee_pct = None
                        after_raw = pick(row, "afterFee").replace(",", ".").replace("$", "").strip()
                        after_fee = None
                        if after_raw:
                            try:
                                after_fee = float(after_raw)
                            except ValueError:
                                after_fee = None
                        if fee_pct is None and after_fee is None:
                            fee_pct = _G().PLATFORM_FEES.get(plat, 0.0)
                        cur.append({"id": int(time.time() * 1000) + i, "date": d_,
                                    "title": pick(row, "title")[:120] or "—",
                                    "src": plat, "srcName": src_name, "qty": 1,
                                    "platform": plat, "buy": buy, "sell": sell,
                                    **({"feePct": round(fee_pct, 6)} if fee_pct is not None else {}),
                                    **({"afterFee": round(after_fee, 4)} if after_fee is not None else {})})
                        added += 1
                    except Exception as e:
                        errs.append("рядок %d: %s" % (i, str(e)[:40]))
                _G()._atomic_dump(_G().PL_FILE, _G()._clean_pl(cur))
                self._json({"ok": True, "added": added, "skipped": skipped,
                            "errors": errs[:5], "total": len(cur)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/suppliers/add":
            try:
                nm = str(body.get("name") or "").strip()[:40]
                base = str(body.get("base") or "").strip()[:200]
                if not _G()._url_public_ok(base):
                    self._json({"ok": False, "error":
                                "URL має бути публічним http(s):// без логіна/пароля "
                                "(localhost, приватні IP і file:// заборонені)"}, code=400)
                    return
                if not nm:
                    self._json({"ok": False, "error": "вкажіть назву"}, code=400)
                    return
                key = re.sub(r"[^a-z0-9]+", "", nm.lower())[:16] or ("s%d" % int(time.time()))
                st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
                extra = [x for x in (st.get("suppliers_extra") or []) if x.get("key") != key]
                extra.append({"key": key, "name": nm, "base": base,
                              "color": "#7c8f6a", "emoji": "\u25cf"})
                st["suppliers_extra"] = extra[:20]
                _G()._atomic_dump(_G().SETTINGS_FILE, st)
                _G().SUPPLIERS[key] = {"name": nm, "base": base,
                                  "color": "#7c8f6a", "emoji": "\u25cf"}
                self._json({"ok": True, "key": key, "suppliers": len(_G().SUPPLIERS)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/demo/load":
            try:
                import random
                today = datetime.date.today()
                games = ["Arknights", "Zenless Zone Zero", "Identity V", "Epic Seven",
                         "Blue Archive", "Nikke", "FGO", "Cookie Run"]
                pl = []
                for i in range(20):
                    d = (today - datetime.timedelta(days=i * 2)).isoformat()
                    sell = round(random.uniform(6, 40), 2)
                    buy = round(sell * random.uniform(0.35, 0.7), 2)
                    src = random.choice(["funpay", "funpay", "zeusx", "eldorado"])
                    fee = {"funpay": 0.015, "zeusx": 0.095, "eldorado": 0.10}[src]
                    pl.append({"id": int(time.time() * 1000) + i, "date": d,
                               "title": random.choice(games), "src": src,
                               "srcName": {"funpay": "FunPay", "zeusx": "ZeusX",
                                           "eldorado": "Eldorado"}[src],
                               "buy": buy, "sell": sell, "qty": 1, "platform": src,
                               "afterFee": round(sell * (1 - fee) - buy, 4)})
                _G()._atomic_dump(_G().PL_FILE, _G()._clean_pl(pl))
                inv = []
                for i in range(4):
                    inv.append({"id": "demo-%d" % (time.time() + i), "date": today.isoformat(),
                                "title": random.choice(games) + " starter", "game": "Demo",
                                "cost": round(random.uniform(3, 15), 2), "source": "Demo",
                                "status": "in_stock", "account": "login: demo\npass: demo"})
                with _G()._inv_lock:
                    _G()._inventory.clear()
                    _G()._inventory.extend(_G()._inv_clean(inv))
                _G()._inv_save()
                self._json({"ok": True, "purchases": len(pl), "inventory": len(inv)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/demo/clear":
            try:
                _G()._atomic_dump(_G().PL_FILE, [])
                _G()._atomic_dump(_G().ED_FILE, [])
                with _G()._inv_lock:
                    _G()._inventory.clear()
                _G()._inv_save()
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/secrets/request":
            what = str(body.get("what") or "both")[:10]
            if body.get("clear"):
                _G()._taobao.pop("cookie_request", None)
            else:
                _G()._taobao["cookie_request"] = {"what": what, "ts": int(time.time())}
            _G()._taobao_save()
            self._json({"ok": True, "requested": None if body.get("clear") else what})
            return
        if self.path == "/api/secrets/status":
            _s = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            self._json({"ok": True,
                        "funpay_cookie": bool(_s.get("funpay_cookie")),
                        "zeusx_cookie": bool(_s.get("zeusx_cookie")),
                        "eldorado_client_id": bool(_s.get("eldorado_client_id")),
                        "eldorado_client_secret": bool(_s.get("eldorado_client_secret"))})
            return
        if self.path == "/api/secrets/save":
            allowed = ("funpay_cookie", "zeusx_cookie", "eldorado_client_id", "eldorado_client_secret", "scraper_api_keys")
            # Запит із самим лише X-GT-TOKEN (агент) не має права чистити
            # куки/підміняти ключі Eldorado/ScraperAPI чи робити clear.
            _collector_only = (self._role() != "owner"
                               and "X-GT-TOKEN" in self.headers)
            if _collector_only:
                if body.get("clear") or any(k in body for k in
                        ("eldorado_client_id", "eldorado_client_secret", "scraper_api_keys")):
                    self._json({"ok": False, "error":
                                "агент може зберігати лише funpay/zeusx cookie"}, code=403)
                    return
                allowed = ("funpay_cookie", "zeusx_cookie")
            if body.get("clear"):
                if _collector_only:
                    self._json({"ok": False, "error": "clear заборонено для агента"}, code=403)
                    return
                keys = body.get("keys") if isinstance(body.get("keys"), list) else list(allowed)
                keys = [k for k in allowed if k != "scraper_api_keys" and k in keys]
                _G()._save_secrets({k: "" for k in keys})
                try:
                    _G()._platforms_mod._platform_cache["ts"] = 0
                except Exception:
                    pass
                self._json({"ok": True, "cleared": keys})
                return
            upd = {}
            for _k in allowed:
                if _k not in body:
                    continue
                if _k == "scraper_api_keys":
                    _raw = body.get(_k)
                    if isinstance(_raw, list):
                        _vals = [str(x).strip() for x in _raw]
                    else:
                        _vals = [x.strip() for x in str(_raw or "").replace(",", "\n").splitlines()]
                    _vals = [x for x in _vals if x]
                    if _vals and (len(_vals) > 20 or any(not re.fullmatch(r"[0-9a-fA-F]{32}", x) for x in _vals)):
                        self._json({"ok": False, "error_code": "invalid_scraper_key",
                                    "error": "ScraperAPI keys must be 32 hex characters, max 20"}, code=400)
                        return
                    upd[_k] = _vals
                    continue
                if _k in body:
                    _v = str(body.get(_k) or "").strip()
                    if len(_v) > 8000:
                        self._json({"ok": False, "error_code": "cookie_too_long",
                                    "error": "The cookie is too long (max 8000 characters)"},
                                   code=400)
                        return
                    upd[_k] = _v
            if not upd:
                self._json({"ok": False, "error_code": "nothing_to_save",
                            "error": "Nothing to save"}, code=400)
                return
            # не даємо затерти робочий cookie токеном без access_token
            _old = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            if ("zeusx_cookie" in upd and "access_token=" not in upd["zeusx_cookie"]
                    and "access_token=" in str(_old.get("zeusx_cookie") or "")):
                self._json({"ok": False, "error_code": "zeusx_cookie_missing_token",
                            "error": "The new ZeusX cookie has no access_token, so the working "
                                     "cookie was not replaced. Sign in at zeusx.com in the "
                                     "agent window and click 'Take from browser'."},
                           code=409)
                return
            _G()._save_secrets(upd)
            try:
                _G()._platforms_mod._platform_cache["ts"] = 0
            except Exception:
                pass
            self._json({"ok": True, "saved": sorted(upd)})
            return
        if self.path == "/api/taobao/mark":
            self._json(_G()._taobao_mod._taobao_mark(
                str(body.get("href") or ""),
                body.get("card_pay") if "card_pay" in body else None,
                body.get("options") if "options" in body else None,
                body.get("cart") if "cart" in body else None))
            return
        if self.path == "/api/taobao/manual":
            self._json(_G()._taobao_mod._taobao_manual(body))
            return
        if self.path == "/api/taobao/cart-clear":
            for _x in _G()._taobao.get("items") or []:
                _x.pop("cart", None)
            _G()._taobao_save()
            self._json({"ok": True})
            return
        if self.path == "/api/taobao/enrich":
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and not hmac.compare_digest(got.encode("utf-8"), tok.encode("utf-8")):
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            self._json(_G()._taobao_mod._taobao_enrich(body.get("rows") or [],
                                                 body.get("blocked") or 0,
                                                 body.get("requested") or 0))
            return
        if self.path == "/api/taobao/enrich-request":
            _G()._taobao["enrich_request"] = int(time.time())
            _G()._taobao_save()
            self._json({"ok": True, "message": "запит на перевірку оплати/варіантів надіслано"})
            return
        if self.path == "/api/taobao/progress":
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and not hmac.compare_digest(got.encode("utf-8"), tok.encode("utf-8")):
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            _G()._taobao["agent_seen"] = time.time()
            _G()._taobao["progress"] = {
                "done": int(body.get("done") or 0),
                "total": int(body.get("total") or 0),
                "found": int(body.get("found") or 0),
                "current": str(body.get("current") or "")[:80],
                "ts": int(time.time()),
                "finished": bool(body.get("finished")),
            }
            _G()._taobao_save()
            self._json({"ok": True})
            return
        if self.path == "/api/taobao/import":
            tok = os.environ.get("GT_COLLECTOR_TOKEN") or \
                  (_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("collector_token") or ""
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and not hmac.compare_digest(got.encode("utf-8"), tok.encode("utf-8")):
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            res = _G()._taobao_upsert(body)
            _G()._taobao["agent_seen"] = time.time()
            pg = dict(_G()._taobao.get("progress") or {})
            if pg.get("total"):          # не скидаємо смугу прогресу, лише оновлюємо «found»
                pg["found"] = int(res.get("total") or pg.get("found") or 0)
                pg["finished"] = False
                pg["ts"] = int(time.time())
                _G()._taobao["progress"] = pg
            _G()._taobao_save()
            self._json(res)
            return
        if self.path == "/api/inventory/save":
            try:
                data = _G()._inv_clean(body.get("items"))
                # зберігаємо секрети/службові поля, яких немає у клієнтській формі
                with _G()._inv_lock:
                    _old = {str((x or {}).get("id")): x for x in list(_G()._inventory) if isinstance(x, dict)}
                for rec in data:
                    prev = _old.get(str(rec.get("id")) or "")
                    if not prev:
                        continue
                    for k in ("account", "sold_at", "sale_id"):
                        if not rec.get(k) and prev.get(k):
                            rec[k] = prev.get(k)
                # manager: жодних додавань/видалень, жодних змін account,
                # і обмежена кількість змін за годину (R3-CRIT-04)
                if self._role() != "owner":
                    with _G()._inv_lock:
                        old_list = [x for x in list(_G()._inventory) if isinstance(x, dict)]
                    old_ids = {str(x.get("id")) for x in old_list}
                    new_ids = {str(x.get("id")) for x in data if isinstance(x, dict)}
                    if old_ids != new_ids:
                        self._json({"ok": False, "error":
                                    "manager не може додавати/видаляти записи складу"}, code=403)
                        return
                    _changed = 0
                    for rec in data:
                        prev = _old.get(str(rec.get("id")) or "")
                        if not prev:
                            continue
                        if str(rec.get("account") or "") and \
                                str(rec.get("account") or "") != str(prev.get("account") or ""):
                            self._json({"ok": False, "error":
                                        "зміна паролів/акаунтів складу — лише owner"}, code=403)
                            return
                        rec["account"] = prev.get("account") or ""
                        rec["sold_at"] = prev.get("sold_at") or 0
                        rec["sale_id"] = prev.get("sale_id") or ""
                        if any(rec.get(k) != prev.get(k)
                               for k in ("title", "status", "cost", "note", "game")):
                            _changed += 1
                    if not _G()._rbac_budget("inventory", _changed):
                        self._json({"ok": False, "error":
                                    "перевищено годинний ліміт змін складу"}, code=429)
                        return
                with _G()._inv_lock:
                    _G()._inventory.clear()
                    _G()._inventory.extend(data)
                if not _G()._inv_save_http(self):
                    return
                self._json({"ok": True, "count": len(data), "rev": _G()._file_rev(_G().INVENTORY_FILE)})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/cashflow/add":
            try:
                try:
                    amount = round(_G()._fnum(body.get("amount") or 0, "amount", 0.0, 1e9), 2)
                except (TypeError, ValueError):
                    amount = 0
                if amount <= 0:
                    self._json({"ok": False, "error": "amount > 0"}); return
                platform = str(body.get("platform") or "other")[:24]
                status = str(body.get("status") or "hold").lower()
                if status not in ("hold", "available", "withdrawn"):
                    status = "hold"
                _date = str(body.get("date") or datetime.date.today().isoformat())[:10]
                _ad = str(body.get("availableDate") or "")[:10]
                if not _ad and status == "hold":
                    try:
                        _pd = (_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("payout_days") or {}
                        _days = int(_pd.get(platform, _G().PAYOUT_DAYS_DEFAULT.get(platform, 3)))
                        _ad = (datetime.date.fromisoformat(_date) + datetime.timedelta(days=max(0, min(90, _days)))).isoformat()
                    except Exception:
                        _ad = ""
                rec = {"id": "cf-" + str(int(time.time() * 1000)),
                       "platform": platform, "amount": amount, "status": status,
                       "date": _date,
                       "note": str(body.get("note") or "")[:200], "ts": int(time.time()),
                       "saleId": str(body.get("saleId") or "")[:80],
                       "order": str(body.get("order") or "")[:80],
                       "availableDate": _ad}
                with _G()._WRITE_LOCK:
                    items = _G()._read_json(_G().CASHFLOW_FILE, []) or []
                    if not isinstance(items, list):
                        items = []
                    if rec["saleId"] and any(str(x.get("saleId") or "") == rec["saleId"] for x in items if isinstance(x, dict)):
                        self._json(_G()._cashflow_data()); return
                    items.append(rec)
                    _G()._atomic_dump(_G().CASHFLOW_FILE, items[:5000])
                self._json(_G()._cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/cashflow/status":
            try:
                with _G()._WRITE_LOCK:
                    items = _G()._read_json(_G().CASHFLOW_FILE, []) or []
                    for x in items:
                        if str(x.get("id")) == str(body.get("id")):
                            st = str(body.get("status") or "").lower()
                            if st in ("hold", "available", "withdrawn"):
                                x["status"] = st
                    _G()._atomic_dump(_G().CASHFLOW_FILE, items)
                self._json(_G()._cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/cashflow/delete":
            try:
                with _G()._WRITE_LOCK:
                    items = [x for x in (_G()._read_json(_G().CASHFLOW_FILE, []) or [])
                             if str(x.get("id")) != str(body.get("id"))]
                    _G()._atomic_dump(_G().CASHFLOW_FILE, items)
                self._json(_G()._cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/inventory/add":
            try:
                _G()._inv_load()
                rec = _G()._inv_clean([body])[0]
                with _G()._inv_lock:
                    if len(_G()._inventory) >= _G().INV_LIMIT:
                        self._json({"ok": False, "error": "склад заповнений (%d)" % _G().INV_LIMIT}, code=400)
                        return
                    _G()._inventory.append(rec)
                if not _G()._inv_save_http(self):
                    return
                _G()._audit("inventory.add", id=rec.get("id"), title=rec.get("title"), cost=rec.get("cost"))
                self._json({"ok": True, "item": _G()._inv_public(rec)})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/inventory/status":
            iid = str(body.get("id") or "")
            status = str(body.get("status") or "")
            if status not in _G().INV_STATUSES:
                self._json({"ok": False, "error": "невірний статус"}, code=400)
                return
            with _G()._inv_lock:
                _G()._inv_load()
                item = next((x for x in _G()._inventory if x.get("id") == iid), None)
                if not item:
                    self._json({"ok": False, "error": "запис не знайдено"}, code=404)
                    return
                item["status"] = status
                if status == "sold" and not item.get("sold_at"):
                    item["sold_at"] = int(time.time())
                if body.get("sale_id"):
                    item["sale_id"] = re.sub(r"[^A-Za-z0-9_.:-]", "",
                                             str(body.get("sale_id")))[:80]
                public = _G()._inv_public(item)
            if not _G()._inv_save_http(self):
                return
            _G()._audit("inventory.status", id=iid, status=status)
            self._json({"ok": True, "item": public})
            return
        if self.path == "/api/inventory/delete":
            iid = str(body.get("id") or "")
            _G()._inv_load()
            with _G()._inv_lock:
                n = len(_G()._inventory)
                _G()._inventory[:] = [x for x in _G()._inventory if x.get("id") != iid]
                removed = n - len(_G()._inventory)
            if not _G()._inv_save_http(self):
                return
            _G()._audit("inventory.delete", id=iid, removed=removed)
            self._json({"ok": True, "removed": removed})
            return
        if self.path == "/api/mail/clear":
            _G()._mailq_load()
            with _G()._mail_q_lock:
                ids = [x.get("id") for x in _G()._mail_queue if x.get("id")]
                n = len(_G()._mail_queue)
                _G()._mail_queue.clear()
            _G()._imported_mark(ids)
            _G()._mailq_save()
            self._json({"ok": True, "removed": n})
            return
        if self.path == "/api/mail/demo":
            try:
                _lg = str(body.get("lang") or "").lower()[:2]
                if _lg not in ("uk", "en", "ru"):
                    _lg = _G()._console_lang()
                _demo = {
                    "uk": ("[ДЕМО] Genshin Impact · AR60 · EU",
                           "Це тестове замовлення. Перевір анімацію, favicon, звук і браузерне сповіщення."),
                    "en": ("[DEMO] Genshin Impact · AR60 · EU",
                           "This is a test order. Check the animation, favicon, sound and browser notification."),
                    "ru": ("[ДЕМО] Genshin Impact · AR60 · EU",
                           "Это тестовый заказ. Проверь анимацию, favicon, звук и браузерное уведомление."),
                }[_lg]
                item = {"id": "demo-" + str(int(time.time() * 1000)),
                        "ts": int(time.time()), "platform": "ZeusX", "kind": "order",
                        "subject": _demo[0], "body": _demo[1],
                        "orderId": "DEMO-" + str(int(time.time()))[-6:],
                        "price": 19.99, "game": "Genshin Impact", "status": "new"}
                _G()._mailq_add(item)
                self._json({"ok": True, "item": item})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/mail/action":
            try:
                qid = str(body.get("id") or "")
                action = str(body.get("action") or "")
                # /api/mail/* тепер доступний manager'у, але видалення з черги —
                # руйнівна дія: не даємо обійти owner-only через цей side door.
                if action == "remove" and self._role() != "owner":
                    self._json({"ok": False, "error": "owner only (remove)"}, code=403)
                    return
                item = _G()._mailq_get(qid)
                if not item:
                    self._json({"ok": False, "error": "запис не знайдено"}, code=404); return
                if action == "ignore":
                    item["status"] = "ignored"
                elif action == "remove":
                    with _G()._mail_q_lock:
                        if item in _G()._mail_queue:
                            _G()._mail_queue.remove(item)
                    _G()._mailq_save()
                    self._json({"ok": True, "removed": True}); return
                elif action in ("add_ed", "add_pl"):
                    if action == "add_ed" and (item.get("platform") or "") in ("FunPay", "ZeusX"):
                        self._json({"ok": False, "error":
                                    "Це замовлення %s — додавайте його в P&L "
                                    "(кнопка ➕ P&L), а не в ELDORADO"
                                    % item.get("platform")}, code=400)
                        return
                    if action == "add_pl" and (item.get("platform") or "") == "Eldorado":
                        self._json({"ok": False, "error":
                                    "Це замовлення Eldorado — додавайте його в "
                                    "вкладку ELDORADO (кнопка ➕ ELDORADO)"}, code=400)
                        return
                    if item.get("status") in ("added", "auto_added"):
                        self._json({"ok": False, "error": "цей лист уже додано"},
                                   code=400)
                        return
                    price = item.get("price")
                    try:
                        price = float(price) if price is not None else 0.0
                    except (TypeError, ValueError):
                        price = 0.0
                    if price <= 0:
                        # у листі немає суми — беремо введену manual
                        try:
                            price = float(body.get("price") or 0)
                        except (TypeError, ValueError):
                            price = 0.0
                    if price <= 0:
                        # серверний fallback: дістаємо суму з тексту листа
                        try:
                            _fld = _G()._parse_order_fields(item.get("body") or "")
                            if _fld.get("price") and _fld["price"] > 0:
                                price = round(float(_fld["price"]), 2)
                                print(f"  💰 amount from email body: ${price}", flush=True)
                        except Exception:
                            pass
                    if price <= 0 and (item.get("platform") or "") == "ZeusX" \
                            and item.get("orderId"):
                        # у листі ZeusX суми немає — беремо з API по коду офера
                        try:
                            d = _G()._zx_call("/v1/earning/ongoing-earning",
                                         _G()._sec_get("zeusx_cookie"), method="POST",
                                         body={"pageIndex": 0})
                            for e in ((d or {}).get("data") or {}).get("earnings") or []:
                                if str(e.get("offer_code") or "") == str(item["orderId"]):
                                    price = round(float(e.get("listed_price") or 0), 2)
                                    print(f"  💰 ZeusX: amount from API ${price}", flush=True)
                                    break
                        except Exception as ex:
                            print(f"  ⚠ ZeusX price: {ex}", flush=True)
                    if price <= 0:
                        self._json({"ok": False,
                                    "error": "у листі не знайдено суму — вкажіть manual"},
                                   code=400)
                        return
                    price = round(price, 2)
                    # Валюта замовлення (FunPay показує € / $ / ₽). У P&L/ELDORADO
                    # зберігаємо USD, тож перераховуємо за курсом, а оригінал
                    # лишаємо в origPrice/origCurrency для історії.
                    try:
                        _body_fld = _G()._parse_order_fields(item.get("body") or "")
                    except Exception:
                        _body_fld = {}
                    _orig_price, _orig_cur = price, str(
                        item.get("currency") or _body_fld.get("currency") or "USD").upper()[:3] or "USD"
                    _usd_override = body.get("price_usd")
                    if _usd_override is not None:
                        try:
                            price = round(float(_usd_override), 2)
                        except (TypeError, ValueError):
                            price = 0.0
                        if price <= 0:
                            self._json({"ok": False, "error": "некоректна сума в USD"}, code=400)
                            return
                    elif _orig_cur != "USD":
                        _fx = _G()._usd_per_unit(_orig_cur)
                        if _fx <= 0:
                            self._json({"ok": False, "fx_unavailable": True,
                                        "error": "немає курсу %s→USD — введіть суму в USD вручну"
                                                 % _orig_cur}, code=400)
                            return
                        price = round(price * _fx, 2)
                    try:
                        buy = round(float(body.get("buy") or 0), 2)
                    except (TypeError, ValueError):
                        buy = 0.0
                    buy = max(0.0, min(buy, 1e6))
                    _inv_id = str(body.get("inventoryId") or "").strip()[:64]
                    if _inv_id and not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", _inv_id):
                        _inv_id = ""
                    _inv_extra = {"inventoryId": _inv_id} if _inv_id else {}
                    today = datetime.date.today().isoformat()
                    _g = str(body.get("game") or "").strip()[:60]
                    if _g:
                        item["game"] = _g
                    title = (item.get("game") or item.get("subject")
                             or item.get("platform") or "Продаж")[:200]
                    if action == "add_ed":
                        fee = round(price * _G().ED_FEE, 2)
                        rec = {"id": int(time.time() * 1000), "date": today, "title": title,
                               "price": price, "buy": buy, "fee": fee,
                               "profit": round(price - fee - buy, 2),
                               "orderId": item.get("orderId") or "",
                               "category": item.get("platform") or "",
                               "origPrice": _orig_price, "origCurrency": _orig_cur,
                               **_inv_extra}
                        with _G()._WRITE_LOCK:
                            data = _G()._read_json_strict(_G().ED_FILE, [])
                            if not isinstance(data, list):
                                data = []
                            data.append(rec)
                            data = _G()._clean_ed(data)
                            _G()._atomic_dump(_G().ED_FILE, data)
                        item["added_to"] = "ELDORADO"
                    else:
                        src = {"ZeusX": "zeusx", "FunPay": "funpay"}.get(
                            item.get("platform"), "other")
                        rec = {"id": int(time.time() * 1000), "date": today, "title": title,
                               "src": src, "srcName": item.get("platform") or "Інше",
                               "buy": buy, "sell": price,
                               "orderId": item.get("orderId") or "",
                               "origPrice": _orig_price, "origCurrency": _orig_cur,
                               "qty": 1, "platform": src, **_inv_extra}
                        with _G()._WRITE_LOCK:
                            data = _G()._read_json_strict(_G().PL_FILE, [])
                            if not isinstance(data, list):
                                data = []
                            data.append(rec)
                            data = _G()._clean_pl(data)
                            _G()._atomic_dump(_G().PL_FILE, data)
                        item["added_to"] = "P&L"
                    if _inv_id:
                        try:
                            _G()._inv_load()      # кеш міг бути змінений ззовні
                            with _G()._inv_lock:
                                for _x in _G()._inventory:
                                    if isinstance(_x, dict) and str(_x.get("id")) == _inv_id:
                                        _x["status"] = "sold"
                                        _x["sold_at"] = int(time.time())
                                        _x["sale_id"] = str(rec.get("id") or "")
                                        break
                            _G()._inv_save()
                        except Exception as _ie:
                            print(f"  ⚠ inventory link: {_ie}", flush=True)
                    item["status"] = "added"
                else:
                    self._json({"ok": False, "error": "unknown action"}, code=400); return
                if action in ("add_ed", "add_pl"):
                    with _G()._mail_q_lock:
                        _G()._mail_queue[:] = [x for x in _G()._mail_queue
                                          if x.get("id") != item.get("id")]
                        _G()._atomic_dump(_G().MAIL_QUEUE_FILE, _G()._mail_queue[-200:])
                    _G()._imported_mark([item.get("id")])
                else:
                    with _G()._mail_q_lock:
                        _G()._atomic_dump(_G().MAIL_QUEUE_FILE, _G()._mail_queue[-200:])
                self._json({"ok": True, "item": item})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/pl/save":
            try:
                data = _G()._clean_pl(body.get("purchases"))
                if not data and body.get("force") and self._role() != "owner":
                    self._json({"ok": False, "error":
                                "очищення P&L — лише owner"}, code=403)
                    return
                if not data and not body.get("force"):
                    old = _G()._read_json(_G().PL_FILE, []) or []
                    if isinstance(old, list) and old:
                        self._json({"ok": False, "error":
                                    "порожній список відхилено — дані не стерто. "
                                    "Для навмисного очищення надішліть force:true"},
                                   code=409)
                        return
                with _G()._WRITE_LOCK:
                    _rev = str(body.get("rev") or "").strip()
                    if _rev and _rev != _G()._file_rev(_G().PL_FILE):
                        self._json({"ok": False, "stale": True,
                                    "error": "дані змінилися на іншому пристрої — перезавантажте"},
                                   code=409)
                        return
                    _old = _G()._read_json(_G().PL_FILE, []) or []
                    if self._role() != "owner" and isinstance(_old, list):
                        _removed, _wiped, _changed = _G()._deal_damage(_old, data)
                        if _wiped:
                            self._json({"ok": False, "error":
                                        "очищення полів існуючих угод — лише власник"}, code=403)
                            return
                        if _old and _removed > max(3, int(len(_old) * 0.1)):
                            self._json({"ok": False, "error": "масове видалення угод — лише власник"},
                                       code=403)
                            return
                        if not _G()._rbac_budget("deals", _removed + _changed):
                            self._json({"ok": False, "error":
                                        "перевищено годинний ліміт змін для manager"}, code=429)
                            return
                    _G()._atomic_dump(_G().PL_FILE, data)   # snapshot робить сам dump
                    _new_rev = _G()._file_rev(_G().PL_FILE)
                _G()._audit("deals.save", count=len(data))
                self._json({"ok": True, "count": len(data), "rev": _new_rev})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/eldorado/save":
            try:
                data = _G()._clean_ed(body.get("sales"))
                if not data and body.get("force") and self._role() != "owner":
                    self._json({"ok": False, "error":
                                "очищення ELDORADO — лише owner"}, code=403)
                    return
                if not data and not body.get("force"):
                    old = _G()._read_json(_G().ED_FILE, []) or []
                    if isinstance(old, list) and old:
                        self._json({"ok": False, "error":
                                    "порожній список відхилено — дані не стерто. "
                                    "Для навмисного очищення надішліть force:true"},
                                   code=409)
                        return
                with _G()._WRITE_LOCK:
                    _rev = str(body.get("rev") or "").strip()
                    if _rev and _rev != _G()._file_rev(_G().ED_FILE):
                        self._json({"ok": False, "stale": True,
                                    "error": "дані змінилися на іншому пристрої — перезавантажте"},
                                   code=409)
                        return
                    _old = _G()._read_json(_G().ED_FILE, []) or []
                    if self._role() != "owner" and isinstance(_old, list):
                        _removed, _wiped, _changed = _G()._deal_damage(_old, data)
                        if _wiped:
                            self._json({"ok": False, "error":
                                        "очищення полів існуючих продажів — лише власник"}, code=403)
                            return
                        if _old and _removed > max(3, int(len(_old) * 0.1)):
                            self._json({"ok": False, "error": "масове видалення продажів — лише власник"},
                                       code=403)
                            return
                        if not _G()._rbac_budget("deals", _removed + _changed):
                            self._json({"ok": False, "error":
                                        "перевищено годинний ліміт змін для manager"}, code=429)
                            return
                    _G()._atomic_dump(_G().ED_FILE, data)   # snapshot робить сам dump
                    _new_rev = _G()._file_rev(_G().ED_FILE)
                _G()._audit("eldorado.save", count=len(data))
                self._json({"ok": True, "count": len(data), "rev": _new_rev})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        else:
            self._send(404, "text/plain", b"404")
