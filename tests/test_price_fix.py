import json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
ROOT = Path(r"C:\Users\User\Downloads\Ledger-and-LedgerPlus-2026-12-01\Ledger")
PORT = 18781
BASE = "http://127.0.0.1:%d" % PORT
d = tempfile.mkdtemp(prefix="gt_price_")
env = dict(os.environ, GT_DATA_DIR=d, GT_AUTH="off", GT_NO_BROWSER="1", GT_PORT=str(PORT),
           GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
log = open(os.path.join(d, "srv.log"), "w+", encoding="utf-8")
p = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env, cwd=str(ROOT),
                     stdout=log, stderr=subprocess.STDOUT,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

def j(path, body=None, method=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())

ok = fail = 0
def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1; print("  OK   " + name)
    else:
        fail += 1; print("  FAIL " + name + "  " + str(info)[:200])

try:
    for _ in range(90):
        try: j("/api/health"); break
        except Exception: time.sleep(0.5)
    try:
        j("/api/settings/save", {"onboarded": True})
    except Exception:
        pass

    # 1) серверний парсинг ціни з тіла листа (фікс mailfix)
    sys.path.insert(0, str(ROOT))
    import game_tracker as G
    for body, want in [("Total: $12.34", 12.34), ("Amount sold: 19.99 USD", 19.99),
                       ("Order total: 7,50 €", 7.5), ("no price here", None)]:
        f = G._parse_order_fields(body)
        got = f.get("price")
        check("parse price from %r -> %r" % (body, want), (got == want) if want is not None else (not got), got)

    # 2) mail -> P&L з собівартістю 0
    demo = j("/api/mail/demo", {"lang": "en"})
    check("demo order created", demo.get("ok") and demo.get("item"), demo)
    qid = demo["item"]["id"]
    res = j("/api/mail/action", {"id": qid, "action": "add_pl", "buy": 0, "game": "Genshin Impact"})
    check("mail add_pl accepted", res.get("ok"), res)
    pl = j("/api/pl")
    rec = next((x for x in pl.get("purchases", []) if "Genshin" in str(x.get("title", ""))), None)
    check("record saved", rec is not None, pl.get("purchases", [])[:1])
    if rec:
        check("buy == 0 (not dropped)", rec.get("buy") == 0, rec.get("buy"))
        check("sell > 0 (from email)", float(rec.get("sell") or 0) > 0, rec.get("sell"))

    # 3) P&L форма: ціна 0 приймається і зберігається
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:150]))
        page.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_selector("#tab-btn-tracker", timeout=30000)
        page.wait_for_timeout(600)
        try:
            if page.evaluate("() => { const e=document.getElementById('onb'); return !!e && getComputedStyle(e).display !== 'none'; }"):
                page.evaluate("() => { try{ onbDone(); }catch(e){} }")
                page.wait_for_timeout(1800)
                page.wait_for_selector("#tab-btn-tracker", timeout=30000)
        except Exception:
            pass
        page.click("#tab-btn-tracker"); page.wait_for_timeout(1200)
        page.fill("#plTitle", "ZeroBuyTest")
        page.fill("#plBuy", "0")
        page.fill("#plSell", "10")
        page.wait_for_timeout(300)
        check("input keeps 0", page.evaluate("document.getElementById('plBuy').value") == "0")
        page.click("[data-act='addPLRecord']")
        page.wait_for_timeout(2200)
        err = page.evaluate("(document.getElementById('plErrBuy')||{}).textContent || ''")
        check("no validation error for buy=0", not err, err)
        rows = page.evaluate("document.getElementById('purList').innerText")
        check("deal appears in list", "ZeroBuyTest" in rows)
        # перезавантаження -> чи зберіглось
        page.reload(wait_until="domcontentloaded"); page.wait_for_timeout(2500)
        page.click("#tab-btn-tracker"); page.wait_for_timeout(1500)
        rows2 = page.evaluate("document.getElementById('purList').innerText")
        check("saved after reload", "ZeroBuyTest" in rows2)
        page.click("#tab-btn-tracker"); page.wait_for_timeout(800)
        api = page.evaluate("fetch('/api/pl').then(r=>r.json()).then(d=>{const x=(d.purchases||[]).find(y=>y.title==='ZeroBuyTest');return x?{buy:x.buy,sell:x.sell}:null})")
        check("API stores buy=0 for form deal", api and api.get("buy") == 0, api)
        check("0 pageerror", not errs, errs[:2])
        b.close()
finally:
    try: p.terminate(); p.wait(timeout=10)
    except Exception: p.kill()
    log.close()
print()
print("PRICE RESULT: %d/%d" % (ok, ok + fail))
sys.exit(0 if fail == 0 else 1)