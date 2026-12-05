#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Хостинг клієнтів: provisioning, бекапи, моніторинг. Витягнуто з game_tracker.py."""
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets

from ledger_telegram import _tg_send

# Заповнюються bind() із game_tracker.py (див. кінець game_tracker.py):
CLIENTS_FILE = None
_BASE_DIR = None
_CLIENT_NAME_RE = None
_ID_RE = None
_SUBDOMAIN_LABEL_RE = None
_atomic_dump = None
_read_json = None


def bind(ns, names):
    """Підставляє глобальні імена game_tracker.py у namespace цього модуля."""
    for n in names:
        globals()[n] = ns[n]


_PROV_LOCK = threading.RLock()


def _serialized(fn):
    """Provisioning змінює systemd/Caddy/порти — виконуємо строго по одному."""
    import functools

    @functools.wraps(fn)
    def _w(*a, **k):
        with _PROV_LOCK:
            return fn(*a, **k)
    return _w


@_serialized
def _provision_instance(name, port, subdomain, plan, paid_until):
    """Create an isolated Ledger instance as a systemd service + Caddy site."""
    name, port, subdomain = _validate_instance_params(name, port, subdomain)
    if os.name != "posix" or not shutil.which("systemctl"):
        raise ValueError("provisioning requires Linux with systemd")
    _domain = (subdomain or "").strip()
    cid = os.urandom(4).hex()
    if not _valid_client_id(cid):
        raise ValueError("internal id generation failed")
    if not port:
        port = 8800 + (int(cid[:4], 16) % 1000)
    # колізія портів: два інстанси на одному порту = другий не стартує
    _used = {int(c.get("port") or 0) for c in _clients_load() if isinstance(c, dict)}
    while port in _used:
        port += 1
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as _s:
            _s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            _s.bind(("127.0.0.1", int(port)))
    except OSError as e:
        raise ValueError("port %s is already in use: %s" % (port, e))
    root = os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients"
    app = os.path.join(root, cid, "app")
    data = os.path.join(root, cid, "data")
    os.makedirs(app, exist_ok=True)
    os.makedirs(data, exist_ok=True)
    src = str(_BASE_DIR)
    for f in ("game_tracker.py", "ui.py", "license.py", "platforms.py",
              "ledger_fx.py", "ledger_mailparse.py", "ledger_reports.py",
              "ledger_api_post.py", "ledger_api_get.py", "ledger_http.py",
              "ledger_backup.py", "ledger_telegram.py", "ledger_provision.py",
              "ledger_gmail.py", "ledger_suppliers.py", "ledger_auth.py",
              "ledger_main.py", "ledger_net.py",
              "taobao.py", "taobao_core.py", "taobao_collector.py", "remote_proxy.py"):
        sp = os.path.join(src, f)
        if os.path.exists(sp):
            shutil.copy2(sp, os.path.join(app, f))
    if os.path.isdir(os.path.join(src, "assets")):
        shutil.copytree(os.path.join(src, "assets"), os.path.join(app, "assets"), dirs_exist_ok=True)
    password = os.urandom(9).hex()
    _env_dir = os.environ.get("GT_CLIENTS_ENV") or "/etc/ledger-clients"
    try:
        os.makedirs(_env_dir, exist_ok=True)
    except OSError:
        pass
    _env_path = os.path.join(_env_dir, cid + ".env")
    _efd = os.open(_env_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(_efd, "w", encoding="utf-8") as _fh:
        _fh.write("GT_AUTH_PASS=%s\n" % password)
    try:
        os.chmod(_env_path, 0o600)      # якщо файл уже існував зі старими правами
    except OSError:
        pass
    _run_user = os.environ.get("GT_CLIENT_USER") or ""
    if not _run_user:
        try:
            import pwd as _pwd
            _pwd.getpwnam("ledger")
            _run_user = "ledger"
        except Exception:
            _run_user = ""
    _user_block = ""
    if _run_user:
        _user_block = "User=%s\nGroup=%s\n" % (_run_user, _run_user)
        try:
            import pwd as _pwd2
            _uid = _pwd2.getpwnam(_run_user).pw_uid
            _gid = _pwd2.getpwnam(_run_user).pw_gid
            for _d in (app, data):
                for _root2, _dirs, _files in os.walk(_d):
                    os.chown(_root2, _uid, _gid)
                    for _fn in _files:
                        os.chown(os.path.join(_root2, _fn), _uid, _gid)
        except Exception:
            pass
    # За Caddy запит приходить з Host=домен: без allowlist _desktop_host_ok
    # відхиляв би його 403 (регресія R3-CRIT-05). GT_TRUST_PROXY=1 також
    # потрібен для коректного X-Forwarded-Proto/IP.
    _proxy_env = ("GT_TRUST_PROXY=1 GT_ALLOWED_HOSTS=%s " % _domain) if _domain else ""
    unit = ("[Unit]\nDescription=Ledger client %s\nAfter=network.target\n\n"
            "[Service]\nType=simple\nWorkingDirectory=%s\n"
            "Environment=PORT=%d GT_DATA_DIR=%s GT_BIND=127.0.0.1 GT_PAID=0 "
            "GT_AUTH=basic GT_NO_BROWSER=1 GT_LICENSE_SERVER_MODE=0 %s\n"
            "EnvironmentFile=%s\n%s"
            "NoNewPrivileges=yes\nPrivateTmp=yes\nProtectSystem=full\nProtectHome=read-only\n"
            "ExecStart=/usr/bin/python3 %s/game_tracker.py\nRestart=always\nRestartSec=3\n\n"
            "[Install]\nWantedBy=multi-user.target\n"
            % (cid, app, port, data, _env_path, _user_block, app))
    upath = "/etc/systemd/system/gametracker-%s.service" % cid
    with open(upath, "w", encoding="utf-8") as fh:
        fh.write(unit)
    rc, out, err = _run(["systemctl", "daemon-reload"])
    if rc != 0:
        raise ValueError("systemd failed: " + (err or out))
    rc, out, err = _run(["systemctl", "enable", "--now",
                         "gametracker-%s" % cid])
    if rc != 0:
        raise ValueError("systemd failed: " + (err or out))
    url = "http://127.0.0.1:%d" % port
    caddy_done = False
    domain = _domain
    if domain:
        block = ("\n# ledger-client:%s\n%s {\n    reverse_proxy 127.0.0.1:%d\n}\n# /ledger-client:%s\n"
                 % (cid, domain, port, cid))
        cf = _caddyfile()
        backup = None
        try:
            with open(cf, encoding="utf-8") as fh:
                old = fh.read()
            backup = old
            with open(cf + ".ledger-bak", "w", encoding="utf-8") as fh:
                fh.write(old)
            with open(cf, "a", encoding="utf-8") as fh:
                fh.write(block)
            rc, out, err = _run(["caddy", "validate", "--config", cf])
            if rc != 0:
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(old)
                raise ValueError("caddy validate failed: " + (err or out))
            rc, out, err = _run(["systemctl", "reload", "caddy"])
            if rc != 0:
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(old)
                raise ValueError("caddy reload failed: " + (err or out))
            caddy_done = True
            url = "https://" + domain
        except Exception:
            if backup is not None:
                try:
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(backup)
                    _run(["systemctl", "reload", "caddy"])
                except Exception:
                    pass
            # відкат: не лишаємо "сирий" юніт/порт, якщо Caddy не піднявся
            try:
                _run(["systemctl", "disable", "--now", "gametracker-%s" % cid])
            except Exception:
                pass
            try:
                os.remove(upath)
            except OSError:
                pass
            try:
                os.remove(_env_path)
            except OSError:
                pass
            shutil.rmtree(os.path.join(root, cid), ignore_errors=True)
            _run(["systemctl", "daemon-reload"])
            raise
    ok, ver = _client_health(url if not domain else "http://127.0.0.1:%d" % port)
    return {"id": cid, "name": name, "port": port, "url": url,
            "subdomain": domain, "plan": plan, "password": password,
            "service": "gametracker-%s" % cid, "created": int(time.time()),
            "paid_until": paid_until, "caddy": caddy_done,
            "last_ok": ok, "last_check": int(time.time()), "version": ver,
            "status": "active" if ok else "starting"}


@_serialized
def _deprovision_instance(cid, purge=False):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    if os.name != "posix":
        raise ValueError("deprovisioning requires Linux")
    _run(["systemctl", "disable", "--now", "gametracker-%s" % cid])
    try:
        os.remove("/etc/systemd/system/gametracker-%s.service" % cid)
    except OSError:
        pass
    _run(["systemctl", "daemon-reload"])
    cf = _caddyfile()
    try:
        with open(cf, encoding="utf-8") as fh:
            text = fh.read()
        start = text.find("# ledger-client:%s\n" % cid)
        end = text.find("# /ledger-client:%s\n" % cid)
        if start >= 0 and end > start:
            end += len("# /ledger-client:%s" % cid)
            with open(cf + ".ledger-bak", "w", encoding="utf-8") as fh:
                fh.write(text)
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(text[:start] + text[end:])
            _run(["systemctl", "reload", "caddy"])
    except OSError:
        pass
    if purge:
        root = os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients"
        shutil.rmtree(os.path.join(root, cid), ignore_errors=True)
        # пароль інстансу лежить в env-файлі: purge мусить прибрати і його
        _env_dir = os.environ.get("GT_CLIENTS_ENV") or "/etc/ledger-clients"
        try:
            os.remove(os.path.join(_env_dir, cid + ".env"))
        except OSError:
            pass


def _chown_client_tree(cid):
    """Права після restore: файли мусять належати сервісному користувачу."""
    try:
        import pwd as _pwd
        user = os.environ.get("GT_CLIENT_USER") or ""
        if not user:
            try:
                _pwd.getpwnam("ledger")
                user = "ledger"
            except Exception:
                return
        pw = _pwd.getpwnam(user)
        root = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients", cid)
        for base in (os.path.join(root, "app"), os.path.join(root, "data")):
            for r, _dirs, files in os.walk(base, followlinks=False):
                if os.path.islink(r):
                    continue
                os.chown(r, pw.pw_uid, pw.pw_gid, follow_symlinks=False)
                for fn in files:
                    fp = os.path.join(r, fn)
                    if os.path.islink(fp):
                        continue          # symlink data/x -> /etc/shadow не чіпаємо
                    os.chown(fp, pw.pw_uid, pw.pw_gid, follow_symlinks=False)
    except Exception:
        pass


def _safe_untar(path, dest):
    """Extract a client backup tar.gz without trusting its member names.

    Members must stay inside dest, may not be symlinks/hardlinks/devices, and
    the archive is capped; restore is the one place a crafted tar could write
    outside the client data directory.
    """
    dest = os.path.realpath(dest)
    root = dest + os.sep
    limit = 4 * 1024 ** 3
    try:
        with tarfile.open(path, "r:gz") as tf:
            members = tf.getmembers()
            if len(members) > 200000:
                raise ValueError("archive has too many entries")
            total = 0
            for m in members:
                name = m.name
                if name.startswith("/") or ".." in name.split("/"):
                    raise ValueError("unsafe archive member: %s" % name)
                if m.issym() or m.islnk() or m.isdev() or m.isfifo():
                    raise ValueError("unsupported archive member: %s" % name)
                total += max(0, int(m.size or 0))
                if total > limit:
                    raise ValueError("archive too large")
            for m in members:
                target = os.path.realpath(os.path.join(dest, m.name))
                if target != dest and not target.startswith(root):
                    raise ValueError("unsafe archive member: %s" % m.name)
            for m in members:
                try:
                    tf.extract(m, dest, filter="data")
                except TypeError:
                    tf.extract(m, dest)
    except (tarfile.TarError, OSError) as exc:
        raise ValueError("cannot read backup: %s" % exc)


def _restore_client(cid):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    backups = _client_backups(cid)
    if not backups:
        raise ValueError("no backups")
    rec = next((c for c in _clients_load() if c.get("id") == cid), None)
    if not rec:
        raise ValueError("client not found")
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients", cid, "data")
    if rec.get("service"):
        _run(["systemctl", "stop", "gametracker-%s" % cid])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if os.path.isdir(data):
        _run(["mv", data, "%s.before-restore-%s" % (data, stamp)])
    os.makedirs(data, exist_ok=True)
    path = os.path.join(_backup_root(), cid, backups[0]["name"])
    try:
        _safe_untar(path, data)
        rc, out, err = 0, "", ""
    except Exception as _te:
        rc, out, err = 1, "", str(_te)
    _chown_client_tree(cid)
    if rec.get("service"):
        _run(["systemctl", "start", "gametracker-%s" % cid])
    if rc != 0:
        raise ValueError("restore failed: " + (err or out))
    return backups[0]["name"]


def _backup_client(cid, keep=7):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients", cid, "data")
    if not os.path.isdir(data):
        raise ValueError("client data dir not found")
    dest = os.path.join(_backup_root(), cid)
    os.makedirs(dest, exist_ok=True)
    name = time.strftime("%Y%m%d-%H%M%S") + ".tar.gz"
    path = os.path.join(dest, name)
    rc, out, err = _run(["tar", "czf", path, "-C", data, "."], timeout=300)
    if rc != 0:
        raise ValueError("tar failed: " + (err or out))
    old = _client_backups(cid)
    for x in old[keep:]:
        try:
            os.remove(os.path.join(dest, x["name"]))
        except OSError:
            pass
    return {"name": name, "size": os.path.getsize(path), "ts": time.time()}


def _monitor_clients(alert=True):
    clients = _clients_load()
    changed = False
    for c in clients:
        if not c.get("service"):
            continue
        prev = c.get("last_ok")
        # здоров'я перевіряємо ЛИШЕ локально: зовнішній URL міг бути за Caddy/Cloudflare
        url = ("http://127.0.0.1:%s" % c.get("port")) if c.get("port") else (c.get("url") or "")
        ok, ver = _client_health(url)
        c["last_ok"] = ok
        c["last_check"] = int(time.time())
        if ver:
            c["version"] = ver
        if prev is not None and bool(prev) != bool(ok):
            changed = True
            name = c.get("name") or c.get("id")
            if not ok and alert:
                _tg_send("🔴 <b>Клієнт недоступний</b>\n%s\n%s" % (_html_mod.escape(str(name)), _html_mod.escape(str(url))))
            elif ok and alert:
                _tg_send("🟢 <b>Клієнт знову працює</b>\n%s\n%s" % (_html_mod.escape(str(name)), _html_mod.escape(str(url))))
        if prev is None:
            changed = True
    if changed:
        _clients_save(clients)
    return clients


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_HEALTH_OPENER = urllib.request.build_opener(_NoRedirect)


def _client_health(url):
    try:
        import urllib.request
        base = str(url or "").rstrip("/")
        _h = (urllib.parse.urlsplit(base).hostname or "").lower()
        if _h not in ("127.0.0.1", "localhost", "::1"):
            return False, "non-local host refused"
        with _HEALTH_OPENER.open(base + "/api/health", timeout=8) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        return bool(d.get("ok")), str(d.get("version") or "")
    except Exception as e:
        return False, str(e)[:80]


def _client_disk(cid):
    if not _valid_client_id(str(cid or "")):
        return "—"
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients", cid, "data")
    rc, out, err = _run(["du", "-sh", data], timeout=20)
    parts = out.split() if rc == 0 else []
    return parts[0] if parts else "—"


def _client_backups(cid):
    if not _valid_client_id(str(cid or "")):
        return []
    d = os.path.join(_backup_root(), cid)
    if not os.path.isdir(d):
        return []
    out = []
    for f in os.listdir(d):
        if f.endswith(".tar.gz"):
            p = os.path.join(d, f)
            try:
                out.append({"name": f, "size": os.path.getsize(p), "ts": os.path.getmtime(p)})
            except OSError:
                pass
    return sorted(out, key=lambda x: x["ts"], reverse=True)


def _clients_load():
    """Клієнти без plaintext-паролів.

    Старі версії писали пароль у .gt_clients.json; при першому читанні
    переписуємо файл без нього (пароль лишається в env інстансу на сервері).
    """
    d = _read_json(CLIENTS_FILE, []) or []
    if not isinstance(d, list):
        return []
    out, had_pw = [], False
    for rec in d:
        if not isinstance(rec, dict):
            continue
        if rec.get("password"):
            had_pw = True
        out.append({k: v for k, v in rec.items() if k != "password"})
    if had_pw:
        try:
            _atomic_dump(CLIENTS_FILE, out[-500:])
        except Exception:
            pass
    return out


def _clients_save(d):
    clean = []
    for rec in (d or [])[-500:]:
        if isinstance(rec, dict):
            clean.append({k: v for k, v in rec.items() if k != "password"})
    _atomic_dump(CLIENTS_FILE, clean)


def _backup_root():
    return os.environ.get("GT_BACKUP_ROOT") or os.path.join(
        os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients", "_backups")


def _caddyfile():
    return os.environ.get("GT_CADDYFILE") or "/etc/caddy/Caddyfile"


def _run(cmd, timeout=90):
    """Run a command WITHOUT a shell; `cmd` must be an argument list.

    No shell is used on this path: client-controlled id/name/subdomain
    values are validated and passed as argv entries, never interpolated into a
    command string.
    """
    import subprocess
    try:
        if isinstance(cmd, str):
            cmd = shlex.split(cmd)   # legacy callers only; never evaluated by a shell
        else:
            cmd = [str(x) for x in cmd]
        p = subprocess.run(cmd, shell=False, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, (p.stdout or "")[-2000:], (p.stderr or "")[-2000:]
    except Exception as e:
        return 1, "", str(e)[:300]


def _valid_client_id(cid):
    """Client ids are generated as 8..16 lowercase hex chars (os.urandom().hex())."""
    return bool(_ID_RE.match(str(cid or "")))


def _validate_instance_params(name, port, subdomain):
    """Validate every client-controlled provision field before use.

    Commands below are argument lists executed with shell=False, so validated
    values are never parsed by a shell. A subdomain may be a single label
    matching ^[a-z0-9-]{1,40}$ or a dotted FQDN whose labels match it (the
    documented client1.<host> form); uppercase, whitespace, ';', '$', quotes
    and '..' are rejected.
    """
    name = str(name or "").strip()
    if not name or not _CLIENT_NAME_RE.match(name):
        raise ValueError("invalid client name (letters, digits, space, . _ @ + ' - only)")
    try:
        port = int(port or 0)
    except (TypeError, ValueError):
        raise ValueError("invalid port (integer required)")
    if port and (port < 1024 or port > 65535):
        raise ValueError("port must be between 1024 and 65535")
    sub = str(subdomain or "").strip()
    if sub:
        labels = sub.split(".")
        if len(sub) > 253 or any(not _SUBDOMAIN_LABEL_RE.match(x) for x in labels):
            raise ValueError("invalid subdomain (lowercase letters, digits, '-' only)")
    return name, port, sub
