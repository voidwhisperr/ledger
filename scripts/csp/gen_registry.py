#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenerate the ACTS registry from data-act attributes found in ui.py.

Names that have no definition in ui.py are reported (exit 1).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui.py"
START_MARK = "/* CSP:ACTS-START"
END_MARK = "/* CSP:ACTS-END */"

USE_RE = re.compile(r'data-(?:act|change|input|keydown|blur|submit)="([A-Za-z_$][\w$]*)"')
ACTATTR_RE = re.compile('actAttr\\(\\s*["\']([A-Za-z_$][\\w$]*)["\']')


def defined(name, src):
    """'bare' for top-level declarations, 'window' when exposed via window.X."""
    bare = [
        r"^(?:async\s+)?function\s+" + re.escape(name) + r"\s*\(",
        r"^(?:const|let|var)\s+" + re.escape(name) + r"\s*=",
    ]
    if any(re.search(p, src, re.M) for p in bare):
        return "bare"
    if re.search(r"^\s*window\." + re.escape(name) + r"\s*=", src, re.M):
        return "window"
    return ""


def main():
    src = UI.read_text(encoding="utf-8")
    names = set(USE_RE.findall(src)) | set(ACTATTR_RE.findall(src))
    kinds = {n: defined(n, src) for n in names}
    missing = sorted(n for n in names if not kinds[n])
    ok = sorted(n for n in names if kinds[n])
    body = "/* CSP:ACTS-START — генерує scripts/csp/gen_registry.py; не редагувати вручну */\n"
    body += "Object.assign(ACTS, {\n"
    for i, n in enumerate(ok):
        if kinds[n] == "bare":
            entry = n
        else:
            entry = n + ": function(){ return window." + n + " && window." + n + ".apply(this, arguments); }"
        body += "  " + entry + ("," if i + 1 < len(ok) else "") + "\n"
    body += "});\n"
    body += END_MARK
    a = src.index(START_MARK)
    b = src.index(END_MARK) + len(END_MARK)
    out = src[:a] + body + src[b:]
    if out != src:
        UI.write_text(out, encoding="utf-8")
    print("acts=%d registry=%d missing=%d" % (len(names), len(ok), len(missing)))
    if missing:
        print("MISSING (no definition):", missing)
        sys.exit(1)


if __name__ == "__main__":
    main()
