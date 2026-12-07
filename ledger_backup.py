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



BACKUP_MAX_RAW = 50 * 1024 * 1024        # стиснений файл
BACKUP_MAX_UNPACKED = 80 * 1024 * 1024   # сумарний розпакований розмір
BACKUP_MAX_FILE = 40 * 1024 * 1024       # один файл
BACKUP_MAX_ENTRIES = 500


def _read_backup_members(raw, password="", require_manifest=True):
    """Безпечно читає zip-бекап у пам'ять із РЕАЛЬНИМ лічильником байтів.

    ZipInfo.file_size підробляється: заголовок може казати 1 КБ, а реально
    розпакуватись 1 ГБ. Тому кожен entry читається шматками, а ліміти
    рахуються за фактично прочитаними байтами. Повертає (manifest, members).
    """
    # розмір СТИСНЕНОГО файлу перевіряємо ДО decrypt: інакше 60 МБ сміття
    # змушувало виконувати PBKDF2 (200k ітерацій) на кожну спробу
    if not raw.startswith(ENC_MAGIC) and len(raw) > BACKUP_MAX_RAW:
        raise ValueError("файл завеликий (>50 МБ)")
    raw = _decrypt_backup(raw, password)
    if len(raw) > BACKUP_MAX_RAW:
        raise ValueError("файл завеликий (>50 МБ)")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise ValueError("це не zip-бекап")
    members = {}
    total = 0
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > BACKUP_MAX_ENTRIES:
            raise ValueError("забагато файлів у бекапі (>%d)" % BACKUP_MAX_ENTRIES)
        for info in infos:
            name = str(info.filename or "")
            if not name or name.startswith("/") or "\\" in name or ".." in name.split("/"):
                raise ValueError("небезпечне ім'я файлу в бекапі")
            if name in members:
                raise ValueError("дубльований файл у бекапі: " + name)
            chunks = []
            size = 0
            with zf.open(info) as fh:
                while True:
                    chunk = fh.read(1 << 20)
                    if not chunk:
                        break
                    size += len(chunk)
                    total += len(chunk)
                    if size > BACKUP_MAX_FILE:
                        raise ValueError("%s: файл більший за 40 МБ" % name)
                    if total > BACKUP_MAX_UNPACKED:
                        raise ValueError("бекап розпаковується завелико (>80 МБ)")
                    chunks.append(chunk)
            if int(getattr(info, "file_size", size) or 0) > BACKUP_MAX_FILE:
                raise ValueError("%s: файл більший за 40 МБ" % name)
            members[name] = b"".join(chunks)
    if not members:
        raise ValueError("zip порожній")
    manifest = {}
    if "manifest.json" in members:
        try:
            manifest = json.loads(members["manifest.json"].decode("utf-8"))
        except Exception as e:
            raise ValueError("manifest.json пошкоджений: %s" % e)
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
            raise ValueError("manifest.json некоректний")
    elif require_manifest:
        raise ValueError("у бекапі немає manifest.json — цілісність перевірити неможливо")
    else:
        manifest = {"files": {}}
    listed = manifest.get("files") or {}
    if not isinstance(listed, dict):
        raise ValueError("manifest.json: files має бути об'єктом")
    if require_manifest and not listed:
        # {"files": {}} раніше повністю вимикав перевірку цілісності
        raise ValueError("manifest.json порожній — цілісність бекапу не підтверджено")
    if listed:
        for name, meta in listed.items():
            if name not in members:
                raise ValueError("%s: відсутній у бекапі" % name)
            if not isinstance(meta, dict):
                raise ValueError("%s: некоректний запис manifest.json" % name)
            want = str(meta.get("sha256") or "")
            got = hashlib.sha256(members[name]).hexdigest()
            if not want or not hmac.compare_digest(got, want):
                raise ValueError("%s: sha256 не збігається — файл пошкоджено" % name)
        # кожен файл даних мусить бути в маніфесті, інакше його можна підмінити
        for name in members:
            if name == "manifest.json":
                continue
            if name not in listed:
                raise ValueError("%s: немає в manifest.json (підміна файлу)" % name)
    return manifest, members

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
    """Restore-test БЕЗ розпакування на диск: parse JSON у пам'яті."""
    try:
        manifest, members = _read_backup_members(raw, password)
        allowed = {".gt_pl.json", ".gt_eldorado.json", ".gt_goal.json",
                   ".gt_settings.json", ".gt_taobao.json", ".gt_imported.json",
                   ".gt_sitemap.json", ".gt_scraper.json", ".gt_mail_queue.json",
                   ".gt_inventory.json", ".gt_cashflow.json", ".gt_team.json",
                   ".gt_audit.json"}
        counts = {}
        for name in members:
            if name not in allowed:
                continue
            data = json.loads(members[name].decode("utf-8"))
            if name == ".gt_pl.json":
                counts["pl"] = len(data) if isinstance(data, list) else 0
            elif name == ".gt_eldorado.json":
                counts["ed"] = len(data) if isinstance(data, list) else 0
            elif name == ".gt_goal.json":
                counts["goal"] = len(data) if isinstance(data, list) else 0
        return {"ok": True, "counts": counts, "files": len(members),
                "created": manifest.get("created"), "version": manifest.get("version")}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def _verify_backup_zip(raw, password=""):
    """Перевіряє zip/enc: обов'язковий manifest + sha256 усіх файлів."""
    try:
        manifest, members = _read_backup_members(raw, password)
        return {"ok": True, "error": None,
                "files": len(manifest.get("files") or {}),
                "created": manifest.get("created"),
                "version": manifest.get("version")}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def _inspect_backup_zip(raw, password=""):
    """Перевіряє бекап без запису: manifest, файли, кількість записів."""
    manifest, members = _read_backup_members(raw, password)
    counts = {}
    for n, key in ((".gt_pl.json", "pl"), (".gt_eldorado.json", "ed"),
                   (".gt_goal.json", "goal")):
        if n in members:
            try:
                counts[key] = len(json.loads(members[n].decode("utf-8")) or [])
            except Exception:
                counts[key] = 0
    return {"ok": True, "files": sorted(members), "manifest": manifest,
            "counts": counts, "version": manifest.get("version"),
            "created": manifest.get("created")}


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
