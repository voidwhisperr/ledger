#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Звіти, CSV та валідація записів. Витягнуто з game_tracker.py."""
import csv
import datetime
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import zipfile

_NS = {}


# Заповнюються bind() із game_tracker.py (див. кінець game_tracker.py):
CASHFLOW_FILE = None
ED_FEE = None
ED_FILE = None
INVENTORY_FILE = None
INV_STATUSES = None
MAX_RECORDS = None
PAYOUT_DAYS_DEFAULT = None
PLATFORM_FEES = None
PL_FILE = None
SETTINGS_FILE = None
ZEUSX_TIERS = None
_DATE_RE = None
_EMOJI_RE = None
_SETTINGS_IMPORT_BOOLS = None
_SETTINGS_IMPORT_NUMS = None
_SETTINGS_IMPORT_STRINGS = None
_TG_DEFAULTS = None
_read_json = None
_supplier_cache = None
_taobao = None
_vault_available = None

def bind(ns, names):
    """Підставляє глобальні імена game_tracker.py у namespace цього модуля."""
    for n in names:
        globals()[n] = ns[n]
    _NS["bound"] = True

def _fnum(value, field, minimum=0.0, maximum=1e9, default=0.0):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError(f"{field}: очікується число")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field}: очікується число")
    if num != num or num in (float("inf"), float("-inf")):
        raise ValueError(f"{field}: некоректне число")
    if num < minimum or num > maximum:
        raise ValueError(f"{field}: поза межами ({minimum}…{maximum})")
    return num


def _is_date(s, allow_empty=False):
    """YYYY-MM-DD. Порожній рядок — лише якщо явно дозволено."""
    global _DATE_RE
    if not s:
        return bool(allow_empty)
    if _DATE_RE is None:
        import re
        _DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    try:
        datetime.date.fromisoformat(s)
    except Exception:
        return False
    return bool(_DATE_RE.match(s))


def _id_sort_key(rec):
    """Сортувальний ключ, стійкий до рядкових id (ed-12345)."""
    try:
        return int(str((rec or {}).get("id") or 0)[:18] or 0)
    except (TypeError, ValueError):
        return 0


def _json_safe(value, depth=0):
    """Рекурсивно приводить довільне значення до JSON-безпечного вигляду.

    NaN/±Infinity → 0.0 (json.dumps з allow_nan=True писав би невалідний JSON,
    який не читають strict-парсери), рядки/колекції обмежуються за розміром.
    Використовується для «зайвих» полів, які UI зберігає разом із записом.
    """
    if depth > 5:
        return None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else 0.0
    if isinstance(value, str):
        return value[:2000]
    if isinstance(value, dict):
        out = {}
        for _i, (_k, _v) in enumerate(value.items()):
            if _i >= 100:
                break
            out[str(_k)[:100]] = _json_safe(_v, depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [_json_safe(_v, depth + 1) for _v in list(value)[:200]]
    return str(value)[:300]


def _strip_emoji(t):
    """Прибирає емодзі з назв платформ («🔵 FunPay» → «FunPay»)."""
    return _EMOJI_RE.sub("", str(t or "")).strip()


def _csv_cell(value):
    s = "" if value is None else str(value)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return s


def _fee_pct_of(rec, default=None):
    """Частка комісії для запису P&L (0…1).

    Нові записи зберігають feePct. Для старих записів без feePct
    відновлюємо частку з afterFee, щоб історія не змінювалася після
    зміни дефолтних ставок. Якщо нічого не відомо — беремо default.
    """
    if not isinstance(rec, dict):
        return 0.0 if default is None else default
    raw = rec.get("feePct")
    if raw not in (None, ""):
        try:
            v = float(raw)
            if v > 1.0 and v <= 100.0:      # 1.0 = 100%, як у JS (> 1 — відсотки)
                v /= 100.0
            if 0.0 <= v <= 1.0:
                return v
        except (TypeError, ValueError):
            pass
    src = str(rec.get("src") or "")
    base = PLATFORM_FEES.get(src, 0.0) if default is None else default
    after = rec.get("afterFee")
    if after in (None, ""):
        return base
    try:
        sell = float(rec.get("sell") or 0)
        buy = float(rec.get("buy") or 0)
        aft = float(after)
    except (TypeError, ValueError):
        return base
    if sell <= 0:
        return base
    v = (sell - buy - aft) / sell
    if 0.0 <= v <= 1.0:
        return v
    return base


def _clean_pl(data):
    """Валідація/нормалізація P&L. Кидає ValueError з людським текстом."""
    if not isinstance(data, list):
        raise ValueError("purchases має бути списком")
    if len(data) > MAX_RECORDS:
        raise ValueError(f"забагато записів (>{MAX_RECORDS})")
    out, now_ms = [], int(time.time() * 1000)
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = rec.get("id")
        if not isinstance(rid, (int, str)) or isinstance(rid, bool) or rid == "":
            rid = now_ms + i
        if isinstance(rid, str):
            rid = re.sub(r"[^A-Za-z0-9_.:-]", "", rid)[:64] or (now_ms + i)
        buy  = _fnum(rec.get("buy"), f"запис #{i + 1} buy")
        sell = _fnum(rec.get("sell"), f"запис #{i + 1} sell")
        expenses = _fnum(rec.get("expenses"), f"запис #{i + 1} expenses")
        currency = str(rec.get("currency") or "USD").upper()[:3]
        if not currency.isalpha():
            currency = "USD"
        fx_rate = _fnum(rec.get("fxRate"), f"запис #{i + 1} fxRate", 0.000001, 1e6, 1) or 1
        src  = str(rec.get("src") or "other").strip()[:32]
        # src підставляється у data-key/атрибути в UI -> дозволяємо лише
        # ідентифікатор майданчика, інакше HTML-інʼєкція через назву (Bug 2026-12-02).
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,32}", src):
            src = "other"
        date = str(rec.get("date") or "")[:10]
        if not _is_date(date):
            raise ValueError(f"запис #{i + 1}: дата має бути YYYY-MM-DD")
        fee_pct = _fee_pct_of({**rec, "src": src, "sell": sell, "buy": buy},
                              PLATFORM_FEES.get(src, 0.0))
        after = round(sell * (1 - fee_pct) - buy, 6)
        out.append({
            # «зайві» поля зберігаємо, але чистимо: NaN/Infinity та вкладені
            # структури довільної глибини не мають потрапляти у файл даних.
            **_json_safe({k: v for k, v in rec.items() if k not in
               ("id", "title", "src", "srcName", "buy", "sell", "afterFee", "feePct", "expenses", "qty", "date", "platform")}),
            "id": rid,
            "title": str(rec.get("title") or "")[:500],
            "src": src,
            "srcName": _strip_emoji(str(rec.get("srcName") or src))[:64],
            "buy": round(buy, 6),
            "sell": round(sell, 6),
            "feePct": round(fee_pct, 6),
            "afterFee": after,
            "expenses": round(expenses, 6),
            "currency": currency,
            "fxRate": round(fx_rate, 6),
            "qty": int(_fnum(rec.get("qty"), "qty", 0, 1e6, 1) or 1),
            "date": date,
            "platform": str(rec.get("platform") or src)[:32],
        })
    return out


def _clean_ed(data):
    if not isinstance(data, list):
        raise ValueError("sales має бути списком")
    if len(data) > MAX_RECORDS:
        raise ValueError(f"забагато записів (>{MAX_RECORDS})")
    out, now_ms = [], int(time.time() * 1000)
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = rec.get("id")
        if not isinstance(rid, (int, str)) or isinstance(rid, bool) or rid == "":
            rid = now_ms + i
        if isinstance(rid, str):
            rid = re.sub(r"[^A-Za-z0-9_.:-]", "", rid)[:64] or (now_ms + i)
        if rec.get("price") in (None, ""):
            raise ValueError(f"запис #{i + 1}: price обовʼязковий")
        price = _fnum(rec.get("price"), f"запис #{i + 1} price")
        if price <= 0:
            raise ValueError(f"запис #{i + 1}: price має бути > 0")
        buy   = _fnum(rec.get("buy"), f"запис #{i + 1} buy")
        fee   = rec.get("fee")
        fee   = round(price * ED_FEE, 6) if fee is None else _fnum(fee, "fee")
        profit = rec.get("profit")
        profit = (round(price - fee - buy, 6) if profit is None
                  else _fnum(profit, "profit", -1e9))
        date = str(rec.get("date") or "")[:10]
        if not _is_date(date):
            raise ValueError(f"запис #{i + 1}: дата обовʼязкова, формат YYYY-MM-DD")
        out.append({
            **_json_safe({k: v for k, v in rec.items() if k not in
               ("id", "date", "title", "price", "buy", "fee", "profit", "orderId", "category")}),
            "id": rid,
            "date": date,
            "title": str(rec.get("title") or "")[:500],
            "price": round(price, 6),
            "buy": round(buy, 6),
            "fee": round(fee, 6),
            "expenses": round(_fnum(rec.get("expenses"), f"запис #{i + 1} expenses", 0, 1e6)
                              if rec.get("expenses") is not None else 0.0, 6),
            "profit": profit,
            "orderId": str(rec.get("orderId") or "")[:120],
            "category": str(rec.get("category") or "")[:80],
        })
    # нові записи — зверху (імпорт історичних даних ішов за спаданням дат)
    out.sort(key=lambda r: (str(r.get("date") or ""),
                            _id_sort_key(r)), reverse=True)
    return out


def _clean_team(data):
    """Валідація team із бекапу: відомі поля, ролі лише manager/viewer."""
    if not isinstance(data, dict):
        raise ValueError("team у бекапі має бути об'єктом")
    members = data.get("members") or []
    invites = data.get("invites") or []
    if not isinstance(members, list) or not isinstance(invites, list):
        raise ValueError("team: members/invites мають бути списками")
    def _iv(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0
    out_m = []
    for m in members[:200]:
        if not isinstance(m, dict):
            continue
        mid = re.sub(r"[^A-Za-z0-9_.:-]", "", str(m.get("id") or ""))[:64]
        if not mid:
            continue
        role = str(m.get("role") or "viewer")
        if role not in ("manager", "viewer"):
            role = "viewer"
        out_m.append({"id": mid, "name": str(m.get("name") or "Team member")[:60],
                      "role": role, "created": _iv(m.get("created")),
                      "last_seen": _iv(m.get("last_seen")),
                      "active": bool(m.get("active"))})
    out_i = []
    for inv in invites[:200]:
        if not isinstance(inv, dict):
            continue
        tok = re.sub(r"[^A-Za-z0-9_-]", "", str(inv.get("token") or ""))[:80]
        if not tok:
            continue
        role = str(inv.get("role") or "viewer")
        if role not in ("manager", "viewer"):
            role = "viewer"
        out_i.append({"token": tok, "role": role,
                      "name": str(inv.get("name") or "Team member")[:60],
                      "created": _iv(inv.get("created")),
                      "expires": _iv(inv.get("expires")),
                      "used_at": _iv(inv.get("used_at")),
                      "used_by": re.sub(r"[^A-Za-z0-9_.:-]", "",
                                        str(inv.get("used_by") or ""))[:64]})
    return {"members": out_m, "invites": out_i}


def _clean_cashflow(data):
    """Валідація cashflow із бекапу: жодного невалідного запису у файл."""
    if not isinstance(data, list):
        raise ValueError("cashflow у бекапі має бути списком")
    if len(data) > 5000:
        raise ValueError("cashflow: забагато записів (>5000)")
    out = []
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"cashflow #{i + 1}: очікується об'єкт")
        rid = re.sub(r"[^A-Za-z0-9_.:-]", "",
                     str(rec.get("id") or ("cf-%d-%d" % (int(time.time() * 1000), i))))[:64]
        platform = str(rec.get("platform") or "other")[:24]
        status = str(rec.get("status") or "hold").lower()
        if status not in ("hold", "available", "withdrawn"):
            status = "hold"
        amount = _fnum(rec.get("amount"), f"cashflow #{i + 1} amount", 0, 1e9)
        date = str(rec.get("date") or "")[:10]
        if date and not _is_date(date):
            date = ""
        ad = str(rec.get("availableDate") or "")[:10]
        if ad and not _is_date(ad):
            ad = ""
        try:
            ts = int(rec.get("ts") or 0)
        except (TypeError, ValueError):
            ts = 0
        out.append({"id": rid, "platform": platform, "amount": round(amount, 2),
                    "status": status, "date": date,
                    "note": str(rec.get("note") or "")[:200], "ts": ts,
                    "saleId": str(rec.get("saleId") or "")[:80],
                    "order": str(rec.get("order") or "")[:80],
                    "availableDate": ad})
    return out


def _clean_audit(data):
    """Валідація audit із бекапу: лише list[dict], останні 500 подій."""
    if not isinstance(data, list):
        raise ValueError("audit у бекапі має бути списком")
    out = []
    for rec in data[-500:]:
        if isinstance(rec, dict):
            out.append(_json_safe(rec))
    return out


def _clean_settings_import(data):
    """Валідація налаштувань із бекапу: відомі ключі з перевіркою ТИПІВ.

    Невалідний тип → ValueError (імпорт відхиляється цілком), інакше після
    restore налаштування з 'NaN'/рядків у числах давали вічні 500.
    """
    if not isinstance(data, dict):
        raise ValueError("налаштування у бекапі мають бути об'єктом")
    out = {}
    for key, (lo, hi) in _SETTINGS_IMPORT_NUMS.items():
        if key not in data:
            continue
        v = data.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"налаштування {key}: очікується число")
        try:
            fv = _fnum(v, key, lo, hi)
        except ValueError as e:
            raise ValueError(f"налаштування {key}: {e}")
        out[key] = fv
    for key in _SETTINGS_IMPORT_BOOLS:
        if key in data:
            if not isinstance(data[key], bool):
                raise ValueError(f"налаштування {key}: очікується true/false")
            out[key] = data[key]
    if out.get("vault_enabled") and not _vault_available():
        out["vault_enabled"] = False
    for key, lim in _SETTINGS_IMPORT_STRINGS.items():
        if key not in data:
            continue
        v = data.get(key)
        if not isinstance(v, str):
            raise ValueError(f"налаштування {key}: очікується рядок")
        out[key] = v.strip()[:lim]
    if "lang" in out and out["lang"].lower() not in ("uk", "en", "ru"):
        raise ValueError("налаштування lang: очікується uk/en/ru")
    if "currency" in out:
        _c = out["currency"].upper()
        if not (_c.isalpha() and len(_c) == 3):
            raise ValueError("налаштування currency: очікується код з 3 літер")
        out["currency"] = _c
    if "app_name" in out and not out["app_name"]:
        out["app_name"] = "Ledger"
    if "zeusx_tier" in out:
        _zt = out["zeusx_tier"].lower()
        out["zeusx_tier"] = _zt if _zt in {t["id"] for t in ZEUSX_TIERS} else "iron"
    if "fee_profiles" in data:
        fp = data.get("fee_profiles")
        if not isinstance(fp, dict):
            raise ValueError("налаштування fee_profiles: очікується об'єкт")
        clean = {}
        for k in ("funpay", "eldorado", "other"):
            if k not in fp:
                continue
            v = fp.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"fee_profiles.{k}: очікується число")
            clean[k] = round(_fnum(v, "fee_profiles." + k, 0.0, 1.0), 6)
        games = {}
        gsrc = fp.get("games")
        if gsrc is not None:
            if not isinstance(gsrc, dict):
                raise ValueError("fee_profiles.games: очікується об'єкт")
            for g, row in list(gsrc.items())[:200]:
                if not isinstance(row, dict):
                    continue
                r = {}
                for pk in ("funpay", "eldorado", "other"):
                    if pk not in row:
                        continue
                    pv = row.get(pk)
                    if isinstance(pv, bool) or not isinstance(pv, (int, float)):
                        raise ValueError(
                            f"fee_profiles.games.{g}.{pk}: очікується число")
                    r[pk] = round(_fnum(pv, "fee", 0.0, 1.0), 6)
                if r:
                    games[str(g)[:80]] = r
        if clean:
            out["fee_profiles"] = {**clean, "games": games}
    if "payout_days" in data:
        pd = data.get("payout_days")
        if not isinstance(pd, dict):
            raise ValueError("налаштування payout_days: очікується об'єкт")
        clean = {}
        for k in PAYOUT_DAYS_DEFAULT:
            if k not in pd:
                continue
            v = pd.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"payout_days.{k}: очікується число")
            clean[k] = int(_fnum(v, "payout_days." + k, 0, 90))
        if clean:
            out["payout_days"] = clean
    for kind in _TG_DEFAULTS:
        key = "notify_" + kind
        if key in data:
            if not isinstance(data[key], bool):
                raise ValueError(f"налаштування {key}: очікується true/false")
            out[key] = data[key]
    if "keep_online" in data:
        if not isinstance(data["keep_online"], dict):
            raise ValueError("налаштування keep_online: очікується об'єкт")
        out["keep_online"] = _json_safe(data["keep_online"])
    if "price_targets" in data:
        if not isinstance(data["price_targets"], list):
            raise ValueError("налаштування price_targets: очікується список")
        out["price_targets"] = _json_safe(data["price_targets"])
    return out


def _inv_clean(items):
    """Валідація списку закупівель."""
    if not isinstance(items, list):
        raise ValueError("items має бути списком")
    if len(items) > 5000:
        raise ValueError("забагато записів (>5000)")
    out = []
    for i, r in enumerate(items):
        if not isinstance(r, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = r.get("id") or f"inv-{int(time.time() * 1000)}-{i}"
        rid = re.sub(r"[^A-Za-z0-9_.:-]", "", str(rid))[:64] or f"inv-{int(time.time() * 1000)}-{i}"
        title = str(r.get("title") or "").strip()[:200]
        if not title:
            raise ValueError(f"запис #{i + 1}: порожня назва")
        try:
            cost = float(r.get("cost") or 0)
        except (TypeError, ValueError):
            raise ValueError(f"запис #{i + 1}: собівартість не число")
        if not math.isfinite(cost):
            raise ValueError(f"запис #{i + 1}: собівартість не скінченна")
        cost = round(cost, 2)
        if cost < 0 or cost > 1e6:
            raise ValueError(f"запис #{i + 1}: собівартість поза межами")
        status = str(r.get("status") or "in_stock")
        if status not in INV_STATUSES:
            status = "in_stock"
        _d = str(r.get("date") or "")[:10]
        if not _is_date(_d):
            _d = datetime.date.today().isoformat()
        out.append({
            "id": str(rid)[:64], "date": _d,
            "title": title, "game": str(r.get("game") or "")[:60],
            "cost": cost, "source": str(r.get("source") or "")[:60],
            "status": status, "sale_id": r.get("sale_id") or "",
            "sold_at": int(r.get("sold_at") or 0),
            "note": str(r.get("note") or "")[:300],
            "account": str(r.get("account") or "")[:4000],
            "ts": int(r.get("ts") or time.time()),
        })
    return out


def _lots_csv(markup=30.0, source="inventory", limit=50, game=""):
    """CSV для заливки лотів: назва, ціна з націнкою, опис, джерело.

    Дані акаунтів (логін/пароль) у файл НЕ потрапляють.
    """
    try:
        markup = max(0.0, min(500.0, float(markup)))
    except (TypeError, ValueError):
        markup = 30.0
    game_l = str(game or "").lower().strip()
    rows = []
    if source == "inventory":
        for r in (_read_json(INVENTORY_FILE, []) or []):
            if r.get("status") != "in_stock":
                continue
            if game_l and game_l not in (str(r.get("game") or "") + str(r.get("title") or "")).lower():
                continue
            cost = float(r.get("cost") or 0)
            rows.append({
                "title": str(r.get("title") or "")[:180],
                "price": round(cost * (1 + markup / 100), 2),
                "game": str(r.get("game") or ""),
                "description": ("Server: see title. Instant delivery. "
                                "Fast response. Cost basis not included."),
                "source": "inventory",
                "cost": cost,
                "url": "",
            })
    elif source == "suppliers":
        # _supplier_cache переприсвоюється в ledger_suppliers.py: беремо ЖИВЕ
        # значення з game_tracker, інакше копія назавжди лишається порожньою
        _sc = None
        try:
            _mod = sys.modules.get("game_tracker") or sys.modules.get("__main__")
            _sc = getattr(_mod, "_supplier_cache", None) if _mod else None
        except Exception:
            _sc = None
        for p in (_sc or []):
            if p.get("gone"):
                continue
            title = str(p.get("title") or "")
            if game_l and game_l not in title.lower():
                continue
            try:
                price = float(p.get("price") or 0)
            except (TypeError, ValueError):
                continue
            rows.append({
                "title": title[:180],
                "price": round(price * (1 + markup / 100), 2),
                "game": str(p.get("sourceName") or ""),
                "description": ("Instant delivery. Fast response. Source: %s"
                                % (p.get("sourceName") or "")),
                "source": str(p.get("sourceName") or ""),
                "cost": price,
                "url": str(p.get("url") or ""),
            })
    else:
        for x in (_taobao.get("items") or []):
            title = str(x.get("title_en") or x.get("title_cn") or "")
            if game_l and game_l not in title.lower():
                continue
            try:
                price = float(x.get("price_usd") or 0)
            except (TypeError, ValueError):
                continue
            rows.append({
                "title": title[:180],
                "price": round(price * (1 + markup / 100), 2),
                "game": str(x.get("game") or ""),
                "description": "Instant delivery. Fast response.",
                "source": "taobao",
                "cost": price,
                "url": str(x.get("href") or ""),
            })
    rows.sort(key=lambda r: r["price"])
    rows = rows[:max(1, min(500, int(limit or 50)))]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["title", "price", "game", "description", "source", "cost", "url"])
    for r in rows:
        w.writerow([_csv_cell(r["title"]), r["price"], _csv_cell(r["game"]),
                    _csv_cell(r["description"]), _csv_cell(r["source"]),
                    r["cost"], _csv_cell(r["url"])])
    return "\ufeff" + buf.getvalue(), len(rows)


def _report_csv(rep, lang="uk"):
    """CSV місячного звіту (Excel: BOM + ;). lang = uk/en/ru."""
    T = {
        "uk": {
            "month": "Місяць", "metric": "Показник", "value": "Значення",
            "sales": "Продажів усього", "revenue": "Виторг",
            "fees": "Комісії майданчиків", "cogs": "Собівартість проданого",
            "profit": "Прибуток", "purchases": "Закупівлі цього місяця",
            "cash": "Касовий потік (виторг-комісії-закупівлі)",
            "plcols": ["P&L", "продажів", "виторг", "після комісії",
                       "собівартість", "комісія", "прибуток"],
            "edcols": ["ELDORADO", "продажів", "виторг", "комісія",
                       "собівартість", "прибуток"],
            "day": "День", "dayrev": "Виторг",
        },
        "en": {
            "month": "Month", "metric": "Metric", "value": "Value",
            "sales": "Total sales", "revenue": "Revenue",
            "fees": "Marketplace fees", "cogs": "Cost of goods sold",
            "profit": "Profit", "purchases": "Purchases this month",
            "cash": "Cash flow (revenue-fees-purchases)",
            "plcols": ["P&L", "deals", "revenue", "after fee",
                       "cost", "fee", "profit"],
            "edcols": ["ELDORADO", "deals", "revenue", "fee",
                       "cost", "profit"],
            "day": "Day", "dayrev": "Revenue",
        },
        "ru": {
            "month": "Месяц", "metric": "Показатель", "value": "Значение",
            "sales": "Продаж всего", "revenue": "Выручка",
            "fees": "Комиссии площадок", "cogs": "Себестоимость проданного",
            "profit": "Прибыль", "purchases": "Закупки за месяц",
            "cash": "Денежный поток (выручка-комиссии-закупки)",
            "plcols": ["P&L", "продаж", "выручка", "после комиссии",
                       "себестоимость", "комиссия", "прибыль"],
            "edcols": ["ELDORADO", "продаж", "выручка", "комиссия",
                       "себестоимость", "прибыль"],
            "day": "День", "dayrev": "Выручка",
        },
    }
    t = T.get(str(lang or "uk")[:2], T["uk"])
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([t["month"], rep.get("month")])
    w.writerow([])
    w.writerow([t["metric"], t["value"]])
    for name, key in ((t["sales"], ("sales", "count")),
                      (t["revenue"], ("sales", "revenue")),
                      (t["fees"], ("sales", "fees")),
                      (t["cogs"], ("sales", "cogs")),
                      (t["profit"], ("sales", "profit")),
                      (t["purchases"], ("purchases", "cost")),
                      (t["cash"], ("cash",))):
        v = rep
        for k in key:
            v = (v or {}).get(k) if isinstance(v, dict) else v
        w.writerow([name, v])
    w.writerow([])
    w.writerow(t["plcols"])
    p = rep.get("pl") or {}
    w.writerow(["", p.get("count"), p.get("sell"), p.get("after_fee"),
                p.get("buy"), p.get("fee"), p.get("profit")])
    w.writerow(t["edcols"])
    e = rep.get("ed") or {}
    w.writerow(["", e.get("count"), e.get("revenue"), e.get("fee"),
                e.get("buy"), e.get("profit")])
    w.writerow([])
    w.writerow([t["day"], t["dayrev"]])
    for d in rep.get("by_day") or []:
        w.writerow([d.get("date"), d.get("revenue")])
    return "\ufeff" + buf.getvalue()


def _month_report(month=""):
    """Місячний звіт: продажі, закупівлі, комісії, касовий потік, прибуток."""
    month = (month or datetime.date.today().strftime("%Y-%m"))[:7]
    pl = [r for r in (_read_json(PL_FILE, []) or [])
          if str(r.get("date") or "").startswith(month)]
    ed = [r for r in (_read_json(ED_FILE, []) or [])
          if str(r.get("date") or "").startswith(month)]
    inv = [r for r in (_read_json(INVENTORY_FILE, []) or [])
           if str(r.get("date") or "").startswith(month)]

    def num(x):
        try:
            return float(x or 0)
        except (TypeError, ValueError):
            return 0.0

    pl_sell = round(sum(num(r.get("sell")) for r in pl), 2)
    pl_after = round(sum(num(r.get("afterFee")) for r in pl), 2)
    pl_buy = round(sum(num(r.get("buy")) for r in pl), 2)
    # afterFee вже = sell - fee - buy, тому комісію НЕ можна рахувати як sell - afterFee
    # (інакше в комісії опиняється закупівля, а прибуток зменшується вдвічі).
    pl_fee = round(sum(num(r.get("sell")) * _fee_pct_of(r) for r in pl), 2)
    pl_expenses = round(sum(num(r.get("expenses")) for r in pl), 2)
    pl_profit = round(pl_after - pl_expenses, 2)

    ed_rev = round(sum(num(r.get("price")) for r in ed), 2)
    ed_fee = round(sum(num(r.get("fee")) for r in ed), 2)
    ed_buy = round(sum(num(r.get("buy")) for r in ed), 2)
    ed_profit = round(sum(num(r.get("profit")) for r in ed), 2)

    inv_rows = _read_json(INVENTORY_FILE, []) or []   # один read замість трьох
    purchases = round(sum(num(r.get("cost")) for r in inv_rows), 2)
    sold_inv = [r for r in inv_rows if r.get("status") == "sold"]
    inv_value = round(sum(num(r.get("cost")) for r in inv_rows
                          if r.get("status") == "in_stock"), 2)

    revenue = round(pl_sell + ed_rev, 2)
    fees = round(pl_fee + ed_fee, 2)
    cogs = round(pl_buy + ed_buy, 2)
    profit = round(pl_profit + ed_profit, 2)
    cash = round(revenue - fees - purchases - pl_expenses, 2)

    items = []
    for r in pl:
        items.append({"date": str(r.get("date") or "")[:10], "title": str(r.get("title") or ""),
                      "platform": str(r.get("srcName") or r.get("src") or ""),
                      "sell": round(num(r.get("sell")), 2), "fee": round(num(r.get("sell")) * _fee_pct_of(r), 2),
                      "buy": round(num(r.get("buy")), 2),
                      "profit": round(num(r.get("afterFee")) - num(r.get("expenses")), 2),
                      "currency": str(r.get("currency") or "USD")})
    for r in ed:
        items.append({"date": str(r.get("date") or "")[:10], "title": str(r.get("title") or ""),
                      "platform": "Eldorado", "sell": round(num(r.get("price")), 2),
                      "fee": round(num(r.get("fee")), 2), "buy": round(num(r.get("buy")), 2),
                      "profit": round(num(r.get("profit")), 2), "currency": "USD"})
    items.sort(key=lambda x: (x["date"], x["title"]), reverse=True)
    cf_month = [x for x in (_read_json(CASHFLOW_FILE, []) or [])
                if isinstance(x, dict) and str(x.get("date") or "").startswith(month)]
    cf_tot = {"hold": 0.0, "available": 0.0, "withdrawn": 0.0}
    for x in cf_month:
        st = str(x.get("status") or "hold")
        if st in cf_tot:
            cf_tot[st] += num(x.get("amount"))
    _st = _read_json(SETTINGS_FILE, {}) or {}
    tax_rate = float(_st.get("tax_rate") if _st.get("tax_rate") is not None else 5)
    tax_base = round(max(0.0, profit), 2)
    tax_est = round(tax_base * tax_rate / 100.0, 2)

    by_day = {}
    for r in pl:
        d = str(r.get("date") or "")[:10]
        if d:
            by_day[d] = round(by_day.get(d, 0) + num(r.get("sell")), 2)
    for r in ed:
        d = str(r.get("date") or "")[:10]
        if d:
            by_day[d] = round(by_day.get(d, 0) + num(r.get("price")), 2)

    return {
        "ok": True, "month": month,
        "sales": {"pl_count": len(pl), "ed_count": len(ed), "count": len(pl) + len(ed),
                  "revenue": revenue, "fees": fees, "cogs": cogs, "profit": profit},
        "pl": {"count": len(pl), "sell": pl_sell, "after_fee": pl_after,
               "buy": pl_buy, "fee": pl_fee, "expenses": pl_expenses, "profit": pl_profit},
        "ed": {"count": len(ed), "revenue": ed_rev, "fee": ed_fee,
               "buy": ed_buy, "profit": ed_profit},
        "items": items[:500],
        "cashflow": {k: round(v, 2) for k, v in cf_tot.items()},
        "tax": {"rate": tax_rate, "base": tax_base, "estimate": tax_est},
        "purchases": {"count": len(inv), "cost": purchases},
        "stock": {"in_stock_value": inv_value, "sold_total": len(sold_inv)},
        "cash": cash,
        "by_day": [{"date": k, "revenue": v} for k, v in sorted(by_day.items())],
    }