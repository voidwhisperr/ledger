#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ledger_mailparse: розбір листів (html->text, класифікація, поля замовлення)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ledger_mailparse as M

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


class Part:
    def __init__(self, ctype, payload, charset="utf-8", disp=None):
        self._ctype, self._payload, self._charset, self._disp = ctype, payload, charset, disp

    def walk(self):
        return [self]

    def is_multipart(self):
        return False

    def get_content_type(self):
        return self._ctype

    def get_content_disposition(self):
        return self._disp

    def get_payload(self, decode=False):
        return self._payload if decode else self._payload.decode(self._charset, "replace")

    def get_content_charset(self):
        return self._charset


check("html_to_text: теги прибрано, <br> -> \\n",
      M.html_to_text("<p>Hello<br>World</p>") == "Hello\nWorld",
      repr(M.html_to_text("<p>Hello<br>World</p>")))
check("html_to_text: <script> вирізано",
      "alert" not in M.html_to_text("<script>alert(1)</script>text"),
      M.html_to_text("<script>alert(1)</script>text"))

plain = Part("text/plain", b"Order ID: ABC12345\nGame: CS2\nOrder price: $5.50")
check("mail_body: text/plain", M.mail_body(plain).startswith("Order ID: ABC12345"), M.mail_body(plain))

html_part = Part("text/html", b"<div>Order price: $7.00</div><div>Game: Dota 2</div>")
body = M.mail_body(html_part)
check("mail_body: html -> текст", "Order price: $7.00" in body and "Game: Dota 2" in body, body)

check("classify: FunPay нове замовлення",
      M.classify_mail("no-reply@funpay.com", "You have a new order #A1B2C3", "Order price: $10") == ("order", "FunPay"),
      M.classify_mail("no-reply@funpay.com", "You have a new order #A1B2C3", "Order price: $10"))
check("classify: ZeusX повідомлення",
      M.classify_mail("noreply@zeusx.com", "New message from buyer", "hi") == ("message", "ZeusX"),
      M.classify_mail("noreply@zeusx.com", "New message from buyer", "hi"))
check("classify: статус Eldorado",
      M.classify_mail("x@eldorado.gg", "Order marked as Received", "") == ("status", "Eldorado"),
      M.classify_mail("x@eldorado.gg", "Order marked as Received", ""))
check("classify: невідоме -> other",
      M.classify_mail("a@b.c", "hello", "hi") == ("other", "?"),
      M.classify_mail("a@b.c", "hello", "hi"))

f = M.parse_order_fields("Order ID: ABC12345\nGame: CS2\nOrder price: $5.50")
check("parse_order_fields: orderId", f["orderId"] == "ABC12345", f)
check("parse_order_fields: price", f["price"] == 5.5, f)
check("parse_order_fields: game", f["game"] == "CS2", f)

print()
print("MAILPARSE RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
