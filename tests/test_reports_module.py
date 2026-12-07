#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ledger_reports: чисті хелпери (числа, дати, CSV, JSON) після виносу з моноліту."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["GT_DATA_DIR"] = tempfile.mkdtemp(prefix="gt_rep_")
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


check("bind виконано", G.ledger_reports._NS.get("bound") is True)
check("_fnum: число", G._fnum("12.5", "f") == 12.5)
check("_fnum: порожнє -> default", G._fnum("", "f") == 0.0)
try:
    G._fnum("abc", "f")
    check("_fnum: сміття -> ValueError", False)
except ValueError:
    check("_fnum: сміття -> ValueError", True)
check("_is_date: ISO", G._is_date("2026-12-03") is True)
check("_is_date: невірний місяць", G._is_date("2026-13-01") is False)
check("_is_date: порожнє", G._is_date("") is False)
check("_csv_cell: формула екранується", G._csv_cell("=1+1") == "'=1+1", G._csv_cell("=1+1"))
check("_csv_cell: звичайний текст", G._csv_cell("a,b") == "a,b", G._csv_cell("a,b"))
check("_json_safe: NaN -> 0.0", G._json_safe(float("nan")) == 0.0)
check("_json_safe: dict обмежується", isinstance(G._json_safe({"k": 1}), dict))
check("_id_sort_key: числовий id", G._id_sort_key({"id": "12345"}) == 12345, G._id_sort_key({"id": "12345"}))
check("_id_sort_key: сміття -> 0", G._id_sort_key({"id": "ed-12345"}) == 0, G._id_sort_key({"id": "ed-12345"}))

print()
print("REPORTS MODULE RESULT: %d/%d" % (ok, ok + fail))
raise SystemExit(0 if fail == 0 else 1)
