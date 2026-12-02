#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert simple static inline handlers of one template section into
data-act attributes.

  python scripts/csp/convert.py --section overview
  python scripts/csp/convert.py --section overview --dry
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csplib as L

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui.py"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", required=True)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default="", help="comma separated acts to convert")
    args = ap.parse_args()

    src = UI.read_text(encoding="utf-8")
    html, start, blocks = L.load(src)
    hs = L.find_handlers(html, src, start, blocks)
    bounds = L.section_bounds(html, blocks)
    only = {s.strip() for s in args.only.split(",") if s.strip()}

    sel = [h for h in hs if not h["dynamic"] and L.section_of(h["pos"], bounds) == args.section]
    edits, skipped = [], []
    for h in sel:
        r = L.convert_simple(h)
        if not r:
            skipped.append(h); continue
        name, vals = r
        if only and name not in only:
            skipped.append(h); continue
        payload = json.dumps(vals, ensure_ascii=False)
        if "'" in payload:
            raise SystemExit("single quote in payload for %s: %r" % (name, payload))
        new = '%s="%s"' % (L.CLICK_ATTR[h["ev"]], name)
        if vals:
            new += " data-args='%s'" % payload
        edits.append((start + h["pos"], start + h["pos"] + len(h["raw"]), new, h, name))

    out = src
    for a, b, new, h, name in sorted(edits, key=lambda e: -e[0]):
        out = out[:a] + new + out[b:]

    print("section %-10s handlers=%d converted=%d skipped=%d" % (args.section, len(sel), len(edits), len(skipped)))
    for h in skipped:
        print("  skip %5d %-9s %s" % (h["line"], h["attr"], h["body"][:90]))
    if args.dry:
        for e in edits[:8]:
            print("  would:", e[3]["body"][:60], "->", e[2][:90])
        return
    UI.write_text(out, encoding="utf-8")
    print("ui.py updated")


if __name__ == "__main__":
    main()
