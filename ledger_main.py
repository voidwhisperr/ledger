#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входу: сервер, потоки, оновлення. Витягнуто з game_tracker.py."""
import sys
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets


def _G():
    """Модуль game_tracker.py (живий стан застосунку)."""
    mod = sys.modules.get("game_tracker")
    if mod is not None:
        return mod
    mod = sys.modules.get("__main__")
    if mod is not None and getattr(mod, "APP_VERSION", None):
        return mod
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", "") or ""
        if f.endswith("game_tracker.py"):
            return m
    return mod



def main():
    # Старі інсталяції (без auth_enabled), але з паролем у .gt_secrets.json,
    # мусять лишатися закритими після оновлення.
    if not (os.environ.get("GT_AUTH") or "").strip():
        try:
            _st0 = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
            _sec0 = _G()._read_json(_G().SECRETS_FILE, {}) or {}
            if "auth_enabled" not in _st0 and str(_sec0.get("auth_pass") or "").strip():
                _G().AUTH_MODE = "basic"
        except Exception:
            pass
    try:
        _G()._apply_fee_profiles(_G()._read_json(_G().SETTINGS_FILE, {}) or {})
    except Exception:
        pass
    _G()._load_extra_suppliers()
    # CLI для cron/обслуговування:
    #   python3 game_tracker.py --backup       (зробити бекап і вийти)
    #   python3 game_tracker.py --check-gmail  (одна перевірка пошти і вийти)
    if "--backup" in sys.argv:
        _G()._load_file_cache()
        _G()._load_sup_cache()
        res = _G().do_backup()
        print(json.dumps({"files": res.get("files"), "cloud": res.get("cloud")},
                         ensure_ascii=False))
        return 0
    if "--check-gmail" in sys.argv:
        print(json.dumps(_G().check_gmail(), ensure_ascii=False))
        return 0

    public_bind = _G().BIND not in ("127.0.0.1", "localhost", "::1")
    if _G().AUTH_MODE == "off" and public_bind:
        if os.environ.get("GT_ALLOW_OPEN") == "1":
            print("=" * 60)
            print("  ⚠  No password + GT_ALLOW_OPEN=1 on " + str(_G().BIND) + " — anyone who reaches this port can open it.")
            print("     Use only on a trusted local network.")
            print("=" * 60)
        else:
            # Безпечний дефолт: без пароля назовні не слухаємо.
            _G().BIND = "127.0.0.1"
            public_bind = False
            print("=" * 60)
            print("  ❌ No password + public bind requested — refusing to expose the dashboard.")
            print("     Listening on 127.0.0.1 only. Set a password in ⚙ → Password,")
            print("     or force open access on a trusted LAN with GT_ALLOW_OPEN=1.")
            print("=" * 60)
    elif not _G().AUTH_PASS and not _G().AUTH_HASH and _G().AUTH_MODE != "off":
        print("  ❌ Empty password in .gt_secrets.json — that opens the dashboard to everyone.")
        print("     Set auth_pass (min 8 chars) and start again.")
        return 2

    weak_pass = (_G().AUTH_PASS == "gametracker2026") or (not _G().AUTH_HASH and len(_G().AUTH_PASS) < 8)
    if _G().AUTH_MODE != "off" and public_bind and weak_pass and os.environ.get("GT_ALLOW_WEAK_PASS") != "1":
        print("=" * 60)
        print("  ❌ Public access with a weak/default password — stopping.")
        print(f"     Listening on {_G().BIND}:{_G().PORT}, but the password is default or shorter than 8 chars.")
        print('     1) у .gt_secrets.json задай:  "auth_pass": "довгий-унікальний-пароль"')
        print("     2) start it again")
        print("     Temporarily allow: GT_ALLOW_WEAK_PASS=1")
        print("=" * 60)
        return 3

    print("=" * 60)
    print("  ▲  Ledger v" + _G().APP_VERSION)
    print("  📊 " + _G()._cl("Угоди · Канали · Склад · Аналітика · Бекапи",
                        "Deals · Channels · Stock · Analytics · Backups",
                        "Сделки · Каналы · Склад · Аналитика · Бэкапы"))
    print("=" * 60 + "\n")

    if _G().AUTH_MODE == "off":
        _open_msg = (_G()._cl("Без пароля — відкритий доступ (задай у ⚙ → Пароль)",
                         "No password — open access (set one in ⚙ → Password)",
                         "Без пароля — открытый доступ (задай в ⚙ → Пароль)")
                     if public_bind else
                     _G()._cl("Без пароля — лише локально, назовні не слухаємо",
                         "No password — local access only, not exposed",
                         "Без пароля — только локально, наружу не слушаем"))
        print("  🔓 " + _open_msg
              + (" · " + _G()._cl("заголовок Access обов'язковий", "Access header required", "заголовок Access обязателен") if _G().REQUIRE_ACCESS else ""))
    else:
        print("  🔐 " + _G()._cl("Пароль увімкнено — вхід лише після логіна",
                        "Password enabled — login required",
                        "Пароль включён — вход только после логина"))
    print()

    _G()._load_file_cache()
    _G()._load_sup_cache()
    _G()._inv_load()
    _G()._load_gmail_state()
    try:
        if _G()._supplier_cache:
            n = _G()._build_compare_index()
            print(f"  ⚖ Compare index: {len(_G()._supplier_cache)} products, "
                  f"дешевше в інших: {n}", flush=True)
    except Exception as e:
        print(f"  ⚠ Compare index: {e}", flush=True)

    _G().Handler.html_bytes = _G()._render_html().encode("utf-8")
    if b"__CSP_NONCE__" not in _G().Handler.html_bytes:
        print("  ❌ ui.py без nonce-плейсхолдера: script-src 'self' заблокує всі "
              "inline-скрипти (порожня сторінка). Перевір, що ui.py відповідає "
              "CSP-релізу.", flush=True)
    try:
        srv = _G()._BoundedHTTPServer((_G().BIND, _G().PORT), _G().Handler)
    except OSError as e:
        print(f"  ❌ Could not bind {_G().BIND}:{_G().PORT} — {e}")
        print("     Close the other tracker instance or set PORT=8766")
        return 1

    scheme = "http"
    opts = _G()._https_opts()
    if opts:
        try:
            import ssl
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(opts[0], opts[1])
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
            scheme = "https"
        except Exception as e:
            print(f"  ⚠ HTTPS did not start: {e}", flush=True)
    elif (_G()._read_json(_G().SETTINGS_FILE, {}) or {}).get("https_enabled"):
        print("  ⚠ HTTPS enabled but cert/key not found — running over HTTP", flush=True)
    _G()._SCHEME = scheme

    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=_G()._backup_loop, daemon=True).start()
    threading.Thread(target=_G()._bg_loop, daemon=True).start()
    threading.Thread(target=_G()._gmail_loop, daemon=True).start()
    threading.Thread(target=_G()._tg_bot_loop, daemon=True).start()
    threading.Thread(target=_G()._watchdog_loop, daemon=True).start()
    threading.Thread(target=_G()._agent_watchdog_loop, daemon=True).start()
    threading.Thread(target=_G()._online_loop, daemon=True).start()
    threading.Thread(target=_G()._fx_usd_cny_loop, daemon=True).start()
    threading.Thread(target=_G()._currency_rate_loop, daemon=True).start()
    threading.Thread(target=_G()._funpay_orders_loop, daemon=True).start()
    threading.Thread(target=_G()._client_backup_loop, daemon=True).start()
    threading.Thread(target=_G()._monitor_loop, daemon=True).start()
    threading.Thread(target=_G()._startup_supplier_refresh,
                     kwargs={"allow_network": os.environ.get("GT_NO_SUPPLIERS") != "1"},
                     daemon=True).start()

    local_ip = _G()._LOCAL_IP or "localhost"
    url = f"{scheme}://localhost:{_G().PORT}"
    print(f"  🌐  {url}")
    if public_bind:
        print(f"  🌍  Listening on {_G().BIND}:{_G().PORT} — reachable from outside")
        if _G().BIND not in ("127.0.0.1", "localhost", "::1"):
            print(f"  📱  Phone URL: {scheme}://{local_ip}:{_G().PORT}")
    elif _G()._is_private_ip(local_ip):
        if _G().BIND not in ("127.0.0.1", "localhost", "::1"):
            print(f"  📱  Phone (WiFi): {scheme}://{local_ip}:{_G().PORT}")
    else:
        print(f"  🖥  Local: {url} — expose it through nginx/domain")
    if public_bind and scheme == "https":
        print("  🔒  HTTPS enabled")
    elif public_bind:
        print("  ⚠  No HTTPS: password and data travel in clear text.")
        print("      Add nginx/Cloudflare with TLS in front, or enable HTTPS in ⚙ → Security.")
    if _G()._gmail_configured():
        print("  📧  Gmail: enabled (checking every 2 min)")
    else:
        print("  📧  " + _G()._cl("Gmail: не налаштовано (⚙ → Gmail)",
                        "Gmail: not configured (⚙ → Gmail)",
                        "Gmail: не настроен (⚙ → Gmail)"))
    print("  " + _G()._cl("Ctrl+C — зупинити", "Ctrl+C — stop", "Ctrl+C — остановить") + "\n" + "-" * 60)
    if os.environ.get("GT_NO_BROWSER") != "1" and sys.stdout.isatty():
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n👋 Bye!")
        try:
            srv.shutdown()
        except Exception:
            pass
    return 0
