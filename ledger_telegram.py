#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Telegram-сповіщення та форматування листів. Витягнуто з game_tracker.py."""
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets

from ledger_mailparse import parse_order_fields as _parse_order_fields

# Заповнюються bind() із game_tracker.py (див. кінець game_tracker.py):
SECRETS_FILE = None
SETTINGS_FILE = None
TG_FILE = None
_DEFAULT_TG = None
_TG_DEFAULTS = None
_URL_RE = None
_read_json = None


def bind(ns, names):
    """Підставляє глобальні імена game_tracker.py у namespace цього модуля."""
    for n in names:
        globals()[n] = ns[n]


def _tg_send(text, force=False):
    """Надсилає повідомлення в Telegram. Ніколи не кидає виняток.

    force=True — для кнопки «Тест»: ігнорує enabled, але токен/chat_id все одно
    мусять бути задані.
    """
    cfg = _tg_cfg()
    token = (cfg.get("token") or "").strip()
    chat  = str(cfg.get("chat_id") or "").strip()
    if not cfg.get("enabled") and not force:
        return {"ok": False, "error_code": "tg_disabled",
                "error": "Telegram notifications are disabled"}
    if not token or not chat:
        return {"ok": False, "error_code": "tg_not_configured",
                "error": "Telegram token or chat_id is not set"}
    try:
        payload = urllib.parse.urlencode({
            "chat_id": chat,
            "text": text[:3900],
            "parse_mode": "HTML",
            "disable_web_page_preview": "true",
        }).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=12) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
        return {"ok": bool(res.get("ok")),
                "error": None if res.get("ok") else res.get("description", "Telegram error")}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _tg_cfg():
    cfg = dict(_DEFAULT_TG)
    cfg.update(_read_json(TG_FILE, {}) or {})
    # Сумісність зі старими .gt_secrets.json (tg_token / tg_chat_id)
    if not cfg.get("token") or not cfg.get("chat_id"):
        s = _read_json(SECRETS_FILE, {}) or {}
        if not cfg.get("token"):
            cfg["token"] = s.get("tg_token") or ""
        if not cfg.get("chat_id"):
            cfg["chat_id"] = str(s.get("tg_chat_id") or "")
    return cfg


def _tg_flag(kind):
    """Чи надсилати цей тип сповіщень (перемикачі в ⚙️ Налаштування)."""
    try:
        st = _read_json(SETTINGS_FILE, {}) or {}
        key = "notify_" + kind
        return bool(st.get(key, _TG_DEFAULTS.get(kind, False)))
    except Exception:
        return bool(_TG_DEFAULTS.get(kind, False))


def _tg_short(text, limit=160):
    """Перший змістовний рядок: без картинок, таблиць, посилань і сміття."""
    raw = str(text or "")
    raw = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", raw)          # ![alt](url)
    raw = re.sub(r"\[[^\]]{0,40}\]\([^)]*\)", " ", raw)       # [text](url) — геть
    raw = re.sub(r"https?://\S+", " ", raw)
    best = ""
    for line in raw.splitlines():
        t = re.sub(r"[|_*`>#~\[\]()]+", " ", line)
        t = re.sub(r"\s+", " ", t).strip(" -·•:;,.")
        if len(re.findall(r"[A-Za-zА-Яа-яІіЇїЄєґҐ0-9]", t)) < 6:
            continue
        if t.lower().startswith(("eldorado", "zeusx", "funpay", "reply now")):
            continue
        if len(t) > len(best):
            best = t
        if len(best) >= limit:
            break
    return (best or "")[:limit]


def _strip_urls(text):
    """Прибирає посилання (трекінгові редиректи) з тексту листа."""
    t = _URL_RE.sub("", str(text or ""))
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


_CUR_SYM = {"USD": "$", "EUR": "€", "RUB": "₽"}


def _mail_details(body):
    """Рядки-деталі для Telegram-сповіщення (HTML-екраповані)."""
    f = _parse_order_fields(body)
    out = []
    if f["orderId"]:
        out.append("🆔 " + _html_mod.escape(str(f["orderId"])))
    if f["price"] is not None:
        _sym = _CUR_SYM.get(str(f.get("currency") or "USD").upper(), "$")
        out.append("💵 %s%.2f" % (_sym, float(f["price"])))
    if f["game"]:
        out.append("🎮 " + _html_mod.escape(str(f["game"])))
    return out


def _mail_who(subject):
    """Імʼя співрозмовника з теми листа («X wants to chat…»)."""
    m = re.search(r"^(.{2,40}?)\s+(?:wants to chat|sent you|is asking|написав|пише)",
                  subject or "", re.I)
    return m.group(1).strip() if m else ""


def _mail_notification(kind, platform, subject, body, test=False):
    """Короткий Telegram-текст листа: хто, про що, без сміття й посилань."""
    prefix = "🧪 <b>СИМУЛЯЦІЯ</b>\n" if test else ""
    raw_body = body
    clean_subj = _strip_urls(subject)[:140]
    clean_body = _strip_urls(body)

    if kind == "message":
        who = _mail_who(clean_subj)
        lines = ["%s💬 <b>%s</b> · %s" % (prefix, _html_mod.escape(who or "Повідомлення"), platform)]
        snippet = _tg_short(raw_body, 160)
        if snippet:
            lines.append("> " + _html_mod.escape(snippet))
        return "\n".join(lines)

    details = _mail_details(body)
    lines = ["%s💰 <b>НОВЕ ЗАМОВЛЕННЯ</b> · %s" % (prefix, platform),
             "📌 " + _html_mod.escape(clean_subj or "(без теми)")]
    lines += details
    if not details:
        short = _tg_short(clean_body, 200)
        if short:
            lines.append("<i>" + _html_mod.escape(short) + "</i>")
    return "\n".join(lines)
