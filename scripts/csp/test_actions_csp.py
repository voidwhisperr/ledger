#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Functional CSP smoke: колишні inline-обробники (тепер data-act) реально працюють."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("CSP_ACTIONS_PORT", "18769"))
BASE = "http://127.0.0.1:%d" % PORT


def jpost(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())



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
    data_dir = tempfile.mkdtemp(prefix="gt_act_")
    env = dict(os.environ, GT_DATA_DIR=data_dir, GT_AUTH="off", GT_NO_BACKUP="1", GT_CLOUD_DIR=data_dir, GT_NO_BROWSER="1",
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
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
            print("  FAIL " + name + "  " + str(info)[:200])

    try:
        for _ in range(90):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        jpost("/api/demo/load", {})
        jpost("/api/settings/save", {"onboarded": True})

        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
            page.wait_for_selector("#tab-btn-overview", timeout=30000)
            page.wait_for_timeout(1500)

            def first_act(name):
                for el in page.query_selector_all("[data-act='%s']" % name):
                    if el.is_visible():
                        return el
                return None

            page.click("#tab-btn-tracker")
            page.wait_for_timeout(1200)
            check("navTracker -> вкладка трекера активна",
                  page.evaluate("document.getElementById('tab-tracker').classList.contains('on')"))

            page.fill("#plBuy", "4")
            page.fill("#plSell", "10")
            page.wait_for_timeout(500)
            fee = page.evaluate("document.getElementById('plFeePreview').textContent")
            check("plFeeInput перерахував комісію", fee not in ("$0.00", "0", ""), fee)

            page.fill("#plTitle", "CSPTest deal")
            el = first_act("addPLRecord")
            check("кнопка addPLRecord доступна", el is not None)
            if el:
                el.click()
                page.wait_for_timeout(2000)
                check("addPLRecord додав угоду",
                      "CSPTest deal" in page.evaluate("document.getElementById('purList').innerText"))

            pg = first_act("plGo")
            if pg:
                before = page.evaluate("document.getElementById('purList').innerText")[:200]
                pg.click(); page.wait_for_timeout(1200)
                after = page.evaluate("document.getElementById('purList').innerText")[:200]
                check("plGo перемикає сторінку списку", before != after)
            else:
                rows = page.evaluate("document.querySelectorAll('#purList tr').length")
                check("plGo: пагінації немає — рядків менше за сторінку", rows <= 50, rows)

            opts = page.evaluate("[...document.querySelectorAll('#plDateFilter option')].map(o=>o.value)")
            if len(opts) > 1:
                page.select_option("#plDateFilter", opts[1])
                page.wait_for_timeout(1200)
                check("plRangeChange без помилок", not errs, errs[:1])
            else:
                check("plRangeChange: є опції фільтра", False, opts)

            page.click("#tab-btn-inventory")
            page.wait_for_timeout(2000)
            summary_before = page.evaluate("document.getElementById('invSummary').innerText")
            sell = first_act("invStatus")
            check("кнопка invStatus є в інвентарі", sell is not None)
            if sell:
                sell.click()
                page.wait_for_timeout(1500)
                summary_after = page.evaluate("document.getElementById('invSummary').innerText")
                check("invStatus змінив стан інвентарю", summary_before != summary_after, summary_after[:80])

            page.click("#tab-btn-taobao")
            page.wait_for_timeout(1800)
            vals = page.evaluate("[...document.querySelectorAll('#tbGame option')].map(o=>o.value)")
            if len(vals) > 1:
                page.select_option("#tbGame", vals[1])
                page.wait_for_timeout(1500)
            check("tbSetGame без помилок", not errs, errs[:1])
            how = first_act("tbHowOpen")
            if how:
                how.click(); page.wait_for_timeout(500)
                check("tbHowOpen розкриває довідку",
                      page.evaluate("document.getElementById('tbHow').open") is True)
            else:
                check("tbHowOpen присутній", False)

            page.keyboard.press("Control+k")
            page.wait_for_timeout(600)
            check("cmdk відкривається", page.evaluate("document.getElementById('cmdk').style.display") != "none")
            page.fill("#cmdkInput", "tracker")
            page.wait_for_timeout(600)
            items = page.evaluate("document.querySelectorAll('#cmdkList .cmdk-item').length")
            check("renderCmdk(@value) показав результати", items > 0, items)
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
            check("cmdkKeys Escape закриває пошук",
                  page.evaluate("document.getElementById('cmdk').style.display") == "none")

            page.click("#tab-btn-setup")
            page.wait_for_timeout(1500)
            page.evaluate("() => { const t = document.querySelector('[data-act=&quot;pickTheme&quot;]'.replace(/&quot;/g, String.fromCharCode(34))); const isl = t && t.closest('.set-island'); const h = isl && isl.querySelector('.set-island-head'); if(h) h.click(); }")
            page.wait_for_timeout(700)
            themes = [e for e in page.query_selector_all("[data-act='pickTheme']") if e.is_visible()]
            check("pickTheme присутній", len(themes) > 0, len(themes))
            if themes:
                themes[-1].click(); page.wait_for_timeout(700)
                check("pickTheme змінив тему",
                      page.evaluate("document.documentElement.getAttribute('data-theme')") is not None)

            check("жодного inline-обробника",
                  page.evaluate("document.querySelectorAll('[onclick],[onchange],[oninput],[onkeydown],[onblur]').length") == 0)

            # 11. статична docs/DEMO.html з nonce-плейсхолдером
            bad_csp = []
            page.on("console", lambda m: bad_csp.append(m.text[:160])
                    if "Content Security Policy" in m.text or "Refused to" in m.text else None)
            resp = page.goto(BASE + "/docs/DEMO.html", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1200)
            demo_csp = (resp.headers.get("content-security-policy") or "") if resp else ""
            demo_items = page.evaluate("document.querySelectorAll('#items > *').length")
            check("DEMO.html: nonce у CSP", "nonce-" in demo_csp, demo_csp[:80])
            check("DEMO.html: скрипт виконався (картки)", demo_items > 0, demo_items)
            check("DEMO.html: 0 CSP-порушень", not bad_csp, bad_csp[:2])

            check("0 pageerror за весь прогін", not errs, errs[:3])
            b.close()
    finally:
        try:
            proc.terminate(); proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()
    print()
    print("ACTIONS RESULT: %d/%d" % (ok, ok + fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())