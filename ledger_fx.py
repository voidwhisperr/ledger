#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Курси валют: USD→UAH (НБУ) та USD→EUR/RUB (er-api / frankfurter).

Витягнуто з game_tracker.py (крок поділу моноліту). Модуль нічого не знає про
сервер: доступ до сховища налаштувань інжектується через init(), тому його
можна тестувати без запуску застосунку.

Кеш: .gt_settings.json -> usd_uah / rate_ts / rate_currency (курс USD→UAH)
і .gt_settings.json -> fx_rates[<CUR>] = {usd_per_unit, ts} (€ / ₽ -> USD).
"""
import json
import time
import urllib.request

RATE_TTL = 6 * 3600
_FX_MEM = {}
_FX_TTL = 6 * 3600
FX_SYMBOLS = {"USD": "$", "EUR": "€", "RUB": "₽"}

_io = {"read": None, "settings": None, "lock": None, "dump": None}


def init(read_json, settings_file, write_lock, atomic_dump):
    """Підключає сховище налаштувань game_tracker.py (викликається один раз)."""
    _io["read"] = read_json
    _io["settings"] = settings_file
    _io["lock"] = write_lock
    _io["dump"] = atomic_dump


def _st():
    return _io["read"](_io["settings"], {}) or {}


def _save(updates):
    with _io["lock"]:
        st = _st()
        st.update(updates)
        _io["dump"](_io["settings"], st)


def get_rate(force=False):
    """Курс USD→UAH: кеш у .gt_settings.json, оновлення з НБУ раз на 6 годин."""
    force = bool(force)
    st = _st()
    rate = float(st.get("usd_uah") or 0)
    ts = float(st.get("rate_ts") or 0)
    cur = str(st.get("currency") or "USD").upper()[:3]
    rate_cur = str(st.get("rate_currency") or "").upper()[:3]
    # Кеш валідний лише для тієї валюти, для якої його отримали: інакше після
    # зміни мови/валюти баланс перераховувався за курсом попередньої валюти.
    if rate and st.get("currency_manual"):
        return rate, ts, "manual"        # ручний курс не перетираємо авто-оновленням
    if rate and not force and (time.time() - ts) < RATE_TTL and rate_cur == cur:
        return rate, ts, "cache"
    try:
        cur = str(_st().get("currency") or "USD").upper()[:3]
        if cur == "USD":
            return 1.0, time.time(), "base"
        if cur == "UAH":
            url = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode=USD&json"
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            rate = float(data[0]["rate"])
            src = "nbu"
        else:
            rate = 0.0
            src = "frankfurter"
            try:
                url = ("https://api.frankfurter.app/latest?from=USD&to=" + cur)
                with urllib.request.urlopen(url, timeout=10) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                rate = float((data.get("rates") or {}).get(cur) or 0)
            except Exception:
                rate = 0.0
            if not rate:
                url2 = "https://open.er-api.com/v6/latest/USD"
                with urllib.request.urlopen(url2, timeout=10) as r:
                    data2 = json.loads(r.read().decode("utf-8", "replace"))
                rate = float((data2.get("rates") or {}).get(cur) or 0)
                src = "er-api"
            if not rate:
                return rate or 0.0, time.time(), "manual"
        ts = time.time()
        _save({"usd_uah": rate, "rate_ts": ts, "rate_source": src, "rate_currency": cur})
        return rate, ts, src
    except Exception:
        return rate, ts, ("manual" if rate else "none")


def usd_per_unit(cur):
    """Скільки USD коштує 1 одиниця валюти cur (USD -> 1.0; невідомо -> 0.0).

    Курс кешується у .gt_settings.json (fx_rates) на 6 годин; джерела —
    open.er-api.com і frankfurter.app (ECB). Для USD конвертація не потрібна.
    """
    cur = str(cur or "USD").upper()[:3]
    if cur in ("", "USD"):
        return 1.0
    now = time.time()
    hit = _FX_MEM.get(cur)
    if hit and (now - hit[1]) < _FX_TTL:
        return hit[0]
    st = _st()
    ent = (st.get("fx_rates") or {}).get(cur) or {}
    try:
        cached = float(ent.get("usd_per_unit") or 0)
        if cached > 0 and (now - float(ent.get("ts") or 0)) < _FX_TTL:
            _FX_MEM[cur] = (cached, now)
            return cached
    except Exception:
        pass
    rate = 0.0
    for url in ("https://open.er-api.com/v6/latest/USD",
                "https://api.frankfurter.app/latest?from=USD&to=" + cur):
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            per_usd = float((data.get("rates") or {}).get(cur) or 0)
            if per_usd > 0:
                rate = 1.0 / per_usd
                break
        except Exception:
            continue
    if rate > 0:
        try:
            with _io["lock"]:
                st = _st()
                cache = dict(st.get("fx_rates") or {})
                cache[cur] = {"usd_per_unit": round(rate, 8), "ts": now}
                st["fx_rates"] = cache
                _io["dump"](_io["settings"], st)
        except Exception:
            pass
        _FX_MEM[cur] = (rate, now)
    return rate


def fx_rates():
    """Курси для UI: {валюта: usd_per_unit} (USD -> 1.0)."""
    out = {"USD": 1.0}
    for cur in ("EUR", "RUB"):
        r = usd_per_unit(cur)
        if r > 0:
            out[cur] = round(r, 6)
    return out


def currency_rate_loop():
    """Оновлює курс обраної валюти кожні 6 годин, навіть якщо сторінка закрита."""
    while True:
        try:
            get_rate(True)
        except Exception as e:
            print(f"  ⚠ currency rate: {e}", flush=True)
        time.sleep(RATE_TTL)
