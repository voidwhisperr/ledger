#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Бекапи: zip, шифрування, перевірка, імпорт. Витягнуто з game_tracker.py."""
import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets

from ledger_reports import (_clean_pl, _clean_ed, _json_safe, _inv_clean,
                            _clean_cashflow, _clean_team, _clean_audit,
                            _clean_settings_import)

# Заповнюються bind() із game_tracker.py (див. кінець game_tracker.py):
APP_VERSION = None
CASHFLOW_FILE = None
ED_FILE = None
ENC_MAGIC = None
GOAL_FILE = None
IMPORTED_FILE = None
INVENTORY_FILE = None
MAIL_QUEUE_FILE = None
NEWS_STATE_FILE = None
PL_FILE = None
SCRAPER_STATE_FILE = None
SETTINGS_FILE = None
TAOBAO_FILE = None
TEAM_FILE = None


def bind(ns, names):
    """Підставляє глобальні імена game_tracker.py у namespace цього модуля."""
    for n in names:
        globals()[n] = ns[n]


def _build_backup_zip():
    """zip з даними трекера + manifest sha256.

    Секрети (.gt_secrets.json), паролі й токени НЕ включаються.
    Приватність: замість «попередити, що всередині є чутливе» обрано
    безпечніший варіант — чутливе не вивозити:
      * .gt_audit.json (журнал із клієнтськими IP та історією дій) у бекап
        не потрапляє взагалі;
      * з .gt_team.json прибираються invite-токени (див. _backup_team_export).
    Сумісність відновлення: _BACKUP_IMPORT_MAP/_restore_test_backup досі
    приймають ці файли, тож бекапи старих версій імпортуються як раніше.
    """
    files = ((".gt_pl.json", PL_FILE), (".gt_eldorado.json", ED_FILE),
             (".gt_goal.json", GOAL_FILE),
             (".gt_settings.json", SETTINGS_FILE),
             # важливі дані, які раніше не потрапляли в бекап:
             (".gt_inventory.json", INVENTORY_FILE),
             (".gt_cashflow.json", CASHFLOW_FILE),
             (".gt_team.json", TEAM_FILE),
             # .gt_audit.json НЕ додаємо: там клієнтські IP та історія дій.
             (".gt_taobao.json", TAOBAO_FILE),
             (".gt_imported.json", IMPORTED_FILE),
             (".gt_sitemap.json", NEWS_STATE_FILE),
             (".gt_scraper.json", SCRAPER_STATE_FILE),
             (".gt_mail_queue.json", MAIL_QUEUE_FILE))
    manifest = {"app": "GameTracker", "version": APP_VERSION,
                "created": datetime.datetime.now().isoformat(timespec="seconds"),
                "files": {},
                # документація в самому бекапі: що саме не вивезено і чому
                "excluded": {
                    ".gt_audit.json": "audit log (client IPs) is not exported",
                    ".gt_team.json invites[].token":
                        "team invite tokens are bearer credentials; not exported",
                }}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in files:
            if not os.path.exists(path):
                continue
            with open(path, "rb") as f:
                data = f.read()
            if name == ".gt_team.json":
                data = _backup_team_export(data)
            z.writestr(name, data)
            manifest["files"][name] = {"size": len(data),
                                       "sha256": hashlib.sha256(data).hexdigest()}
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buf.getvalue(), manifest


def _restore_test_backup(raw, password=""):
    """Безпечний restore-test у тимчасовій папці: розпаковує, парсить JSON, прибирає."""
    import tempfile
    raw = _decrypt_backup(raw, password)
    tmp = tempfile.mkdtemp(prefix="ledger_restore_")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            _total = sum(i.file_size for i in z.infolist())
            if _total > 80 * 1024 * 1024:
                return {"ok": False, "error": "zip too large: %.0f MB" % (_total / 1048576.0)}
            names = set(z.namelist())
            manifest = json.loads(z.read("manifest.json").decode("utf-8")) if "manifest.json" in names else {}
            allowed = {".gt_pl.json", ".gt_eldorado.json", ".gt_goal.json",
                       ".gt_settings.json", ".gt_taobao.json", ".gt_imported.json",
                       ".gt_sitemap.json", ".gt_scraper.json", ".gt_mail_queue.json",
                       ".gt_inventory.json", ".gt_cashflow.json", ".gt_team.json",
                       ".gt_audit.json"}
            counts = {}
            for name in names:
                if name not in allowed:
                    continue
                path = z.extract(name, tmp)
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                if name == ".gt_pl.json":
                    counts["pl"] = len(data) if isinstance(data, list) else 0
                elif name == ".gt_eldorado.json":
                    counts["ed"] = len(data) if isinstance(data, list) else 0
                elif name == ".gt_goal.json":
                    counts["goal"] = len(data) if isinstance(data, list) else 0
            return {"ok": True, "counts": counts, "files": len(names),
                    "created": manifest.get("created"), "version": manifest.get("version")}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
    finally:
        try:
            import shutil as _sh
            _sh.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


def _verify_backup_zip(raw, password=""):
    """Перевіряє zip/enc: manifest + sha256 кожного файлу."""
    raw = _decrypt_backup(raw, password)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            _total = sum(i.file_size for i in z.infolist())
            if _total > 80 * 1024 * 1024:
                return {"ok": False, "error": "zip too large: %.0f MB" % (_total / 1048576.0)}
            names = set(z.namelist())
            if "manifest.json" not in names:
                return {"ok": False, "error": "manifest.json відсутній"}
            manifest = json.loads(z.read("manifest.json").decode("utf-8"))
            bad = []
            for name, meta in (manifest.get("files") or {}).items():
                if name not in names:
                    bad.append(name + ": missing"); continue
                h = hashlib.sha256(z.read(name)).hexdigest()
                if h != meta.get("sha256"):
                    bad.append(name + ": sha256")
            return {"ok": not bad, "error": "; ".join(bad[:5]) if bad else None,
                    "files": len(manifest.get("files") or {}),
                    "created": manifest.get("created")}
    except zipfile.BadZipFile:
        return {"ok": False, "error": "не zip"}


def _inspect_backup_zip(raw, password=""):
    """Перевіряє бекап без запису: manifest, файли, кількість записів."""
    raw = _decrypt_backup(raw, password)
    if len(raw) > 50 * 1024 * 1024:
        raise ValueError("файл завеликий (>50 МБ)")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            # захист від zip-бомби: ліміт на РОЗПАКОВАНИЙ розмір
            try:
                _unpacked = sum(int(i.file_size) for i in z.infolist())
            except Exception:
                raise ValueError("не вдалося перевірити розмір бекапу — відхилено")
            if _unpacked > 80 * 1024 * 1024:
                raise ValueError("бекап розпаковується завелико (>80 МБ)")
            manifest = {}
            if "manifest.json" in names:
                manifest = json.loads(z.read("manifest.json").decode("utf-8"))
            counts = {}
            for n, key in ((".gt_pl.json", "pl"), (".gt_eldorado.json", "ed"),
                           (".gt_goal.json", "goal")):
                if n in names:
                    try:
                        counts[key] = len(json.loads(z.read(n).decode("utf-8")) or [])
                    except Exception:
                        counts[key] = 0
            return {"ok": True, "files": names, "manifest": manifest,
                    "counts": counts, "version": manifest.get("version"),
                    "created": manifest.get("created")}
    except zipfile.BadZipFile:
        raise ValueError("це не zip-бекап")


def _decrypt_backup(raw, password):
    if not raw.startswith(ENC_MAGIC):
        return raw
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
    except Exception:
        raise ValueError("для розшифрування потрібен пакет cryptography")
    body = raw[len(ENC_MAGIC):]
    if len(body) < 29:
        raise ValueError("пошкоджений зашифрований бекап")
    salt, nonce, ct = body[:16], body[16:28], body[28:]
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200000)
    key = kdf.derive(str(password or "").encode("utf-8"))
    try:
        return AESGCM(key).decrypt(nonce, ct, ENC_MAGIC + salt)
    except Exception:
        raise ValueError("невірний пароль або пошкоджений файл")


def _apply_backup_import(kind, obj, name):
    """Перетворює розпарсений JSON на безпечний для запису об'єкт."""
    if kind == "pl":
        return _clean_pl(obj)
    if kind == "ed":
        return _clean_ed(obj)
    if kind == "goal":
        if not isinstance(obj, dict):
            raise ValueError("ціль у бекапі має бути об'єктом")
        return _json_safe(obj)
    if kind == "inv":
        return _inv_clean(obj)
    if kind == "cashflow":
        return _clean_cashflow(obj)
    if kind == "team":
        return _clean_team(obj)
    if kind == "audit":
        return _clean_audit(obj)
    if kind == "settings":
        return _clean_settings_import(obj)
    raise ValueError(f"{name}: невідомий тип файлу")


def _backup_team_export(data):
    """Серіалізує .gt_team.json для бекапу БЕЗ invite-токенів.

    Токен запрошення — це bearer-креденшел: хто його має, той стає учасником
    команди. Тому токен не вивозиться; решта полів запрошення лишається, щоб
    бекап зберігав контекст. Формат файлу не змінюється, і _clean_team() на
    імпорті так само приймає СТАРІ бекапи з токенами — сумісність збережено.
    """
    try:
        team = json.loads(data.decode("utf-8")) if data else {}
    except Exception:
        team = {}
    if not isinstance(team, dict):
        team = {}
    invites = []
    for inv in (team.get("invites") or []):
        if isinstance(inv, dict):
            invites.append({k: v for k, v in inv.items() if k != "token"})
    out = {"members": list(team.get("members") or []),
           "invites": invites,
           "invite_tokens_exported": False}
    return json.dumps(out, ensure_ascii=False).encode("utf-8")


def _vault_available():
    try:
        import cryptography.fernet  # noqa: F401
        return True
    except Exception:
        return False
