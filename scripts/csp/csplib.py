#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared helpers for the CSP tooling.

Після поділу ui.py (2026-12-03) розмітка лежить у assets/web/index.html,
а JS — в assets/web/*.js. `load()` повертає об'єднаний текст (шаблон + JS),
щоб інвентар/лінт бачили і статичні, і динамічні (з JS-рядків) обробники.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "assets" / "web"
TPL = WEB / "index.html"
START = 'HTML = r"""'

SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.S | re.I)
ATTR_RE = re.compile(r"""(?<![\w.$-])on([a-z]{2,12})=("([^"]*)"|'([^']*)'|([^\s>"']+))""")
TAB_RE = re.compile(r'<div id="tab-([a-z]+)"')
CLICK_ATTR = {"click": "data-act", "change": "data-change", "input": "data-input",
              "keydown": "data-keydown", "blur": "data-blur"}

# (start, end, path, text) для шаблону і кожного JS-файлу
RANGES = []
TPL_LEN = 0


def load(src=None):
    """Return (html, start, blocks). html = шаблон + усі assets/web/*.js.

    src ігнорується (лишився для сумісності зі старими викликами).
    """
    global RANGES, TPL_LEN
    if not TPL.is_file():
        raise FileNotFoundError("assets/web/index.html відсутній")
    tpl = TPL.read_text(encoding="utf-8")
    RANGES = [(0, len(tpl), str(TPL), tpl)]
    TPL_LEN = len(tpl)
    html = tpl
    for p in sorted(WEB.glob("*.js")):
        txt = "\n" + p.read_text(encoding="utf-8")
        RANGES.append((len(html), len(html) + len(txt), str(p), txt))
        html += txt
    blocks = [(TPL_LEN, len(html))] if len(html) > TPL_LEN else []
    return html, 0, blocks


def locate(pos):
    """(path, line) для позиції в об'єднаному тексті."""
    for a, b, path, text in RANGES:
        if a <= pos < b:
            return path, text.count("\n", 0, pos - a) + 1
    return "?", 0


def in_blocks(pos, blocks):
    for a, b in blocks:
        if a <= pos < b:
            return True
    return False


def find_handlers(html, src=None, start=0, blocks=()):
    out = []
    for m in ATTR_RE.finditer(html):
        body = m.group(3)
        if body is None:
            body = m.group(4) if m.group(4) is not None else m.group(5)
        pos = m.start()
        lt = html.rfind("<", 0, pos)
        tagtxt = html[lt:pos]
        tm = re.match(r"<\s*([A-Za-z][\w-]*)", tagtxt)
        hint = ""
        for pat in (r'id="([^"]*)"', r'class="([^"]*)"', r'data-i18n="([^"]*)"'):
            hm = re.search(pat, tagtxt)
            if hm:
                hint += (" " if hint else "") + hm.group(1)[:40]
        path, line = locate(pos)
        out.append({
            "attr": "on" + m.group(1).lower(),
            "ev": m.group(1).lower(),
            "body": body,
            "pos": pos,
            "line": line,
            "file": path,
            "tag": (tm.group(1).lower() if tm else "?"),
            "hint": hint,
            "dynamic": in_blocks(pos, blocks),
            "raw": m.group(0),
        })
    return out


def section_bounds(html, blocks):
    """Ordered (name, start, end) regions of the markup template."""
    tabs = [(m.group(1), m.start()) for m in TAB_RE.finditer(html[:TPL_LEN])]
    bounds = []
    first_tab = tabs[0][1] if tabs else TPL_LEN
    bounds.append(("head", 0, first_tab))
    for i, (name, pos) in enumerate(tabs):
        end = tabs[i + 1][1] if i + 1 < len(tabs) else TPL_LEN
        bounds.append((name, pos, end))
    bounds.append(("cmdk", TPL_LEN, len(html)))
    return bounds


def section_of(pos, bounds):
    for name, a, b in bounds:
        if a <= pos < b:
            return name
    return "?"


CALL_RE = re.compile(r"^([A-Za-z_$][\w$]*)\s*\((.*)\)$", re.S)
STR1 = re.compile(r"^'([^'\\]*)'$")
STR2 = re.compile(r'^"([^"\\]*)"$')
NUM = re.compile(r"^-?\d+(?:\.\d+)?$")


def split_top(s, sep=","):
    out, depth, q, cur = [], 0, None, []
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(s):
                cur.append(s[i + 1]); i += 2; continue
            elif ch == q:
                q = None
        else:
            if ch in "\"'`":
                q = ch; cur.append(ch)
            elif ch in "([{":
                depth += 1; cur.append(ch)
            elif ch in ")]}":
                depth -= 1; cur.append(ch)
            elif ch == sep and depth == 0:
                out.append("".join(cur)); cur = []
            else:
                cur.append(ch)
        i += 1
    out.append("".join(cur))
    return [x.strip() for x in out]


def statement_list(body):
    return [x for x in split_top(body, ";") if x]


def classify(body):
    stmts = statement_list(body)
    calls = []
    for s in stmts:
        m = CALL_RE.match(s)
        if not m:
            return "complex", []
        calls.append([m.group(1), m.group(2).strip()])
    return ("call" if len(calls) == 1 else "calls"), calls


def conv_arg(a):
    a = a.strip()
    if a == "this":
        return "@el"
    if a in ("event", "e"):
        return "@event"
    if a == "this.value":
        return "@value"
    if a == "this.checked":
        return "@checked"
    if a in ("true", "false", "null"):
        return {"true": True, "false": False, "null": None}[a]
    if NUM.match(a):
        return float(a) if "." in a else int(a)
    m = STR1.match(a) or STR2.match(a)
    if m:
        return m.group(1)
    raise ValueError(a)


def render_arg(v):
    tok = {"@el": "this", "@event": "event", "@value": "this.value", "@checked": "this.checked"}
    if isinstance(v, str):
        if v in tok:
            return tok[v]
        return "'" + v + "'"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if v is None:
        return "null"
    return repr(v)


def convert_simple(h):
    """Return (name, args) for a plain single call with safe literal args, else None."""
    body = h["body"].strip()
    if h["dynamic"] or h["ev"] not in CLICK_ATTR:
        return None
    if any(t in body for t in ("${", "+'", "'+", "\\\\", "`", "<", ">")):
        return None
    kind, calls = classify(body)
    if kind != "call":
        return None
    name, raw_args = calls[0]
    try:
        args = [conv_arg(a) for a in split_top(raw_args)] if raw_args else []
    except ValueError:
        return None
    rebuilt = name + "(" + ", ".join(render_arg(v) for v in args) + ")"
    if re.sub(r"\s+", "", rebuilt) != re.sub(r"\s+", "", body):
        return None
    return name, args
