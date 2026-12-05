#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пінить версії та хеші вендорних JS-бібліотек (регресія після аудиту 2026-12-03).

Оновлення бібліотеки = свідома дія: замініть файл, оновіть SHA256 нижче і
`THIRD-PARTY-NOTICES.md`. Тест не дає тихо підмінити файл або відкотити
виправлену версію (SheetJS 0.18.5 мав CVE-2023-30533 / CVE-2024-22363).
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

# Очікувані артефакти (оновлюйте разом із THIRD-PARTY-NOTICES.md)
PINNED = {
    "xlsx.full.min.js": "cc015130aa8521e7f088f88898eba949ccdcbfb38df0bd129b44b7273c3a6f41",
    "chart.umd.min.js": "81ffafe13c37e1b25793b020d446f4d9739b949dadb7f9f79d709a0cad781c2f",
}

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


for name, want in PINNED.items():
    p = ASSETS / name
    check("%s існує" % name, p.is_file())
    if not p.is_file():
        continue
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    check("%s: SHA-256 збігається з піном" % name, got == want, got)

xlsx = ASSETS / "xlsx.full.min.js"
if xlsx.is_file():
    text = xlsx.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'version="0\.(\d+)\.(\d+)"', text)
    ver = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    check("SheetJS >= 0.20 (CVE-2023-30533, CVE-2024-22363 виправлені)",
          ver >= (20, 0), m.group(0) if m else "version not found")

print()
print("ASSETS RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
