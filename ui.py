#!/usr/bin/env python3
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
