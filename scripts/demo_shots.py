#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерує скріншоти для /demo (docs/demo/<lang>/*.png) і для docs/img (туторіал).

Запуск: python scripts/demo_shots.py            (усе)
        python scripts/demo_shots.py --demo     (тільки docs/demo)
        python scripts/demo_shots.py --docs-img (тільки docs/img)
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

ROOT = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("DEMO_SHOTS_PORT", "18800"))
BASE = "http://127.0.0.1:%d" % PORT

# (файл, вкладка) — docs/demo
DEMO_TABS = [
    ("01-overview", "overview"),
    ("02-deals", "tracker"),
    ("03-orders", "mail"),
    ("04-channels", "channels"),
    ("05-catalog", "supply"),
    ("06-plan", "buy"),
    ("07-taobao", "taobao"),
    ("08-inventory", "inventory"),
    ("09-analytics", "stats"),
    ("10-setup", "setup"),
    ("12-plus", "plus"),
]
ALIASES = {
    "overview": "01-overview", "deals": "02-deals", "orders": "03-orders",
    "channels": "04-channels", "catalog": "05-catalog", "plan": "06-plan",
    "taobao": "07-taobao", "inventory": "08-inventory",
    "analytics": "09-analytics", "setup": "10-setup", "plus": "12-plus",
    "pricing": "13-pricing",
}
LANGS = ("uk", "en", "ru")


def jpost(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--docs-img", action="store_true")
    args = ap.parse_args()
    do_demo = args.demo or not args.docs_img
    do_docs = args.docs_img or not args.demo

    data_dir = tempfile.mkdtemp(prefix="gt_shots_")
    env = dict(os.environ, GT_DATA_DIR=data_dir, GT_AUTH="off", GT_NO_BROWSER="1",
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8",
               GT_CLOUD_DIR=os.path.join(data_dir, "cloud"),
               GT_NO_UPDATE="1")
    log = open(os.path.join(data_dir, "srv.log"), "w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env,
                            cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(120):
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
            if do_demo:
                make_demo(b)
            if do_docs:
                make_docs(b)
            b.close()
    finally:
        try:
            proc.terminate(); proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()
    return 0


def _open_tab(page, name):
    page.click("#tab-btn-" + name)
    page.wait_for_timeout(2400)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(400)


def _open_islands(page):
    """Розкриває всі згорнуті блоки налаштувань (set-island), щоб скріншот був повним."""
    try:
        page.evaluate("""() => {
          document.querySelectorAll('.set-island').forEach(p => {
            p.classList.add('set-open');
            const b = p.querySelector('.set-island-body');
            if (b) { b.setAttribute('aria-hidden', 'false'); try { b.inert = false; } catch(e) {} }
            const t = p.querySelector('.set-island-toggle');
            if (t) t.setAttribute('aria-expanded', 'true');
          });
        }""")
        page.wait_for_timeout(500)
    except Exception:
        pass


def _settle(page):
    try:
        page.add_style_tag(content="*{transition:none!important;animation:none!important}")
    except Exception:
        pass


def make_demo(b):
    out_root = ROOT / "docs" / "demo"
    for lang in LANGS:
        ctx = b.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
        page = ctx.new_page()
        page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#tab-btn-overview", timeout=30000)
        page.wait_for_timeout(1200)
        page.evaluate("setLang(%r)" % lang)
        page.wait_for_load_state("load")
        page.wait_for_selector("#tab-btn-overview", timeout=30000)
        page.wait_for_timeout(1200)
        _settle(page)
        # демо-замовлення для вкладки Orders
        try:
            jpost("/api/mail/clear", {})
        except Exception:
            pass
        for _ in range(3):
            try:
                jpost("/api/mail/demo", {"lang": lang})
            except Exception:
                pass
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#tab-btn-overview", timeout=30000)
        page.wait_for_timeout(1500)
        _settle(page)

        out = out_root / lang
        out.mkdir(parents=True, exist_ok=True)
        for stem, tab in DEMO_TABS:
            _open_tab(page, tab)
            page.screenshot(path=str(out / (stem + ".png")))
            print("  %-3s %s" % (lang, stem))
        # 11-appearance — блок теми (розкритий), разом із розміром шрифту
        _open_tab(page, "setup")
        _open_islands(page)
        el = page.query_selector("#themePanel")
        if el:
            box = el.bounding_box()
            el.screenshot(path=str(out / "11-appearance.png"))
            print("  %-3s 11-appearance (element %.0fx%.0f)" % (lang, box["width"], box["height"]))
        # 13-pricing
        page.goto(BASE + "/pricing", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(out / "13-pricing.png"))
        print("  %-3s 13-pricing" % lang)
        # аліаси
        for alias, stem in ALIASES.items():
            src = out / (stem + ".png")
            if src.exists():
                shutil.copyfile(src, out / (alias + ".png"))
        ctx.close()


def make_docs(b):
    """Скріншоти для docs/img (TUTORIAL.md) — українською, 1440px."""
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    jpost("/api/settings/save", {"onboarded": False})
    # 01-onboarding — окремий контекст 1100x760, поки онбординг видимий
    ctx0 = b.new_context(viewport={"width": 1100, "height": 760}, device_scale_factor=1)
    page0 = ctx0.new_page()
    page0.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
    page0.wait_for_selector("#onb", timeout=30000)
    page0.wait_for_timeout(1500)
    _settle(page0)
    page0.screenshot(path=str(out / "01-onboarding.png"))
    ctx0.close()
    jpost("/api/settings/save", {"onboarded": True})
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector("#tab-btn-overview", timeout=30000)
    page.wait_for_timeout(1500)
    _settle(page)
    # 02-overview (верх екрана)
    _open_tab(page, "overview")
    page.screenshot(path=str(out / "02-overview.png"), clip={"x": 0, "y": 0, "width": 1440, "height": 420})
    # 03-deals (як у старому туторіалі — 1440x950)
    _open_tab(page, "tracker")
    page.screenshot(path=str(out / "03-deals.png"), clip={"x": 0, "y": 0, "width": 1440, "height": 950})
    # 04-channels (верх)
    _open_tab(page, "channels")
    page.screenshot(path=str(out / "04-channels.png"), clip={"x": 0, "y": 0, "width": 1440, "height": 480})
    # 05-platform-select — відкритий вибір платформи у формі угоди
    _open_tab(page, "tracker")
    try:
        page.click('[data-act="plPlatToggle"]')
        page.wait_for_timeout(800)
        box = page.evaluate("""() => {
            const p = document.querySelector('#plPlatSel');
            if (!p) return null;
            const r1 = p.getBoundingClientRect();
            const l = p.querySelector('.psel-list');
            const r2 = (l && l.offsetParent) ? l.getBoundingClientRect() : r1;
            const pad = 28;
            const x = Math.max(0, Math.min(r1.left, r2.left) - pad);
            const y = Math.max(0, Math.min(r1.top, r2.top) - pad);
            const w = Math.min(innerWidth, Math.max(r1.right, r2.right) + pad) - x;
            return {x: x, y: y, width: w, height: Math.min(innerHeight, Math.max(r1.bottom, r2.bottom) + pad) - y};
        }""")
        if box and box["width"] > 50:
            page.screenshot(path=str(out / "05-platform-select.png"), clip=box)
    except Exception:
        pass
    # 06-inventory (зліва 60, ширина 1320)
    _open_tab(page, "inventory")
    page.screenshot(path=str(out / "06-inventory.png"), clip={"x": 60, "y": 0, "width": 1320, "height": 420})
    # 07-plan
    _open_tab(page, "buy")
    page.screenshot(path=str(out / "07-plan.png"), clip={"x": 60, "y": 0, "width": 1320, "height": 320})
    # 08-taobao
    _open_tab(page, "taobao")
    page.screenshot(path=str(out / "08-taobao.png"), clip={"x": 60, "y": 0, "width": 1320, "height": 320})
    ctx.close()
    print("  docs/img: 8 files")


if __name__ == "__main__":
    sys.exit(main())