#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Розбір листів: HTML -> текст, класифікація, поля замовлення.

Витягнуто з game_tracker.py (крок 2 поділу моноліту). Функції чисті:
жодних глобалів сервера, тому легко тестуються окремо.
"""
import html
import re


def html_to_text(s):
    import re as _re, html as _html
    s = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    s = _re.sub(r"(?is)<br\s*/?>", "\n", s)
    s = _re.sub(r"(?is)</(p|div|tr|li|h[1-6]|table)>", "\n", s)
    s = _re.sub(r"(?is)<[^>]+>", " ", s)
    s = _html.unescape(s)
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def mail_body(msg, limit=1400):
    """Текст листа: спершу text/plain, інакше HTML без тегів. Обрізає до limit."""
    chunks, html_chunks = [], []
    try:
        parts = msg.walk() if msg.is_multipart() else [msg]
        for part in parts:
            if part.get_content_disposition() == "attachment":
                continue
            ctype = part.get_content_type()
            if ctype not in ("text/plain", "text/html"):
                continue
            try:
                raw = part.get_payload(decode=True) or b""
            except Exception:
                continue
            text = raw.decode(part.get_content_charset() or "utf-8", "replace")
            (chunks if ctype == "text/plain" else html_chunks).append(text)
    except Exception:
        pass
    text = "\n".join(chunks).strip()
    html_text = html_to_text("\n".join(html_chunks)) if html_chunks else ""
    # Eldorado: у plain лише трекінгове посилання — сума/гра є тільки в HTML.
    # Тягнемо з HTML тільки змістовні рядки, а не весь документ.
    frag = ""
    if html_text:
        keep = []
        for line in html_text.splitlines():
            low = line.lower()
            if any(k in low for k in ("order price", "order total", "total:", "amount",
                                      "game:", "category:", "order id", "order#")):
                line = " ".join(line.split())
                if line and line not in keep:
                    keep.append(line[:420])   # «Order ID: <uuid> … Game: … Order price: …»
        frag = "\n".join(keep)[:700]
    if not text and html_text:
        text = html_text
    elif frag:
        text = text + "\n" + frag
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text[:limit]


def classify_mail(sender, subject, body):
    """('order'|'message'|'other', платформа).

    Тема листа — сильніший сигнал, ніж текст: у листах про повідомлення майже
    завжди згадується «order», і раніше вони приходили як «НОВЕ ЗАМОВЛЕННЯ».
    """
    # Display Name у From можна підробити: домен беремо лише з адреси
    try:
        from email.utils import parseaddr as _pa
        _addr = (_pa(str(sender or ""))[1] or "").lower()
    except Exception:
        _addr = str(sender or "").lower()
    s = _addr
    subj = (subject or "").lower()
    text = f"{subject or ''}\n{body or ''}".lower()
    if "funpay" in s:
        platform = "FunPay"
    elif "zeusx" in s:
        platform = "ZeusX"
    elif "eldorado" in s or "talkjs" in s:
        platform = "Eldorado"
    else:
        platform = "?"

    order_words = ("new order", "new sale", "you have a new order", "order #",
                   "order id", "you sold", "sold your", "has been purchased",
                   "item has been purchased", "замовлення", "продано",
                   "оплачено", "purchased", "paid")
    msg_words = ("new message", "message from", "you received a message",
                 "sent you a message", "new chat", "повідомлення", "написав",
                 "написала", "новое сообщение", "chat",
                 # Eldorado: «Your order needs a reply» — це нагадування про
                 # повідомлення покупця, а не нове замовлення (у тілі є Order ID,
                 # тому без цих маркерів лист класифікувався як order і дублював
                 # те саме замовлення в черзі).
                 "needs a reply", "needing a reply", "waiting to hear from you",
                 "waiting for your reply", "reply on your order", "awaiting your reply")

    # Покупки самого продавця (Eldorado "Your new order" / "You bought from…")
    # — не додаємо в трекер замовлень: це видатки, а не продаж.
    buyer_words = ("you bought from", "you bought ", "we collected your payment",
                   "your order is ready", "a seller on eldorado",
                   # ZeusX: «Thank you for your purchase!» / «Thank you for shopping
                   # with us» — підтвердження покупки самого користувача, а не продаж.
                   "thank you for your purchase", "thank you for shopping",
                   "attached below is your order details")
    if any(w in text[:1600] for w in buyer_words):
        return "status", platform

    # статусні листи ("order marked as Received", "funds released", "payout")
    # — це НЕ нова покупка і НЕ повідомлення: не сповіщаємо взагалі
    status_words = ("marked as", "is now", "has been marked", "status changed",
                    "payment received", "funds released", "funds have been",
                    "payout", "payouts", "completed", "shipped", "delivered",
                    "cancelled", "canceled", "refund", "dispute", "on hold",
                    "отримано", "позначено", "завершено", "виконано", "виплат",
                    "зараховано", "зараховані", "кошти", "withdrawal", "withdrew")
    new_order_markers = ("new order", "new sale", "you have a new order", "you sold",
                         "order placed", "has been purchased", "item has been purchased",
                         "нове замовлення", "продано", "куплено")
    subj_status = any(w in subj for w in status_words)
    subj_new = any(w in subj for w in new_order_markers)
    if subj_status and not subj_new:
        return "status", platform
    if not subj_new and any(w in text[:600] for w in ("marked as received",
                                                      "funds released", "payout processed")):
        return "status", platform

    subj_msg = any(w in subj for w in msg_words)
    subj_order = any(w in subj for w in order_words)
    if subj_msg and not subj_order:
        return "message", platform
    if any(w in text for w in order_words):
        return "order", platform
    if subj_msg or any(w in text for w in msg_words):
        return "message", platform
    return "other", platform


def parse_order_fields(body):
    """Order ID / сума / гра з тексту листа (структуровано)."""
    import re as _re
    out = {"orderId": "", "price": None, "game": "", "currency": ""}
    m = _re.search(r"(?:\border\s*(?:id|#)|номер\s*замовлення|замовлення)\s*[:#№]?\s*"
                   r"([A-Za-z0-9][A-Za-z0-9\-]{5,40})", body or "", _re.I)
    if m:
        out["orderId"] = m.group(1)
    body_s = body or ""
    pats = [
        r"amount\s*sold\s*[:\-]?\s*\*?\s*(?:\$|USD|EUR|€)?\s*(\d+(?:[.,]\d{1,2})?)",
        r"(?:order\s*price|order\s*total|total|amount|sum|сума)\s*[:\-]?\s*"
        r"(?:\$|USD|EUR|€)?\s*(\d+(?:[.,]\d{1,2})?)",
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:USD|EUR|€|\$)",
        r"(?:\$|USD\s*)(\d+(?:[.,]\d{1,2})?)",
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:₽|RUB|руб)",
        r"(?:₽|RUB)\s*(\d+(?:[.,]\d{1,2})?)",
    ]
    for pat in pats:
        m = _re.search(pat, body_s, _re.I)
        if m:
            try:
                val = float(m.group(1).replace(",", "."))
            except ValueError:
                continue
            if 0 < val < 1e6:
                out["price"] = val
                break
    # валюта: без неї 1000 ₽ записувались як $1000
    _cm = _re.search(r"(₽|\bруб\.?\b|\bRUB\b|€|\bEUR\b|\$|\bUSD\b)", body_s, _re.I)
    if _cm:
        _tok = _cm.group(1).lower()
        out["currency"] = ("RUB" if _tok in ("₽", "руб", "руб.", "rub")
                           else "EUR" if _tok in ("€", "eur") else "USD")
    # \b обов'язковий: без нього «pro_gamer» давав «🎮 r_2026»
    m = _re.search(r"\b(?:game|гра|item|товар|product)\b\s*[:#]?\s*([^\n]{3,60})",
                   body or "", _re.I)
    if m:
        out["game"] = " ".join(m.group(1).split())
    return out
