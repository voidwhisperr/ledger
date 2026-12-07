#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регресія: фільтр/пошук P&L скидає пагінацію (баг знайдено UI-аудитом 2026-12-03)."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 18931
BASE = "http://127.0.0.1:%d" % PORT
d = tempfile.mkdtemp(prefix="gt_plpag_")
env = dict(os.environ, GT_DATA_DIR=d, GT_AUTH="off", GT_NO_BROWSER="1",
           GT_PORT=str(PORT), GT_NO_SUPPLIERS="1", GT_NO_BACKUP="1",
           GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8",
           GT_CLOUD_DIR=os.path.join(d, "cloud"))
log = open(os.path.join(d, "srv.log"), "w+", encoding="utf-8")
proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env, cwd=str(ROOT),
                        stdout=log, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def post(path, obj):
    req = urllib.request.Request(BASE + path, data=json.dumps(obj).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())


ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


try:
    for _ in range(90):
        try:
            urllib.request.urlopen(BASE + "/api/health", timeout=2)
            break
        except Exception:
            time.sleep(0.5)
    post("/api/settings/save", {"onboarded": True})
    recs = []
    for i in range(120):
        recs.append({"id": i + 1, "date": "2026-11-01",
                     "title": "ZebraUniq" if i == 0 else ("Orange-%03d" % i),
                     "src": "funpay", "srcName": "FunPay", "buy": 10, "sell": 12,
                     "feePct": 0.1, "expenses": 0, "afterFee": 0.8, "currency": "USD"})
    res = post("/api/pl/save", {"purchases": recs})
    check("120 угод засіяно", res.get("ok") is True and res.get("count") == 120, res)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1400, "height": 900}).new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:200]))
        page.goto(BASE + "/", wait_until="load")
        page.wait_for_selector("#tab-btn-tracker")
        page.click("#tab-btn-tracker")
        page.wait_for_timeout(800)
        check("усього 120 записів", page.inner_text("#purCnt").strip() == "120",
              page.inner_text("#purCnt"))
        page.evaluate("plGo(2)")
        page.wait_for_timeout(400)
        page.fill("#purQ", "ZebraUniq")
        page.wait_for_timeout(500)
        check("пошук зі стор.2 дає 1 результат", page.inner_text("#purCnt").strip() == "1",
              page.inner_text("#purCnt"))
        txt = page.inner_text("#purList")
        check("знайдений запис видно", "ZebraUniq" in txt, txt[:120])
        check("немає 'не знайдено'", "не знайдено" not in txt)
        check("0 pageerror", not errs, errs[:2])
        b.close()
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    log.close()

print()
print("PL PAGINATION RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
