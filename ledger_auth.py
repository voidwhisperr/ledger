#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Авторизація: пароль, 2FA, recovery-коди, сесії, команда. Витягнуто з game_tracker.py."""
import sys
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets


def _G():
    """Модуль game_tracker.py (живий стан застосунку)."""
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



def _hash_password(pw):
    import hashlib as _h
    salt = os.urandom(16)
    it = 200000
    dk = _h.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), salt, it)
    return "pbkdf2_sha256$%d$%s$%s" % (it, base64.b64encode(salt).decode("ascii"),
                                       base64.b64encode(dk).decode("ascii"))


def _verify_password(pw):
    if _G().AUTH_HASH:
        try:
            algo, it, salt_b64, hash_b64 = _G().AUTH_HASH.split("$", 3)
            if algo != "pbkdf2_sha256":
                return False
            import hashlib as _h
            salt = base64.b64decode(salt_b64)
            want = base64.b64decode(hash_b64)
            got = _h.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), salt, int(it))
            return hmac.compare_digest(got, want)
        except Exception:
            return False
    return bool(_G().AUTH_PASS) and hmac.compare_digest(str(pw).encode("utf-8"),
                                                   _G().AUTH_PASS.encode("utf-8"))


def _load_secrets():
    """Пароль дашборда і ключ ScraperAPI — поза кодом: .gt_secrets.json."""
    if not os.path.exists(_G().SECRETS_FILE):
        return
    try:
        s = json.loads(open(_G().SECRETS_FILE, encoding="utf-8").read())
    except Exception as e:
        print(f"⚠ .gt_secrets.json: {e}")
        return
    _G().AUTH_USER       = s.get("auth_user")       or _G().AUTH_USER
    _G().AUTH_HASH       = s.get("auth_hash")       or _G().AUTH_HASH
    _G().AUTH_PASS       = s.get("auth_pass")       or _G().AUTH_PASS
    if not _G().AUTH_HASH and _G().AUTH_PASS:
        _G().AUTH_HASH = _G()._hash_password(_G().AUTH_PASS)
        _G().AUTH_PASS = ""
        s["auth_hash"] = _G().AUTH_HASH
        s.pop("auth_pass", None)
        try:
            _G()._atomic_dump(_G().SECRETS_FILE, s)
        except Exception:
            pass
        print("🔐 Password migrated to PBKDF2 hash")
    _G().SCRAPER_API_KEY = s.get("scraper_api_key") or _G().SCRAPER_API_KEY
    print("🔐 Secrets loaded from .gt_secrets.json")


def _save_secrets(updates):
    """Оновлює .gt_secrets.json, не втрачаючи інші ключі.

    read-modify-write під _WRITE_LOCK (RLock): інакше два паралельні запити
    (напр. зміна пароля + активація ліцензії) могли затерти оновлення один одного.
    """
    with _G()._WRITE_LOCK:
        s = {}
        if os.path.exists(_G().SECRETS_FILE):
            try:
                s = json.loads(open(_G().SECRETS_FILE, encoding="utf-8").read())
            except Exception:
                s = {}
        s.update(updates)
        _G()._atomic_dump(_G().SECRETS_FILE, s)
        try:
            os.chmod(_G().SECRETS_FILE, 0o600)      # на Linux — тільки власнику
        except OSError:
            pass


def _totp_secret():
    return str((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("totp_secret") or "")


def _totp_enabled():
    s = _G()._read_json(_G().SECRETS_FILE, {}) or {}
    return bool(s.get("totp_enabled") and s.get("totp_secret"))


def _totp_code(secret, at=None):
    """6-значний TOTP (RFC 6238, SHA-1, 30 с) без зовнішніх залежностей."""
    try:
        key = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8), casefold=True)
        counter = int((time.time() if at is None else at) // 30)
        digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
        off = digest[-1] & 0x0F
        num = struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF
        return str(num % 1000000).zfill(6)
    except Exception:
        return ""


def _totp_verify_secret(secret, code):
    code = re.sub(r"\D", "", str(code or ""))[-6:]
    if len(code) != 6 or not secret:
        return False
    now = time.time()
    return any(hmac.compare_digest(code, _G()._totp_code(secret, now + d))
               for d in (-30, 0, 30))


def _totp_verify(code):
    secret = _G()._totp_secret()
    if not (_G()._totp_enabled() and secret):
        return True
    code = re.sub(r"\D", "", str(code or ""))[-6:]
    if len(code) != 6:
        return False
    # read-check-write під локом: два паралельні запити з одним OTP
    # інакше обидва проходили перевірку replay
    with _G()._WRITE_LOCK:
        step = int(time.time() // 30)
        try:
            used = int((_G()._read_json(_G().SECRETS_FILE, {}) or {}).get("totp_last_step") or 0)
        except Exception:
            used = 0
        for off in (-1, 0, 1):
            st = step + off
            if hmac.compare_digest(code, _G()._totp_code(secret, st * 30)):
                if st <= used:
                    return False          # код уже використано — replay
                _G()._save_secrets({"totp_last_step": st})
                return True
    return False


def _totp_new_secret():
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _totp_uri(secret):
    label = urllib.parse.quote("Ledger:" + str(_G().AUTH_USER or "admin"))
    return ("otpauth://totp/%s?secret=%s&issuer=Ledger&digits=6&period=30"
            % (label, secret))


def _recovery_norm(code):
    return re.sub(r"[^A-Z0-9]", "", str(code or "").upper())


def _recovery_hash(code):
    return hashlib.sha256(_G()._recovery_norm(code).encode("utf-8")).hexdigest()


def _recovery_generate(count=8):
    """Генерує одноразові recovery-коди; у файлі зберігаються лише хеші."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codes, hashes = [], []
    for _ in range(count):
        raw = "".join(secrets.choice(alphabet) for _ in range(8))
        code = raw[:4] + "-" + raw[4:]
        codes.append(code)
        hashes.append(_G()._recovery_hash(code))
    _G()._save_secrets({"totp_recovery": hashes})
    return codes


def _recovery_consume(code):
    norm = _G()._recovery_norm(code)
    if len(norm) != 8:
        return False
    h = _G()._recovery_hash(code)
    with _G()._WRITE_LOCK:      # одноразовий код не можна використати двічі
        s = _G()._read_json(_G().SECRETS_FILE, {}) or {}
        rows = list(s.get("totp_recovery") or [])
        if h not in rows:
            return False
        rows.remove(h)
        _G()._save_secrets({"totp_recovery": rows})
        return True


def _auth_from_settings():
    """Вирішує режим входу: env GT_AUTH > налаштування auth_enabled > без пароля."""
    env = (os.environ.get("GT_AUTH") or "").strip().lower()
    if env in ("off", "basic", "cloudflare"):
        _G().AUTH_MODE = env
        return
    try:
        _st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
    except Exception:
        _st = {}
    if "auth_enabled" in _st:
        _G().AUTH_MODE = "basic" if _st.get("auth_enabled") else "off"
        return
    # Старі інсталяції не мали auth_enabled: якщо пароль уже заданий у
    # .gt_secrets.json, вхід лишається обовʼязковим (інакше оновлення
    # відкривало б дані в інтернет без пароля).
    try:
        _sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
    except Exception:
        _sec = {}
    _has_pass = bool((os.environ.get("GT_AUTH_PASS") or "").strip()) or bool(_sec.get("auth_pass") or _sec.get("auth_hash"))
    _G().AUTH_MODE = "basic" if _has_pass else "off"


def _csrf_key():
    """Random persisted key for CSRF/device/team cookies (not the password)."""
    if _G()._SESSION_KEY_CACHE:
        return _G()._SESSION_KEY_CACHE.encode("utf-8")
    sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
    key = str(sec.get("session_key") or "")
    if not key:
        import secrets as _secrets
        key = _secrets.token_urlsafe(32)
        sec["session_key"] = key
        _G()._atomic_dump(_G().SECRETS_FILE, sec)
        try:
            os.chmod(_G().SECRETS_FILE, 0o600)
        except OSError:
            pass
    _G()._SESSION_KEY_CACHE = key
    return key.encode("utf-8")


def _revoke_sessions(extra=None):
    """Інвалідує ВСІ gt_device/gt_member сесії: +1 device_version + новий session_key.

    Використовується при зміні пароля, виході та відновленні пароля. Повертає
    новий session_key. Викликати з-під _WRITE_LOCK (він RLock — вкладеність ок).
    """
    with _G()._WRITE_LOCK:
        sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
        try:
            ver = int(sec.get("device_version") or 0) + 1
        except (TypeError, ValueError):
            ver = 1
        key = os.urandom(32).hex()
        # device_ids is the per-device registry: clearing it together with the
        # version bump means every previously issued gt_device cookie dies.
        upd = {"device_version": ver, "session_key": key, "device_ids": []}
        if extra:
            upd.update(extra)
        _G()._save_secrets(upd)
        _G()._SESSION_KEY_CACHE = key
        return key


def _device_ids():
    """Active device records (id + issued ts), pruned to the 90-day window."""
    sec = _G()._read_json(_G().SECRETS_FILE, {}) or {}
    now = int(time.time())
    out = []
    for rec in (sec.get("device_ids") or []):
        if not isinstance(rec, dict):
            continue
        did = str(rec.get("id") or "")
        try:
            ts = int(rec.get("ts") or 0)
        except (TypeError, ValueError):
            continue
        if did and 0 <= now - ts <= 90 * 86400:
            out.append({"id": did, "ts": ts})
    return out


def _device_register(did):
    """Remember a freshly issued device id so it can be revoked individually."""
    did = str(did or "")
    if not did:
        return False
    with _G()._WRITE_LOCK:
        recs = [d for d in _device_ids() if d["id"] != did][-49:]
        recs.append({"id": did, "ts": int(time.time())})
        _G()._save_secrets({"device_ids": recs})
    return True


def _device_known(did):
    did = str(did or "")
    return bool(did) and any(d["id"] == did for d in _device_ids())


def _device_forget(did=None):
    """Drop one device id, or every one of them when did is None."""
    with _G()._WRITE_LOCK:
        keep = [] if did is None else [d for d in _device_ids() if d["id"] != str(did)]
        _G()._save_secrets({"device_ids": keep})


def _team_load():
    d = _G()._read_json(_G().TEAM_FILE, {}) or {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("members", [])
    d.setdefault("invites", [])
    return d


def _team_save(d):
    _G()._atomic_dump(_G().TEAM_FILE, d)


def _team_member_from_cookie(handler):
    raw = (handler._cookie("gt_member") or "").strip()
    if not raw or raw.count(".") != 2:
        return None
    mid, ts, sig = raw.split(".")
    if not mid or not ts.isdigit():
        return None
    want = hmac.new(_G()._csrf_key(), ("member|" + mid + "|" + ts).encode("utf-8"),
                    "sha256").hexdigest()[:24]
    if not hmac.compare_digest(sig, want):
        return None
    if time.time() - int(ts) > 30 * 86400:
        return None
    # read-modify-write під локом: інакше /api/team/remove міг загубитись,
    # а last_seen "воскресив" видаленого учасника
    with _G()._WRITE_LOCK:
        d = _G()._team_load()
        m = next((x for x in d["members"] if x.get("id") == mid and x.get("active")), None)
        if m:
            _now = int(time.time())
            _prev = int(m.get("last_seen") or 0)
            if _now - _prev >= 300:          # не пишемо файл на кожен запит
                m["last_seen"] = _now
                try:
                    _G()._team_save(d)
                except Exception:
                    pass
    return m


def _team_cookie_for(mid):
    ts = str(int(time.time()))
    sig = hmac.new(_G()._csrf_key(), ("member|" + mid + "|" + ts).encode("utf-8"),
                   "sha256").hexdigest()[:24]
    return mid + "." + ts + "." + sig
