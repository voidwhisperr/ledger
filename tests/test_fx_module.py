#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ledger_fx: конвертація валют без мережі (курси з кешу налаштувань)."""
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ledger_fx as FX

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


state = {"settings": {}}
lock = threading.RLock()


def fake_read(path, default=None):
    return dict(state["settings"])


def fake_dump(path, obj):
    state["settings"] = dict(obj)


FX.init(fake_read, "settings.json", lock, fake_dump)
FX._FX_MEM.clear()


def no_net(*a, **k):
    raise OSError("network disabled in test")


FX.urllib.request.urlopen = no_net

check("USD -> 1.0", FX.usd_per_unit("USD") == 1.0)
check("порожня валюта -> 1.0", FX.usd_per_unit("") == 1.0)

state["settings"] = {"fx_rates": {"EUR": {"usd_per_unit": 1.0877, "ts": time.time()}}}
check("EUR з кешу", abs(FX.usd_per_unit("EUR") - 1.0877) < 1e-9, FX.usd_per_unit("EUR"))
check("кеш у пам'яті (другий виклик)", abs(FX.usd_per_unit("EUR") - 1.0877) < 1e-9)

state["settings"] = {"fx_rates": {"EUR": {"usd_per_unit": 1.0, "ts": time.time() - 7 * 3600}}}
FX._FX_MEM.clear()
check("протухлий кеш без мережі -> 0.0", FX.usd_per_unit("EUR") == 0.0, FX.usd_per_unit("EUR"))

state["settings"] = {"currency": "USD"}
r, t, src = FX.get_rate()
check("get_rate USD -> base", r == 1.0 and src == "base", (r, t, src))

ts = time.time()
state["settings"] = {"usd_uah": 41.5, "rate_ts": ts, "rate_currency": "UAH", "currency": "UAH"}
r, t, src = FX.get_rate()
check("get_rate UAH з кешу", r == 41.5 and t == ts and src == "cache", (r, t, src))

state["settings"] = {"fx_rates": {"EUR": {"usd_per_unit": 1.09, "ts": time.time()},
                                  "RUB": {"usd_per_unit": 0.0121, "ts": time.time()}}}
FX._FX_MEM.clear()
rates = FX.fx_rates()
check("fx_rates: USD/EUR/RUB", set(rates) == {"USD", "EUR", "RUB"}, rates)
check("fx_rates: USD == 1.0", rates["USD"] == 1.0)
check("FX_SYMBOLS", FX.FX_SYMBOLS == {"USD": "$", "EUR": "€", "RUB": "₽"})
check("RATE_TTL == 6h", FX.RATE_TTL == 6 * 3600)

print()
print("FX MODULE RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
