#!/usr/bin/env python3
"""Report i18n key overrides in ui.py (layered Object.assign is intentional)."""
import re, sys, collections

PATH = sys.argv[1] if len(sys.argv) > 1 else "assets/web/app-20-lang.js"
src = open(PATH, encoding="utf-8").read()
n = len(src)
QUOTES = "'\"" + chr(96)

def string(i):
    q = src[i]; j = i + 1; buf = []
    while j < n:
        c = src[j]
        if c == "\\":
            buf.append(src[j + 1:j + 2]); j += 2; continue
        if c == q:
            return "".join(buf), j + 1
        buf.append(c); j += 1
    return None, n

def skip(i):
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1; continue
        if c == "/" and src[i + 1:i + 2] == "/":
            while i < n and src[i] != "\n": i += 1
            continue
        if c == "/" and src[i + 1:i + 2] == "*":
            i += 2
            while i < n and src[i:i + 2] != "*/": i += 1
            i += 2; continue
        break
    return i

def matching(open_idx):
    depth = 0; i = open_idx
    while i < n:
        c = src[i]
        if c in QUOTES:
            _, i = string(i); continue
        if c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return i
        i += 1
    return -1

def pairs(start, end):
    out = []; i = start; depth = 0
    while i < end:
        c = src[i]
        if c in QUOTES:
            key, j = string(i)
            if key is None: break
            k = skip(j)
            if k < end and src[k] == ":":
                v = skip(k + 1)
                if v < end and src[v] in QUOTES:
                    val, e = string(v)
                    if val is not None and depth == 0:
                        out.append(key)
                    i = e; continue
            i = j; continue
        if c == "{": depth += 1
        elif c == "}": depth -= 1
        i += 1
    return out

blocks = []
m = re.search(r"const I18N\s*=\s*\{", src)
if m:
    outer_open = src.index("{", m.start())
    outer_close = matching(outer_open)
    for lang in ("uk", "en", "ru"):
        mm = re.search(r"\b" + lang + r"\s*:\s*\{", src[outer_open:outer_close])
        if mm:
            ob = outer_open + mm.end() - 1
            cb = matching(ob)
            blocks.append(("I18N." + lang, ob, cb))
for am in re.finditer(r"Object\.assign\(\s*I18N\.(uk|en|ru)\s*,\s*\{", src):
    ob = src.index("{", am.end() - 1)
    cb = matching(ob)
    blocks.append(("assign." + am.group(1), ob, cb))

per_lang = collections.defaultdict(list)
same = {}
for tag, ob, cb in blocks:
    keys = pairs(ob + 1, cb)
    per_lang[tag.split(".")[-1]].extend(keys)
    dup = [k for k, c in collections.Counter(keys).items() if c > 1]
    if dup:
        same[tag] = dup

print("layers:", len(blocks))
print("same-layer duplicates:", sum(len(v) for v in same.values()))
for tag, dup in same.items():
    print("  ", tag, dup[:12])
print("cross-layer overrides (last wins):", sum(
    1 for lang, keys in per_lang.items()
    for c in collections.Counter(keys).values() if c > 1))
sys.exit(1 if same else 0)