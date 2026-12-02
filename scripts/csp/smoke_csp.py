#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CSP refactor smoke: start a throwaway Ledger server, drive all tabs in
Chromium, and report per-tab page errors, CSP violations, leftover inline
handlers and unresolved data-act names.

Usage:
  python scripts/csp/smoke_csp.py                    # all tabs, screenshots
  python scripts/csp/smoke_csp.py --tabs tracker,mail
  python scripts/csp/smoke_csp.py --sweep            # also click every data-act
  python scripts/csp/smoke_csp.py --no-shots --label phase2-tracker

Exit code 0 only when there are no pageerrors, no CSP script violations,
no unresolved data-act names and (with --strict-inline) no inline handlers.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

ALL_TABS = ["overview", "tracker", "mail", "channels", "supply", "buy",
            "taobao", "inventory", "stats", "plus", "setup"]


def http_json(url, body=None, timeout=15):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data,
                                 method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


class Server:
    def __init__(self, port, data_dir):
        self.port = port
        self.data_dir = data_dir
        self.base = "http://127.0.0.1:%d" % port
        self.log = open(os.path.join(data_dir, "..", "server.log"), "w+", encoding="utf-8", errors="replace")

    def start(self, timeout=90):
        env = dict(os.environ, GT_DATA_DIR=self.data_dir, GT_AUTH="off", GT_NO_BACKUP="1",
               GT_CLOUD_DIR=os.path.join(self.data_dir, "cloud"),
                   GT_NO_BROWSER="1", GT_PORT=str(self.port),
                   GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8",
                   GT_NO_UPDATE="1")
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")],
                                     env=env, cwd=str(ROOT), stdout=self.log,
                                     stderr=subprocess.STDOUT,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None:
                raise RuntimeError("server exited early:\n" + self.tail())
            try:
                http_json(self.base + "/api/health", timeout=3)
                return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError("server did not start:\n" + self.tail())

    def tail(self, n=40):
        try:
            self.log.flush()
            self.log.seek(0)
            return "".join(self.log.readlines()[-n:])
        except Exception:
            return ""

    def stop(self):
        try:
            self.proc.terminate()
            self.proc.wait(timeout=10)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        try:
            self.log.close()
        except Exception:
            pass


PROBE_JS = r"""(sel) => {
  const els = [...document.querySelectorAll(sel)];
  return els.filter(e => e.offsetParent !== null || e.getClientRects().length);
}"""

COLLECT_JS = r"""() => {
  const inlineSel = '[onclick],[onchange],[oninput],[onkeydown],[onblur],[onload],[onerror]';
  const inline = [...document.querySelectorAll(inlineSel)].map(e =>
    (e.id ? "#" + e.id : e.tagName.toLowerCase()) + ":" +
    ["onclick","onchange","oninput","onkeydown","onblur"].filter(a => e.hasAttribute(a)).join(","));
  const acts = [...document.querySelectorAll("[data-act],[data-change],[data-input],[data-keydown],[data-blur]")];
  const missing = [];
  const badArgs = [];
  for (const el of acts) {
    const name = el.getAttribute("data-act") || el.getAttribute("data-change") ||
                 el.getAttribute("data-input") || el.getAttribute("data-keydown") ||
                 el.getAttribute("data-blur");
    const reg = window.__acts || {};
    if (typeof reg[name] !== "function") missing.push(name);
    const raw = el.getAttribute("data-args");
    if (raw) { try { const v = JSON.parse(raw); if (!Array.isArray(v)) badArgs.push(name); }
               catch (e) { badArgs.push(name + ":json"); } }
  }
  return {inline, acts: acts.length, missing: [...new Set(missing)], badArgs: [...new Set(badArgs)]};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18880)
    ap.add_argument("--tabs", default="")
    ap.add_argument("--shots", default=str(ROOT / "scripts" / "csp" / "shots"))
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--strict-inline", action="store_true")
    ap.add_argument("--label", default="run")
    ap.add_argument("--demo", default="1")
    ap.add_argument("--keep-server", action="store_true")
    args = ap.parse_args()

    tabs = [t.strip() for t in args.tabs.split(",") if t.strip()] or ALL_TABS
    data_dir = tempfile.mkdtemp(prefix="gt_csp_")
    srv = Server(args.port, data_dir)
    shots = Path(args.shots)
    if not args.no_shots:
        shots.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    result = {"label": args.label, "tabs": {}, "ok": True}
    srv.start()
    print("server up:", srv.base)
    try:
        if args.demo != "0":
            try:
                print("demo seed:", http_json(srv.base + "/api/demo/load", {}))
            except Exception as e:
                print("demo seed skipped:", e)
        for _ in range(12):
            try:
                if http_json(srv.base + "/api/settings").get("onboarded"):
                    break
            except Exception as e:
                print("settings read skipped:", e)
            try:
                http_json(srv.base + "/api/settings/save", {"onboarded": True})
            except Exception as e:
                print("settings seed skipped:", e)
            time.sleep(0.4)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            errs, console_bad = [], []
            page.on("pageerror", lambda e: errs.append(str(e)[:300]))
            page.on("console", lambda m: console_bad.append(m.text[:300])
                    if m.type == "error" or "Content Security Policy" in m.text else None)
            resp = page.goto(srv.base + "/", wait_until="domcontentloaded", timeout=45000)
            page.wait_for_selector("#tab-btn-overview", timeout=30000)
            csp = (resp.headers.get("content-security-policy") or "") if resp else ""
            result["csp"] = csp
            script_src = [p.strip() for p in csp.split(";") if "script-src" in p]
            print("CSP script-src:", script_src)
            if not script_src or "unsafe-inline" in script_src[0]:
                result["ok"] = False
                print("  !! script-src still allows unsafe-inline (or missing)")
            import re as _re
            _m = _re.search(r"'nonce-([^']+)'", csp)
            hdr_nonce = _m.group(1) if _m else ""
            page_nonces = page.evaluate(
                "() => Array.from(document.querySelectorAll('script'))"
                ".filter(s => s.hasAttribute('nonce')).map(s => s.nonce)")
            result["nonce"] = {"header": hdr_nonce, "scripts": page_nonces}
            if not hdr_nonce or not page_nonces:
                result["ok"] = False
                print("  !! nonce missing:", hdr_nonce, page_nonces)
            elif any(n and n != hdr_nonce for n in page_nonces):
                result["ok"] = False
                print("  !! nonce mismatch:", hdr_nonce, page_nonces)
            page.evaluate("() => { try{localStorage.setItem('gt_onboarded','1')}catch(e){} }")
            time.sleep(0.5)
            try:
                vis = page.evaluate(
                    "() => { const el = document.getElementById('onb');"
                    " return !!el && getComputedStyle(el).display !== 'none'; }")
            except Exception:
                vis = False
            if vis:
                page.evaluate("() => { try{ onbDone(); }catch(e){} }")
                time.sleep(2.0)
            if not vis:
                page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#tab-btn-overview", timeout=30000)
            time.sleep(1.0)
            for t in tabs:
                errs.clear(); console_bad.clear()
                try:
                    page.click("#tab-btn-" + t, timeout=8000)
                except Exception as e:
                    result["tabs"][t] = {"error": "click failed: %s" % e}
                    result["ok"] = False
                    print("  %-10s CLICK FAILED %s" % (t, e))
                    continue
                time.sleep(1.6)
                try:
                    active = page.evaluate(
                        "() => { const p = document.getElementById('tab-%s');"
                        " return !!p && p.classList.contains('on') && p.getClientRects().length > 0; }" % t)
                except Exception as e:
                    active = False
                if not active:
                    result["tabs"].setdefault(t, {})["error"] = "tab panel not active after click"
                    result["ok"] = False
                    print("  %-10s TAB NOT ACTIVATED" % t)
                info = page.evaluate(COLLECT_JS)
                swept = {"clicked": 0, "errs": []}
                if args.sweep:
                    swept = page.evaluate(r"""() => {
                      const out = {clicked: 0, errs: []};
                      const els = [...document.querySelectorAll("[data-act],[data-change],[data-input]")]
                                  .filter(e => (e.offsetParent !== null || e.getClientRects().length) && !e.disabled);
                      for (const el of els) {
                        try { el.click(); out.clicked++; } catch (err) { out.errs.push(String(err).slice(0,120)); }
                      }
                      return out;
                    }""")
                    time.sleep(0.8)
                csp_msgs = [m for m in console_bad if "Content Security Policy" in m or "Refused to" in m]
                other = [m for m in console_bad if m not in csp_msgs]
                entry = {"pageerrors": list(errs), "csp": csp_msgs,
                         "console_errors": other[:8], "inline": info["inline"],
                         "acts": info["acts"], "missing_acts": info["missing"],
                         "bad_args": info["badArgs"], "sweep": swept}
                result["tabs"][t] = entry
                if errs or csp_msgs or info["missing"] or info["badArgs"]:
                    result["ok"] = False
                if args.strict_inline and info["inline"]:
                    result["ok"] = False
                if not args.no_shots:
                    page.screenshot(path=str(shots / ("%s-%s.png" % (args.label, t))))
                print("  %-10s inline=%-3d acts=%-3d missing=%-2d badargs=%-2d errs=%d csp=%d sweep=%d" % (
                    t, len(info["inline"]), info["acts"], len(info["missing"]),
                    len(info["badArgs"]), len(errs), len(csp_msgs), swept.get("clicked", 0)))
                for e in errs[:3]:
                    print("      pageerror:", e[:200])
                for m in csp_msgs[:3]:
                    print("      CSP:", m[:200])
                if info["missing"]:
                    print("      missing acts:", info["missing"][:10])
            b.close()
    finally:
        if not args.keep_server:
            srv.stop()
        else:
            print("server left running on", srv.base, "data:", data_dir)

    out = ROOT / "scripts" / "csp" / ("smoke-%s.json" % args.label)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("RESULT:", "OK" if result["ok"] else "FAIL", "->", out)
    if not result["ok"]:
        print("server log tail:")
        print(srv.tail(25))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()