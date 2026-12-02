#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CSP smoke для сторінки входу: nonce-CSP, жодного inline-обробника,
перемикання мови, невдалий і успішний вхід."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PASS = "csp-test-pass-123"
PORT = int(os.environ.get("CSP_LOGIN_PORT", "18768"))
BASE = "http://127.0.0.1:%d" % PORT



def _port_free(port):
    """Чи вільний порт: інакше тест тихо підʼєднається до чужого інстанса."""
    import socket
    s = socket.socket(); s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) != 0
    finally:
        s.close()
def main():
    if not _port_free(PORT):
        print("  FAIL порт %d уже зайнятий іншим інстансом — закрий його або зміни порт" % PORT)
        return 2
    data_dir = tempfile.mkdtemp(prefix="gt_login_")
    env = dict(os.environ, GT_DATA_DIR=data_dir, GT_AUTH="on", GT_AUTH_PASS=PASS, GT_NO_BACKUP="1",
               GT_CLOUD_DIR=os.path.join(data_dir, "cloud"),
               GT_ALLOW_WEAK_PASS="1", GT_NO_BROWSER="1", GT_PORT=str(PORT),
               GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(data_dir, "srv.log"), "w+", encoding="utf-8")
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
            print("  FAIL " + name + "  " + str(info)[:160])

    try:
        for _ in range(90):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 1100, "height": 800})
            page = ctx.new_page()
            errs, bad = [], []
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.on("console", lambda m: bad.append(m.text[:200])
                    if "Content Security Policy" in m.text or "Refused to" in m.text else None)
            resp = page.goto(BASE + "/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(800)
            csp = (resp.headers.get("content-security-policy") or "") if resp else ""
            check("показано форму входу", page.evaluate("!!document.getElementById('pw')"), page.url)
            check("CSP має nonce", "nonce-" in csp, csp)
            check("CSP без unsafe-inline", "unsafe-inline" not in csp.split(";")[1], csp)
            check("жодного inline-обробника у DOM",
                  page.evaluate("document.querySelectorAll('[onclick],[onsubmit],[onchange]').length") == 0)
            check("скрипт сторінки виконався",
                  page.evaluate("typeof setL === 'function' && typeof recoverPw === 'function'"))
            page.click("#l-uk")
            page.wait_for_timeout(400)
            check("перемикання мови через addEventListener",
                  page.evaluate("document.querySelector('#t1').textContent") == "Вхід",
                  page.evaluate("document.querySelector('#t1').textContent"))
            page.fill("#pw", "wrong-password")
            page.click("#btn")
            page.wait_for_timeout(1500)
            err_txt = page.evaluate("document.getElementById('err').textContent")
            check("невірний пароль показує помилку", bool(err_txt), err_txt)
            page.fill("#pw", PASS)
            page.click("#btn")
            page.wait_for_timeout(2500)
            check("успішний вхід -> дашборд", page.evaluate("document.querySelectorAll('.tab').length") > 0, page.url)
            check("0 CSP-порушень", not bad, bad[:2])
            check("0 pageerror", not errs, errs[:2])
            b.close()
    finally:
        try:
            proc.terminate(); proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()
    print()
    print("LOGIN RESULT: %d/%d" % (ok, ok + fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())