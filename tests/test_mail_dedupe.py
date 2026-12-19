#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Черга замовлень з пошти: те саме замовлення (один orderId) не має
з'являтися двічі, навіть якщо прийшло кілька листів різного типу.

Кейс 19.12.2026: Eldorado надіслав «New Order» і «Your order needs a reply»
для одного замовлення bf2ac640… — у Ledger було дві картки.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("MAILDEDUP_TEST_PORT", "18784"))
BASE = "http://127.0.0.1:%d" % PORT


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return json.loads(r.read().decode())


def main():
    d = tempfile.mkdtemp(prefix="gt_maildedup_")
    oid = "bf2ac640-9b47-4d07-70c3-08df5cee5dbc"
    items = [
        {"id": "mid:new-order-1", "ts": 1797661332, "platform": "Eldorado",
         "kind": "order", "subject": "New Order", "orderId": oid,
         "price": 4.99, "game": "Project SEKAI", "status": "new"},
        {"id": "mid:needs-reply-2", "ts": 1797662559, "platform": "Eldorado",
         "kind": "order", "subject": "Your order needs a reply", "orderId": oid,
         "price": 4.99, "game": "Project SEKAI", "status": "new"},
    ]
    Path(d, ".gt_mail_queue.json").write_text(json.dumps(items), encoding="utf-8")
    env = dict(os.environ, GT_DATA_DIR=d, GT_AUTH="off", GT_NO_BROWSER="1",
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8")
    log = open(os.path.join(d, "srv.log"), "w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(ROOT / "game_tracker.py")], env=env,
                            cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    ok = fail = 0

    def check(name, cond, info=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  OK   " + name)
        else:
            fail += 1
            print("  FAIL " + name + "  " + str(info)[:200])

    try:
        up = False
        for _ in range(90):
            try:
                get("/api/health")
                up = True
                break
            except Exception:
                time.sleep(0.5)
        check("сервер піднявся", up)
        q = get("/api/mail/queue")
        rows = [x for x in (q.get("items") or q.get("queue") or []) if str(x.get("orderId")) == oid]
        check("у черзі 1 картка на замовлення", len(rows) == 1, rows)
        check("лишилась перша картка (New Order)",
              rows and rows[0].get("id") == "mid:new-order-1", rows)
        kept = json.loads(Path(d, ".gt_mail_queue.json").read_text(encoding="utf-8"))
        check("файл черги теж без дубля", len(kept) == 1, kept)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()

    print()
    print("MAILDEDUP RESULT: %d/%d" % (ok, ok + fail))
    raise SystemExit(0 if fail == 0 else 1)


if __name__ == "__main__":
    main()
