#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tokenise assets/web/app.css: snap spacing, type and radii onto one scale.

Dry run by default; --write applies the change. The mapping is deliberately
conservative (max 1-2px shift) so the visual rhythm tightens without a redesign.
"""
import argparse
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "assets" / "web" / "app.css"

TOKENS = """
  /* design scale: single source of truth for rhythm, type and corners */
  --sp-0:2px; --sp-1:4px; --sp-2:6px; --sp-3:8px; --sp-4:10px;
  --sp-5:12px; --sp-6:14px; --sp-7:16px; --sp-8:20px; --sp-9:24px; --sp-10:32px;
  --fs-2xs:10px; --fs-xs:11px; --fs-sm:12px; --fs-md:13px; --fs-base:14px;
  --fs-lg:16px; --fs-xl:20px; --fs-2xl:24px;
  --r-xs:4px; --r-sm:6px; --r-md:8px; --r-lg:12px; --r-xl:16px; --r-pill:999px;
"""

SPACE = {
    "2px": "--sp-0", "3px": "--sp-1", "4px": "--sp-1", "5px": "--sp-1",
    "6px": "--sp-2", "7px": "--sp-3", "8px": "--sp-3", "9px": "--sp-4",
    "10px": "--sp-4", "11px": "--sp-5", "12px": "--sp-5", "13px": "--sp-5",
    "14px": "--sp-6", "15px": "--sp-7", "16px": "--sp-7", "18px": "--sp-8",
    "20px": "--sp-8", "22px": "--sp-9", "24px": "--sp-9",
}

TYPE = {
    "8.5px": "--fs-2xs", "9px": "--fs-2xs", "9.5px": "--fs-2xs",
    "10px": "--fs-2xs", "10.5px": "--fs-2xs",
    "11px": "--fs-xs", "11.5px": "--fs-xs",
    "12px": "--fs-sm", "12.5px": "--fs-sm",
    "13px": "--fs-md",
    "14px": "--fs-base", "15px": "--fs-base",
    "16px": "--fs-lg", "18px": "--fs-lg",
    "20px": "--fs-xl", "22px": "--fs-xl",
    "24px": "--fs-2xl",
}

# rem values are deliberately NOT converted: html{font-size:calc(16.5px*var(--fs))},
# so 1rem is 16.5px, not 16px, and snapping them to px tokens shifts the whole
# header/logo geometry. They keep scaling with the A-/A+ control instead.

RADII = {
    "2px": "--r-xs", "3px": "--r-xs", "4px": "--r-xs",
    "6px": "--r-sm", "7px": "--r-sm", "8px": "--r-sm", "9px": "--r-md",
    "10px": "--r-md", "11px": "--r-md", "12px": "--r-lg", "13px": "--r-lg",
    "14px": "--r-lg", "16px": "--r-xl", "18px": "--r-xl", "20px": "--r-xl",
    "999px": "--r-pill", "9999px": "--r-pill",
}

COLORS = {
    "#0d1017": "--bg", "#11151e": "--bg2", "#151a24": "--card", "#1b2130": "--card2",
    "#28303f": "--brd", "#e9ebf2": "--tx", "#8b95a9": "--mu",
    "#08090a": "--bg", "#0b0c0e": "--bg", "#111214": "--card2", "#1d1f23": "--brd",
    "#15161a": "--card2", "#131417": "--card2", "#edeef0": "--tx", "#262a30": "--brd",
}

SPACE_PROPS = ("padding", "margin", "gap", "row-gap", "column-gap")
TYPE_PROPS = ("font-size",)
RADIUS_PROPS = ("border-radius",)
COLOR_PROPS = ("color", "background", "background-color", "border", "border-color",
               "border-top", "border-right", "border-bottom", "border-left",
               "border-top-color", "border-right-color", "border-bottom-color",
               "border-left-color", "outline-color", "fill", "stroke")

DECL = re.compile(r"(?P<prefix>(?<![\w-])(?P<prop>[a-z-]+)\s*:\s*)(?P<val>[^;{}]+)")


def snap(value: str, table: dict) -> str:
    out = value
    for literal, token in table.items():
        if re.search(r"(?<![\w.])%s(?![\w.%%])" % re.escape(literal), out, re.I):
            out = re.sub(r"(?<![\w.])%s(?![\w.%%])" % re.escape(literal),
                         "var(%s)" % token, out, flags=re.I)
    return out


BLOCK = re.compile(r"([^{}]*)\{([^{}]*)\}")

# Header, logo and h1 geometry is load-bearing: the brand mark is a fixed 50px
# <img> next to a two-line title. Snapping their padding or type shifts the mark
# by a pixel or two and makes it look cropped, so those rules keep their
# hand-tuned values.
SKIP_SELECTOR = re.compile(
    r"(^|[\s,>~+])(header|\.logo|\.logo-i|h1)([\s,>~+.:#\[]|$)", re.I)


def convert(text: str) -> tuple[str, Counter]:
    """Rewrite declarations only: selectors (incl. [style*="..."] ) stay intact."""
    stats = Counter()

    def repl(m):
        prop = m.group("prop").lower()
        val = m.group("val").strip()
        if prop.startswith("--") or "var(" in val:
            return m.group(0)
        if "calc(" in val or "clamp(" in val:
            return m.group(0)
        important = ""
        if val.endswith("!important"):
            important = "!important"
            val = val[: -len("!important")].strip()
        if val in ("inherit", "0", "auto", "none"):
            return m.group(0)
        if '"' in val or "'" in val:
            return m.group(0)
        new = val
        if prop in SPACE_PROPS:
            new = snap(val, SPACE)
        elif prop in TYPE_PROPS:
            new = snap(val, TYPE)
        elif prop in RADIUS_PROPS:
            new = snap(val, RADII)
        elif prop in COLOR_PROPS:
            new = snap(val, COLORS)
        if new != val:
            stats[prop] += 1
            return m.group("prefix") + new + important
        return m.group(0)

    def block(m):
        prelude, body = m.group(1), m.group(2)
        if SKIP_SELECTOR.search(prelude):
            return m.group(0)
        return prelude + "{" + DECL.sub(repl, body) + "}"

    out = BLOCK.sub(block, text)
    return out, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    text = CSS.read_text(encoding="utf-8")
    body, stats = convert(text)
    if "--sp-0:2px" not in body:
        body = re.sub(r"(:root\{\n\s+--fs:1;\n)", r"\1" + TOKENS, body, count=1)

    # Guard: layout-critical rules must survive byte-identical. A 1px drift here
    # is what made the 50px brand mark look cropped in the first attempt.
    for sel in (r"body\{", r"header\{", r"\.logo\{", r"h1\{"):
        before = re.search(sel + r"[^}]*\}", text)
        after = re.search(sel + r"[^}]*\}", body)
        if before and after and before.group(0) != after.group(0):
            raise SystemExit("refusing to write: rule %r changed:\n  %s\n  %s"
                             % (sel, before.group(0)[:120], after.group(0)[:120]))

    print("declarations rewritten by property:", dict(stats))
    print("bytes:", len(text), "->", len(body))
    if args.write:
        CSS.write_text(body, encoding="utf-8")
        print("written:", CSS)
    else:
        print("dry run (use --write)")


if __name__ == "__main__":
    main()
