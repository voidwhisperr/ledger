#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Одноразовий/повторюваний поділ ui.py на шаблон + статичні ресурси.

Розкладка:
  ui.py                     — тонкий рендерер (плейсхолдери, бренд-іконка)
  assets/web/index.html     — розмітка
  assets/web/app.css        — стилі
  assets/web/dispatcher.js  — делегування data-act (CSP)
  assets/web/app.js         — основний UI-код
  assets/web/i18n.js        — переклади
  assets/web/registry.js    — реєстр ACTS
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui.py"
WEB = ROOT / "assets" / "web"


def main():
    src = UI.read_text(encoding="utf-8")
    start = src.index('HTML = r"""') + len('HTML = r"""')
    end = src.index('"""', start)
    html = src[start:end]

    WEB.mkdir(parents=True, exist_ok=True)

    # ── CSS (перший <style> — основний) ──
    styles = list(re.finditer(r"<style\b[^>]*>(.*?)</style>", html, re.S))
    assert len(styles) >= 1, "no style block"
    css = styles[0].group(1)
    (WEB / "app.css").write_text(css, encoding="utf-8")

    # ── JS-блоки ──
    scripts = [m for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S)
               if "src=" not in m.group(1)]
    # порядок: 0 lang, 1 pwaEarly, 2 dispatcher, 3 app, 4 i18n, 5 registry
    assert len(scripts) == 6, "unexpected inline script count: %d" % len(scripts)
    names = {2: "dispatcher.js", 3: "app.js", 4: "i18n.js", 5: "registry.js"}
    blocks = {}
    for idx, m in enumerate(scripts):
        blocks[idx] = m
        if idx in names:
            body = m.group(2)
            if idx == 3:
                body = (body.replace("const FEE_CFG = __FEE_CONFIG__;",
                                     "const FEE_CFG = window.__FEE_CONFIG__;")
                            .replace("const GT_PAID = __PAID_MODE__;",
                                     "const GT_PAID = window.__PAID_MODE__;"))
            (WEB / names[idx]).write_text(body, encoding="utf-8")

    # ── нова розмітка: посилання на статичні файли ──
    # Всі правки застосовуємо З КІНЦЯ до початку, інакше зміщення зсуваються
    # після першої ж заміни (CSS стоїть раніше за скрипти).
    edits = [(styles[0].start(), styles[0].end(),
              '<link rel="stylesheet" href="/assets/web/app.css?v=__ASSET_V__">')]
    for idx in (2, 3, 4, 5):
        m = blocks[idx]
        edits.append((m.start(), m.end(),
                      '<script src="/assets/web/%s?v=__ASSET_V__"></script>' % names[idx]))
    out = html
    for a, b, new in sorted(edits, key=lambda e: -e[0]):
        out = out[:a] + new + out[b:]

    # конфіг-скрипт перед dispatcher (app.js читає window.__FEE_CONFIG__)
    cfg = ('<script nonce="__CSP_NONCE__">window.__FEE_CONFIG__=__FEE_JSON__;'
           'window.__PAID_MODE__=__PAID_BOOL__;</script>\n')
    anchor = '<script src="/assets/web/dispatcher.js?v=__ASSET_V__"></script>'
    assert out.count(anchor) == 1
    out = out.replace(anchor, cfg + anchor, 1)

    (WEB / "index.html").write_text(out, encoding="utf-8")

    # ── новий ui.py ──
    new_ui = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML-шаблон дашборда.

Розмітка лежить у assets/web/index.html, стилі й JS — у assets/web/*.css|*.js.
Цей модуль лише підставляє конфіг комісій, мову, режим оплати та бренд-іконку.
Так фронтенд можна редагувати й лінтити окремо від Python-коду.
"""
import base64
from pathlib import Path

_HERE = Path(__file__).resolve().parent
WEB = _HERE / "assets" / "web"
HTML = (WEB / "index.html").read_text(encoding="utf-8")


def _asset_v():
    """Версія для cache-busting: найновіший mtime статичних файлів."""
    try:
        return str(int(max(p.stat().st_mtime for p in WEB.iterdir() if p.is_file())))
    except Exception:
        return "0"


ASSET_V = _asset_v()


def _icon_data_uri(name):
    p = _HERE / "assets" / name
    if not p.is_file():
        return ""
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def render_html(fee_cfg_json, paid=False, lang="en", hosted=False):
    """HTML з підставленими комісіями, мовою та режимом без продажної сторінки."""
    lang = lang if lang in ("uk", "en", "ru") else "en"
    out = (HTML.replace("__FEE_JSON__", fee_cfg_json)
                .replace("__PAID_BOOL__", "true" if paid else "false")
                .replace("__GT_LANG_VALUE__", lang)
                .replace("__ASSET_V__", ASSET_V))
    base_uri = _icon_data_uri("ledger-plus-192.png" if (paid or hosted) else "ledger-192.png")
    if base_uri:
        img = ('<img id="brandMark" src="' + base_uri + '" width="50" height="50" '
               'style="border-radius:14px;flex:none;box-shadow:0 6px 18px rgba(0,0,0,.45)" alt="Ledger">')
        out = out.replace(
            '<img id="brandMark" src="/app-icon-192.png" width="50" height="50" style="border-radius:14px;flex:none;box-shadow:0 6px 18px rgba(0,0,0,.45)" alt="Ledger">',
            img)
    return out
'''
    UI.write_text(new_ui, encoding="utf-8")

    # ── верифікація: витягнутий контент = оригінальні блоки ──
    checks = []
    checks.append(("app.css", (WEB / "app.css").read_text(encoding="utf-8") == css))
    orig_app = blocks[3].group(2).replace("const FEE_CFG = __FEE_CONFIG__;",
                                         "const FEE_CFG = window.__FEE_CONFIG__;") \
                                .replace("const GT_PAID = __PAID_MODE__;",
                                         "const GT_PAID = window.__PAID_MODE__;")
    checks.append(("app.js", (WEB / "app.js").read_text(encoding="utf-8") == orig_app))
    for idx, nm in ((2, "dispatcher.js"), (4, "i18n.js"), (5, "registry.js")):
        checks.append((nm, (WEB / nm).read_text(encoding="utf-8") == blocks[idx].group(2)))
    checks.append(("index.html має config-скрипт", "window.__FEE_CONFIG__=__FEE_JSON__" in out))
    checks.append(("index.html не має inline обробників", not re.search(r"(?<![\w.$-])on[a-z]{2,12}=", out)))
    checks.append(("рівно 4 зовнішні web-скрипти", out.count('/assets/web/' ) - out.count('.css') >= 4))
    checks.append(("inline <script> лишилось 3 (lang, pwa, config)", out.count('<script nonce=') == 3))
    checks.append(("немає <script> з тілом", not re.search(r"<script nonce=\"__CSP_NONCE__\">(?!window\.__GT_LANG__|window\.__pwaEarly|window\.__FEE_CONFIG__)", out)))
    for name, ok in checks:
        print(("  OK   " if ok else "  FAIL ") + name)
    if not all(ok for _, ok in checks):
        return 1
    print()
    print("ui.py: %d рядків -> %d" % (len(src.splitlines()), len(new_ui.splitlines())))
    print("assets/web:", ", ".join(sorted(p.name for p in WEB.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main())