#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регресії навігації після CSP-рефакторингу (UI-01).

Смоук --sweep лише клікає елементи й ловить винятки, тому «мертві» обробники,
які тихо роблять return, його проходять. Цей тест перевіряє СТАН: чи справді
перемкнулась вкладка / закрилась палітра / оновився QR.

Причина регресій: у JS лишились пошуки вкладок через getAttribute('onclick'),
а після рефакторингу жоден елемент не має onclick -> завжди null.
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("CSP_NAV_PORT", "18890"))
BASE = "http://127.0.0.1:%d" % PORT

JS_ACTIVE = "() => { const t = document.querySelector('.tab.on'); return t ? t.id : null; }"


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
    data_dir = tempfile.mkdtemp(prefix="gt_nav_")
    env = dict(os.environ, GT_DATA_DIR=data_dir, GT_AUTH="off", GT_NO_BROWSER="1", GT_NO_BACKUP="1",
               GT_CLOUD_DIR=os.path.join(data_dir, "cloud"),
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(data_dir, "srv.log"), "w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env,
                            cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT)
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
        req = urllib.request.Request(BASE + "/api/demo/load", data=b"{}",
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            urllib.request.urlopen(req, timeout=60).read()
        except Exception as e:
            print("  (demo seed failed: %s)" % e)

        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 1100, "height": 800})
            page = ctx.new_page()
            errs, bad = [], []
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.on("console", lambda m: bad.append(m.text[:200])
                    if "Content Security Policy" in m.text or "Refused to" in m.text else None)
            page.goto(BASE + "/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(900)

            def active():
                return page.evaluate(JS_ACTIVE)

            # 1. звичайний клік по вкладці (делегований data-act)
            page.evaluate("document.getElementById('tab-btn-inventory').click()")
            page.wait_for_timeout(400)
            check("клік по вкладці перемикає її", active() == "tab-btn-inventory", active())

            # 2. мобільна навігація (mnavGo більше не шукає onclick)
            page.evaluate("document.querySelector('.mn-more-item[data-tab=\"channels\"]').click()")
            page.wait_for_timeout(500)
            check("мобільна навігація -> channels", active() == "tab-btn-channels", active())

            page.evaluate("mnavGo('stats')")
            page.wait_for_timeout(600)
            check("mnavGo('stats') -> stats", active() == "tab-btn-stats", active())

            # 3. банер замовлення
            page.evaluate("document.getElementById('tab-btn-overview').click()")
            page.wait_for_timeout(300)
            page.evaluate("goOrders()")
            page.wait_for_timeout(400)
            check("goOrders() -> mail", active() == "tab-btn-mail", active())

            # 4. палітра команд: клік по пункту
            page.evaluate("openCmdk(); renderCmdk('tracker')")
            page.wait_for_timeout(300)
            page.evaluate("document.querySelector('#cmdkList .cmdk-item').click()")
            page.wait_for_timeout(400)
            check("пункт палітри перемикає вкладку", active() == "tab-btn-tracker", active())

            # 5. палітра команд: Enter (per-event data-keydown-args -> @event)
            page.evaluate("openCmdk()")
            page.wait_for_timeout(200)
            page.fill("#cmdkInput", "stats")
            page.wait_for_timeout(300)
            page.press("#cmdkInput", "Enter")
            page.wait_for_timeout(400)
            disp = page.evaluate("getComputedStyle(document.getElementById('cmdk')).display")
            check("Enter у палітрі закриває її", disp == "none", disp)
            check("Enter у палітрі запускає команду", active() == "tab-btn-stats", active())

            # 6. mobileSel: change (а не click) перемальовує QR
            page.evaluate("loadMobile()")
            page.wait_for_timeout(900)
            n_items = page.evaluate("(window.__mobileItems||[]).length")
            if n_items > 1:
                before = page.evaluate("document.getElementById('mobileQr').src")
                page.evaluate("""() => {
                    const s = document.getElementById('mobileSel');
                    s.value = '1';
                    s.dispatchEvent(new Event('change', {bubbles: true}));
                }""")
                page.wait_for_timeout(500)
                after = page.evaluate("document.getElementById('mobileQr').src")
                check("зміна mobileSel перемальовує QR", before != after, (before[-24:], after[-24:]))
            else:
                print("  SKIP mobileSel: у середовищі лише одне посилання")

            # 7. «продати зі складу» веде на tracker
            inv_id = page.evaluate("""async () => {
                const r = await fetch('/api/inventory'); const d = await r.json();
                const it = (d.items || [])[0]; return it ? it.id : null;
            }""")
            if inv_id:
                page.evaluate("document.getElementById('tab-btn-overview').click()")
                page.wait_for_timeout(300)
                page.evaluate("(id) => invSell(id)", inv_id)
                page.wait_for_timeout(500)
                check("invSell веде на tracker", active() == "tab-btn-tracker", active())

            # токени-аргументи не повинні збігатися з даними користувача
            tok = page.evaluate("""() => {
                const html = actAttr("noop", ["@checked", "@el"], "change");
                const box = document.createElement("div");
                box.innerHTML = "<input " + html + ">";
                const el = box.querySelector("input");
                const args = actArgs(el, new Event("change"), "data-change");
                const html2 = actAttr("noop2", [{tok: "@el"}], "change");
                const box2 = document.createElement("div");
                box2.innerHTML = "<input " + html2 + ">";
                const el2 = box2.querySelector("input");
                const args2 = actArgs(el2, new Event("change"), "data-change");
                return {html: html, a0type: typeof args[0], a0: args[0],
                        a1type: typeof args[1], a1isEl: args2[0] === el2};
            }""")
            check("літеральний @checked не стає токеном",
                  tok["a0type"] == "string" and tok["a0"] == "@checked", tok)
            check("літеральний @el лишається рядком", tok["a1type"] == "string", tok)
            check("{tok:@el} розгортається в елемент", tok["a1isEl"] is True, tok)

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
    print("NAV RESULT: %d/%d" % (ok, ok + fail))
    return 0 if fail == 0 else 1

if __name__ == "__main__":
    sys.exit(main())