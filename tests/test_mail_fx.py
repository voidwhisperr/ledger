#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Конвертація валют замовлень FunPay (€ / $ / ₽) у USD при додаванні в P&L."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("FX_TEST_PORT", "18782"))
BASE = "http://127.0.0.1:%d" % PORT


def j(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data,
                                 method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"ok": False, "http": e.code}


def main():
    d = tempfile.mkdtemp(prefix="gt_fx_")
    now = time.time()
    settings = {"onboarded": True,
                "fx_rates": {"RUB": {"usd_per_unit": 0.011111, "ts": now},
                             "EUR": {"usd_per_unit": 1.08, "ts": now}}}
    Path(d, ".gt_settings.json").write_text(json.dumps(settings), encoding="utf-8")
    items = [
        {"id": "fx-rub", "platform": "FunPay", "kind": "order", "subject": "RUB order",
         "price": 9000, "currency": "RUB", "status": "new", "orderId": "R1", "ts": int(now)},
        {"id": "fx-eur", "platform": "FunPay", "kind": "order", "subject": "EUR order",
         "price": 100, "currency": "EUR", "status": "new", "orderId": "R2", "ts": int(now)},
        {"id": "fx-usd", "platform": "FunPay", "kind": "order", "subject": "USD order",
         "price": 50, "currency": "USD", "status": "new", "orderId": "R3", "ts": int(now)},
        {"id": "fx-manual", "platform": "FunPay", "kind": "order", "subject": "manual USD",
         "price": 7000, "currency": "RUB", "status": "new", "orderId": "R4", "ts": int(now)},
        {"id": "fx-ui", "platform": "FunPay", "kind": "order", "subject": "UI RUB order",
         "price": 5000, "currency": "RUB", "status": "new", "orderId": "R6",
         "game": "Genshin Impact", "ts": int(now)},
        {"id": "fx-unknown", "platform": "FunPay", "kind": "order", "subject": "no rate",
         "price": 10, "currency": "XYZ", "status": "new", "orderId": "R5", "ts": int(now)},
    ]
    Path(d, ".gt_mail_queue.json").write_text(json.dumps(items), encoding="utf-8")
    env = dict(os.environ, GT_DATA_DIR=d, GT_AUTH="off", GT_NO_BROWSER="1",
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(d, "srv.log"), "w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env,
                            cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    ok = fail = 0

    def check(name, cond, info=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  OK   " + name)
        else:
            fail += 1
            print("  FAIL " + name + "  " + str(info)[:200])

    try:
        for _ in range(90):
            try:
                j("/api/health"); break
            except Exception:
                time.sleep(0.5)

        r = j("/api/mail/action", {"id": "fx-rub", "action": "add_pl", "buy": 0})
        check("RUB прийнято", r.get("ok"), r)
        r = j("/api/mail/action", {"id": "fx-eur", "action": "add_pl", "buy": 0})
        check("EUR прийнято", r.get("ok"), r)
        r = j("/api/mail/action", {"id": "fx-usd", "action": "add_pl", "buy": 0})
        check("USD прийнято", r.get("ok"), r)
        r = j("/api/mail/action", {"id": "fx-manual", "action": "add_pl", "buy": 0, "price_usd": 42.5})
        check("ручна сума в USD прийнята", r.get("ok"), r)
        r = j("/api/mail/action", {"id": "fx-unknown", "action": "add_pl", "buy": 0})
        check("невідомий курс -> fx_unavailable", (not r.get("ok")) and r.get("fx_unavailable"), r)

        pl = j("/api/pl")
        recs = {str(x.get("orderId")): x for x in (pl.get("purchases") or [])}
        rub = recs.get("R1") or {}
        eur = recs.get("R2") or {}
        usd = recs.get("R3") or {}
        man = recs.get("R4") or {}
        check("RUB 9000 -> ~$100", abs(float(rub.get("sell") or 0) - 100.0) < 0.5, rub.get("sell"))
        check("RUB: оригінал збережено", rub.get("origCurrency") == "RUB" and float(rub.get("origPrice") or 0) == 9000,
              (rub.get("origCurrency"), rub.get("origPrice")))
        check("EUR 100 -> $108", abs(float(eur.get("sell") or 0) - 108.0) < 0.02, eur.get("sell"))
        check("EUR: оригінал збережено", eur.get("origCurrency") == "EUR", eur.get("origCurrency"))
        check("USD 50 -> $50 без конвертації", float(usd.get("sell") or 0) == 50.0, usd.get("sell"))
        check("price_usd override -> 42.5", float(man.get("sell") or 0) == 42.5, man.get("sell"))
        check("P&L лишився USD (currency не змінено)",
              all(str(x.get("currency") or "USD").upper() in ("USD",) for x in recs.values()),
              [x.get("currency") for x in recs.values()])

        # ── UI: показ ₽ і клік «➕ P&L» конвертує суму в USD ──
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                page = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
                errs, csp_bad = [], []
                page.on("pageerror", lambda e: errs.append(str(e)[:120]))
                page.on("console", lambda m: csp_bad.append(m.text[:160])
                        if ("Content Security Policy" in m.text or "Refused to" in m.text) else None)
                page.on("dialog", lambda dlg: dlg.accept("0"))
                page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
                page.wait_for_selector("#tab-btn-mail", timeout=30000)
                page.click("#tab-btn-mail")
                page.wait_for_timeout(2200)
                txt = page.evaluate("document.getElementById('mailList').innerText")
                check("UI показує ₽ для RUB-замовлення", ("₽" in txt) and ("5000" in txt), txt[:200])
                target = None
                for e in page.query_selector_all('[data-act="mailAct"]'):
                    args = e.get_attribute("data-args") or ""
                    if "fx-ui" in args and "add_pl" in args:
                        target = e
                        break
                check("є кнопка ➕ P&L для RUB-замовлення", target is not None)
                if target:
                    target.click()
                    page.wait_for_timeout(3000)
                    pl_ui = j("/api/pl")
                    rec_ui = next((x for x in (pl_ui.get("purchases") or [])
                                   if str(x.get("orderId")) == "R6"), None)
                    check("UI-додавання: запис створено", rec_ui is not None)
                    if rec_ui:
                        check("UI: 5000 ₽ -> ~$55.6", abs(float(rec_ui.get("sell") or 0) - 55.56) < 0.6,
                              rec_ui.get("sell"))
                        check("UI: оригінал ₽ збережено",
                              rec_ui.get("origCurrency") == "RUB" and float(rec_ui.get("origPrice") or 0) == 5000,
                              (rec_ui.get("origCurrency"), rec_ui.get("origPrice")))
                check("UI: 0 pageerror", not errs, errs[:2])
                check("UI: 0 CSP-порушень", not csp_bad, csp_bad[:2])
                b.close()
        except ImportError:
            print("  SKIP UI-частина: playwright не встановлено")
    finally:
        try:
            proc.terminate(); proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()
    print()
    print("FX RESULT: %d/%d" % (ok, ok + fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())