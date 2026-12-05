#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2FA recovery codes: генерація не падає (раніше був NameError на _secrets)."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["GT_DATA_DIR"] = tempfile.mkdtemp(prefix="gt_rec_")
os.environ["GT_AUTH"] = "off"
sys.path.insert(0, str(ROOT))
import game_tracker as G

ok = fail = 0


def check(name, cond, info=""):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   " + name)
    else:
        fail += 1
        print("  FAIL " + name + "  " + str(info)[:200])


try:
    codes = G._recovery_generate(3)
    check("_recovery_generate не падає", isinstance(codes, list) and len(codes) == 3, codes)
    check("формат XXXX-XXXX",
          all(len(c) == 9 and c[4] == "-" and all(ch.isalnum() for ch in c.replace("-", ""))
              for c in codes), codes)
    st = G._read_json(G.SETTINGS_FILE, {}) or {}
    sec = G._read_json(G.SECRETS_FILE, {}) or {}
    rec = sec.get("totp_recovery")
    check("хеші збережено у .gt_secrets.json", isinstance(rec, list) and len(rec) == 3, rec)
    check("зберігаються лише хеші (64 hex)",
          all(isinstance(h, str) and len(h) == 64 for h in (rec or [])), (rec or [])[:1])
    check("коди унікальні", len(set(codes)) == 3, codes)
except Exception as e:
    check("_recovery_generate", False, repr(e))

print()
print("RECOVERY RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
