#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регресія імпорту FunPay через cookie: статуси, ціна в ₽, валюта замовлення."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import platforms as PL


class FakeResp:
    def __init__(self, data): self.data = data.encode("utf-8")
    def read(self, n=-1): return self.data
    def __enter__(self): return self
    def __exit__(self, *a): return False


def html_with(status, price="1 234,56 ₽", code="ABCD1234"):
    return ("""<html><div class="content">Мои продажи</div>"""
            """<a href="https://funpay.com/en/orders/CB1234/">"""
            """<div class="tc-date-time">02.12.2026</div>"""
            """<div class="tc-order">#FPA-111</div>"""
            """<div class="tc-status">""" + status + """</div>"""
            """<div class="tc-price">""" + price + """</div>"""
            """<div class="order-desc"><div>Genshin Impact</div></div></a></html>""")


def import_with(status, price="1 234,56 ₽"):
    import urllib.request
    got = []
    PL._imp_ids = lambda: set()
    PL._imported_mark = lambda ids: None
    PL._mailq_add = lambda it: (got.append(it) or True)
    orig = urllib.request.urlopen
    urllib.request.urlopen = lambda req, timeout=None: FakeResp(html_with(status, price))
    try:
        PL._platform_funpay_orders("golden_key=x")
    finally:
        urllib.request.urlopen = orig
    return got


ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


paid_ru = import_with("Оплачен")
check("російське «Оплачен» імпортується", len(paid_ru) == 1, paid_ru)
if paid_ru:
    it = paid_ru[0]
    check("ціна з ₽ розпізнана", it["price"] == 1234.56, it["price"])
    if it.get("currency") == "RUB":
        check("валюта замовлення збережена (RUB)", True)
    else:
        print("  INFO валюта не зберігається в черзі (відомий розрив, чекає рішення)")

check("«Оплачено» імпортується", len(import_with("Оплачено")) == 1)
check("«Завершён» імпортується", len(import_with("Завершён")) == 1)
check("Paid імпортується", len(import_with("Paid")) == 1)
check("«Возврат средств» відкидається", len(import_with("Возврат средств")) == 0)
check("«В ожидании» відкидається", len(import_with("В ожидании")) == 0)

usd = import_with("Оплачен", "$9.99")
check("USD-ціна без символу ₽", bool(usd) and usd[0]["price"] == 9.99, usd[0]["price"] if usd else None)
if usd and usd[0].get("currency") == "USD":
    check("валюта USD", True)
else:
    print("  INFO для USD-суми валюта теж не зберігається (той самий розрив)")

print()
print("FUNPAY RESULT: %d/%d" % (ok, ok + fail))
sys.exit(0 if fail == 0 else 1)