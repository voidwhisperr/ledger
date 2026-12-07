#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CSP lint: не дає inline-обробникам повернутися.

Перевіряє:
  1. assets/web/index.html + assets/web/*.js — 0 inline on*-атрибутів;
  2. усі data-act/data-change/... імена мають визначення (ACTS-реєстр);
  3. усі inline <script> у шаблонах мають nonce="__CSP_NONCE__";
  4. у CSP немає script-src unsafe-inline.

Запуск: python scripts/csp/lint_csp.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csplib as L

ROOT = Path(__file__).resolve().parents[2]
errors = []


def check(name, cond, detail=""):
    if cond:
        print("  OK   " + name)
    else:
        errors.append(name)
        print("  FAIL " + name + "  " + str(detail)[:200])


def scan_inline_handlers(path, text, label):
    hits = L.ATTR_RE.findall(text)
    check("%s: 0 inline on*-атрибутів" % label, not hits, [h[0] for h in hits[:5]])


def scan_scripts(text, label):
    """Кожен inline <script> мусить мати nonce-плейсхолдер."""
    bad = []
    for m in re.finditer(r"<script\b([^>]*)>", text, re.I):
        attrs = m.group(1)
        if "src=" in attrs:
            continue
        if "__CSP_NONCE__" not in attrs:
            bad.append(m.group(0)[:60])
    check("%s: inline <script> має nonce" % label, not bad, bad[:3])


def main():
    gt = (ROOT / "game_tracker.py").read_text(encoding="utf-8")
    template = (L.WEB / "index.html").read_text(encoding="utf-8")
    js_files = sorted(L.WEB.glob("*.js"))
    js_all = "\n".join(p.read_text(encoding="utf-8") for p in js_files)

    html, start, blocks = L.load()
    handlers = L.find_handlers(html, None, 0, blocks)
    check("assets/web: 0 inline on*-атрибутів", not handlers,
          [(h["file"], h["line"], h["attr"]) for h in handlers[:5]])
    scan_scripts(template, "index.html")
    check("assets/web: JS-модулі (%d)" % len(js_files), len(js_files) >= 4)

    # реєстр дій
    names = set(re.findall(r'data-(?:act|change|input|keydown|blur)="([A-Za-z_$][\w$]*)"', template + "\n" + js_all))
    names |= set(re.findall('actAttr\\(\\s*["\']([A-Za-z_$][\\w$]*)["\']', js_all))
    missing = []
    for n in sorted(names):
        pats = [r"^(?:async\s+)?function\s+" + re.escape(n) + r"\s*\(",
                r"^(?:const|let|var)\s+" + re.escape(n) + r"\s*=",
                r"^\s*window\." + re.escape(n) + r"\s*="]
        if not any(re.search(p, js_all, re.M) for p in pats):
            missing.append(n)
    check("усі data-act мають обробник (%d)" % len(names), not missing, missing[:5])

    # CSP-політика
    m = re.search(r"_CSP_TEMPLATE = \((.*?)\n\)", gt, re.S)
    template = m.group(1) if m else ""
    script_src = [ln for ln in template.split("\n") if "script-src" in ln]
    check("CSP: script-src без unsafe-inline",
          bool(script_src) and "unsafe-inline" not in script_src[0], script_src)
    check("CSP: script-src має nonce-плейсхолдер", "{nonce}" in (script_src[0] if script_src else ""),
          script_src)
    check("CSP: _csp_header підставляє 'nonce-'", "'nonce-%s'" in gt or '"nonce-%s"' in gt, "")
    check("CSP: style-src лишає unsafe-inline",
          "style-src" in template and "unsafe-inline" in template.split("style-src")[1][:80])

    # сторінка входу
    scan_inline_handlers("game_tracker.py", gt, "game_tracker.py")
    m2 = re.search(r'LOGIN_HTML = """(.*?)"""', gt, re.S)
    if m2:
        scan_scripts(m2.group(1), "LOGIN_HTML")

    # статичні docs-сторінки, які віддає сервер
    for f in (ROOT / "docs").rglob("*.html"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if "<script" not in t and not L.ATTR_RE.search(t):
            continue
        scan_inline_handlers(str(f), t, f.name)
        scan_scripts(t, f.name)

    print()
    if errors:
        print("LINT FAILED:", len(errors))
        return 1
    print("LINT OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
