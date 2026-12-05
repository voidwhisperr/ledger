#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gmail IMAP: перевірка пошти, класифікація, сповіщення. Витягнуто з game_tracker.py."""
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



def _gmail_cfg():
    """(user, app_password) з .gt_secrets.json. Пробіли в App Password прибираємо."""
    s = _G()._read_json(_G().SECRETS_FILE, {}) or {}
    user = str(s.get("gmail_user") or "").strip()
    pwd = "".join(str(s.get("gmail_pass") or "").split())
    return user, pwd


def _gmail_configured():
    user, pwd = _G()._gmail_cfg()
    return bool(user and pwd)


def _load_gmail_state():
    d = _G()._read_json(_G().GMAIL_STATE_FILE, {}) or {}
    if isinstance(d, dict):
        for k in list(_G()._gmail_state):
            if k in d and d[k] is not None:
                _G()._gmail_state[k] = d[k]
    if not isinstance(_G()._gmail_state.get("seen"), list):
        _G()._gmail_state["seen"] = []


def _save_gmail_state():
    _G()._gmail_state["seen"] = [str(x) for x in (_G()._gmail_state.get("seen") or [])][-3000:]
    try:
        _G()._atomic_dump(_G().GMAIL_STATE_FILE, _G()._gmail_state)
    except Exception as e:
        print(f"  ⚠ Gmail state save failed: {e}", flush=True)


def _gmail_folders(mail):
    """INBOX + локальні Gmail-папки з оновленнями/промо (назви бувають локалізовані)."""
    cand = ["INBOX"]
    try:
        typ, data = mail.list()
        if typ == "OK":
            for raw in data or []:
                line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
                name = line.split('"')[-2] if line.count('"') >= 2 else ""
                low = name.lower()
                if name and name.upper() != "INBOX" and any(h in low for h in _G()._MAIL_FOLDER_HINTS):
                    if name not in cand:
                        cand.append(name)
    except Exception:
        pass
    return cand[:6]


def _gmail_login_test(user=None, pwd=None):
    """Перевіряє логін/App Password, нічого не надсилає і не змінює стан."""
    if user is None or pwd is None:
        user, pwd = _G()._gmail_cfg()
    if not user or not pwd:
        return {"ok": False, "error_code": "gmail_credentials_required",
                "error": "Gmail address or App Password is not set"}
    try:
        import imaplib, ssl as _ssl
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=25,
                                 ssl_context=_ssl.create_default_context())
        try:
            mail.login(user, pwd)
            typ, data = mail.select("INBOX", True)
            total = int((data[0] or b"0")) if typ == "OK" and data and data[0] else 0
        finally:
            try:
                mail.logout()
            except Exception:
                pass
        return {"ok": True, "msg_code": "gmail_connected",
                "msg": f"Gmail connected ({user}); messages in INBOX: {total}"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def check_gmail(dry=False):
    """Один прохід по Gmail. Повертає {ok, found, sent, error}. Ніколи не кидає."""
    user, pwd = _G()._gmail_cfg()
    if not user or not pwd:
        return {"ok": False, "found": 0, "sent": 0,
                "error_code": "gmail_not_configured",
                "error": "Gmail is not configured (Settings → Gmail)"}
    # вкладка «Замовлення з пошти» має працювати й без Telegram: листи
    # потрапляють у mail queue, а сповіщення просто не надсилаються
    if not _G()._gmail_lock.acquire(blocking=False):
        return {"ok": False, "found": 0, "sent": 0, "error_code": "check_in_progress",
                "error": "A check is already running"}
    found = sent = skipped = 0
    try:
        import imaplib, email as _email, ssl as _ssl
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30,
                                 ssl_context=_ssl.create_default_context())
        try:
            mail.login(user, pwd)
            now = time.time()
            since_ts = int(_G()._gmail_state.get("last_check") or 0)
            if not since_ts or since_ts > now:
                since_ts = now - 3 * 86400
            # запас 1 година, але не глибше 3 діб; last_check міг відстати після простою
            since_ts = max(min(since_ts - 3600, now), now - 3 * 86400)
            # RFC 3501 вимагає англійські місяці; %b залежить від локалі ОС
            _MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
            _t = time.gmtime(since_ts)
            since = "%02d-%s-%04d" % (_t.tm_mday, _MON[_t.tm_mon - 1], _t.tm_year)
            seen_list = [str(x) for x in (_G()._gmail_state.get("seen") or [])]
            seen = set(seen_list)

            def _mark(*keys):
                for _k in keys:
                    if _k and _k not in seen:
                        seen.add(_k)
                        seen_list.append(_k)
            folders = _G()._gmail_folders(mail)

            for folder in folders:
                try:
                    if mail.select('"' + folder.replace('"', '') + '"', True)[0] != "OK":
                        continue
                except Exception:
                    continue
                ids = set()
                for sender in _G()._MAIL_SENDERS:
                    try:
                        typ, data = mail.search(None, "SINCE", since, "FROM", f'"{sender}"')
                        if typ == "OK" and data and data[0]:
                            ids.update(data[0].split())
                    except Exception:
                        continue
                for uid in ids:
                    uid_s = uid.decode() if isinstance(uid, bytes) else str(uid)
                    key = f"{folder}:{uid_s}"
                    if key in seen:
                        continue
                    try:
                        ftyp, fdata = mail.fetch(uid, "(RFC822)")
                        raw = fdata[0][1]
                    except Exception:
                        continue
                    msg = _email.message_from_bytes(raw)
                    subject = _G()._mail_hdr(msg.get("Subject"))
                    sender_hdr = _G()._mail_hdr(msg.get("From"))
                    body = _G()._mail_body(msg)
                    mid = _G()._mail_key(msg, subject, sender_hdr, body)
                    if mid in seen:
                        _mark(key)         # той самий лист в іншій папці
                        skipped += 1
                        continue
                    found += 1
                    kind, platform = _G()._classify_mail(sender_hdr, subject, body)
                    if kind in ("other", "status"):
                        _mark(key, mid)
                        skipped += 1
                        continue

                    text = _G()._mail_notification(kind, platform, subject, body)
                    if dry:
                        _mark(key, mid)
                        continue
                    # у чергу — ЛИШЕ замовлення; повідомлення йдуть тільки в Telegram
                    fld = _G()._parse_order_fields(body)
                    if kind == "order":
                        _G()._mailq_add({"id": mid, "ts": int(time.time()), "platform": platform,
                                    "kind": kind, "subject": subject[:200],
                                    "body": _G()._strip_urls(body)[:800],
                                    "orderId": fld["orderId"], "price": fld["price"],
                                    "game": fld["game"],
                                    "currency": fld.get("currency") or "",
                                    "status": "new"})
                    if not _G()._tg_flag("order" if kind == "order" else "message"):
                        _mark(key, mid)
                        continue
                    res = _G()._tg_send(text)
                    if res.get("ok"):
                        _mark(key, mid)
                        sent += 1
                        print(f"  📧 Gmail → TG: [{platform}] {subject[:60]}", flush=True)
                    else:
                        # не позначаємо як оброблений — спробуємо наступного разу
                        skipped += 1
                        print(f"  ⚠ Gmail → TG not sent: {res.get('error')}", flush=True)

            _G()._gmail_state.update({"seen": seen_list[-3000:], "last_check": int(now),
                                 "last_ok": int(now), "last_error": "",
                                 "last_found": found, "last_sent": sent,
                                 "runs": int(_G()._gmail_state.get("runs") or 0) + 1})
            return {"ok": True, "found": found, "sent": sent, "skipped": skipped,
                    "error": None, "folders": folders}
        finally:
            try:
                mail.logout()
            except Exception:
                pass
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        _G()._gmail_state["last_error"] = err
        # друкуємо помилку не частіше ніж раз на 30 хв
        if _G()._gmail_last_log["error"] != err or time.time() - _G()._gmail_last_log["at"] > 1800:
            print(f"  ⚠ Gmail: {err}", flush=True)
            _G()._gmail_last_log.update({"error": err, "at": time.time()})
        return {"ok": False, "found": found, "sent": sent, "error": err}
    finally:
        _G()._save_gmail_state()
        _G()._gmail_lock.release()


def _gmail_loop():
    """Фон: перевірка пошти кожні 2 хв (тільки якщо налаштована)."""
    time.sleep(15)
    while True:
        try:
            if _G()._gmail_configured():
                _G().check_gmail()
        except Exception as e:
            print(f"  ⚠ Gmail loop: {e}", flush=True)
        time.sleep(_G().GMAIL_CHECK_INTERVAL)
