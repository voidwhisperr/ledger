#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Перевіряє, що застосунок віддає АКТУАЛЬНІ іконки/лого з assets/.

Запуск: python tests/test_icons.py
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("ICON_TEST_PORT", "18801"))
BASE = "http://127.0.0.1:%d" % PORT
ASSETS = ROOT / "assets"

# URL -> файл в assets/ (безкоштовний бренд = ledger-*)
EXPECT = {
    "/app-icon.svg": "ledger.svg",
    "/app-icon-32.png": "ledger-32.png",
    "/app-icon-180.png": "ledger-180.png",
    "/app-icon-192.png": "ledger-192.png",
    "/app-icon-512.png": "ledger-512.png",
    "/app-icon-maskable-192-v6.png": "ledger-maskable-192.png",
    "/app-icon-maskable-512-v6.png": "ledger-maskable-512.png",
    "/favicon.ico": "ledger.ico",
    "/favicon-v5.ico": "ledger.ico",
    "/favicon-32-v5.png": "ledger-32.png",
    "/favicon-32.png": "ledger-32.png",
    "/apple-touch-icon.png": "ledger-180.png",
    "/apple-touch-icon-precomposed.png": "ledger-180.png",
    "/icon-192.png": "ledger-192.png",
    "/icon-512.png": "ledger-512.png",
    "/ledger-192.png": "ledger-192.png",
    "/ledger-512.png": "ledger-512.png",
    "/ledger-32.png": "ledger-32.png",
    "/ledger-touch.png": "ledger-180.png",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    d = tempfile.mkdtemp(prefix="gt_icons_")
    env = dict(os.environ, GT_DATA_DIR=d, GT_AUTH="off", GT_NO_BROWSER="1",
               GT_PORT=str(PORT), GT_BIND="127.0.0.1", PYTHONIOENCODING="utf-8",
               GT_CLOUD_DIR=os.path.join(d, "cloud"))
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
        for _ in range(90):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        for url, fname in EXPECT.items():
            want = sha((ASSETS / fname).read_bytes())
            try:
                with urllib.request.urlopen(BASE + url, timeout=10) as r:
                    got = sha(r.read())
                    ct = r.headers.get("Content-Type") or ""
            except Exception as e:
                check("%s -> %s" % (url, fname), False, e)
                continue
            check("%s == assets/%s" % (url, fname), got == want, "hash mismatch (served %s)" % ct)

        # manifest посилається лише на наявні файли
        with urllib.request.urlopen(BASE + "/manifest.json", timeout=10) as r:
            man = json.loads(r.read().decode())
        missing = []
        for ic in man.get("icons") or []:
            src = ic.get("src") or ""
            try:
                with urllib.request.urlopen(BASE + src, timeout=10) as r:
                    r.read(64)
            except Exception:
                missing.append(src)
        check("manifest: усі іконки віддаються", not missing, missing)

        # усі іконки, на які посилається UI, існують
        html = urllib.request.urlopen(BASE + "/", timeout=10).read().decode("utf-8", "replace")
        import re
        refs = set(re.findall(r'href="(/[^"]*\.(?:png|ico|svg))"', html))
        refs |= set(re.findall(r'src="(/[^"]*\.(?:png|ico|svg))"', html))
        bad = []
        for ref in sorted(refs):
            if ref.startswith("/docs/"):
                continue
            try:
                with urllib.request.urlopen(BASE + ref, timeout=10) as r:
                    r.read(64)
            except Exception:
                bad.append(ref)
        check("UI: усі посилання на іконки живі (%d)" % len(refs), not bad, bad[:5])
    finally:
        try:
            proc.terminate(); proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log.close()
    print()
    print("ICONS RESULT: %d/%d" % (ok, ok + fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
