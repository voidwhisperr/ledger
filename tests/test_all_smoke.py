
import json, os, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error, re
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
PY = sys.executable
R = []

def check(name, cond, extra=""):
    R.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else " :: " + str(extra)[:200]))

# ---------- 1. platforms ----------
try:
    import platforms as PL
    cases = [
        ("1 234,56 ₽", (1234.56, "RUB")),
        ("1,234.56 $", (1234.56, "USD")),
        ("5000 ₽", (5000.0, "RUB")),
        ("", (None, None)),
        ("—", (None, None)),
    ]
    for raw, exp in cases:
        got = PL._parse_money(raw)
        check("parse_money %r -> %r" % (raw, exp), got == exp, got)
    html = '<html><body>Мои продажи <a href="/en/orders/ABCD1234/">x</a> <span class="tc-price">1 234,56 ₽</span> <span class="tc-price">9,99 $</span>'
    m = re.search(r'(?:https://funpay\.com)?/[^"]*?/orders/([A-Za-z0-9_-]{4,})/"', html)
    check("funpay href regex relative", bool(m), m and m.group(1))
    check("funpay auth ru", bool(re.search(r"(Мо[їи] продаж[іи]|My sales)", html, re.I)))
except Exception as e:
    check("platforms import/tests", False, e)


# ---------- 1b. ZeusX import logic ----------
try:
    import platforms as PL2
    seen = set()
    got = []
    PL2._imp_ids = lambda: set(seen)
    PL2._imported_mark = lambda ids: seen.update(ids)
    PL2._mailq_add = lambda it: (got.append(it) or True)
    def fake_zx(path, cookie, method="GET", body=None):
        page = (body or {}).get("pageIndex", 0)
        if page > 0:
            return {"data": {"earnings": []}}
        return {"data": {"earnings": [
            {"transaction_status": "SUCCEEDED", "transaction_id": "t1", "offer_code": "OFF", "listed_price": "10", "earning_amount": "9"},
            {"transaction_status": "SUCCEEDED", "transaction_id": "t2", "offer_code": "OFF", "listed_price": "10", "earning_amount": "9"},
            {"transaction_status": "SUCCEEDED", "offer_code": "NO-TID", "listed_price": "10"},
        ]}}
    PL2._zx_call = fake_zx
    n = PL2._platform_zeusx_orders("cookie")
    check("zeusx 2 unique ids, no-tid skipped", n == 2 and len({x["id"] for x in got}) == 2, (n, [x["id"] for x in got]))
except Exception as e:
    check("zeusx import logic", False, e)

# ---------- 2. license ----------
try:
    import license as LIC
    check("license.has(garbage) False", LIC.has("garbage", "hosted") is False, None)
    check("license.verify(garbage) None", LIC.verify("garbage") is None, None)
except Exception as e:
    check("license tests", False, e)

# ---------- 3. server smoke ----------
tmp = tempfile.mkdtemp(prefix="gt_test_")
env = dict(os.environ, GT_DATA_DIR=tmp, GT_AUTH="off", GT_NO_BROWSER="1", GT_PORT="18766", GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
proc = subprocess.Popen([PY, BASE + "/game_tracker.py"], env=env, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
API = "http://127.0.0.1:18766"
def api(path, body=None, method=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:200]
    except Exception as e:
        return None, str(e)

ok = False
for _ in range(40):
    s, d = api("/api/health")
    if s == 200:
        ok = True; break
    time.sleep(0.5)
check("server started", ok, d)

if ok:
    s, d = api("/api/inventory/add", {"title": "Test account", "cost": 5, "account": "login: u\npass: p"})
    check("inventory add", s == 200 and d.get("ok"), (s, d))
    iid = (d.get("item") or {}).get("id") if isinstance(d, dict) else None
    s, d = api("/api/inventory/status", {"id": iid, "status": "sold"})
    check("inventory status hides account", s == 200 and isinstance(d, dict) and "account" not in (d.get("item") or {}), (s, d))
    s, d = api("/api/inventory")
    items = (d or {}).get("items") or []
    check("inventory list empty-safe", s == 200 and all("account" not in x for x in items), (s, items[:1]))
    s, d = api("/api/inventory/save", {"items": [{"id": iid, "title": "Test account", "cost": 5, "status": "sold"}]})
    check("inventory save (no account in payload)", s == 200 and d.get("ok"), (s, d))
    inv_path = os.path.join(tmp, ".gt_inventory.json")
    raw = open(inv_path, encoding="utf-8").read() if os.path.exists(inv_path) else ""
    check("save kept account field", "account" in raw and len(raw) > 10, raw[:120])
    s, d = api("/api/demo/load", {})
    check("demo load", s == 200 and d.get("ok"), (s, d))
    s, d = api("/api/inventory")
    check("demo load inventory >0", s == 200 and len((d or {}).get("items") or []) >= 4, (s, len((d or {}).get("items") or [])))

    s, d = api("/api/cashflow")
    check("cashflow GET", s == 200 and isinstance(d, dict) and "items" in d, (s, d))
    s, d = api("/api/cashflow/add", {"amount": 10, "status": "hold", "availableDate": "2000-01-01"})
    check("cashflow add", s == 200, (s, d))
    s, d = api("/api/cashflow")
    mig = any((x.get("status") == "available") for x in ((d or {}).get("items") or []))
    check("cashflow migration hold->available", mig, ((d or {}).get("items") or [])[:1])
    try:
        with urllib.request.urlopen(API + "/api/backup/export", timeout=20) as r:
            cd = r.headers.get("Content-Disposition") or ""
        check("backup export honours encryption", ".enc" in cd, cd)
    except Exception as e:
        check("backup export honours encryption", False, e)


    # optimistic lock: rev
    try:
        s, d = api("/api/pl")
        rv = (d or {}).get("rev") if isinstance(d, dict) else ""
        check("pl GET has rev", bool(rv), d)
        s, d = api("/api/pl/save", {"purchases": [{"id": 1, "title": "a", "date": "2026-12-01", "buy": 1, "sell": 2}], "rev": "0-0"})
        check("pl save rejects stale rev 409", s == 409 and isinstance(d, dict) and d.get("stale") is True, (s, d))
        s, d = api("/api/pl/save", {"purchases": [{"id": 1, "title": "a", "date": "2026-12-01", "buy": 1, "sell": 2}], "rev": rv})
        check("pl save accepts fresh rev", s == 200 and isinstance(d, dict) and d.get("ok"), (s, d))
        s, d = api("/api/eldorado/save", {"sales": [{"id": "ed-1", "title": "b", "date": "2026-12-01", "price": 5, "profit": 2}], "force": True})
        check("ed save initial", s == 200 and isinstance(d, dict) and d.get("ok"), (s, d))
        erv = (d or {}).get("rev") if isinstance(d, dict) else ""
        s, d = api("/api/eldorado/save", {"sales": [{"id": "ed-1", "title": "b", "date": "2026-12-01", "price": 5, "profit": 2}], "rev": "0-0"})
        check("ed save rejects stale rev 409", s == 409 and isinstance(d, dict) and d.get("stale") is True, (s, d))
        s, d = api("/api/eldorado/save", {"sales": [{"id": "ed-1", "title": "b", "date": "2026-12-01", "price": 5, "profit": 2}], "rev": erv})
        check("ed save accepts fresh rev", s == 200 and isinstance(d, dict) and d.get("ok"), (s, d))
    except Exception as e:
        check("rev tests", False, e)

    s, d = api("/api/demo/clear", {})
    check("demo clear", s == 200 and d.get("ok"), (s, d))

# docs MIME
docs = BASE + "/docs"
os.makedirs(docs, exist_ok=True)
try:
    with open(docs + "/_mime_test.svg", "w", encoding="utf-8") as f:
        f.write("<svg xmlns='http://www.w3.org/2000/svg'></svg>")
    if ok:
        try:
            with urllib.request.urlopen(API + "/docs/_mime_test.svg", timeout=10) as r:
                check("docs svg MIME", "image/svg+xml" in (r.headers.get("Content-Type") or ""), r.headers.get("Content-Type"))
        except Exception as e:
            check("docs svg MIME", False, e)
finally:
    try: os.remove(docs + "/_mime_test.svg")
    except Exception: pass

# ---------- 4. proxy ----------
try:
    import remote_proxy as RP
    up = subprocess.Popen([PY, "-m", "http.server", "18767", "--bind", "127.0.0.1"], cwd=tmp,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    time.sleep(1.2)
    port, boot = RP.start_proxy("http://127.0.0.1:18767", "", "")
    time.sleep(0.6)
    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener(NoRedir)
    try:
        op.open(boot, timeout=10)
        cookie = ""
    except urllib.error.HTTPError as e:
        cookie = (e.headers.get("Set-Cookie") or "").split(";")[0]
    check("proxy bootstrap sets cookie", "gt_proxy=" in cookie, cookie)
    def raw(req):
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        s.sendall(req.encode("latin-1"))
        data = b""
        try:
            while True:
                c = s.recv(4096)
                if not c: break
                data += c
                if b"\r\n\r\n" in data and len(data) > 20: break
        except Exception: pass
        s.close()
        return data.split(b"\r\n")[0].decode("latin-1", "replace")
    st1 = raw("GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\n\r\n" % (port, cookie))
    check("proxy normal request 200", " 200 " in st1, st1)
    st2 = raw("GET .evil.com/steal HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\n\r\n" % (port, cookie))
    check("proxy rejects non-/ target", " 400 " in st2, st2)
    st3 = raw("POST /x HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n" % (port, cookie))
    check("proxy rejects TE chunked", " 413 " in st3, st3)
    st4 = raw("GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\nOrigin: https://evil.example\r\n\r\n" % (port, cookie))
    check("proxy rejects foreign origin", " 403 " in st4, st4)
    up.terminate()
except Exception as e:
    check("proxy tests", False, e)

if proc.poll() is None:
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
tail = ""
try:
    tail = proc.stdout.read().decode("utf-8", "replace")[-400:]
except Exception: pass

fails = [x for x in R if not x[1]]
print("\nRESULT: %d passed, %d failed" % (len(R) - len(fails), len(fails)))
if fails:
    print("FAILED:", [x[0] for x in fails])
print("SERVER LOG TAIL:", tail.replace("\n", " | ")[:400])
try:
    full = proc.stdout.read().decode("utf-8", "replace")
except Exception:
    full = ""
import re as _re
errs = [m.start() for m in _re.finditer("Traceback", full)]
print("TRACEBACKS:", len(errs))
for pos in errs[:2]:
    print(full[pos:pos+900].replace("\n", " | "))
sys.exit(1 if fails else 0)