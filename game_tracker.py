#!/usr/bin/env python3
"""
Game Account Tracker v4.6
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ПРОДАЖІ   : ручний облік (P&L) + ELDORADO
  ЗАКУПІВЛЯ : 4 Shopify-постачальники (нове / що зникло)
  БЕКАП     : P&L + ELDORADO + ціль · gt_backups/ + хмара + відновлення
  ПОШТА     : Gmail IMAP → Telegram (нові замовлення/повідомлення)

ЩО ЗМІНЕНО В v4.6 (відносно v4.4):
  • прибрано 326 демо-записів, які автоматично засівались у P&L
  • сервер валідовує всі записи: порожній/битий POST більше не стирає дані
  • битий JSON не читається як «0 записів»: 500 + карантин файлу
  • атомарний запис з блокуванням і унікальним tmp (без torn-файлів)
  • сервер піднімається ДО скрапінгу постачальників
  • Gmail-сповіщення повернено (стан перевірок зберігається на диску)
  • UTF-8 stdout (Windows cp1251 більше не вбиває фоновий бекап)
  • auth: не-ASCII логін не валить запит; rate limit на 401
  • security-заголовки, Host allowlist, ліміт тіла запиту
  • ЗАКУПІВЛЯ: gzip+ETag (947 КБ → 95 КБ, повторно 0 байт), пагінація по 50
  • ⚖ порівняння цін між 4 магазинами (та сама гра/регіон/схожа ціна)
  • 🗑 «що зникло»: товари, які зникли з полиць, помічаються на 14 днів
  • ⬇⬆ експорт/імпорт усіх даних одним zip з sha256-перевіркою
  • PWA: service worker зареєстровано (без кешу — UI завжди свіжий)

НАЛАШТУВАННЯ:
  1. python game_tracker.py
  2. http://localhost:8765 — логін/пароль з .gt_secrets.json
  3. З телефона по Wi-Fi: http://<IP-ПК>:8765
  4. ⚙️ → Gmail: адреса + App Password (Google Account → Security → App passwords)
  5. Одноразово (якщо у P&L були демо-записи): python cleanup_demo.py --apply

ХОСТИНГ (Vultr та інші VPS):
  • GT_BIND=127.0.0.1 — слухати лише локально, назовні через nginx з TLS
  • пароль мусить бути ≥8 символів і не дефолтний, інакше на 0.0.0.0 старт
    блокується (обхід: GT_ALLOW_WEAK_PASS=1)
  • POST захищений CSRF-токеном (cookie gt_csrf + заголовок X-GT-CSRF),
    тому працює за будь-яким доменом/проксі; після оновлення — Ctrl+F5
  • деталі: VULTR_DEPLOY.md поруч
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

# ╔══════════════════════════════════════════════╗
# ║  ⚙️  НАЛАШТУВАННЯ                           ║
# ╚══════════════════════════════════════════════╝
SCRAPER_API_KEY  = ""   # ← .gt_secrets.json -> "scraper_api_key" (обхід блокування Shopify)
# ════════════════════════════════════════════════

import os, sys, json, time, threading, urllib.request, urllib.parse, shutil, datetime
import http.server, webbrowser, pathlib, base64, hmac, subprocess, socket
import gzip, hashlib, io, zipfile, tarfile, html as _html_mod, re, random, statistics, csv, struct, shlex, math, ipaddress
import secrets
import ledger_fx
import ledger_net
from ledger_net import (_dpapi_protect,
    _dpapi_unprotect,
    _lan_ips,
    _pinned_handlers,
    _url_public_ok,
    _sitemap_handles,
    _smart_get)
import ledger_main
from ledger_main import (main)
import ledger_auth
from ledger_auth import (_hash_password,
    _verify_password,
    _load_secrets,
    _save_secrets,
    _totp_secret,
    _totp_enabled,
    _totp_code,
    _totp_verify_secret,
    _totp_verify,
    _totp_new_secret,
    _totp_uri,
    _recovery_norm,
    _recovery_hash,
    _recovery_generate,
    _recovery_consume,
    _auth_from_settings,
    _csrf_key,
    _revoke_sessions,
    _device_ids,
    _device_register,
    _device_known,
    _device_forget,
    _team_load,
    _team_save,
    _team_member_from_cookie,
    _team_cookie_for)
import ledger_suppliers
from ledger_suppliers import (_load_file_cache,
    _load_sup_cache,
    _sup_status,
    _sup_hours,
    _sup_due,
    _sup_mark,
    _refresh_suppliers,
    _refresh_suppliers_inner,
    _merge_supplier_cache,
    _supplier_counts,
    _supplier_sort,
    _build_compare_index,
    _notify_news,
    _notify_new_products,
    _notify_price_drops,
    _compare_products,
    fetch_supplier,
    _startup_supplier_refresh)
import ledger_gmail
from ledger_gmail import (_gmail_cfg,
    _gmail_configured,
    _load_gmail_state,
    _save_gmail_state,
    _gmail_folders,
    _gmail_login_test,
    check_gmail,
    _gmail_loop)
from ledger_http import HttpMixin
from ledger_api_post import PostRoutes
from ledger_api_get import GetRoutes
import ledger_provision
from ledger_provision import (_provision_instance,
    _deprovision_instance,
    _restore_client,
    _backup_client,
    _monitor_clients,
    _client_health,
    _client_disk,
    _client_backups,
    _clients_load,
    _clients_save,
    _backup_root,
    _caddyfile,
    _run,
    _valid_client_id,
    _validate_instance_params)
import ledger_telegram
from ledger_telegram import (_tg_send,
    _tg_cfg,
    _tg_flag,
    _tg_short,
    _strip_urls,
    _mail_details,
    _mail_who,
    _mail_notification)
import ledger_backup
from ledger_backup import (_build_backup_zip,
    _restore_test_backup,
    _verify_backup_zip,
    _inspect_backup_zip,
    _read_backup_members,
    _decrypt_backup,
    _apply_backup_import,
    _backup_team_export,
    _vault_available)
import ledger_reports
from ledger_reports import (_fnum,
    _is_date,
    _id_sort_key,
    _json_safe,
    _strip_emoji,
    _csv_cell,
    _fee_pct_of,
    _clean_pl,
    _clean_ed,
    _clean_team,
    _clean_cashflow,
    _clean_audit,
    _clean_settings_import,
    _inv_clean,
    _lots_csv,
    _report_csv,
    _month_report)
from ledger_mailparse import (
    html_to_text as _html_to_text, mail_body as _mail_body,
    classify_mail as _classify_mail, parse_order_fields as _parse_order_fields)

try:
    import ui                     # HTML-шаблон дашборда
except Exception:                 # модуль відсутній — без UI
    ui = None

try:
    import license as lic         # офлайн-перевірка ліцензійних ключів
except Exception:
    lic = None

try:
    import taobao_core          # чисті функції Taobao (без стану)
except Exception:
    taobao_core = None

# Windows-консоль часто в cp1251/cp866: будь-який print з емодзі валив фоновий
# потік бекапу (UnicodeEncodeError). Перемикаємо stdout/stderr на UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PORT = int(os.environ.get("PORT") or os.environ.get("GT_PORT") or "8766")
# GT_BIND=127.0.0.1 — слухати лише локально (рекомендовано за nginx/Cloudflare)
BIND = (os.environ.get("GT_BIND") or "127.0.0.1").strip() or "127.0.0.1"
# GT_AUTH=off — не вимагати пароль (коли застосунок стоїть за Cloudflare Access
# і слухає лише 127.0.0.1). GT_REQUIRE_ACCESS=1 — додатково вимагати заголовок
# від Cloudflare, щоб навіть локальний обхід тунелю не працював.
AUTH_MODE = (os.environ.get("GT_AUTH") or "").strip().lower()  # "" = вирішуємо після налаштувань
REQUIRE_ACCESS = (os.environ.get("GT_REQUIRE_ACCESS") or "").strip() == "1"
# Єдине джерело версії: /api/health, /api/diag, /api/update/check, банер старту.
APP_VERSION = "1.66.79"
_SESSION_SECRET = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
_BASE_DIR   = pathlib.Path(os.environ.get("GT_DATA_DIR") or pathlib.Path(__file__).parent)
try:
    _BASE_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass
_CODE_DIR = pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).resolve().parent))
_ASSETS_DIR = (_BASE_DIR / "assets") if (_BASE_DIR / "assets").exists() else (_CODE_DIR / "assets")
_DOCS_DIR = (_BASE_DIR / "docs") if (_BASE_DIR / "docs").exists() else (_CODE_DIR / "docs")
PL_FILE       = str(_BASE_DIR / ".gt_pl.json")
ED_FILE       = str(_BASE_DIR / ".gt_eldorado.json")
GOAL_FILE     = str(_BASE_DIR / ".gt_goal.json")
BACKUP_DIR    = str(_BASE_DIR / "gt_backups")
SUP_TS_FILE   = str(_BASE_DIR / ".gt_sup_ts.json")
SCRAPER_STATE_FILE = str(_BASE_DIR / ".gt_scraper.json")
NEWS_STATE_FILE = str(_BASE_DIR / ".gt_sitemap.json")
TAOBAO_FILE = str(_BASE_DIR / ".gt_taobao.json")

GAMES_FILE = str(_BASE_DIR / ".gt_taobao_games.json")

# Канонічний список ігор і пошукових запитів Taobao: (гра, запит)
TAOBAO_QUERIES = [
    ("Arknights", "明日方舟 初始号"), ("Arknights", "明日方舟 成品号"),
    ("Arknights Endfield", "明日方舟终末地 初始号"),
    ("FGO", "FGO 初始号"), ("FGO", "FGO 成品号"), ("FGO", "FGO 毕业号"),
    ("Zenless Zone Zero", "绝区零 初始号"), ("Zenless Zone Zero", "绝区零 成品号"),
    ("Wuthering Waves", "鸣潮 初始号"), ("Wuthering Waves", "鸣潮 成品号"),
    ("Wuthering Waves", "鸣潮 毕业号"),
    ("Nikke", "NIKKE 初始号"), ("Nikke", "NIKKE 成品号"),
    ("Blue Archive", "碧蓝档案 初始号"), ("Blue Archive", "碧蓝档案 成品号"),
    ("Dokkan", "七龙珠爆裂大战 初始号"),
    ("Cookie Run", "姜饼人王国 初始号"), ("Cookie Run", "姜饼人王国 成品号"),
    ("Epic Seven", "第七史诗 初始号"), ("Epic Seven", "第七史诗 成品号"),
    ("Dragon Ball Legends", "龙珠激斗 初始号"), ("Dragon Ball Legends", "龙珠激斗 成品号"),
    ("One Piece", "海贼王 初始号"),
    ("Reverse 1999", "重返未来1999 初始号"),
    ("Uma Musume", "赛马娘 初始号"), ("Uma Musume", "赛马娘 成品号"),
    ("Princess Connect", "公主连结 初始号"),
    ("Granblue Fantasy", "碧蓝幻想 初始号"),
    ("Limbus Company", "边狱公司 初始号"),
    ("Snowbreak", "尘白禁区 初始号"),
    ("Bleach", "死神brave souls 初始号"),
    # додано з каталогу постачальників (2026-12-01)
    ("Genshin Impact", "原神 初始号"),
    ("Honkai Star Rail", "崩坏星穹铁道 初始号"),
    ("Honkai Impact 3", "崩坏3 初始号"),
    ("Punishing Gray Raven", "战双帕弥什 初始号"),
    ("Aether Gazer", "深空之眼 初始号"),
    ("Tower of Fantasy", "幻塔 初始号"),
    ("Brown Dust 2", "棕色尘埃2 初始号"),
    ("Path to Nowhere", "无期迷途 初始号"),
    ("Girls' Frontline 2", "少女前线2 初始号"),
    ("Alchemy Stars", "白夜极光 初始号"),
    ("Azur Promilia", "蓝色星原 初始号"),
    ("Star Savior", "崩坏 星 初始号"),
    ("Ensemble Stars", "偶像梦幻祭 初始号"),
    ("Monster Hunter Outlanders", "怪物猎人 初始号"),
]


def _taobao_custom_games():
    try:
        v = _read_json(GAMES_FILE, []) or []
        return v if isinstance(v, list) else []
    except Exception:
        return []


def _taobao_games_list():
    """Список ігор для UI: [{name, queries, custom}] — вбудовані + свої."""
    merged = {}
    per = {}
    for g, q in TAOBAO_QUERIES:
        per.setdefault(g, []).append(q)
    for g, qs in per.items():
        merged[g] = {"name": g, "queries": qs, "custom": False}
    out = list(merged.values())
    for it in _taobao_custom_games():
        name = str((it or {}).get("name") or "").strip()[:60]
        query = str((it or {}).get("query") or "").strip()[:120]
        if name and query and name not in merged:
            out.append({"name": name, "queries": [query], "custom": True})
    return out




def _taobao_scan(selected=None):
    """Пари (гра, запит) для вибраних ігор; порожній вибір = всі."""
    games = _taobao_games_list()
    by = {g["name"]: g for g in games}
    names = [n for n in (selected or []) if n in by] or [g["name"] for g in games]
    scan, used = [], []
    for n in names:
        for q in by[n]["queries"]:
            scan.append({"game": n, "query": q})
        used.append(n)
    return scan, used

INVENTORY_FILE = str(_BASE_DIR / ".gt_inventory.json")
SETTINGS_FILE = str(_BASE_DIR / ".gt_settings.json")
PAYMENTS_FILE = str(_BASE_DIR / ".gt_payments.json")
TEAM_FILE = str(_BASE_DIR / ".gt_team.json")
CLIENTS_FILE = str(_BASE_DIR / ".gt_clients.json")
CASHFLOW_FILE = str(_BASE_DIR / ".gt_cashflow.json")
AUDIT_FILE    = str(_BASE_DIR / ".gt_audit.json")
TG_FILE       = str(_BASE_DIR / ".gt_tg.json")
GMAIL_STATE_FILE = str(_BASE_DIR / ".gt_gmail_state.json")
MAIL_QUEUE_FILE  = str(_BASE_DIR / ".gt_mail_queue.json")
_START_TS = time.time()
UA   = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 OPR/127.0.0.0"

# 🔐 АВТОРИЗАЦІЯ (браузер спитає логін/пароль при відкритті дашборду)
AUTH_USER = os.environ.get("GT_AUTH_USER", "admin")
AUTH_PASS = os.environ.get("GT_AUTH_PASS", "")

SECRETS_FILE = str(_BASE_DIR / ".gt_secrets.json")
PLUS_MODE = bool(os.environ.get("LEDGER_PLUS") or os.environ.get("GT_CLIENTS_ROOT"))

_WRITE_LOCK = threading.RLock()

_PRIVATE_FILES = None


def _atomic_write(path, text):
    """Атомарний запис: унікальний tmp + fsync + os.replace під блокуванням.

    Унікальний tmp потрібен, бо два потоки (напр. /api/settings/save і
    оновлення курсу) писали один і той самий path.tmp і псували файл.
    Приватні файли створюються з правами 0o600 одразу (без вікна TOCTOU
    між відкриттям і chmod).
    """
    global _PRIVATE_FILES
    if _PRIVATE_FILES is None:
        _PRIVATE_FILES = {SECRETS_FILE, TG_FILE, CLIENTS_FILE, INVENTORY_FILE}
    private = path in _PRIVATE_FILES
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with _WRITE_LOCK:
        try:
            if private and os.name == "posix":
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                f_obj = os.fdopen(fd, "w", encoding="utf-8")
            else:
                f_obj = open(tmp, "w", encoding="utf-8")
            with f_obj as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

_SNAP_LAST = {}
SNAP_KEEP = 20          # скільки знімків тримати на файл
SNAP_MIN_GAP = 180      # не частіше ніж раз на 3 хв на файл
SNAP_TOTAL_MB = 60      # загальний ліміт папки знімків


def _file_rev(path):
    """Версія файлу для optimistic-lock: mtime + size (наносекунди).

    int(st_mtime) мав 1-секундну гранулярність: дві правки тієї ж довжини
    в межах секунди давали однаковий rev, і конфлікт не виявлявся.
    """
    try:
        st = os.stat(path)
        ns = int(getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)))
        return "%d-%d" % (ns, int(st.st_size))
    except OSError:
        return "0-0"


def _snapshot_before_save(path, tag):
    """Копія файлу перед перезаписом: не частіше 3 хв, максимум 20 на файл."""
    try:
        if not os.path.exists(path) or os.path.getsize(path) < 3:
            return
        now = time.time()
        if now - float(_SNAP_LAST.get(tag) or 0) < SNAP_MIN_GAP:
            return
        _SNAP_LAST[tag] = now
        os.makedirs(BACKUP_DIR, exist_ok=True)
        nm = "snap_%s_%s.json" % (tag, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(path, os.path.join(BACKUP_DIR, nm))
        olds = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("snap_" + tag + "_"))
        for f in olds[:-SNAP_KEEP]:
            try:
                os.remove(os.path.join(BACKUP_DIR, f))
            except OSError:
                pass
        # загальний ліміт папки
        files = [os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR)
                 if f.startswith("snap_") and f.endswith(".json")]
        total = sum(os.path.getsize(x) for x in files if os.path.exists(x))
        if total > SNAP_TOTAL_MB * 1024 * 1024:
            for x in sorted(files, key=lambda z: os.path.getmtime(z))[:-SNAP_KEEP]:
                try:
                    os.remove(x)
                except OSError:
                    pass
    except Exception as e:
        print(f"  ⚠ snapshot {tag}: {e}", flush=True)


_SNAP_TAGS = None


def _atomic_dump(path, obj):
    global _SNAP_TAGS
    if _SNAP_TAGS is None:
        # теги БЕЗ префікса "snap_": _snapshot_before_save() сам додає "snap_",
        # інакше виходило snap_snap_pl_*, які не відновлювались
        _SNAP_TAGS = {PL_FILE: "pl", ED_FILE: "ed",
                      INVENTORY_FILE: "inv", SETTINGS_FILE: "settings",
                      MAIL_QUEUE_FILE: "mail"}
    _tag = _SNAP_TAGS.get(path)
    if _tag:
        _snapshot_before_save(path, _tag)
    _atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False))

def _audit(event, **detail):
    """Журнал дій: останні 500 подій, без секретів і паролів."""
    try:
        row = {"ts": round(time.time(), 3), "event": str(event)[:80],
               "detail": {str(k)[:40]: (str(v)[:300] if not isinstance(v, (int, float, bool)) else v)
                          for k, v in (detail or {}).items()}}
        with _WRITE_LOCK:
            rows = _read_json(AUDIT_FILE, []) or []
            if not isinstance(rows, list):
                rows = []
            rows.append(row)
            _atomic_dump(AUDIT_FILE, rows[-500:])
    except Exception as e:
        print(f"  ⚠ audit: {e}", flush=True)


def _quarantine(path):
    """Копіює пошкоджений файл поруч як .corrupt-<ts>, щоб його не втратити."""
    try:
        dst = f"{path}.corrupt-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(path, dst)
        print(f"  ⚠ Corrupted file saved as {os.path.basename(dst)}", flush=True)
        return dst
    except Exception:
        return ""

def _read_json_strict(path, default):
    """Як _read_json, але НЕ ховає помилку: битий файл → виняток, а не «0 записів»."""
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ─────────────────────────────────────────────────
# 💵 КОМІСІЇ — єдине джерело істини (віддаються в JS через __FEE_CONFIG__)
#   fees   — комісія майданчика, яку рахує P&L
#   payout — додаткові витрати на вивід грошей, які враховує калькулятор ціни
#   ed     — комісія ELDORADO
# ─────────────────────────────────────────────────
PLATFORM_FEES = {"zeusx": 0.10, "funpay": 0.0, "eldorado": 0.10, "other": 0.0,
                 "g2g": 0.08, "gameflip": 0.10, "pa": 0.13}
PAYOUT_FEES   = {"zeusx": 0.015, "funpay": 0.06, "g2g": 0.02, "gameflip": 0.0, "pa": 0.02}
PAYOUT_DAYS_DEFAULT = {"g2g": 7, "gameflip": 3, "pa": 7, "zeusx": 3,
                       "funpay": 3, "eldorado": 3, "other": 3}
ED_FEE        = 0.10

DEFAULT_PLATFORM_FEES = dict(PLATFORM_FEES)


def _apply_fee_profiles(st):
    """Застосовує збережені дефолтні комісії до PLATFORM_FEES."""
    fp = (st or {}).get("fee_profiles") or {}
    for k in ("funpay", "eldorado", "other"):
        try:
            v = float(fp.get(k))
            if 0.0 <= v <= 1.0:
                PLATFORM_FEES[k] = v
        except (TypeError, ValueError):
            pass


# ZeusX: комісія залежить від рангу продавця (5–10%).
# Точну ставку продавець бачить у кабінеті; це стартові пресети,
# які можна перебити полем «Комісія %».
ZEUSX_TIERS = [
    {"id": "iron",      "name": "Iron",      "fee": 0.10, "criteria": "Default"},
    {"id": "bronze",    "name": "Bronze",    "fee": 0.09, "criteria": ">$300 total successful sales"},
    {"id": "silver",    "name": "Silver",    "fee": 0.08, "criteria": ">$1,000 total successful sales"},
    {"id": "gold",      "name": "Gold",      "fee": 0.07, "criteria": ">$10,000 total successful sales"},
    {"id": "platinum",  "name": "Platinum",  "fee": 0.06, "criteria": ">$100,000 total successful sales"},
    {"id": "vibranium", "name": "Vibranium", "fee": 0.05, "criteria": "Invitation / admin approval only"},
]

# Майданчики для калькулятора «де вигідніше продавати» (комісії орієнтовні!)
MARKETPLACES = [
    {"id": "funpay",   "name": "FunPay",           "emoji": "🔵", "fee": 0.0,   "payout": 0.06,  "note": "продавець отримує повну суму; комісія 3–6% + мін. — лише на виводі"},
    {"id": "ggsel",    "name": "GGsel",            "emoji": "🔴", "fee": 0.05,  "payout": 0.0,   "note": ""},
    {"id": "own",      "name": "Своя вітрина",     "emoji": "🏠", "fee": 0.05,  "payout": 0.03,  "note": ""},
    {"id": "z2u",      "name": "Z2U",              "emoji": "🟣", "fee": 0.07,  "payout": 0.02,  "note": ""},
    {"id": "g2g",      "name": "G2G",              "emoji": "🟢", "fee": 0.08,  "payout": 0.02,  "note": "8% seller fee + payout"},
    {"id": "gameflip", "name": "Gameflip",         "emoji": "🎮", "fee": 0.10,  "payout": 0.0,   "note": "10% seller fee; payment fees may apply"},
    {"id": "zeusx",    "name": "ZeusX",            "emoji": "⚡", "fee": 0.10,  "payout": 0.005, "note": "5–10% залежно від рангу продавця"},
    {"id": "eldorado", "name": "Eldorado",         "emoji": "🟡", "fee": 0.10,  "payout": 0.0,   "note": "10% для акаунтів; окремі ігри 15–30%"},
    {"id": "pa",       "name": "PlayerAuctions",   "emoji": "🅿️", "fee": 0.13,  "payout": 0.02,  "note": ""},
    {"id": "tg",       "name": "Telegram (прямо)", "emoji": "✈️", "fee": 0.0,   "payout": 0.0,   "note": ""},
]

MAX_RECORDS = 20000
_DATE_RE = None










_EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]+\s*")








# ─────────────────────────────────────────────────
# 💼 ПЛАТФОРМИ: ZeusX / FunPay / Eldorado
#   Дані з кабінетів за збереженими cookie. Нові продажі → у чергу 📥.
# ─────────────────────────────────────────────────
# ─────────────────────────────────────────────────



# ─────────────────────────────────────────────────
# 🇨🇳 TAOBAO: ціни постачальників з Китаю (збирає колектор на ПК)
# ─────────────────────────────────────────────────
# ─────────────────────────────────────────────────

def _taobao_en(title):
    """Переклад на англійську (taobao_core)."""
    return taobao_core.translate(title) if taobao_core else str(title or "")[:160]




def _taobao_region(title):
    """Регіон сервера (taobao_core)."""
    return taobao_core.region(title) if taobao_core else ""


def _taobao_segment(title):
    """Тип лота (taobao_core)."""
    return taobao_core.segment(title) if taobao_core else "other"


_TAOBAO_GAME_PATTERNS = (taobao_core.GAME_PATTERNS if taobao_core else {})


AUTH_HASH = os.environ.get("GT_AUTH_HASH", "")







_load_secrets()



_VAULT_PREFIX = "enc:v1:"


def _vault_key():
    """Fernet-ключ з .gt_secrets.json; створюється один раз."""
    try:
        from cryptography.fernet import Fernet
    except Exception:
        return None
    s = _read_json(SECRETS_FILE, {}) or {}
    k = str(s.get("vault_key") or "")
    if not k:
        k = Fernet.generate_key().decode()
        _save_secrets({"vault_key": k})
    return k.encode()




def _vault_enabled():
    return bool((_read_json(SETTINGS_FILE, {}) or {}).get("vault_enabled"))


def _vault_encrypt(text):
    key = _vault_key()
    if not key:
        raise ValueError("cryptography не встановлено")
    from cryptography.fernet import Fernet
    return _VAULT_PREFIX + Fernet(key).encrypt(str(text).encode("utf-8")).decode()


def _vault_decrypt(value):
    s = str(value or "")
    if not s.startswith(_VAULT_PREFIX):
        return s
    key = _vault_key()
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet
        return Fernet(key).decrypt(s[len(_VAULT_PREFIX):].encode()).decode("utf-8")
    except Exception:
        # ключ неправильний/пошкоджений: повертаємо None, щоб НЕ затерти шифротекст
        return None


# ─────────────────────────────────────────────────
# ПОСТАЧАЛЬНИКИ (Shopify — де закуповувати)
# ─────────────────────────────────────────────────










def _device_version():
    try:
        return str(int((_read_json(SECRETS_FILE, {}) or {}).get("device_version") or 0))
    except Exception:
        return "0"














def _load_extra_suppliers():
    """Додає постачальників, яких користувач вписав у налаштуваннях."""
    try:
        _st = _read_json(SETTINGS_FILE, {}) or {}
        for x in (_st.get("suppliers_extra") or []):
            if not isinstance(x, dict):
                continue
            _k = str(x.get("key") or "")[:16]
            if not _k or not x.get("base"):
                continue
            _base = str(x.get("base"))[:200]
            # збережений раніше URL теж перевіряємо: private/loopback/file-схеми
            # не мають ставати запитами сервера (SSRF) після перезапуску.
            if not _url_public_ok(_base):
                print(f"  ⚠ suppliers_extra «{_k}»: URL не публічний http(s) — пропущено",
                      flush=True)
                continue
            SUPPLIERS.setdefault(_k, {"name": str(x.get("name") or _k)[:40],
                                      "base": _base,
                                      "color": x.get("color") or "#7c8f6a",
                                      "emoji": x.get("emoji") or "\u25cf"})
    except Exception as e:
        print(f"  ⚠ suppliers_extra: {e}", flush=True)


SUPPLIERS = {
  # Додайте свої Shopify-магазини тут (або через ⚙ → Постачальники).
  # Приклад:
  # "demo": {"name": "Demo Shop", "base": "https://example-shop.com",
  #          "color": "#7c8f6a", "emoji": "\u25cf"},
  }
_supplier_cache = []
_supplier_seen  = {}   # {product_id: {"seen_at","updated_at","price","available","history"}}
_price_drops    = []   # зниження цін за поточне оновлення (для алерту в TG)
# Кеші лежать у каталозі даних (_BASE_DIR / GT_DATA_DIR), а не поруч з кодом:
# інакше один інстанс/тест перезаписує кеш іншого і встановлена копія пише в Program Files.
_CACHE_FILE = str(_BASE_DIR / ".gt_cache.json")
SUP_CACHE_FILE = str(_BASE_DIR / ".gt_suppliers.json")



# ── пароль входу: увімкнений лише якщо користувач сам попросив ────


# ВАЖЛИВО: виклик _auth_from_settings() перенесено ПІСЛЯ визначення _read_json()
# (див. нижче). Раніше NameError ковтався, і на холодному старті AUTH_MODE ставав
# "off" — свіжий інстал з паролем/2FA відкривався без авторизації.



def _save_file_cache():
    try:
        _atomic_dump(_CACHE_FILE, {"sup_seen": _supplier_seen})
    except Exception as e:
        print(f"  ⚠ Cache save failed: {e}")


def _save_sup_cache():
    try:
        _atomic_dump(SUP_CACHE_FILE, _supplier_cache)
    except Exception as e:
        print(f"  ⚠ Product cache save failed: {e}")


def _read_json(path, default):
    """Безпечне читання JSON: будь-яка помилка → default."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


# Вирішуємо режим входу ЛИШЕ після появи _read_json(), інакше на холодному
# старті читання налаштувань/секретів падало з NameError і AUTH_MODE = "off"
# (свіжий інстал з auth_enabled/auth_hash ставав відкритим).
_auth_from_settings()


# ─────────────────────────────────────────────────
# НАЛАШТУВАННЯ: курс, Telegram, хмарний бекап
# ─────────────────────────────────────────────────
_DEFAULT_TG = {"token": "", "chat_id": "", "enabled": False,
               "notify_mail": True, "notify_price": True, "notify_new": True}


_TG_DEFAULTS = {
    "order": True, "message": True, "watchdog": True,
    "agent": False, "digest": False, "new": False,
    "price": False, "restock": False, "deal": False,
    "deadstock": False,
}





# ─────────────────────────────────────────────────
# 📧 GMAIL → TELEGRAM
#   Скрапінг пошти: нові замовлення / повідомлення FunPay, ZeusX, Eldorado.
#   Налаштування: ⚙️ → Gmail (адреса + App Password), або .gt_secrets.json:
#     {"gmail_user": "...@gmail.com", "gmail_pass": "xxxx xxxx xxxx xxxx"}
# ─────────────────────────────────────────────────
GMAIL_CHECK_INTERVAL = 120          # кожні 2 хвилини
_MAIL_SENDERS = ("funpay", "zeusx", "eldorado.gg", "eldorado", "talkjs.com")
_MAIL_FOLDER_HINTS = ("inbox", "updates", "promotions", "all mail",
                      "онов", "уведом", "промо", "важлив")

_gmail_lock = threading.Lock()
_gmail_state = {"seen": [], "last_check": 0, "last_ok": 0, "last_error": "",
                "last_found": 0, "last_sent": 0, "runs": 0}
_gmail_last_log = {"error": "", "at": 0.0}










def _mail_hdr(value):
    """Декодує заголовок листа (RFC 2047) у звичайний текст."""
    try:
        import email.header
        out = []
        for part, enc in email.header.decode_header(value or ""):
            out.append(part.decode(enc or "utf-8", "replace") if isinstance(part, bytes)
                       else str(part))
        return " ".join(" ".join(out).split())
    except Exception:
        return " ".join(str(value or "").split())
















def _mail_key(msg, subject, sender, body):
    """Стабільний ключ листа: Message-ID, інакше хеш вмісту.

    Ключ folder:uid не годиться — Gmail показує той самий лист у кількох
    папках (INBOX + Updates + All Mail), і без цього були дублі в Telegram.
    """
    import hashlib
    mid = str(msg.get("Message-ID") or "").strip()
    if mid:
        mid = re.sub(r"[^A-Za-z0-9@._:+-]", "", mid)[:160]
        if mid:
            return "mid:" + mid
    raw = "|".join([subject or "", sender or "", str(msg.get("Date") or ""), (body or "")[:200]])
    return "sha:" + hashlib.sha1(raw.encode("utf-8", "replace"),
                                usedforsecurity=False).hexdigest()


_URL_RE = re.compile(r"https?://\S+")










# ─────────────────────────────────────────────────
# 🔑 СТОРІНКА ВХОДУ (замість браузерного Basic-діалогу)
# ─────────────────────────────────────────────────
LOGIN_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in · Ledger</title>
<link rel="icon" href="/ledger.svg?v=2" type="image/svg+xml">
<link rel="icon" type="image/png" sizes="32x32" href="/app-icon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="/favicon-32-v5.png">
<link rel="apple-touch-icon" sizes="180x180" href="/app-icon-180.png">
<link rel="shortcut icon" href="/favicon-v5.ico">
<style>
:root{--bg:#0b0c0e;--card:#111214;--brd:#26282c;--tx:#edeef0;--mu:#8a8f98;--a1:#edeef0}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;display:flex;align-items:center;justify-content:center;background:var(--bg);
color:var(--tx);font-family:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
-webkit-font-smoothing:antialiased;
background-image:radial-gradient(900px 420px at 50% -20%,rgba(255,255,255,.045),transparent 70%)}
.box{width:100%;max-width:352px;background:var(--card);border:1px solid var(--brd);
border-radius:14px;padding:28px 26px 24px;box-shadow:0 24px 70px rgba(0,0,0,.55)}
.brand{display:flex;align-items:center;gap:9px;margin-bottom:22px}
.brand svg{width:18px;height:18px;flex:none}
.brand b{font-size:15px;font-weight:600;letter-spacing:-.01em}
h1{font-size:17px;font-weight:600;margin:0 0 6px;letter-spacing:-.01em}
p{color:var(--mu);font-size:12.5px;line-height:1.5;margin:0 0 18px}
input{width:100%;padding:11px 13px;border-radius:9px;border:1px solid var(--brd);
background:#0d0e10;color:var(--tx);font-size:15px;margin-bottom:10px;font-family:inherit}
input:focus{outline:none;border-color:#4a4d54}
button{width:100%;padding:11px;border-radius:9px;border:1px solid #2c2f34;background:var(--a1);
color:#0b0c0e;font-weight:600;font-size:14px;cursor:pointer;font-family:inherit}
button:hover{filter:brightness(.94)}
button:disabled{opacity:.55;cursor:default}
.err{color:#ef6b6b;font-size:12.5px;min-height:16px;margin-top:10px}
.ok{color:#5fbf7f;font-size:12.5px;margin-top:10px}
.lang{display:flex;gap:10px;justify-content:center;margin-top:16px;font-size:11.5px}
.lang a{color:var(--mu);text-decoration:none;cursor:pointer}
.lang a.on{color:var(--tx)}
</style></head><body>
<form class="box">
  <div class="brand">
    <img src="/app-icon-192.png" width="18" height="18" style="border-radius:5px;flex:none" alt="Ledger">
    <b>Ledger</b>
  </div>
  <h1 id="t1">Sign in</h1>
  <p id="t2">Enter the password. This device stays signed in for a year.</p>
  <input id="pw" type="password" placeholder="Password" autofocus autocomplete="current-password">
  <input id="otp" type="text" inputmode="text" maxlength="20" placeholder="2FA code or recovery code" autocomplete="one-time-code" style="letter-spacing:.12em">
  <button id="btn" type="submit">Continue</button>
  <div class="err" id="err"></div>
  <div style="text-align:center;margin:10px 0 0"><a href="#" id="forgotLink" style="color:#8b95a9;font-size:12px;text-decoration:none"><span id="forgot">Forgot password?</span></a></div>
  <div class="lang">
    <a id="l-uk">UA</a>
    <a id="l-en" class="on">EN</a>
    <a id="l-ru">RU</a>
  </div>
  <div style="margin-top:18px;text-align:center;font-size:12px">
    <a href="https://t.me/ledger_os" target="_blank" rel="noopener" style="color:#7ad3a1;text-decoration:none">Telegram</a>
    <span style="color:#566070">·</span>
    <a href="https://discord.gg/eMBXnKA3Pa" target="_blank" rel="noopener" style="color:#7ad3a1;text-decoration:none">Discord</a>
  </div>
</form>
<script nonce="__CSP_NONCE__">
var L = {
  uk:{title:'Вхід · Ledger',t1:'Вхід',t2:'Введіть пароль. Цей пристрій запам’ятається на рік.',ph:'Пароль',btn:'Увійти',err:'Введіть пароль',wrong:'Невірний пароль',otpWrong:'Невірний код 2FA',otpReq:'Введіть код 2FA',tooMany:'Забагато спроб — спробуйте пізніше',net:'Помилка мережі: ',ok:'Входимо…',forgot:'Забули пароль?',otp:'Код 2FA або код відновлення',recEmail:'Пошта для відновлення',recCode:'Код із листа',recNew:'Новий пароль (мін. 8 символів)',recDone:'Пароль змінено. Увійдіть із новим паролем.',recBadCode:'Невірний або прострочений код',recNoCfg:'Відновлення пароля не налаштоване',recSendFail:'Не вдалося надіслати лист',recShort:'Пароль має бути мінімум 8 символів'},
  en:{title:'Sign in · Ledger',t1:'Sign in',t2:'Enter the password. This device stays signed in for a year.',ph:'Password',btn:'Continue',err:'Enter the password',wrong:'Wrong password',otpWrong:'Wrong 2FA code',otpReq:'Enter the 2FA code',tooMany:'Too many attempts — try again later',net:'Network error: ',ok:'Signing in…',forgot:'Forgot password?',otp:'2FA code or recovery code',recEmail:'Recovery email',recCode:'Code from email',recNew:'New password (min 8 characters)',recDone:'Password reset. Sign in with the new password.',recBadCode:'Invalid or expired code',recNoCfg:'Password recovery is not configured',recSendFail:'Failed to send the email',recShort:'Password must be at least 8 characters'},
  ru:{title:'Вход · Ledger',t1:'Вход',t2:'Введите пароль. Это устройство запомнится на год.',ph:'Пароль',btn:'Войти',err:'Введите пароль',wrong:'Неверный пароль',otpWrong:'Неверный код 2FA',otpReq:'Введите код 2FA',tooMany:'Слишком много попыток — попробуйте позже',net:'Ошибка сети: ',ok:'Входим…',forgot:'Забыли пароль?',otp:'Код 2FA или код восстановления',recEmail:'Почта для восстановления',recCode:'Код из письма',recNew:'Новый пароль (мин. 8 символов)',recDone:'Пароль изменён. Войдите с новым паролем.',recBadCode:'Неверный или просроченный код',recNoCfg:'Восстановление пароля не настроено',recSendFail:'Не удалось отправить письмо',recShort:'Пароль должен быть минимум 8 символов'}
};
var cur = 'en';
function setL(l){
  cur = l;
  var x = L[l];
  document.title = x.title;
  document.documentElement.lang = l;
  document.getElementById('t1').textContent = x.t1;
  document.getElementById('t2').textContent = x.t2;
  document.getElementById('pw').placeholder = x.ph;
  document.getElementById('otp').placeholder = x.otp;
  document.getElementById('forgot').textContent = x.forgot;
  document.getElementById('btn').textContent = x.btn;
  ['uk','en','ru'].forEach(function(k){
    var a = document.getElementById('l-'+k);
    if(a){ a.className = (k===l ? 'on' : ''); }
  });
  try{ localStorage.setItem('gt_lang', l); }catch(e){}
}
try{ var s = localStorage.getItem('gt_lang'); if(s && L[s]) setL(s); }catch(e){}
function loginErr(x, d, status){
  var c = (d && d.error_code) || '';
  if(c === 'invalid_password') return x.wrong;
  if(c === 'invalid_otp') return x.otpWrong;
  if(c === 'otp_required') return x.otpReq;
  if(c === 'too_many_attempts') return x.tooMany;
  if(d && d.error) return String(d.error);
  return status === 401 ? x.wrong : (x.wrong + ' (' + status + ')');
}
async function go(e){
  e.preventDefault();
  var pw = document.getElementById('pw').value;
  var otp = document.getElementById('otp').value.trim();
  var err = document.getElementById('err'), btn = document.getElementById('btn');
  var x = L[cur];
  if(!pw){ err.textContent = x.err; return false; }
  btn.disabled = true; err.textContent = '';
  try{
    var r = await fetch('/api/login', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({password: pw, otp: otp})});
    var d = await r.json().catch(function(){ return {}; });
    if(r.ok && d.ok){ err.className = 'ok'; err.textContent = x.ok; location.href = '/'; }
    else { err.className = 'err'; err.textContent = loginErr(x, d, r.status); btn.disabled = false; }
  }catch(ex){ err.className = 'err'; err.textContent = x.net + ex.message; btn.disabled = false; }
  return false;
}
function recErr(x, d, status){
  var c = (d && d.error_code) || '';
  if(c === 'recovery_not_configured') return x.recNoCfg;
  if(c === 'too_many_requests' || c === 'too_many_attempts') return x.tooMany;
  if(c === 'email_send_failed') return x.recSendFail;
  if(c === 'invalid_code') return x.recBadCode;
  if(c === 'password_too_short') return x.recShort;
  return (d && d.error) ? String(d.error) : ('Error ' + status);
}
async function recoverPw(){
  var x = L[cur];
  var email = prompt(x.recEmail);
  if(!email) return;
  try{
    var r = await fetch('/api/auth/recovery/request',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:email})});
    var d = await r.json().catch(function(){return {};});
    if(!d.ok){ alert(recErr(x, d, r.status)); return; }
    var code = prompt(x.recCode);
    if(!code) return;
    var np = prompt(x.recNew);
    if(!np) return;
    var r2 = await fetch('/api/auth/recovery/confirm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:email,code:code,new_password:np})});
    var d2 = await r2.json().catch(function(){return {};});
    if(d2.ok){ alert(x.recDone); }
    else { alert(recErr(x, d2, r2.status)); }
  }catch(e){ alert(x.net + e.message); }
}
/* CSP: жодних inline-обробників — усе через addEventListener. */
(function(){
  var f = document.querySelector('form.box');
  if(f) f.addEventListener('submit', function(ev){ go(ev); });
  var fl = document.getElementById('forgotLink');
  if(fl) fl.addEventListener('click', function(ev){ ev.preventDefault(); recoverPw(); });
  ['uk','en','ru'].forEach(function(k){
    var a = document.getElementById('l-' + k);
    if(a) a.addEventListener('click', function(){ setL(k); });
  });
})();
</script></body></html>"""


def _login_html():
    """Login page: Ledger for local, Ledger+ for hosted instances."""
    import base64 as _b64
    try:
        with open(os.path.join(str(_ASSETS_DIR), "ledger-192.png"), "rb") as _fh:
            _uri = "data:image/png;base64," + _b64.b64encode(_fh.read()).decode("ascii")
        _img = ('<img src="' + _uri + '" width="20" height="20" '
                'style="border-radius:5px;flex:none" alt="Ledger">')
        h = LOGIN_HTML.replace(
            '<img src="/app-icon-192.png" width="18" height="18" style="border-radius:5px;flex:none" alt="Ledger">',
            _img)
    except Exception:
        h = LOGIN_HTML
    if not PLUS_MODE:
        return h
    # icon stays the base mark; the wordmark + HOSTED badge carry the Plus identity
    h = h.replace("<title>Sign in · Ledger</title>", "<title>Sign in · Ledger+</title>")
    for _href in ("/app-icon-32.png", "/app-icon.svg", "/app-icon-192.png",
                  "/app-icon-180.png", "/favicon-v5.ico", "/favicon-32-v5.png"):
        h = h.replace('href="' + _href + '"', 'href="' + _href + '?v=14"')
    h = h.replace("'Вхід · Ledger'", "'Вхід · Ledger+'")
    h = h.replace("'Sign in · Ledger'", "'Sign in · Ledger+'")
    h = h.replace("'Вход · Ledger'", "'Вход · Ledger+'")
    h = h.replace("<b>Ledger</b>",
                  "<b>Ledger<span style=\"color:#7ad3a1\">+</span></b>"
                  "<span style=\"margin-left:8px;padding:2px 7px;border:1px solid #2f6b4f;"
                  "border-radius:999px;color:#7ad3a1;font-size:9px;letter-spacing:.1em\">HOSTED 24/7</span>")
    return h


# ─────────────────────────────────────────────────
# 🤖 TELEGRAM-БОТ (команди): /stats /balance /new /taobao /help
# ─────────────────────────────────────────────────
def _tg_api(method, payload, timeout=40):
    """Виклик Telegram Bot API."""
    cfg = _tg_cfg()
    token = cfg.get("token") or ""
    if not token:
        raise RuntimeError("немає токена Telegram")
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _bot_stats():
    today = datetime.date.today().isoformat()
    mon = today[:7]
    pl = _read_json(PL_FILE, []) or []
    ed = _read_json(ED_FILE, []) or []
    def agg(rows, date_key, sell_key, profit_key=None):
        n, sell, prof = 0, 0.0, 0.0
        for r in rows:
            n += 1
            sell += float(r.get(sell_key) or 0)
            if profit_key:
                prof += float(r.get(profit_key) or 0) - float(r.get("expenses") or 0)
            else:
                exp = float(r.get("expenses") or 0)
                after = r.get("afterFee")
                if after not in (None, ""):
                    prof += float(after) - exp
                else:
                    prof += (float(r.get("sell") or 0) * (1 - _fee_pct_of(r))
                             - float(r.get("buy") or 0) - exp)
        return n, sell, prof
    def block(label, pred):
        rows_pl = [r for r in pl if pred(str(r.get("date") or ""))]
        rows_ed = [r for r in ed if pred(str(r.get("date") or ""))]
        n1, s1, p1 = agg(rows_pl, "date", "sell")
        n2, s2, p2 = agg(rows_ed, "date", "price", "profit")
        return ("<b>%s</b>: %d продажів · виторг <b>$%.2f</b> · прибуток <b>$%.2f</b>"
                % (label, n1 + n2, s1 + s2, p1 + p2))
    lines = ["📊 <b>Статистика</b>",
             block("Сьогодні", lambda d: d == today),
             block("Цей місяць", lambda d: d.startswith(mon))]
    try:
        an = _analytics()
        top = (an.get("games") or [{}])[0]
        lines.append("Топ-гра: <b>%s</b> — $%.2f" % (_html_mod.escape(str(top.get("game", "—"))),
                                                     float(top.get("profit") or 0)))
        lines.append("Мертвих лотів: %s" % (an.get("dead_total") or 0))
    except Exception:
        pass
    return "\n".join(lines)


def _bot_balance():
    try:
        d = platforms_data()
    except Exception as e:
        return "⚠ не вдалось прочитати платформи: %s" % str(e)[:80]
    z = d.get("zeusx") or {}
    f = d.get("funpay") or {}
    e = d.get("eldorado") or {}
    lines = ["💼 <b>Платформи</b>"]
    if z.get("ok"):
        lines.append("⚡ ZeusX: баланс <b>$%.2f</b> · в обробці $%.2f · виведено $%.2f"
                     % (float(z.get("balance") or 0), float(z.get("on_going") or 0),
                        float(z.get("withdraw") or 0)))
        lines.append("   замовлень: %s (✅%s · ⏳%s · ↩%s)" % (
            z.get("orders_all"), z.get("orders_good"), z.get("orders_pending"),
            z.get("orders_refunded")))
    else:
        lines.append("⚡ ZeusX: %s" % (z.get("error") or "немає даних"))
    if f.get("ok"):
        lines.append("🔵 FunPay: замовлень у списку %s" % f.get("orders_count"))
    else:
        lines.append("🔵 FunPay: %s" % (f.get("error") or "немає даних"))
    if e.get("ok"):
        lines.append("🟡 Eldorado: %s продажів · прибуток <b>$%.2f</b>"
                     % (e.get("count"), float(e.get("profit") or 0)))
    return "\n".join(lines)


def _bot_new():
    _mailq_load()
    items = list(_mail_queue)[-5:]
    if not items:
        return "📥 Черга порожня — нових замовлень немає"
    lines = ["📥 <b>Останні в черзі</b> (%d)" % len(items)]
    for x in reversed(items):
        price = x.get("price")
        lines.append("• %s · %s%s — %s" % (
            _html_mod.escape(str(x.get("platform") or "?")),
            ("$%.2f · " % float(price)) if price else "",
            _html_mod.escape((x.get("subject") or "")[:50]),
            _html_mod.escape(str(x.get("status") or "new"))))
    return "\n".join(lines)


def _bot_taobao():
    try:
        idx = _taobao_sup_index()
    except Exception:
        idx = {}
    deals = []
    for x in (_taobao.get("items") or []):
        sup = idx.get(x.get("game") or "")
        if not sup or not x.get("price_usd"):
            continue
        landed = float(x["price_usd"]) * (1 + LANDED_PCT)
        if landed > 0:
            deals.append((sup["min"] / landed, landed, x))
    if not deals:
        return "🏮 Taobao: база порожня або немає порівняння"
    deals.sort(key=lambda t: -t[0])
    lines = ["🏮 <b>Вигідні лоти Taobao</b> · ≥%.0fx" % float((_read_json(SETTINGS_FILE, {}) or {}).get("deal_x") or 5)]
    for ratio, landed, x in deals[:5]:
        title = _html_mod.escape((x.get("title_en") or x.get("title_cn") or "")[:45])
        url = _html_mod.escape(str(x.get("href") or ""), quote=True)
        link = '<a href="%s">%s</a>' % (url, title) if url else title
        lines.append("• %s — <b>×%.1f</b> · $%.2f" % (link, ratio, landed))
    if len(deals) > 5:
        lines.append("…і ще %d" % (len(deals) - 5))
    return "\n".join(lines)


_TG_KEYBOARD = {
    "keyboard": [[{"text": "📊 Статистика"}, {"text": "💼 Баланс"}],
                 [{"text": "📥 Замовлення"}, {"text": "🏮 Taobao"}]],
    "resize_keyboard": True,
    "is_persistent": True,
}

_LABEL_CMDS = (("статистика", "stats"), ("баланс", "balance"),
               ("замовлення", "new"), ("taobao", "taobao"), ("склад", "stock"))


def _tg_bot_cmd(text):
    raw = (text or "").strip()
    low = raw.lower()
    # натиснута плашка меню → відповідна команда
    for label, cmd_name in _LABEL_CMDS:
        if label in low and not raw.startswith("/"):
            return _tg_bot_cmd("/" + cmd_name)
    cmd = raw.split()[0].lower().lstrip("/").split("@")[0] if raw else ""
    if cmd in ("start", "help", ""):
        return ("🤖 <b>Game Tracker</b>\n"
                "/stats — продажі сьогодні й за місяць\n"
                "/balance — баланс ZeusX / FunPay / Eldorado\n"
                "/new — останні замовлення з черги\n"
                "/taobao — топ вигідних лотів\n"
                "/stock — склад (що є в наявності)")
    if cmd == "stats":
        return _bot_stats()
    if cmd == "balance":
        return _bot_balance()
    if cmd == "new":
        return _bot_new()
    if cmd == "taobao":
        return _bot_taobao()
    if cmd == "stock":
        d = inventory_data()
        lines = ["📦 <b>Склад</b>",
                 "на складі: <b>%s</b> · заморожено <b>$%.2f</b>"
                 % (d.get("in_stock"), float(d.get("frozen") or 0)),
                 "продано: %s · витрачено всього $%.2f"
                 % (d.get("sold"), float(d.get("cost_total") or 0))]
        for x in [i for i in d.get("items") or [] if i.get("status") == "in_stock"][-5:]:
            lines.append("• %s · $%.2f · %s"
                         % (_html_mod.escape(str(x.get("game") or "—")),
                            float(x.get("cost") or 0),
                            _html_mod.escape(str(x.get("account_hint") or x.get("title") or ""))))
        return "\n".join(lines)
    return "Невідома команда. /help — список"


def _tg_bot_handle(update, allowed_chat):
    """Одна update → текст відповіді або None (чужий чат/не команда)."""
    msg = update.get("message") or {}
    chat = str((msg.get("chat") or {}).get("id") or "")
    text = (msg.get("text") or "").strip()
    low = text.lower()
    is_cmd = text.startswith("/") or any(lbl in low for lbl, _ in _LABEL_CMDS)
    if not is_cmd:
        return None
    if allowed_chat and chat != str(allowed_chat):
        return None
    return _tg_bot_cmd(text)


_wd_state = {"fails": 0, "down": False}


def _funpay_orders_loop():
    """Кожні 10 хв: нові замовлення FunPay → у чергу 📥 (якщо є cookie)."""
    while True:
        try:
            ck = str((_read_json(SECRETS_FILE, {}) or {}).get("funpay_cookie") or "")
            if ck:
                n = _platforms_mod._platform_funpay_orders(ck)
                if n:
                    print(f"  🛒 FunPay: +{n} orders queued", flush=True)
        except Exception as e:
            msg = str(e)[:80]
            if "cookie" in msg.lower() or "кабінет" in msg:
                print(f"  ⚠ FunPay cookie expired: {msg}", flush=True)
            else:
                print(f"  ⚠ FunPay orders: {msg}", flush=True)
        time.sleep(600)


def _fx_usd_cny_loop():
    """Курс USD/CNY раз на 6 год (frankfurter.app, без ключа)."""
    while True:
        try:
            st = _read_json(SETTINGS_FILE, {}) or {}
            if time.time() - float(st.get("usd_cny_ts") or 0) > 6 * 3600:
                with urllib.request.urlopen(
                        "https://api.frankfurter.app/latest?from=USD&to=CNY",
                        timeout=15) as r:
                    d = json.loads(r.read().decode("utf-8", "replace"))
                rate = float((d.get("rates") or {}).get("CNY") or 0)
                if 4 < rate < 12:
                    st["usd_cny"] = round(rate, 4)
                    st["usd_cny_ts"] = time.time()
                    with _WRITE_LOCK:
                        _atomic_dump(SETTINGS_FILE, st)
                    print("  💱 " + _cl("Курс ¥/$", "FX ¥/$", "Курс ¥/$") + f" = {rate:.3f}", flush=True)
        except Exception as e:
            print(f"  ⚠ fx: {e}", flush=True)
        time.sleep(6 * 3600)


def _agent_watchdog_loop():
    """Пильнує Taobao-агента: офлайн > 2 год або збір завис > 30 хв → Telegram."""
    while True:
        try:
            now = time.time()
            seen = int(_taobao.get("agent_seen") or 0)
            st = _read_json(SETTINGS_FILE, {}) or {}
            alert = dict(st.get("agent_alert") or {})

            def mark(key, val):
                st2 = _read_json(SETTINGS_FILE, {}) or {}
                a = dict(st2.get("agent_alert") or {})
                a[key] = val
                st2["agent_alert"] = a
                with _WRITE_LOCK:
                    _atomic_dump(SETTINGS_FILE, st2)

            if seen and (now - seen) > 2 * 3600:
                if now - float(alert.get("offline_ts") or 0) > 6 * 3600:
                    if _tg_flag("agent"):
                        _tg_send("⚠️ <b>Taobao-агент не працює</b>\n"
                             "Останній звʼязок: %d хв тому.\n"
                             "Запустіть taobao_agent.bat (він є в автозапуску Windows)."
                             % int((now - seen) // 60))
                    mark("offline_ts", now)
                    print("  ⚠ agent watchdog: agent offline, alert", flush=True)
            elif seen and alert.get("offline_ts"):
                if _tg_flag("agent"):
                    _tg_send("✅ <b>Taobao-агент знову онлайн</b>")
                mark("offline_ts", 0)
                print("  ✅ agent watchdog: agent is back", flush=True)

            pg = _taobao.get("progress") or {}
            if pg.get("total") and not pg.get("finished"):
                if now - int(pg.get("ts") or 0) > 1800:
                    if now - float(alert.get("stall_ts") or 0) > 3600:
                        if _tg_flag("agent"):
                            _tg_send("⏳ <b>Збір Taobao завис</b>\n"
                                 "Прогрес: %s/%s · %s. Пройдіть капчу у вікні браузера або перезапустіть агента."
                                 % (pg.get("done"), pg.get("total"), pg.get("current") or ""))
                        mark("stall_ts", now)
                        print("  ⏳ agent watchdog: collection stuck", flush=True)
        except Exception as e:
            print(f"  ⚠ agent watchdog: {e}", flush=True)
        time.sleep(600)


def _watchdog_check(url=None):
    """Чи відповідає сайт через Caddy.

    TLS перевіряється завжди, крім локальних/приватних адрес (там зазвичай
    самопідписаний сертифікат Caddy). Health-проба не передає даних, але
    вимкнена перевірка дозволяла MITM приглушити алерти про падіння.
    """
    import ssl
    url = (url or os.environ.get("GT_WATCHDOG_URL")
           or os.environ.get("GT_HEALTH_URL", "http://127.0.0.1:8766/api/health"))
    ctx = ssl.create_default_context()
    try:
        _host = (urllib.parse.urlsplit(url).hostname or "").lower()
    except Exception:
        _host = ""
    _local = (_host == "localhost")
    try:
        _ip = ipaddress.ip_address(_host)
        _local = bool(_ip.is_loopback or _ip.is_private)
    except ValueError:
        pass
    if _local:
        # локальний/приватний вузол: сертифікат майже завжди самопідписаний
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(url, timeout=8, context=ctx) as r:
            return r.status == 200
    except Exception:
        return False


def _watchdog_loop():
    """Пильнує доступність: 2 збої поспіль → алерт у Telegram, відновлення → ✅."""
    while True:
        try:
            if _watchdog_check():
                if _wd_state["down"]:
                    _wd_state["down"] = False
                    _wd_state["fails"] = 0
                    if _tg_flag("watchdog"):
                        _tg_send("✅ <b>Трекер знову працює</b>")
                    print("  ✅ watchdog: site is back", flush=True)
            else:
                _wd_state["fails"] = int(_wd_state.get("fails") or 0) + 1
                if _wd_state["fails"] >= 2 and not _wd_state["down"]:
                    _wd_state["down"] = True
                    if not _tg_flag("watchdog"):
                        continue
                    _tg_send("⚠️ <b>Трекер недоступний</b>\n"
                             "health не відповідає через Caddy. Перевір gametracker/caddy.")
                    print("  ⚠ watchdog: site unreachable", flush=True)
        except Exception as e:
            print(f"  ⚠ watchdog: {e}", flush=True)
        time.sleep(180)


def _tg_bot_loop():
    """Long-poll getUpdates — відповідає лише власнику чату."""
    cfg = _tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")):
        return
    allowed = str(cfg.get("chat_id"))
    offset = 0
    try:
        _tg_api("setMyCommands", {"commands": [
            {"command": "buy", "description": "Ledger+ Solo — оплатити зірками"},
            {"command": "stats", "description": "Продажі сьогодні й за місяць"},
            {"command": "balance", "description": "Баланс ZeusX / FunPay / Eldorado"},
            {"command": "new", "description": "Останні замовлення"},
            {"command": "taobao", "description": "Топ вигідних лотів"},
            {"command": "stock", "description": "Склад: що є в наявності"},
            {"command": "help", "description": "Довідка"},
        ]})
    except Exception:
        pass
    print("  🤖 Telegram bot: listening for commands", flush=True)
    while True:
        try:
            resp = _tg_api("getUpdates", {"offset": offset, "timeout": 25,
                                          "allowed_updates": ["message", "pre_checkout_query"]},
                           timeout=40)
            for upd in (resp.get("result") or []):
                offset = max(offset, int(upd.get("update_id") or 0) + 1)
                if upd.get("pre_checkout_query"):
                    _q = upd["pre_checkout_query"]
                    _payload = str(_q.get("invoice_payload") or "")
                    _p_parts = _payload.split(":")
                    _ok = (len(_p_parts) >= 3 and _p_parts[0] == "ledger")
                    if _ok:
                        _plan = "team" if _p_parts[1] == "team" else "solo"
                        try:
                            _want = _stars_price(_plan)
                        except Exception:
                            _want = 0
                        _ok = (str(_q.get("currency") or "") == "XTR"
                               and int(_q.get("total_amount") or 0) == _want
                               and _p_parts[2] == "30"
                               and str((_q.get("from") or {}).get("id") or "") == allowed)
                    try:
                        _tg_api("answerPreCheckoutQuery", {
                            "pre_checkout_query_id": _q.get("id"), "ok": _ok,
                            "error_message": "" if _ok else "Unknown invoice"})
                    except Exception as _qe:
                        print(f"  ⚠ pre-checkout: {_qe}", flush=True)
                    continue
                _msg = upd.get("message") or {}
                if _msg.get("successful_payment"):
                    _tg_stars_fulfilled(_msg)
                    continue
                _txt = (_msg.get("text") or "").strip().lower()
                if _txt.startswith("/buy"):
                    _chat = str((_msg.get("chat") or {}).get("id") or "")
                    if not allowed or _chat != allowed:
                        # інвойс створює лише власник: інакше будь-хто міг
                        # змушувати бота слати рахунки/збирати статистику
                        try:
                            _tg_api("sendMessage", {"chat_id": _chat or allowed,
                                                    "text": "⛔ /buy доступна лише власнику бота."})
                        except Exception:
                            pass
                        continue
                    try:
                        _tg_send_invoice(allowed, "team" if "team" in _txt else "solo")
                    except Exception as _be:
                        print(f"  ⚠ invoice: {_be}", flush=True)
                    continue
                reply = _tg_bot_handle(upd, allowed)
                if reply:
                    try:
                        _txt = ((upd.get("message") or {}).get("text") or "")[:40]
                        print(f"  🤖 bot: «{_txt}» → replied", flush=True)
                    except Exception:
                        pass
                    try:
                        _tg_api("sendMessage", {"chat_id": allowed, "text": reply,
                                                "parse_mode": "HTML",
                                                "disable_web_page_preview": True,
                                                "reply_markup": _TG_KEYBOARD})
                    except Exception as e:
                        print(f"  ⚠ bot send: {e}", flush=True)
        except Exception as e:
            print(f"  ⚠ bot poll: {str(e)[:100]}", flush=True)
            time.sleep(10)
        time.sleep(2)


# ─────────────────────────────────────────────────
# 📦 СКЛАД: куплені акаунти → продаж (реальна маржа)
# ─────────────────────────────────────────────────
_inventory = []
_inv_lock = threading.RLock()
INV_STATUSES = ("in_stock", "sold", "written_off")


def _inv_load():
    global _inventory
    with _inv_lock:
        d = _read_json(INVENTORY_FILE, [])
        _inventory = d if isinstance(d, list) else []
        for x in _inventory:
            if isinstance(x, dict) and x.get("account"):
                plain = _vault_decrypt(x.get("account"))
                if plain is not None:
                    x["account"] = plain


INV_LIMIT = 5000


def _inv_save():
    """Запис складу. Піднімає виняток, якщо зберегти не вдалось (щоб не було тихої втрати)."""
    with _inv_lock:
        items = list(_inventory)
        if len(items) > INV_LIMIT:
            print("  ⚠ Stock: %d записів, зберігаю останні %d" % (len(items), INV_LIMIT), flush=True)
            items = items[-INV_LIMIT:]
        enc = _vault_enabled()
        data = []
        for x in items:
            y = dict(x)
            if enc and y.get("account") and not str(y.get("account")).startswith(_VAULT_PREFIX):
                y["account"] = _vault_encrypt(y.get("account"))
            data.append(y)
        _atomic_dump(INVENTORY_FILE, data)
        return True


def _inv_save_http(handler):
    """Зберегти склад для HTTP-обробника: на помилку — 500, без тихого ok:true."""
    try:
        _inv_save()
        return True
    except Exception as e:
        handler._json({"ok": False, "error": "не вдалось зберегти склад: %s" % str(e)[:120]}, code=500)
        return False




def _inv_public(x):
    """Запис без паролів: тільки підказка (перший рядок) і прапорець."""
    out = {k: v for k, v in x.items() if k != "account"}
    acc = str(x.get("account") or "")
    hint = acc.strip().splitlines()[0][:40] if acc.strip() else ""
    out["has_account"] = bool(acc.strip())
    # навіть без Vault не віддаємо логін у список: лише факт «є дані»
    out["account_hint"] = ("••••••••" if acc.strip() else "")
    return out




_RBAC_LOCK = threading.RLock()
_RBAC_FILE = str(_BASE_DIR / ".gt_rbac.json")
_RBAC_WINDOW = 3600
_RBAC_LIMIT = {"deals": 60, "inventory": 30}


def _rbac_budget(kind, n=1):
    """Ковзний годинний ліміт мутацій для не-owner ролей (п. R3-CRIT-04)."""
    if n <= 0:
        return True
    now = time.time()
    with _RBAC_LOCK:
        data = _read_json(_RBAC_FILE, {}) or {}
        ev = [float(x) for x in (data.get(kind) or []) if isinstance(x, (int, float))]
        ev = [x for x in ev if now - x < _RBAC_WINDOW]
        if len(ev) + n > _RBAC_LIMIT.get(kind, 30):
            return False
        ev.extend([now] * n)
        data[kind] = ev[-1000:]
        try:
            _atomic_dump(_RBAC_FILE, data)
        except Exception:
            pass
        return True


def _deal_damage(old, new):
    """(removed, wiped, changed) для non-owner P&L/ELDORADO save."""
    def _n(v):
        try:
            return float(v or 0)
        except Exception:
            return 0.0
    old_by = {str(r.get("id")): r for r in old if isinstance(r, dict)}
    new_by = {str(r.get("id")): r for r in new if isinstance(r, dict)}
    removed = wiped = changed = 0
    for _id, o in old_by.items():
        n = new_by.get(_id)
        if n is None:
            removed += 1
            continue
        o_sum = o.get("sell") if o.get("sell") is not None else o.get("price")
        n_sum = n.get("sell") if n.get("sell") is not None else n.get("price")
        if (str(o.get("title") or "") and not str(n.get("title") or "")) or            (_n(o_sum) > 0 and _n(n_sum) <= 0):
            wiped += 1
        if any(o.get(k) != n.get(k) for k in
               ("title", "sell", "buy", "price", "fee", "expenses",
                "afterFee", "profit", "orderId", "category")):
            changed += 1
    return removed, wiped, changed


def inventory_data():
    _inv_load()
    items = [_inv_public(x) for x in _inventory]
    stock = [x for x in items if x.get("status") == "in_stock"]
    sold = [x for x in items if x.get("status") == "sold"]
    total_cost = round(sum(float(x.get("cost") or 0) for x in items), 2)
    frozen = round(sum(float(x.get("cost") or 0) for x in stock), 2)
    # «мертвий» склад: куплено давно, досі не продано
    today = datetime.date.today()
    old_days, old_value, oldest = 0, 0.0, 0
    buckets = {7: {"count": 0, "value": 0.0}, 30: {"count": 0, "value": 0.0},
               60: {"count": 0, "value": 0.0}, 90: {"count": 0, "value": 0.0}}
    for x in stock:
        try:
            d0 = datetime.date.fromisoformat(str(x.get("date") or "")[:10])
        except ValueError:
            continue
        age = (today - d0).days
        oldest = max(oldest, age)
        cost = float(x.get("cost") or 0)
        for days in (7, 30, 60, 90):
            if age >= days:
                buckets[days]["count"] += 1
                buckets[days]["value"] += cost
        if age >= 30:
            old_days += 1
            old_value += cost
    sold_cost = round(sum(float(x.get("cost") or 0) for x in sold), 2)
    sold_days = []
    for x in sold:
        try:
            ts = float(x.get("sold_at") or 0)
            d0 = datetime.date.fromisoformat(str(x.get("date") or "")[:10])
            if ts:
                sold_days.append(max(0, (datetime.date.fromtimestamp(ts) - d0).days))
        except Exception:
            pass
    return {"ok": True, "items": items, "count": len(items),
            "in_stock": len(stock), "sold": len(sold),
            "cost_total": total_cost, "frozen": frozen,
            "sold_cost": sold_cost,
            "sell_through": round(len(sold) * 100.0 / max(1, len(sold) + len(stock)), 1),
            "avg_sold_days": round(sum(sold_days) / len(sold_days), 1) if sold_days else None,
            "aging": {str(k): {"count": v["count"], "value": round(v["value"], 2)}
                      for k, v in buckets.items()},
            "old_count": old_days, "old_value": round(old_value, 2),
            "oldest_days": oldest,
            "sources": sorted({x.get("source") for x in items if x.get("source")})}


def _cashflow_data():
    items = _read_json_strict(CASHFLOW_FILE, []) or []
    if not isinstance(items, list):
        items = []
    items = [x for x in items if isinstance(x, dict)][:5000]
    totals = {"hold": 0.0, "available": 0.0, "withdrawn": 0.0}
    today = datetime.date.today().isoformat()
    changed = False
    for x in items:
        st = str(x.get("status") or "hold")
        if st not in totals:
            st = "hold"
        ad = str(x.get("availableDate") or "")[:10]
        if st == "hold" and ad and ad <= today:
            x["status"] = "available"
            st = "available"
            changed = True
        try:
            totals[st] += float(x.get("amount") or 0)
        except (TypeError, ValueError):
            pass
    if changed:
        with _WRITE_LOCK:
            fresh = _read_json_strict(CASHFLOW_FILE, []) or []
            if isinstance(fresh, list):
                for x in fresh:
                    if not isinstance(x, dict):
                        continue
                    if (str(x.get("status") or "hold") == "hold"
                            and str(x.get("availableDate") or "")[:10]
                            and str(x.get("availableDate") or "")[:10] <= today):
                        x["status"] = "available"
                try:
                    _atomic_dump(CASHFLOW_FILE, fresh)
                except Exception:
                    pass
                items = fresh
    return {"ok": True, "items": items,
            "totals": {k: round(v, 2) for k, v in totals.items()},
            "all": round(sum(totals.values()), 2)}


def supplier_roi():
    """ROI по постачальниках: склад + прив'язані продажі P&L."""
    _inv_load()
    pl = _read_json(PL_FILE, []) or []
    by_inv = {}
    for r in pl:
        if isinstance(r, dict) and r.get("inventoryId") not in (None, ""):
            by_inv[str(r.get("inventoryId"))] = r
    today = datetime.date.today()
    agg = {}
    for x in _inventory:
        if not isinstance(x, dict):
            continue
        src = str(x.get("source") or "").strip() or "—"
        row = agg.setdefault(src, {"source": src, "items": 0, "sold": 0, "stock": 0,
                                   "cost_total": 0.0, "sold_cost": 0.0,
                                   "revenue": 0.0, "profit": 0.0, "days": []})
        row["items"] += 1
        cost = float(x.get("cost") or 0)
        row["cost_total"] += cost
        status = x.get("status") or "in_stock"
        if status == "sold":
            row["sold"] += 1
            row["sold_cost"] += cost
            sale = by_inv.get(str(x.get("id")))
            if sale:
                row["revenue"] += float(sale.get("sell") or 0)
                row["profit"] += float(sale.get("afterFee") or 0) - float(sale.get("expenses") or 0)
            try:
                ts = float(x.get("sold_at") or 0)
                d0 = datetime.date.fromisoformat(str(x.get("date") or "")[:10])
                if ts:
                    row["days"].append(max(0, (datetime.date.fromtimestamp(ts) - d0).days))
            except Exception:
                pass
        elif status == "in_stock":
            row["stock"] += 1
        # written_off / інші статуси не є ні складом, ні продажем
    out = []
    for r in agg.values():
        sold_cost = r["sold_cost"]
        out.append({
            "source": r["source"], "items": r["items"], "sold": r["sold"], "stock": r["stock"],
            "cost_total": round(r["cost_total"], 2), "sold_cost": round(sold_cost, 2),
            "revenue": round(r["revenue"], 2), "profit": round(r["profit"], 2),
            "roi": round(r["profit"] * 100.0 / sold_cost, 1) if sold_cost > 0 else 0.0,
            "sell_through": round(r["sold"] * 100.0 / max(1, r["items"]), 1),
            "avg_days": round(sum(r["days"]) / len(r["days"]), 1) if r["days"] else None,
        })
    out.sort(key=lambda x: (x["profit"], x["revenue"]), reverse=True)
    return {"ok": True, "suppliers": out, "count": len(out)}


def _inv_match(title, limit=3):
    """Схожі позиції на складі (для підказки при продажу)."""
    import difflib
    _inv_load()
    t = str(title or "").lower()
    scored = []
    for x in _inventory:
        if x.get("status") != "in_stock":
            continue
        ratio = difflib.SequenceMatcher(None, t, str(x.get("title") or "").lower()).ratio()
        if ratio >= 0.45:
            scored.append((round(ratio, 2), x))
    scored.sort(key=lambda p: -p[0])
    out = []
    for r, x in scored[:limit]:
        pub = _inv_public(x)
        pub["match"] = r
        out.append(pub)
    return out


_inv_load()


# ─────────────────────────────────────────────────
# 📥 ЧЕРГА ЗАМОВЛЕНЬ З ПОШТИ
#   Лист нічого не додає у P&L сам — він лягає в чергу, а ви одним кліком
#   переносите його в ELDORADO/P&L або ігноруєте.
# ─────────────────────────────────────────────────
_mail_queue = []
_mail_q_lock = threading.Lock()


def _mailq_load():
    global _mail_queue
    d = _read_json(MAIL_QUEUE_FILE, [])
    _mail_queue = d if isinstance(d, list) else []


def _mailq_save():
    try:
        with _mail_q_lock:
            _atomic_dump(MAIL_QUEUE_FILE, _mail_queue[-200:])
    except Exception as e:
        print(f"  ⚠ Mail queue: {e}", flush=True)


IMPORTED_FILE = str(_BASE_DIR / ".gt_imported.json")
_imported_ids = set()
_imported_lock = threading.Lock()


def _imported_load():
    d = _read_json(IMPORTED_FILE, {}) or {}
    ids = d.get("ids") if isinstance(d, dict) else (d if isinstance(d, list) else [])
    if isinstance(ids, list):
        _imported_ids.update(str(x) for x in ids if x)


def _imported_save():
    try:
        _atomic_dump(IMPORTED_FILE,
                     {"ids": sorted(_imported_ids)[-3000:], "ts": int(time.time())})
    except Exception:
        pass


def _imported_mark(ids):
    ids = [str(x) for x in ids if x]
    with _imported_lock:
        if not ids or all(i in _imported_ids for i in ids):
            return
        _imported_ids.update(ids)
        _imported_save()


def _pl_order_exists(item):
    """Чи це замовлення вже є в P&L (за orderId)."""
    oid = str(item.get("orderId") or "").strip()
    if not oid:
        return False
    try:
        rows = _read_json(PL_FILE, [])
    except Exception:
        return False
    if not isinstance(rows, list):
        return False
    return any(str(r.get("orderId") or "").strip() == oid for r in rows)


def _mailq_drop_known():
    """Прибрати з черги те, що вже імпортовано, вже є в P&L або дублює
    інший запис тієї самої угоди (той самий orderId)."""
    dropped = []
    with _mail_q_lock:
        keep = []
        seen_oids = set()
        for x in _mail_queue:
            iid = str(x.get("id") or "")
            if iid and iid in _imported_ids:
                dropped.append(iid)
                continue
            oid = str(x.get("orderId") or "").strip()
            if oid and oid in seen_oids:
                # те саме замовлення вже є в черзі (напр. «New Order» +
                # «Your order needs a reply») — лишаємо перший запис
                if iid:
                    dropped.append(iid)
                continue
            if _pl_order_exists(x):
                if iid:
                    dropped.append(iid)
                continue
            if oid:
                seen_oids.add(oid)
            keep.append(x)
        if len(keep) != len(_mail_queue):
            _mail_queue[:] = keep
            _atomic_dump(MAIL_QUEUE_FILE, _mail_queue[-200:])
    if dropped:
        _imported_mark(dropped)


def _imported_seed():
    """Підняти стан черги та список імпортованого після старту.

    ВАЖЛИВО: елементи, що ЛИШИЛИСЬ у черзі, НЕ позначаються імпортованими —
    інакше необроблене замовлення зникає при наступному рестарті (інцидент
    2026-12-02: FunPay-замовлення WPHYX4UH зникло без запису в P&L).
    """
    _mailq_load()
    _imported_load()
    _mailq_drop_known()


def _mailq_add(item):
    iid = str(item.get("id") or "")
    oid = str(item.get("orderId") or "").strip()
    if iid and iid in _imported_ids:
        return False
    if _pl_order_exists(item):
        if iid:
            _imported_mark([iid])
        return False
    with _mail_q_lock:
        if not _mail_queue:
            _mailq_load()
        if any(x.get("id") == item.get("id") for x in _mail_queue):
            return False
        # одне замовлення = один запис у черзі, навіть якщо про нього
        # прийшло кілька листів різного типу
        if oid and any(str(x.get("orderId") or "").strip() == oid for x in _mail_queue):
            return False
        _mail_queue.append(item)
        del _mail_queue[:-200]
        _atomic_dump(MAIL_QUEUE_FILE, _mail_queue[-200:])
    _maybe_auto_add_order(item)
    return True


def _mailq_get(qid):
    if not _mail_queue:
        _mailq_load()
    item = next((x for x in _mail_queue if x.get("id") == qid), None)
    if item is None:
        # можливо, запис додав інший процес (CLI/колектор) — перечитаємо під локом
        with _mail_q_lock:
            _mailq_load()
        item = next((x for x in _mail_queue if x.get("id") == qid), None)
    return item






_load_gmail_state()
_mailq_load()
_imported_seed()      # усе, що вже в черзі, не імпортуємо повторно

# 🇨🇳 TAOBAO — стан і логіка в taobao.py (залежності ін'єктуються)
# ─────────────────────────────────────────────────
import taobao as _taobao_mod

_taobao_mod.configure(read_json=_read_json, atomic_dump=_atomic_dump,
                      settings_file=SETTINGS_FILE, secrets_file=SECRETS_FILE,
                      data_file=TAOBAO_FILE, write_lock=_WRITE_LOCK,
                      supplier_cache=lambda: _supplier_cache,
                      tg_cfg=_tg_cfg, tg_send=_tg_send, html_mod=_html_mod)

_taobao = _taobao_mod._taobao
_taobao_load = _taobao_mod._taobao_load
_taobao_save = _taobao_mod._taobao_save
_taobao_upsert = _taobao_mod._taobao_upsert
_taobao_sup_index = _taobao_mod._taobao_sup_index
taobao_data = _taobao_mod.taobao_data
_TAOBAO_GAME_PATTERNS = _taobao_mod._TAOBAO_GAME_PATTERNS
USD_CNY = _taobao_mod.USD_CNY
LANDED_PCT = _taobao_mod.LANDED_PCT
TAOBAO_SKIP_GAMES = _taobao_mod.TAOBAO_SKIP_GAMES
TAOBAO_COOLDOWN = _taobao_mod.TAOBAO_COOLDOWN

# 💼 ПЛАТФОРМИ — логіка в platforms.py (залежності ін'єктуються)
# ─────────────────────────────────────────────────
import platforms as _platforms_mod

_platforms_mod.configure(ua=UA, secrets_file=SECRETS_FILE, ed_file=ED_FILE,
                         game_of=lambda t: _game_of(t),
                         read_json=_read_json, mailq_add=_mailq_add,
                         imported_ids=lambda: _imported_ids,
                         imported_mark=_imported_mark,
                         mail_queue=lambda: _mail_queue,
                         supplier_cache=lambda: _supplier_cache)

_platform_cache = _platforms_mod._platform_cache
PLATFORM_TTL = _platforms_mod.PLATFORM_TTL
_offers_cache = _platforms_mod._offers_cache
_sec_get = _platforms_mod._sec_get
_cookie_parse = _platforms_mod._cookie_parse
_zx_call = _platforms_mod._zx_call
_platform_zeusx = _platforms_mod._platform_zeusx
_platform_funpay = _platforms_mod._platform_funpay
_platform_eldorado = _platforms_mod._platform_eldorado
platforms_data = _platforms_mod.platforms_data
my_offers = _platforms_mod.my_offers
_supplier_match = _platforms_mod._supplier_match
_title_tokens = _platforms_mod._title_tokens


ONLINE_FILE = str(_BASE_DIR / ".gt_online.json")
_online_lock = threading.Lock()
_ONLINE_PLATFORMS = ("zeusx", "funpay", "eldorado")


def _eldorado_keepalive():
    cid = str(_sec_get("eldorado_client_id") or "").strip()
    sec = str(_sec_get("eldorado_client_secret") or "").strip()
    if not cid or not sec:
        return {"ok": False, "error_code": "eldorado_not_connected",
                "error": "Eldorado Seller API keys are not set. Add the client_id and "
                         "client_secret on the Channels tab."}
    import urllib.request
    req = urllib.request.Request(
        "https://www.eldorado.gg/api/authentication/seller/token",
        data=json.dumps({"clientId": cid, "clientSecret": sec}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": UA},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        _ok_el = bool(data.get("accessToken"))
        return {"ok": _ok_el,
                "error_code": None if _ok_el else "eldorado_auth_failed",
                "error": "" if _ok_el else "Eldorado returned no access token"}
    except Exception as e:
        return {"ok": False, "error_code": "eldorado_api_error",
                "error": str(e)[:200]}


_ONLINE_CALLS = {"zeusx": lambda: _platform_zeusx(), "funpay": lambda: _platform_funpay(),
                 "eldorado": lambda: _eldorado_keepalive()}


def _online_cfg():
    st = _read_json(SETTINGS_FILE, {}) or {}
    raw = st.get("keep_online") or {}
    out = {}
    for key in ("zeusx", "funpay", "eldorado"):
        v = raw.get(key) or {}
        out[key] = {
            "enabled": bool(v.get("enabled")),
            "start": str(v.get("start") or "")[:5],
            "end": str(v.get("end") or "")[:5],
            "tz": int(v.get("tz") if v.get("tz") is not None else 120),
        }
    return out


def _online_window(cfg, now=None):
    start = (cfg.get("start") or "").strip()
    end = (cfg.get("end") or "").strip()
    if not start or not end:
        return True
    try:
        sh, sm = [int(x) for x in start.split(":")]
        eh, em = [int(x) for x in end.split(":")]
    except ValueError:
        return True
    tz = int(cfg.get("tz") or 0)
    utc = now or datetime.datetime.utcnow()
    local = utc + datetime.timedelta(minutes=tz)
    cur = local.hour * 60 + local.minute
    a, b = sh * 60 + sm, eh * 60 + em
    return (a <= cur <= b) if a <= b else (cur >= a or cur <= b)


def _online_state():
    return _read_json(ONLINE_FILE, {}) or {}


def _online_check_once(force=False):
    st = _read_json(SETTINGS_FILE, {}) or {}
    cfg = _online_cfg()
    state = _online_state()
    now = time.time()
    changed = False
    for key in _ONLINE_PLATFORMS:
        c = cfg[key]
        prev = state.get(key) or {}
        if not c["enabled"]:
            state[key] = {**prev, "state": "off", "error": "", "error_code": ""}
            changed = True
            continue
        if not force and not _online_window(c):
            state[key] = {**prev, "state": "scheduled", "error": "", "error_code": ""}
            changed = True
            continue
        try:
            data = _ONLINE_CALLS[key]() or {}
            if data.get("ok"):
                state[key] = {"state": "online", "ts": int(now), "ok_ts": int(now),
                              "error": "", "error_code": ""}
            else:
                state[key] = {**prev, "state": "error", "ts": int(now),
                              "error_code": str(data.get("error_code") or "online_check_failed")[:64],
                              "error": str(data.get("error") or "No data")[:200]}
        except Exception as e:
            state[key] = {**prev, "state": "error", "ts": int(now),
                          "error_code": "online_check_failed", "error": str(e)[:200]}
        changed = True
    if changed:
        try:
            _atomic_dump(ONLINE_FILE, state)
        except Exception as e:
            print(f"  ⚠ online state: {e}", flush=True)


def _online_loop():
    while True:
        try:
            _online_check_once()
        except Exception as e:
            print(f"  ⚠ keep-online: {e}", flush=True)
        time.sleep(300)


def _online_payload():
    cfg = _online_cfg()
    state = _online_state()
    now = time.time()
    out = {}
    for key in ("zeusx", "funpay", "eldorado"):
        c = cfg[key]
        s = state.get(key) or {}
        last_ok = int(s.get("ok_ts") or 0)
        if not c["enabled"]:
            stt = "off"
        elif not _online_window(c):
            stt = "scheduled"
        elif s.get("state") == "online" and now - last_ok < 900:
            stt = "online"
        elif s.get("state") == "error":
            stt = "error"
        else:
            stt = "waiting"
        out[key] = {**c, "state": stt, "last_ts": int(s.get("ts") or 0),
                    "last_ok": last_ok, "error": str(s.get("error") or "")[:200],
                    "error_code": str(s.get("error_code") or "")[:64],
                    "in_window": _online_window(c)}
    return {"ok": True, "now": int(now), "platforms": out}



_taobao_load()

# ── курси та конвертація валют: ledger_fx.py (крок поділу моноліту) ──
ledger_fx.init(_read_json, SETTINGS_FILE, _WRITE_LOCK, _atomic_dump)
RATE_TTL = ledger_fx.RATE_TTL
FX_SYMBOLS = ledger_fx.FX_SYMBOLS
_get_rate = ledger_fx.get_rate
_usd_per_unit = ledger_fx.usd_per_unit
_fx_rates = ledger_fx.fx_rates
_currency_rate_loop = ledger_fx.currency_rate_loop


def _cloud_dir():
    """Папка хмарного бекапу: GT_CLOUD_DIR → своя з налаштувань → OneDrive\\GameTrackerBackups.

    GT_CLOUD_DIR потрібен тестовим інстансам: інакше вони пишуть бекапи
    в реальну OneDrive-папку оператора й перетирають бекап за той самий день.
    """
    env_dir = (os.environ.get("GT_CLOUD_DIR") or "").strip()
    if env_dir:
        return env_dir
    st = _read_json(SETTINGS_FILE, {}) or {}
    custom = (st.get("cloud_dir") or "").strip()
    if custom:
        return custom
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        base = os.environ.get(env)
        if base:
            return os.path.join(base, "GameTrackerBackups")
    return ""


def _tunnel_log_path():
    """Лог cloudflared (щоб показати актуальний URL тунелю в інтерфейсі)."""
    st = _read_json(SETTINGS_FILE, {}) or {}
    p = (st.get("tunnel_log") or "").strip()
    if p:
        return p
    for cand in ("/root/cf_quick.log", str(_BASE_DIR / "cf_quick.log")):
        if os.path.exists(cand):
            return cand
    return ""


def _tunnel_url():
    """Останній trycloudflare-URL зі логу (quick tunnel змінює адресу при рестарті)."""
    p = _tunnel_log_path()
    if not p or not os.path.exists(p):
        return ""
    try:
        import re as _re
        with open(p, encoding="utf-8", errors="replace") as f:
            txt = f.read()[-200000:]
        found = _re.findall(r"https://[a-z0-9-]+\.trycloudflare\.com", txt)
        return found[-1] if found else ""
    except Exception:
        return ""


def _archive_backup():
    """Щоденний tar.gz усіх даних (14 днів) — на випадок втрати окремих файлів."""
    try:
        adir = os.path.join(BACKUP_DIR, "archive")
        os.makedirs(adir, exist_ok=True)
        name = f"gt_data_{datetime.datetime.now().strftime('%Y-%m-%d')}.tar.gz"
        path = os.path.join(adir, name)
        files = [f for f in (PL_FILE, ED_FILE, GOAL_FILE, SETTINGS_FILE, INVENTORY_FILE, CASHFLOW_FILE) if os.path.exists(f)]
        tmp = path + ".tmp"
        with tarfile.open(tmp, "w:gz") as tar:
            for f in files:
                tar.add(f, arcname=os.path.basename(f))
        os.replace(tmp, path)
        keep = sorted(f for f in os.listdir(adir) if f.startswith("gt_data_"))
        for old in keep[:-14]:
            try:
                os.remove(os.path.join(adir, old))
            except OSError:
                pass
        return path
    except Exception as e:
        print(f"  ⚠ Backup archive: {e}", flush=True)
        return ""

def _copy_cloud(files):
    """Копіює бекапи в хмару. Повертає статус для UI."""
    dst = _cloud_dir()
    if not dst:
        return {"dir": "", "copied": [], "error": "Хмару не знайдено"}
    if not files:
        return {"dir": dst, "copied": [], "error": None}
    try:
        os.makedirs(dst, exist_ok=True)
        copied = []
        for name in files:
            src = os.path.join(BACKUP_DIR, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(dst, name))
                copied.append(name)
        _keep = max(1, min(365, int((_read_json(SETTINGS_FILE, {}) or {}).get("backup_keep") or 30)))
        for prefix in ("gt_pl_", "gt_eldorado_", "gt_goal_", "gt_enc_"):
            keep = sorted(f for f in os.listdir(dst) if f.startswith(prefix))
            for old in keep[:-_keep]:
                try: os.remove(os.path.join(dst, old))
                except OSError: pass
        return {"dir": dst, "copied": copied, "error": None}
    except Exception as e:
        return {"dir": dst, "copied": [], "error": str(e)}


def _https_opts():
    """Повертає (cert, key), якщо HTTPS увімкнено і файли існують."""
    st = _read_json(SETTINGS_FILE, {}) or {}
    if not st.get("https_enabled"):
        return None
    cert = (st.get("https_cert") or "").strip()
    key  = (st.get("https_key") or "").strip()
    if cert and key and os.path.isfile(cert) and os.path.isfile(key):
        return (cert, key)
    return None

def _https_gen():
    """Генерує self-signed сертифікат через openssl (якщо встановлено)."""
    cert_dir = os.path.join(_BASE_DIR, "certs")
    cert = os.path.join(cert_dir, "server.crt")
    key  = os.path.join(cert_dir, "server.key")
    exe = shutil.which("openssl")
    if not exe:
        return {"ok": False, "error_code": "https_openssl_missing",
                "error": "OpenSSL was not found. Install OpenSSL or provide cert/key "
                         "manually (on hosting, HTTPS is usually terminated by a proxy)."}
    try:
        os.makedirs(cert_dir, exist_ok=True)
        subprocess.run(
            [exe, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
             "-keyout", key, "-out", cert, "-days", "397",
             "-subj", "/CN=localhost",
             "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"],
            check=True, capture_output=True, timeout=60)
        try:
            os.chmod(key, 0o600)      # приватний TLS-ключ не має бути 0644
        except OSError:
            pass
        return {"ok": True, "cert": cert, "key": key}
    except Exception as e:
        msg = str(e)
        try:
            msg = e.stderr.decode("utf-8", "replace") if getattr(e, "stderr", None) else msg
        except Exception:
            pass
        return {"ok": False, "error": msg[:500]}






def _backup_password():
    env = os.environ.get("GT_BACKUP_PASSWORD") or ""
    if env:
        return env
    sec = _read_json(SECRETS_FILE, {}) or {}
    if sec.get("backup_password_dpapi"):
        pw = _dpapi_unprotect(str(sec.get("backup_password_dpapi")))
        if pw:
            return pw
    return str(sec.get("backup_password") or "")


def _ensure_backup_password():
    """Backups are encrypted by default; create a local key if none exists.

    На Windows ключ зберігається через DPAPI (а не plaintext), запис — під
    _WRITE_LOCK, щоб два старти не створили/затерли різні ключі.
    """
    pw = _backup_password()
    if pw:
        return pw
    import secrets as _secrets
    pw = _secrets.token_urlsafe(24)
    with _WRITE_LOCK:
        sec = _read_json(SECRETS_FILE, {}) or {}
        if sec.get("backup_password") or sec.get("backup_password_dpapi"):
            return _backup_password() or pw
        protected = _dpapi_protect(pw)
        if protected:
            sec["backup_password_dpapi"] = protected
            sec.pop("backup_password", None)
        else:
            sec["backup_password"] = pw
            sec.pop("backup_password_dpapi", None)
        _atomic_dump(SECRETS_FILE, sec)
        try:
            os.chmod(SECRETS_FILE, 0o600)
        except OSError:
            pass
    print("  🔐 Backup encryption key created in .gt_secrets.json", flush=True)
    return pw


def do_backup():
    """Бекап P&L + ELDORADO + цілі у gt_backups/ і, якщо є, у хмару."""
    made = []
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        date_str = datetime.datetime.now().strftime("%Y-%m-%d")
        _st0 = _read_json(SETTINGS_FILE, {}) or {}
        _encrypt = bool(_st0.get("backup_encrypt", True))
        if not _encrypt:
            for src, prefix in ((PL_FILE, "gt_pl"), (ED_FILE, "gt_eldorado"), (GOAL_FILE, "gt_goal")):
                if not os.path.exists(src):
                    continue
                name = f"{prefix}_{date_str}.json"
                shutil.copy2(src, os.path.join(BACKUP_DIR, name))
                made.append(name)
                keep = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith(prefix + "_"))
                for old in keep[:-30]:
                    try: os.remove(os.path.join(BACKUP_DIR, old))
                    except OSError: pass
        _keepn = max(1, min(365, int(_st0.get("backup_keep") or 30)))
        for prefix in ("gt_pl", "gt_eldorado", "gt_goal", "gt_enc"):
            keep = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith(prefix + "_"))
            for old in keep[:-_keepn]:
                try: os.remove(os.path.join(BACKUP_DIR, old))
                except OSError: pass
        _st = _read_json(SETTINGS_FILE, {}) or {}
        _verify_status = "ok"
        _restore_status = "skip"
        if _st.get("backup_encrypt", True):
            _pw = _ensure_backup_password()
            if _pw:
                try:
                    _raw, _man = _build_backup_zip()
                    _enc = _encrypt_backup(_raw, _pw)
                    _ename = f"gt_enc_{date_str}.ledger.enc"
                    _epath = os.path.join(BACKUP_DIR, _ename)
                    _etmp = _epath + ".tmp"
                    _fd = os.open(_etmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(_fd, "wb") as _f:
                        _f.write(_enc)
                        _f.flush()
                        os.fsync(_f.fileno())
                    os.replace(_etmp, _epath)
                    _v = _verify_backup_zip(_enc, _pw)
                    if not _v.get("ok"):
                        print(f"  ⚠ Backup verify: {_v.get('error')}", flush=True)
                        _verify_status = "failed: " + str(_v.get("error") or "")
                    else:
                        _verify_status = "ok"
                    _rt = _restore_test_backup(_enc, _pw)
                    if _rt.get("ok"):
                        _restore_status = "ok: " + str((_rt.get("counts") or {}).get("pl", 0)) + " PL"
                    else:
                        _restore_status = "failed: " + str(_rt.get("error") or "")
                        print(f"  ⚠ Restore test: {_rt.get('error')}", flush=True)
                    made.append(_ename)
                except Exception as e:
                    _verify_status = "failed: " + str(e)[:100]
                    print(f"  ⚠ Encrypted backup: {e}", flush=True)
        if made:
            print(f"  💾 Backup: {', '.join(made)}", flush=True)
    except Exception as e:
        print(f"  ⚠ Backup: {e}", flush=True)
    # незашифрований tar поруч із .enc зводив нанівець сенс шифрування
    if not _encrypt:
        _archive_backup()
    cloud = _copy_cloud(made)
    if cloud.get("copied"):
        print(f"  ☁ Cloud: {len(cloud['copied'])} file(s) → {cloud['dir']}", flush=True)
    elif cloud.get("error") and cloud.get("dir"):
        print(f"  ⚠ Cloud: {cloud['error']}", flush=True)
    try:
        with _WRITE_LOCK:
            st = _read_json(SETTINGS_FILE, {}) or {}
            st["backup_last_ts"] = int(time.time())
            st["backup_last_status"] = "ok" if cloud.get("copied") else (cloud.get("error") or "local")
            st["backup_last_verify"] = _verify_status
            st["backup_last_restore_test"] = _restore_status
            _atomic_dump(SETTINGS_FILE, st)
    except Exception:
        pass
    return {"ok": True, "files": made, "cloud": cloud}

def _backup_loop():
    if os.environ.get("GT_NO_BACKUP") == "1":
        return
    while True:
        try:
            st = _read_json(SETTINGS_FILE, {}) or {}
            hours = max(1, min(168, float(st.get("backup_hours") or 24)))
            last = float(st.get("backup_last_ts") or 0)
            if time.time() - last >= hours * 3600:
                do_backup()
        except Exception as e:
            print(f"  ⚠ Backup loop: {e}", flush=True)
        time.sleep(300)






def _digest_due():
    st = _read_json(SETTINGS_FILE, {}) or {}
    try:
        hour = int(st.get("digest_hour") if st.get("digest_hour") is not None else 9)
    except Exception:
        hour = 9
    now = datetime.datetime.now()
    return now.hour >= hour and str(st.get("digest_last") or "") != now.date().isoformat()


def _digest_send():
    if not _tg_flag("digest"):
        return 0
    cfg = _tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_digest", True)):
        return False
    today = datetime.date.today().isoformat()
    pl_t = [r for r in (_read_json(PL_FILE, []) or []) if str(r.get("date") or "") == today]
    ed_t = [r for r in (_read_json(ED_FILE, []) or []) if str(r.get("date") or "") == today]
    an = _analytics()
    top = (an.get("games") or [{}])[0]
    sales = len(pl_t) + len(ed_t)
    revenue = sum(float(r.get("sell") or 0) for r in pl_t) + sum(float(r.get("price") or 0) for r in ed_t)
    profit = sum((float(r.get("afterFee") or 0) if r.get("afterFee") not in (None, "")
                  else float(r.get("sell") or 0) * (1 - _fee_pct_of(r)) - float(r.get("buy") or 0))
                 - float(r.get("expenses") or 0) for r in pl_t) \
             + sum(float(r.get("profit") or 0) - float(r.get("expenses") or 0)
                   for r in ed_t)
    lines = ["📊 <b>Дайджест за %s</b>" % today,
             "Продажів: <b>%d</b> · виторг <b>$%.2f</b> · прибуток <b>$%.2f</b>" % (sales, revenue, profit),
             "Taobao: %d лотів · постачальники: %d products" % (len(_taobao.get("items") or []), len(_supplier_cache)),
             "Топ-гра: <b>%s</b> ($%.2f прибутку)" % (_html_mod.escape(str(top.get("game") or "—")), float(top.get("profit") or 0)),
             "Кредити ScraperAPI: %s/%s" % (_scraper_state.get("used", 0), _scraper_state.get("limit", 30))]
    try:
        _tg_send("\n".join(lines))
    except Exception as e:
        print(f"  ⚠ digest: {e}", flush=True)
        return False
    with _WRITE_LOCK:
        st = _read_json(SETTINGS_FILE, {}) or {}
        st["digest_last"] = today
        _atomic_dump(SETTINGS_FILE, st)
    print("  📊 Digest sent", flush=True)
    return True


def _probe_direct():
    """Один безкоштовний запит: чи IP уже не в 429 (тоді знімаємо блокування)."""
    blocked = _scraper_state.get("blocked") or {}
    if not any(int(v or 0) > time.time() for v in blocked.values()):
        return False
    for key, src in SUPPLIERS.items():
        try:
            if not _url_public_ok(src["base"] + "/products.json?limit=1&page=1"):
                continue
            req = urllib.request.Request(
                src["base"] + "/products.json?limit=1&page=1",
                headers={"User-Agent": UA, "Accept": "application/json"})
            with _safe_opener.open(req, timeout=20) as r:
                if r.status == 200:
                    _scraper_state["blocked"] = {}
                    _scraper_save()
                    print("  ✅ Direct access restored", flush=True)
                    return True
        except Exception:
            continue
    return False


def _deadstock_rows(days=30):
    """Позиції на складі, старші за N днів."""
    now = time.time()
    out = []
    for x in (_read_json(INVENTORY_FILE, []) or []):
        if not isinstance(x, dict) or x.get("status") != "in_stock":
            continue
        age = None
        try:
            ts = float(x.get("ts") or 0)
            if ts > 0:
                age = (now - ts) / 86400
        except Exception:
            pass
        if age is None:
            try:
                d = datetime.date.fromisoformat(str(x.get("date") or "")[:10])
                age = (datetime.date.today() - d).days
            except Exception:
                age = 0
        if age >= days:
            out.append({"title": str(x.get("title") or "")[:80],
                        "cost": float(x.get("cost") or 0), "age": int(age)})
    return sorted(out, key=lambda r: -r["age"])


def _price_target_tick():
    """Раз на день: алерт, якщо товар у кеші постачальників досяг цільової ціни."""
    if not _tg_flag("price"):
        return 0
    st = _read_json(SETTINGS_FILE, {}) or {}
    targets = st.get("price_targets") or []
    if not isinstance(targets, list) or not targets:
        return 0
    today = datetime.date.today().isoformat()
    hits, changed = [], False
    for t in targets[:50]:
        if not isinstance(t, dict) or str(t.get("last") or "") == today:
            continue
        q = str(t.get("q") or "").strip().lower()
        try:
            mx = float(t.get("max") or 0)
        except (TypeError, ValueError):
            mx = 0
        if not q or mx <= 0:
            continue
        best = None
        for x in _supplier_cache:
            try:
                title = str(x.get("title") or "")
                price = float(x.get("price") or 0)
            except (TypeError, ValueError):
                continue
            if q in title.lower() and 0 < price <= mx:
                if best is None or price < best[1]:
                    best = (title, price, x.get("sourceName") or "")
        if best:
            hits.append(best)
            t["last"] = today
            changed = True
    if not hits:
        return 0
    lines = ["🎯 <b>Цільова ціна досягнута</b>"]
    for title, price, src in hits[:10]:
        lines.append("• %s — <b>$%.2f</b> · %s" %
                     (_html_mod.escape(title[:70]), price, _html_mod.escape(str(src)[:30])))
    try:
        if not (_tg_send("\n".join(lines)) or {}).get("ok"):
            return 0
    except Exception as e:
        print(f"  ⚠ target: {e}", flush=True)
        return 0
    if changed:
        with _WRITE_LOCK:
            st2 = _read_json(SETTINGS_FILE, {}) or {}
            by_q = {str(t.get("q")): t for t in (st2.get("price_targets") or []) if isinstance(t, dict)}
            for t in targets:
                if str(t.get("q")) in by_q:
                    by_q[str(t.get("q"))]["last"] = t.get("last")
            st2["price_targets"] = list(by_q.values())[:50]
            _atomic_dump(SETTINGS_FILE, st2)
    print(f"  🎯 target alert: {len(hits)}", flush=True)
    return len(hits)


def _deadstock_tick():
    """Раз на день: повідомити про товар, що лежить 30+ днів."""
    now = datetime.datetime.now()
    if now.hour < 10:
        return False
    st = _read_json(SETTINGS_FILE, {}) or {}
    today = now.date().isoformat()
    if str(st.get("deadstock_last") or "") == today:
        return False
    rows = _deadstock_rows(30)
    if not rows:
        return False
    if not _tg_flag("deadstock"):
        return False
    total = sum(r["cost"] for r in rows)
    over60 = sum(1 for r in rows if r["age"] >= 60)
    over90 = sum(1 for r in rows if r["age"] >= 90)
    lines = ["🧊 <b>Мертвий склад</b>",
             "Позицій 30+ днів: <b>%d</b> · заморожено <b>$%.2f</b>" % (len(rows), total),
             "60+ днів: <b>%d</b> · 90+ днів: <b>%d</b>" % (over60, over90)]
    for r in rows[:8]:
        lines.append("• %s — $%.2f · %d дн." % (_html_mod.escape(str(r["title"] or "—")[:70]), r["cost"], r["age"]))
    try:
        if not (_tg_send("\n".join(lines)) or {}).get("ok"):
            return False
    except Exception as e:
        print(f"  ⚠ deadstock: {e}", flush=True)
        return False
    with _WRITE_LOCK:
        st = _read_json(SETTINGS_FILE, {}) or {}
        st["deadstock_last"] = today
        _atomic_dump(SETTINGS_FILE, st)
    print("  🧊 deadstock alert sent", flush=True)
    return True


def _bg_loop():
    """Фон: перевіряє, чи час оновити постачальників (інтервал sup_hours)."""
    while True:
        try:
            _deadstock_tick()
            _price_target_tick()
            if _digest_due():
                _digest_send()
            _probe_direct()
            if _news_due():
                news_check()
            if _sup_due():
                _refresh_suppliers("scheduled")
        except Exception as e:
            print(f"  ⚠ Background: {e}", flush=True)
        time.sleep(300)


# ─────────────────────────────────────────────────
# 💳 БЮДЖЕТ ScraperAPI + стан оновлення постачальників
# ─────────────────────────────────────────────────
_scraper_state = {"day": "", "used": 0, "limit": 30, "blocked": {}}
_scraper_lock = threading.Lock()
_refresh_lock = threading.Lock()
_direct_pace_lock = threading.Lock()
_last_direct_ts = [0.0]
DIRECT_PACE = 25.0        # навмисно повільно: ~2-3 запити/хв, менше 429


def _pace_direct():
    """Тримає безпечний інтервал між прямими запитами (0 кредитів)."""
    with _direct_pace_lock:
        wait = _last_direct_ts[0] + DIRECT_PACE - time.time()
        if wait > 0:
            time.sleep(min(wait, DIRECT_PACE))
        _last_direct_ts[0] = time.time()


def _scraper_load():
    d = _read_json(SCRAPER_STATE_FILE, {})
    if isinstance(d, dict):
        for k in ("day", "used", "limit", "blocked", "keys"):
            if k in d:
                _scraper_state[k] = d[k]
    if not isinstance(_scraper_state.get("blocked"), dict):
        _scraper_state["blocked"] = {}
    if not isinstance(_scraper_state.get("keys"), dict):
        _scraper_state["keys"] = {}


def _scraper_save():
    try:
        _atomic_dump(SCRAPER_STATE_FILE, _scraper_state)
    except Exception:
        pass


def _scraper_allow():
    """Денний ліміт кредитів (за замовч. 120)."""
    today = datetime.date.today().isoformat()
    with _scraper_lock:
        if _scraper_state.get("day") != today:
            _scraper_state["day"] = today
            _scraper_state["used"] = 0
            _scraper_save()
        st = _read_json(SETTINGS_FILE, {}) or {}
        try:
            limit = int(st.get("scraper_limit") or _scraper_state.get("limit") or 30)
        except Exception:
            limit = int(_scraper_state.get("limit") or 30)
        _scraper_state["limit"] = limit
        return int(_scraper_state.get("used") or 0) < limit


def _scraper_take():
    with _scraper_lock:
        _scraper_state["used"] = int(_scraper_state.get("used") or 0) + 1
    _scraper_save()


def _direct_blocked(key):
    return int((_scraper_state.get("blocked") or {}).get(key) or 0) > time.time()


def _mark_direct_blocked(key, secs=1800):
    _scraper_state.setdefault("blocked", {})[key] = int(time.time()) + secs
    _scraper_save()








_quota_cache = {}       # tail -> {"ts": ..., "data": {...}}


def _scraper_keys():
    """Усі ключі: список scraper_api_keys + одиничний scraper_api_key."""
    s = _read_json(SECRETS_FILE, {}) or {}
    keys = s.get("scraper_api_keys") or []
    if isinstance(keys, str):
        keys = [keys]
    one = s.get("scraper_api_key")
    out = []
    for k in list(keys) + ([one] if one else []):
        k = str(k or "").strip()
        if k and k not in out:
            out.append(k)
    return out


def _scraper_quota(key):
    """Квота конкретного ключа (кеш 10 хв)."""
    tail = key[-6:]
    c = _quota_cache.get(tail)
    if c and time.time() - c["ts"] < 600:
        return c["data"]
    out = {}
    try:
        u = "https://api.scraperapi.com/account?api_key=" + key
        with urllib.request.urlopen(u, timeout=12) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        out = {"used": d.get("requestCount"), "limit": d.get("requestLimit"),
               "left": d.get("creditsLeft"),
               "renews": str(d.get("nextBillingDate") or "")[:10]}
    except Exception as e:
        out = {"error": str(e)[:80]}
    _quota_cache[tail] = {"ts": time.time(), "data": out}
    return out


def _ban_key(key, secs=3600, why=""):
    st = _scraper_state.setdefault("keys", {})
    st.setdefault(key[-6:], {})["until"] = int(time.time()) + secs
    st[key[-6:]]["err"] = str(why)[:80]
    _scraper_save()


def _scraper_key():
    """Ключ із найбільшим залишком; вичерпані/забанені пропускаємо."""
    keys = _scraper_keys()
    if not keys:
        return None
    now = time.time()
    st = _scraper_state.setdefault("keys", {})
    best, best_left = None, -1
    for k in keys:
        info = st.get(k[-6:]) or {}
        if int(info.get("until") or 0) > now:
            continue
        q = _scraper_quota(k)
        if q.get("error"):
            left = 1                       # не змогли перевірити — пробуємо
        else:
            left = q.get("left")
            left = 10 ** 9 if left is None else int(left)
        if left <= 5:
            _ban_key(k, 1800, "квота вичерпана")
            continue
        if left > best_left:
            best, best_left = k, left
    return best




_scraper_load()



# ─────────────────────────────────────────────────
# 🆕 ДЕТЕКТОР НОВИНОК (sitemap) + Telegram-алерти
# ─────────────────────────────────────────────────
_news_state = {"by_supplier": {}, "checked": 0, "last_new": 0}
_news_cache = {}
_new_products = []
_news_lock = threading.Lock()


def _news_load():
    d = _read_json(NEWS_STATE_FILE, {})
    if isinstance(d, dict):
        for k in ("by_supplier", "checked", "last_new"):
            if k in d:
                _news_state[k] = d[k]
    if not isinstance(_news_state.get("by_supplier"), dict):
        _news_state["by_supplier"] = {}


def _news_save():
    try:
        _atomic_dump(NEWS_STATE_FILE, _news_state)
    except Exception:
        pass


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Перевіряє КОЖЕН redirect перед переходом (анти-SSRF після 30x)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _url_public_ok(newurl):
            raise urllib.error.HTTPError(newurl, code,
                                         "unsafe redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_safe_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),   # env-проксі обходили б pinned-конект
    _SafeRedirectHandler, *_pinned_handlers())










def news_check(force=False):
    """Швидка перевірка новинок: sitemap кожного магазину замість повного скану."""
    if not _news_lock.acquire(blocking=False):
        return {"ok": False, "error": "перевірка вже виконується"}
    try:
        found = []
        known_all = _news_state.get("by_supplier") or {}
        first_run = not known_all
        for key, src in SUPPLIERS.items():
            try:
                handles = _sitemap_handles(src["base"])
            except Exception as e:
                print(f"  ⚠ sitemap {key}: {e}", flush=True)
                continue
            known = set(known_all.get(key) or [])
            if not first_run:
                for h in handles:
                    if h not in known:
                        found.append({"title": h.replace("-", " ")[:70],
                                      "source": src["name"],
                                      "url": f"{src['base']}/products/{h}"})
            known_all[key] = sorted(handles)
        _news_state["by_supplier"] = known_all
        _news_state["checked"] = int(time.time())
        _news_state["last_new"] = len(found)
        _news_save()
        sent = 0 if first_run else _notify_news(found)
        print("  🆕 " + _cl("Новинки: перевірено ", "News: checked ", "Новинки: проверено ") + f"{len(known_all)} " + _cl("магазинів, нових ", "shops, new ", "магазинов, новых ") + f"{len(found)}"
              + (" (перший запуск — без алерту)" if first_run else ""), flush=True)
        return {"ok": True, "new": len(found), "notified": sent, "baseline": first_run}
    finally:
        _news_lock.release()


def _news_due():
    st = _read_json(SETTINGS_FILE, {}) or {}
    try:
        hrs = max(0.25, float(st.get("news_hours") or 2))
    except Exception:
        hrs = 2.0
    return (time.time() - int(_news_state.get("checked") or 0)) >= hrs * 3600


_news_load()




# ─────────────────────────────────────────────────
# HTTP SERVER
# ─────────────────────────────────────────────────
GONE_TTL = 14 * 86400            # скільки днів показуємо «товар зник»
_TITLE_STOP = {
    "account", "accounts", "acc", "accs", "global", "region", "server", "fresh",
    "stacked", "starter", "starters", "new", "the", "and", "for", "with", "game",
    "gaming", "shop", "store", "best", "cheap", "buy", "sale", "top", "full",
    "ready", "instant", "delivery", "custom", "selective", "official", "fast",
    "auto", "gift", "code", "key", "pack", "bonus", "item", "items", "sell",
    "selling", "available", "stock", "limited", "premium", "secure", "safe",
    "trusted", "cheapest", "price", "off", "all", "any", "your", "you", "our",
    "from", "that", "this", "are", "was", "will", "can", "not", "has", "have",
}
_REGION_WORDS = {"global", "eu", "na", "asia", "jp", "kr", "europe", "america",
                 "sea", "ru", "tr", "cn"}






def _title_parts(title):
    """(регіон, змістовні слова) — для порівняння products між магазинами."""
    import re as _re
    t = (title or "").lower()
    t = _re.sub(r"[^0-9a-zа-яіїєґё]+", " ", t)
    words = [w for w in t.split() if w]
    region = next((w for w in words if w in _REGION_WORDS), "")
    core = [w for w in words if w not in _TITLE_STOP and w not in _REGION_WORDS]
    return region, core


_cheaper_map = {}
_cmp_index = {}
_cmp_parts = {}


def _cmp_core(pid):
    """(регіон, змістовні слова) товару — з індексу, інакше рахуємо на місці."""
    info = _cmp_parts.get(pid)
    if info:
        return info
    p = next((x for x in (_supplier_cache or []) if x.get("id") == pid), None)
    return _title_parts(p.get("title")) if p else ("", [])




def _my_game_tokens(min_sales=None, max_catalog_pct=0.05):
    """Унікальні слова ігор, які ви продаєте.

    Беремо слова з назв ваших продажів/складу, які:
      • зустрічаються щонайменше у min_sales ваших записах (не випадковість),
      • рідко зустрічаються в каталозі постачальників (не «america»/«starter»).
    """
    from collections import Counter
    pl_all = _read_json(PL_FILE, []) or []
    ed_all = _read_json(ED_FILE, []) or []
    if min_sales is None:
        # на малих даних (нова інсталяція) вистачить одного згадування
        min_sales = 2 if (len(pl_all) + len(ed_all)) >= 30 else 1
    mine = Counter()
    for src in (PL_FILE, ED_FILE):
        for r in (_read_json(src, []) or []):
            for t in set(_title_tokens(r.get("title"))):
                mine[t] += 1
    for r in (_read_json(INVENTORY_FILE, []) or []):
        for t in (set(_title_tokens(r.get("title"))) | set(_title_tokens(r.get("game")))):
            mine[t] += 1
    cat = Counter()
    for p in (_supplier_cache or []):
        for t in set(_title_tokens(p.get("title"))):
            cat[t] += 1
    limit = max(3, int(len(_supplier_cache or []) * max_catalog_pct))
    return {t for t, c in mine.items() if c >= min_sales and cat.get(t, 0) <= limit}


def _my_games():
    """Ігри, які ви реально продаєте (за назвами P&L / ELDORADO / складу)."""
    games = set()
    for src in (PL_FILE, ED_FILE):
        for r in (_read_json(src, []) or []):
            g = _game_of(r.get("title"))
            if g and g != "Other":
                games.add(g)
    for r in (_read_json(INVENTORY_FILE, []) or []):
        g = _game_of(r.get("title")) or _game_of(r.get("game"))
        if g and g != "Other":
            games.add(g)
    return games


def _alert_relevant(text, allowed):
    """Чи стосується алерт ваших ігор (якщо список порожній — усе)."""
    if not allowed:
        return True
    return _game_of(text) in allowed






def _cmp_product(p):
    return {"id": p.get("id"), "title": p.get("title"), "price": p.get("price"),
            "url": p.get("url"), "source": p.get("source"),
            "sourceName": p.get("sourceName"), "sourceColor": p.get("sourceColor"),
            "sourceEmoji": p.get("sourceEmoji"), "available": p.get("available")}


def _notify_restock(items, limit=5):
    if not _tg_flag("restock"):
        return 0
    """«Знову в наявності» — товар, який ви продавали, повернувся в каталог."""
    try:
        cfg = _tg_cfg()
        if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
                and cfg.get("notify_new", True)):
            return 0
        my = _my_games() if "_my_games" in globals() else set()
        rows = [p for p in items
                if not my or _game_of(p.get("title")) in my]
        if not rows:
            return 0
        rows.sort(key=lambda p: float(p.get("price") or 0))
        lines = ["🔄 <b>Знову в наявності</b> (%d)" % len(rows)]
        for p in rows[:limit]:
            lines.append("• %s — $%.2f · %s" % (
                _html_mod.escape(str(p.get("title") or "")[:46]),
                float(p.get("price") or 0),
                _html_mod.escape(str(p.get("sourceName") or p.get("source") or ""))))
        if len(rows) > limit:
            lines.append("…і ще %d" % (len(rows) - limit))
        _tg_send("\n".join(lines))
        print("  🔄 restock: %d products, alert" % len(rows), flush=True)
        return len(rows)
    except Exception as e:
        print(f"  ⚠ restock: {e}", flush=True)
        return 0




_AN_GAMES = [
    # порядок важливий: специфічні ігри — раніше, «fate» — останнім і з \b,
    # інакше «Primogems Fates Genshin Impact» розпізнавалось як FGO
    ("Arknights", r"arknights|方舟"),
    ("ZZZ", r"zenless|\bzzz\b|绝区"),
    ("Wuthering Waves", r"wuthering|\bwuwa\b|鸣潮"),
    ("Nikke", r"nikke|胜利女神"),
    ("Blue Archive", r"blue archive|碧蓝档案"),
    ("Cookie Run", r"cookie run|姜饼人"),
    ("Epic Seven", r"epic seven|第七史诗"),
    ("DB Legends", r"dragon ball legends|龙珠激斗"),
    ("Dokkan", r"dokkan|爆裂"),
    ("One Piece", r"one piece|海贼"),
    ("Genshin", r"genshin|primogem|原神"),
    ("Star Rail", r"star rail|honkai|星穹"),
    ("FGO", r"\bfgo\b|\bfate\b|冠位"),
    ("Identity V", r"identity\s*v|第五人格"),
    ("Genshin", r"\bgenshin\b"),
    ("Honkai", r"honkai"),
    ("Clash of Clans", r"clash of clans|\bcoc\b"),
    ("Brawl Stars", r"brawl stars"),
    ("Free Fire", r"free fire"),
    ("PUBG", r"\bpubg\b"),
    ("Valorant", r"valorant"),
    ("Roblox", r"roblox"),
    ("Minecraft", r"minecraft"),
    ("Fortnite", r"fortnite"),
    ("Steam", r"\bsteam\b"),
]


def _game_of(title):
    t = str(title or "")
    for name, pat in _AN_GAMES:
        if re.search(pat, t, re.I):
            return name
    return "Other"


def _analytics():
    """Прибуток/виторг по іграх і місяцях + «мертві» лоти."""
    pl = _read_json(PL_FILE, []) or []
    ed = _read_json(ED_FILE, []) or []
    games, months = {}, {}

    def add(g, m, sell, prof):
        a = games.setdefault(g, {"n": 0, "sell": 0.0, "profit": 0.0})
        a["n"] += 1; a["sell"] += sell; a["profit"] += prof
        b = months.setdefault(m, {"n": 0, "sell": 0.0, "profit": 0.0})
        b["n"] += 1; b["sell"] += sell; b["profit"] += prof

    for r in (pl if isinstance(pl, list) else []):
        try:
            sell = float(r.get("sell") or 0); buy = float(r.get("buy") or 0)
        except Exception:
            sell = buy = 0.0
        fee = round(sell * _fee_pct_of(r), 2)
        exp = round(float(r.get("expenses") or 0), 2)
        add(_game_of(r.get("title")), str(r.get("date") or "")[:7] or "?",
            sell, round(sell - buy - fee - exp, 2))
    for r in (ed if isinstance(ed, list) else []):
        try:
            price = float(r.get("price") or 0); prof = float(r.get("profit") or 0)
        except Exception:
            price = prof = 0.0
        try:
            exp = float(r.get("expenses") or 0)
        except Exception:
            exp = 0.0
        add(_game_of(r.get("title")), str(r.get("date") or "")[:7] or "?", price,
            round(prof - exp, 2))
    for d in (games, months):
        for v in d.values():
            v["sell"] = round(v["sell"], 2)
            v["profit"] = round(v["profit"], 2)
            v["avg"] = round(v["sell"] / v["n"], 2) if v["n"] else 0
    now = time.time()
    dead = []
    for x in _supplier_cache:
        seen = int((_supplier_seen.get(x.get("id")) or {}).get("seen_at") or 0)
        if seen and (now - seen) > 14 * 86400:
            dead.append({"title": (x.get("title") or "")[:60], "price": x.get("price"),
                         "sourceName": x.get("sourceName"),
                         "age": int((now - seen) // 86400)})
    dead.sort(key=lambda r: -r["age"])
    gl = sorted(games.items(), key=lambda kv: -kv[1]["profit"])
    return {"ok": True, "games": [{"game": k, **v} for k, v in gl],
            "months": [{"month": k, **v} for k, v in sorted(months.items())],
            "dead": dead[:30], "dead_total": len(dead)}


def _game_stats(days=90):
    """Статистика продажів по іграх за останні N днів (для «що купити»)."""
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    stats = {}
    for src, field in ((PL_FILE, "sell"), (ED_FILE, "price")):
        for r in (_read_json(src, []) or []):
            if str(r.get("date") or "") < since:
                continue
            g = _game_of(r.get("title"))
            st = stats.setdefault(g, {"sells": [], "n": 0})
            st["n"] += 1
            try:
                v = float(r.get(field) or 0)
            except (TypeError, ValueError):
                v = 0.0
            if v > 0:
                st["sells"].append(v)
    for g, st in stats.items():
        st["median_sell"] = round(statistics.median(st["sells"]), 2) if st["sells"] else 0
        st["max_sell"] = round(max(st["sells"]), 2) if st["sells"] else 0
    return stats


def _sales_tokens(days=180):
    """[(токени назви, ціна продажу)] — щоб порівнювати схожі лоти, а не всю гру."""
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    out = []
    for src, field in ((PL_FILE, "sell"), (ED_FILE, "price")):
        for r in (_read_json(src, []) or []):
            if str(r.get("date") or "") < since:
                continue
            try:
                price = float(r.get(field) or 0)
            except (TypeError, ValueError):
                continue
            if price <= 0:
                continue
            out.append((_game_of(r.get("title")), set(_title_tokens(r.get("title"))), price))
    return out


_CUSTOM_RE = re.compile(r"custom|selective|choose|choice|build your|pick your", re.I)


def _buy_list(limit=20, days=180, fee=0.095):
    """«Що купити сьогодні»: постачальник vs схожі ваші продажі.

    Порівнюємо не «гру в цілому», а лоти зі спільними словами назви, і
    відсікаємо нісенітницю (різниця понад 8× — це різні товари).
    """
    sales = _sales_tokens(days)
    stats = _game_stats(days)
    rows = []
    for p in (_supplier_cache or []):
        if p.get("gone"):
            continue
        try:
            price = float(p.get("price") or 0)
        except (TypeError, ValueError):
            continue
        if price <= 0:
            continue
        title = str(p.get("title") or "")
        # «Custom / Selective» — ціна залежить від вибору героя в каталозі,
        # це не фіксований товар, тому в порівняння не беремо
        if _CUSTOM_RE.search(title):
            continue
        g = _game_of(title)
        if not g or g == "Other":
            continue           # невідома гра — порівнювати нема з чим
        toks = set(_title_tokens(p.get("title")))
        if not toks:
            continue
        prices = [v for (sg, st, v) in sales if sg == g and (toks & st)]
        if not prices:
            continue
        expected = round(statistics.median(prices), 2)
        # 1.1× … 8× — інакше це різні за класом товари, а не вигідна ціна
        if not (price * 1.1 <= expected <= price * 8):
            continue
        net = round(expected * (1 - fee), 2)
        margin = round(net - price, 2)
        if margin <= 0:
            continue
        rows.append({
            "title": str(p.get("title") or "")[:160],
            "game": g,
            "source": str(p.get("sourceName") or p.get("source") or ""),
            "price": price,
            "expected": expected,
            "margin": margin,
            "roi": round(margin / price, 3),
            "demand": len(prices),
            "url": str(p.get("url") or ""),
        })
    rows.sort(key=lambda r: (-r["roi"], -r["margin"]))
    return {"ok": True, "items": rows[:max(1, min(100, int(limit or 20)))],
            "games": len(stats), "days": days, "fee": fee}










ENC_MAGIC = b"LEDGER-ENC-1\n"


def _encrypt_backup(raw, password):
    if len(str(password or "")) < 8:
        raise ValueError("пароль закороткий (мін. 8)")
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
    except Exception:
        raise ValueError("для шифрування потрібен пакет cryptography")
    salt = os.urandom(16)
    nonce = os.urandom(12)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200000)
    key = kdf.derive(str(password).encode("utf-8"))
    ct = AESGCM(key).encrypt(nonce, raw, ENC_MAGIC + salt)
    return ENC_MAGIC + salt + nonce + ct














# ── імпорт бекапу: мапа файлів, валідація ВСІХ файлів ДО запису ──────
_BACKUP_IMPORT_MAP = {
    ".gt_pl.json": ("pl", PL_FILE),
    ".gt_eldorado.json": ("ed", ED_FILE),
    ".gt_goal.json": ("goal", GOAL_FILE),
    ".gt_settings.json": ("settings", SETTINGS_FILE),
    ".gt_inventory.json": ("inv", INVENTORY_FILE),
    ".gt_cashflow.json": ("cashflow", CASHFLOW_FILE),
    ".gt_team.json": ("team", TEAM_FILE),
    ".gt_audit.json": ("audit", AUDIT_FILE),
}

# Налаштування, які дозволено відновлювати з бекапу: (ліміт, тип перевірки).
_SETTINGS_IMPORT_NUMS = {
    "usd_uah": (0.0, 1e6), "rate_ts": (0.0, 1e12), "tax_rate": (0.0, 50.0),
    "taobao_min_cny": (0.0, 10000.0), "deal_x": (1.0, 100.0),
    "backup_hours": (1.0, 168.0), "backup_keep": (1.0, 365.0),
    "sup_hours": (1.0, 48.0), "news_hours": (0.25, 24.0),
    "digest_hour": (0.0, 23.0), "scraper_limit": (1.0, 5000.0),
}
_SETTINGS_IMPORT_BOOLS = ("onboarded", "auto_add_orders", "currency_manual",
                          "backup_encrypt", "alerts_only_my_games",
                          "https_enabled", "vault_enabled")
# cloud_dir/https_cert/https_key навмисно НЕ імпортуються: бекап не має
# права задавати шляхи на диску (запис/ротація файлів у довільній теці).
_SETTINGS_IMPORT_STRINGS = {"currency": 3, "app_name": 32,
                            "lang": 2, "zeusx_tier": 16,
                            "rate_source": 16,
                            "pay_usdt": 300, "pay_binance": 300,
                            "pay_payoneer": 300, "pay_tg": 300, "pay_note": 300}












def _import_backup_zip(raw, password=""):
    """Відновлення з zip: manifest/sha256 → валідація ВСІХ файлів → бекап →
    атомарний запис; будь-яка помилка запису відкочує вже змінені файли."""
    if not raw:
        raise ValueError("порожній файл")
    # Потокове читання з реальним підрахунком байтів + обов'язковий manifest:
    # ZipInfo.file_size можна підробити, а без manifest перевірки цілісності немає.
    manifest, members = _read_backup_members(raw, password)
    loaded_raw = {name: data for name, data in members.items()
                  if name in _BACKUP_IMPORT_MAP}
    if not loaded_raw:
        raise ValueError("у zip немає файлів трекера")

    # 2) розбір/валідація ВСІХ файлів — жодного запису, поки все не перевірено
    prepared = {}
    for name, data in loaded_raw.items():
        kind, path = _BACKUP_IMPORT_MAP[name]
        try:
            obj = json.loads(data.decode("utf-8"))
        except Exception as e:
            raise ValueError(f"{name}: некоректний JSON ({e})")
        prepared[name] = (kind, path, _apply_backup_import(kind, obj, name))

    # 3) страхові копії + оригінали в пам'яті (для відкату)
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
    except OSError as e:
        raise ValueError(f"не вдалось створити {os.path.basename(BACKUP_DIR)}: {e}")
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    originals = {}
    for name, (kind, path, _obj) in prepared.items():
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                originals[path] = fh.read()
            shutil.copy2(path, os.path.join(
                BACKUP_DIR, f"{kind}_before_import_{ts}.json"))
        except OSError as e:
            raise ValueError(f"не вдалось зробити страхову копію {name}: {e}")

    # 4) запис; будь-яка помилка → відкат уже записаних файлів
    written = []
    try:
        with _WRITE_LOCK:
            for name, (kind, path, obj) in prepared.items():
                if kind == "settings":
                    cur = _read_json(SETTINGS_FILE, {}) or {}
                    if not isinstance(cur, dict):
                        cur = {}
                    cur.update(obj)
                    if "fee_profiles" in obj:
                        # відновлені комісії застосовуємо одразу, без рестарту
                        try:
                            _apply_fee_profiles(cur)
                        except Exception:
                            pass
                    obj = cur
                _atomic_dump(path, obj)
                written.append(name)
    except Exception as e:
        for name in written:
            _kind, path, _obj = prepared[name]
            try:
                if path in originals:
                    _atomic_write(path, originals[path])
                elif os.path.exists(path):
                    os.remove(path)
            except Exception as _re:
                print(f"  ⚠ import rollback {name}: {_re}", flush=True)
        raise ValueError(f"імпорт перервано ({type(e).__name__}: {e}); "
                         "дані відкочено до попереднього стану")
    counts = {name: (len(obj) if isinstance(obj, list) else None)
              for name, (_k, _p, obj) in prepared.items()}
    return {"ok": True, "files": sorted(written), "counts": counts}
def _local_ip():
    """IP цієї машини (для підказки «з телефона» / публічної адреси)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return ""


_LOCAL_IP = _local_ip()
_SCHEME = "http"          # ставиться в main() після можливого TLS-обгортання
_access_seen = set()      # унікальні email-и з Cloudflare Access (для логу/перевірки)


def _is_private_ip(ip):
    """192.168.x / 10.x / 172.16–31.x — домашня мережа, а не публічний VPS."""
    parts = (ip or "").split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    return a == 10 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)


# ── анти-SSRF: постачальник має бути публічним http(s)-хостом ──────────
_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost",
                      "ip6-loopback", "metadata", "metadata.google.internal",
                      "instance-data", "instance-data.ec2.internal"}
_BLOCKED_NETS_V4 = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
)
_BLOCKED_NETS_V6 = (
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("2002::/16"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
)


def _ip_is_blocked(ip):
    """True для приватних/loopback/link-local/metadata та інших непублічних IP."""
    try:
        addr = ipaddress.ip_address(str(ip or "").strip())
    except ValueError:
        return True
    if addr.version == 6 and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    if addr.version == 4:
        return any(addr in net for net in _BLOCKED_NETS_V4)
    return any(addr in net for net in _BLOCKED_NETS_V6)




_SESSION_KEY_CACHE = ""
_RECOVERY_LOCK = threading.Lock()
_RECOVERY_REQUESTS = {}
_RECOVERY_CONFIRMS = {}     # невдалі /confirm-спроби (окремо від /request)






def _csrf_token():
    """Токен CSRF: випадкове значення + HMAC-підпис.

    Підпис робить cookie неспроможним до підробки без ключа
    (захист від cookie-injection із сусіднього піддомену).
    """
    raw = base64.urlsafe_b64encode(os.urandom(18)).decode("ascii").rstrip("=")
    sig = hmac.new(_csrf_key(), raw.encode("utf-8"), "sha256").hexdigest()[:16]
    return f"{raw}.{sig}"


# ─────────────────────────────────────────────────
# 🛡️  ADMIN SESSION COOKIE (/admin, /hosting)
# ─────────────────────────────────────────────────
# The admin token is never accepted in URLs for state changes. GET /admin?token=…
# (or /hosting?token=…) exchanges a valid token for this signed, HttpOnly cookie
# once and redirects to the token-less URL. Every later page load and every
# action uses only the cookie + a CSRF value bound to it.
_ADMIN_COOKIE = "gt_admin"
_ADMIN_COOKIE_TTL = 8 * 3600
_ADMIN_ACTION_PATHS = (
    "/admin/revoke",
    "/hosting/save", "/hosting/check", "/hosting/delete",
    "/hosting/provision", "/hosting/backup", "/hosting/restore", "/hosting/monitor",
)


def _admin_sig_key():
    """HMAC key for the admin cookie, derived from the existing admin token."""
    return hmac.new(_license_admin_token().encode("utf-8"),
                    b"gt-admin-cookie-v1", hashlib.sha256).digest()


def _admin_token_ok(token):
    """Constant-time comparison of a supplied admin token (never logged)."""
    tok = str(token or "")
    if not tok:
        return False
    try:
        return hmac.compare_digest(tok.encode("utf-8"),
                                   _license_admin_token().encode("utf-8"))
    except Exception:
        return False


def _admin_cookie_value(now=None):
    """Signed cookie value: v1.<issued>.<csrf-raw>.<hmac>."""
    ts = str(int(now if now is not None else time.time()))
    raw = base64.urlsafe_b64encode(os.urandom(24)).decode("ascii").rstrip("=")
    sig = hmac.new(_admin_sig_key(), ("v1|" + ts + "|" + raw).encode("utf-8"),
                   hashlib.sha256).hexdigest()
    return "v1." + ts + "." + raw + "." + sig


def _admin_cookie_parse(value):
    """Return the CSRF raw embedded in a valid signed admin cookie, else None."""
    parts = str(value or "").split(".")
    if len(parts) != 4 or parts[0] != "v1":
        return None
    _ver, ts, raw, sig = parts
    if not ts.isdigit() or not raw or not sig:
        return None
    try:
        age = time.time() - int(ts)
    except Exception:
        return None
    if age < -120 or age > _ADMIN_COOKIE_TTL:
        return None
    want = hmac.new(_admin_sig_key(), ("v1|" + ts + "|" + raw).encode("utf-8"),
                    hashlib.sha256).hexdigest()
    try:
        if not hmac.compare_digest(sig, want):
            return None
    except Exception:
        return None
    return raw


# ─────────────────────────────────────────────────
# 🎨 ІКОНКИ (favicon / PWA / iOS) — вшиті в один файл
# ─────────────────────────────────────────────────
_LOGOS = {
    "zeusx": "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",
    "funpay": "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",
    "eldorado": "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",
}


_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs>
<linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F9FBFE"/><stop offset="1" stop-color="#B2BCCC"/></linearGradient>
<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#CED6E4"/><stop offset="1" stop-color="#7E8A9E"/></linearGradient>
<clipPath id="sq"><rect x="14.5" y="14.5" width="35" height="35" rx="6"/></clipPath>
</defs>
<rect x="1" y="1" width="62" height="62" rx="13.5" fill="#0E1014" stroke="#2C3139" stroke-width="1.2"/>
<g clip-path="url(#sq)">
<rect x="14.5" y="14.5" width="35" height="35" fill="url(#a)"/>
<path d="M49.5 14.5 L49.5 49.5 L14.5 49.5 Z" fill="url(#b)"/>
<line x1="11.9" y1="50.6" x2="51.9" y2="10.6" stroke="#0E1014" stroke-width="4.4"/>
</g>
</svg>"""

_LEDGER_SVG = _ICON_SVG

def _console_lang():
    try:
        lng = str((_read_json(SETTINGS_FILE, {}) or {}).get("lang") or "uk").lower()
    except Exception:
        lng = "uk"
    return "ru" if lng.startswith("ru") else ("en" if lng.startswith("en") else "uk")


def _cl(uk, en, ru=None):
    lng = _console_lang()
    if lng == "ru":
        return ru if ru is not None else uk
    if lng == "en":
        return en
    return uk




def _mobile_info(handler):
    host = (handler.headers.get("Host") or "").strip()
    scheme = "https" if handler._is_https() else "http"
    origin = (scheme + "://" + host) if host else ""
    items = []
    if origin:
        items.append({"label": "public", "url": origin + "/"})
    bind = str(getattr(handler.server, "server_address", ("", ""))[0] or "")
    port = str(getattr(handler.server, "server_address", ("", 8766))[1])
    lan_ok = bind not in ("127.0.0.1", "::1", "localhost", "")
    if AUTH_MODE == "off" and lan_ok:
        for ip in _lan_ips():
            items.append({"label": "lan", "url": "http://%s:%s/" % (ip, port)})
    return {"ok": True, "origin": origin, "items": items, "lan_ok": lan_ok,
            "auth": AUTH_MODE != "off", "port": port}


def _app_brand():
    st = _read_json(SETTINGS_FILE, {}) or {}
    nm = (str(st.get("app_name") or "Ledger").strip()[:32] or "Ledger")
    letter = (nm[0] if nm else "A").upper()
    tag = "l" if letter == "L" else "a"
    return nm, letter, tag


_ICONS_B64 = {
    "favicon.ico": ("image/x-icon", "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"),
    "favicon-32.png": ("image/png", "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAeklEQVR42u2XyxGAMAgFybvq2H99NKIdaD6QPQgNsDsQIO04r9vAkMFRAAWwDODuHMBq8rASrICItA9twlkgkfbhz3AGTKR9yiAaBRRpnzaKR0BF2qcuo15gkfbp67gHXKT9loPkS0Ck/baT7E1EpL2ZWaufUQH8HuABJEk3f3JzN04AAAAASUVORK5CYII="),
    "apple-touch-icon.png": ("image/png", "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"),
    "icon-192.png": ("image/png", "iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAYAAABS3GwHAAACO0lEQVR42u3WsRGEMBAEQYQrivzjUyIiBgwMarpDeG5WP+Z17wOiTj8BAgABgABAACAAEAAIAAQAAgABgABAACAAEAAIAAQAAgABgABAACAAEAAIAAQAAgABgABAACAAEAAIAAQAAgABgABAACAAEAAIAAQAAvihtZYfQQCOHwEIAQE4egQgCATg2BGAMBCAI0cAAkEAjhsBCAUBOGoEIBgE4JgRgHAQgCNGAAJCAI4XAQgJAThaBCAoBOBYEYCwEIAjRQACQwCOUwAITQA4SgEgOAHgGAWA8ASAIxQAAhQAjk8ACFEAODoBIEgBODYEgDAF4MgQAAIVgONCAAhVAI4KASBYATgmBIBwBeCIEAACFoDjQQAIWQCOBgEgaAE4FgSAsAXgSBAAAheA40AACF0AjgIBIHgBOAYEgPAF4AgQAAZAAD4+AsAQCMBHRwAYBAH42AgAwyAAHxkBYCAEYP3xAmAoigFYf7wAGIxiANYfLwCGoxiA9ccLgAEpBmD98QJgSIoBWH+8ABiUYgDWHy8AhqUYgPXHC4CBKQZg/fECYGiKAVh/vAAYnGIA1h8vAIanGID1xwuAASoGYP3xAmCIigFYf7wAGKRiANYfLwCGqRiA9ccLgIEqBmD98QJgqIoBWH++MOZ1bz8D/gKBAEAAIAAQAAgABAACAAGAAEAAIAAQAAgABAACAAGAAEAAIAAQAAgABAACAAGAAEAAIAAQAAgABAACAAGAAEAAIAAQAAgABAACAAHACw8JlCHeazi3LAAAAABJRU5ErkJggg=="),
    "icon-512.png": ("image/png", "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"),
}
_ICONS_B64.update({
    'ledger-512.png': ("image/png", 'iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAYAAAD0eNT6AAANYklEQVR42u3dvVEdSRSA0TtdeFAkIBU+IRCA8pGjKMhFaRACJZeSEqDAZm39rYA303277zneGqvdGsG733T3m9mClM4vLl9cBWAVz0+Pm6uQi78QAx5AIAgADHsAUSAAMPABBIEAwMAHEAQCwNAHQAwIAEMfADEgAAx9AMSAADD4ARACAsDQB0AMCACDHwAhIAAMfgCEgACoOvg/fLzymwlM78f3ByEgAAx+Ax4gdyBUCYHN4DfsAURBvRDYDH8DH0AQ1IuAzeDPO/Rn2TcDWP2zccUQ2Az+sT/YhjwgDub5DF0pBDbDv98PrGEPMP9n7CoRsBn8x/1QGvgA6372zh4Cm+G/3w+egQ+QKwiO/lyeOQI2w/+0HzBDHyB/DBz5WT1rBGwGv8EPIATqhcBm+L/+h8fQB1gjBo76PJ8pArbqw9/gBxACFSNgM/gNfgAhUC8ENsPf4AcQAvUiYKs0/A1+AHrPgqwRsFUY/gY/ACNnQ8YI2CoPf4MfgF5zIlsEbBWHv8EPwIiZkSkCthWHv7t+ALLOjywRsFUZ/gY/AFlmSYYIaIY/ALxubrz3VcWj3mKbegVgj4tgyR+AGbcERq4EbKsOf4MfgBm2BEZFQDP8ASCGbQmM2g5ohj8A1IuAbZXhb/ADEAO3BGbbDmiGPwCcvhow20pAM/wBoF4ENMMfAOpFQIvCey0AkDUCpg+AUyvG8AegYgQcvQrQDH8AqBcBzfAHgHoR0Oz5A0C9MwEt292/4Q+ACDh+FaAZ/gBQLwKa4Q8A9SKgzfbSBQBY4SVCscoZgL3v/gEgCr1MqPcqQLP0DwD1tgKar/sBQL2vB7ZMLyww/AFwHqDP/G0z7n8AQDgPMG4F4L31YekfAKsAp0fAKasAzfAHgHoR0Hw/EgDqzb82+u4fAOi/CtDc/QNAvTnYRt39G/4A8Ps87LUK0HzlDwCi3FcD24iH/rj7B4D95+Jb5nRz9w8A9VYBmrt/AKi3CtDc/QNAvVWA5u4fAOqtAjR3/wBQbxWgeegPANR7OFA7Yvnf3T8AjF0F+Nf8bu7+AaDeKkBz9w8A9VYBmrt/AKi3CtBcYgCopx25/O/uHwDGvinwb/PcCgAAWAEID/4BgFj/wUDtqEf/Wv4HgEhxGPBPc90WAACELYDYYznC3T8A5DoM+M8A2OvNfwBAHr/Od1sAABC2AMLyPwDE8tsAVgAAoPoKgP1/AIgS5wCah/8AQJR7KFDz5j8AiHJvCHQGAACi8BkA+/8AEGXOATT7/wAQ5c4BNPv/ABDlzgE4AwAA4UmAAECVAHAAEACi1EHA5gAgAES5g4DNAUAAiHIHAZ0BAIBwCBAAEAAAgAAAAAQAADBpAHgGAABYAYi3ftfQVwABIIZ/FfCtzwKwBQAAVgAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAQAAAAAIAABAAAIAAAAAEAAAgAAAAAQAACAAAQAAAAJ2duQRU8fDwMM3/6+fPn+Pr16/+0gArAACAAAAABAAAIAAAAAEAAAgAABAALgEACAAAQAAAAAIAABAAAIAAAAAEAAAgAAAAAQAACAAAoKMzlwBgPdd3t93/m/c3X1x4KwAAVBr+I/+7CAAAw3/wEBYBAgCAosNXBAgAAEAAAAACAAAQAACAAAAg5vwevucBCAAAig1fw18AAFBsCBv+4VHAAFiGxwoAACAAAAABAAAIAABAAAAAAgAAEAAAgAAAAAQAACAAAAABAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAAIAAAAByOHMJANZzfXd72J99f/PFBbYCAECl4d/jz0cAAJB0OIsAAQBAseEvAgQAACAAAAABAAAIAABAAAAQc38/3/MABAAAxSLA8BcAABSLAMM/PAoYANsBWAEAAAQAACAAAAABAAAIAABAAAAAAgAAEAAAgAAAAAQAACAAAAABAAAIAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAAAgAAAAAQAACAAAQAAAAAIAABAAAEBuZy4BwHqu725P/jPub764kFYAAKg0/Pf8cxAAAEwy/EWAAACg6PAXAQIAABAAAIAAAAAEAAAgAADo5Kjv7XsegAAAoFgEGP4CAIBiEWD4h0cBA2A7ACsAAIAAAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAAIAAAAAEAAAgAAAAAQAACAAAEAAAgAAAAAQAACAAAAABAAAIAABAAAAAAgAAEAAAgAAAAAQAACAAAAABAAAIAABAAAAAAgAAEAAAIABcAgAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAAAgAAAAAQAACAAAYBXb+cXly1v+hQ8fr3765x/fH1xFpvDw4GeVY3z69Cm+ffvmQtDdKTPZCgAAhC0AAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAABAAAIAAAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAAIAAAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAAFDVmUtAFVdXVy4CgBUAABAAAIAAAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAAIAAAAAEAAAgAAAAAQAACAAAQAAAAAIAABAAACAAAAABAAAIAABAAAAAAgAAEAAAgAAAAAQAACAAAAABAAAIAABAAAAAAgAAEAAAgAAAAAQAACAAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAQAACAAAAABAAAIAAAAAEAAAgAAEAAAAACAAAEAAAgAAAAAQAACAAAYFZnLgG9XN/dugjwCvc3X1wEBAAGP1T9nRECCAAMfhACEM4AYPiD3ycQAACAAMDdCvi9AgEAAAgA3KWA3y94ewD8+P7w0z9/+HjlKgJAZ7/O31/n8z8D4PnpcXMZAcAKAAAgAAAAAQDhGebg9wsBAAAIAHCXAn6vKBIAvgoIADHsK4DdAuCt3zXE3Qrg94njvGcun0VEPD89bucXly8uIUd8aHl6GRj85PL89LiduQwIATD4qUcA4EMNIBwCDAcBASCWPgB4UgA4CAgAMeUBwJ8CwEuBACBKHAD0ICAACGcAwjkAAIjl9/9PDgDnAAAgptv//y0AnAMAgFh+/98ZAAAIZwBij+UH5wAAIA7f/z91G94KAABYAXAOAABi8f3/3VYAbAMAQEyz/G8LAADCFkDsuQ1gFQAAcjz8509zvWV4GAEA0Hfe2gIAgLAFEKdsAzgMCACR6vDf3+a5FQAAsAKQ+81FAODwX4cA2GMbAACIIYf//m+OtxUqBgDc/e+8BWAVAADWuvvvegjQKgAA5JmXLfuDCgDA3f+gANjrDYFWAQDg+Dn5mrndZqwWAHD332kLwCoAAKxx99/lEKBVAADINz/bEVVhFQAA8t79d/saoFUAAMg1N9uRdeFNgQBw/Bv/3jOfW4WHHQBA5Yf+7BYAe60CAAD97/6HrwBYBQDA3f9EKwB7rwKIAACqD/+ed/8nrwCIAACYb/gP3QJwHgAAxs3D1vOhA84DAODuP7o/9CfdIUBbAQBY+o85VwBOrRARAIDh33/1vWVYinAeAICw7991672F70cCQLl5tmsA2AoAgNxL/4etAIgAAMg9/A/bAhABABj+eYd/2jMAIgAAwz/mOQOwZ62IAAAM/2Pu/g9fARABABj++YZ/ly0AEQCA4Z9r+Kd+DoAIAMCe/+QBsEfFiAAAqgz/o+/+u64AiAAADP8cw7/7FoAIAMDwHz/8IyK2ERfu/OLy5ahnK3uxEAC9n+s/2/AfdgjwqJUAqwEAGP7JvwUgAgAw/McM/4hBWwDRaTvAlgAAmefLqOGfIgD2igDnAgCY5a5/9PCPSPIgoL0ugi0BAAz/iVYAeq0EWA0AYPT8yDD80wXAnhFgSwCAbDMjy/BPGQC9IkAIANBzTmQa/mkDoGcECAEAg7/a8E8dAHtHgBAAYMQsyDj80wfAEREgBAAM/l6f/VmH/xQBMCoChABAjcFfcfhPEwBCAACDv3AAHBUBQgDA4K80/KcMgCMj4C1PDRQDAHMN/aM/u2ca/tMGgBAAwOAvHABHR8Bb3yMgBgDyDP0en8uzDv8lAqBHBLz3pUKCAGDdz96Zh/8yAZA9BAQBwDqfsbMP/iUDoGcE7PWqYVEAGPbzfIauMvyXDIBRIbDHD7I4AAz5nJ+NKw3+5QNgZAgc8QMPUNmoG6IVB3+ZABgZAYIAYN4V0JWHf5kAyBQCogAg93bn6oO/ZABkDQGBABjwBr8AEAIAGPwCQAgAYPALACEAgMEvAMQAAIa+ABACABj8AkAMABj6CAAxAGDoIwDEAIChLwAQBAAGvgBAEAAY+AIAUQBg2C/lP9v2SNcLl7LgAAAAAElFTkSuQmCC'),
    'ledger-192.png': ("image/png", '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'),
    'ledger-touch.png': ("image/png", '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'),
    'ledger-32.png': ("image/png", 'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAD50lEQVR42r1XTWhcVRT+zrn33fveZJq2iUYEKwE3gjuRolmVLgRDuhChC8EuFAluBOkiiK6qZqeLCm4ruBJ0pdCFKIEsBMWCdhO6MIu2kEVsTNP33tw3757jYpqYNG8yk78eGBh4b+Z893zn+865hF4YABHwk+129r5NzAxAk0SwAAiHDAW6UL1d1/X1KpRXq6q6tZmTNr+k6cjFNEu/NMZOxBghEnGUwcwwxkIkrhWd4nIoimsADAFAlrXfSFvZd6qKKoQIgI/i5LsLAXHOG2ZGpyzfLoqNa4Q0PXMqG/kLRCdDpyPMbHCMISLivQeAUOQbL5p22rqSOH/ucSQHACKiGKM45x2IRmn09PjfDJqsqgAiIjyGUFVNnAMB95iJnhWJNCznRIQjwEkShYh43FJPBcPyhxh76jDGgJmHSPWw/fqpY1gJlUWOqakpLCwsYHFxEdPT0yiLHMaYvRBDawG0PwI7bNlFIsbGxvDKy2cBABMTExCJzXQQQUOFsTfPoT31PFa//hn577dgMg8V3T+AzajrGnnRgbUW3W53ry4DJRbr1//AxsJNxPsF2CW7ku8bABGBmcHMgxuRCPHfB6j/EbBLAKaD98ABxA4NXYy/dR7PfHYJlDlApFFn9piEDnIW6z/+hvuJhVZdgLlRDfYYLQ/1vQc9MD45nAwPklxChSfffRXjl85DOgHUpweOjQJ2Cda+/xWqCvauUQGHArBdEY86ooj0KFjPe+8aPpwRNSUPIUBEkOc56rre8dx735OqGcyw3ecUg6pibW0Ns7OzuHBhBtYm0Eesdm5uDsvLy/De73p2KADOObQyD2vtliU3xfz8PGLs2fSRAFBVOOextLSETz6dRwhhqxpNsbKygiRJBiYHADo99oTGGFHX9Z72SkSoqgpVKAf+adpqwxrTF4CqwhgLa+2QFBCgInDOIUuzvQc8gDrGoU4/PAXdCGKGRkEdZbiGFQHZwbuOVUD6OSIxI+Ylnv7oIk7NnEXcKPs62v8moOATKTZ+uYk7H38DbnlA9lhIVPUOM5/ZtkDt4Ko312+gs3QX2q2BQWP44W+q26ugxPZli5lVVdZp5MTJr1KfvleWRSQi0+jrRYDGevCCt20JJGN6p9fGJoxplpkqhG/Je/9c1mr/CSALIYCbNk3e/yasqo2lFxFxzisxSb5RvmRijGvMdDdx6evGMMXe2rtzTVeFyv4+DYvo1tXMWsudTvFB6OQ/bF1Ofav9TubTL4wxo3VdQ1QGV3vo4QEwMaw1iFGKUJUflnl+detyugkiSZIXfDZy2RrzGhE/1dSYB78MyWqs5adOJ3ze7RY3NnP+By+u7+h8jZC+AAAAAElFTkSuQmCC'),
})
_icons_cache = {}
_ICON_VERSIONED = {
    "app-icon-v5.svg": "icon.svg",
    "app-icon-32-v5.png": "favicon-32.png",
    "app-icon-180-v5.png": "apple-touch-icon.png",
    "app-icon-192-v5.png": "icon-192.png",
    "app-icon-512-v5.png": "icon-512.png",
    "favicon-v5.ico": "favicon.ico",
    "favicon-32-v5.png": "favicon-32.png",
}
_ICON_ALIASES = {
    "apple-touch-icon-precomposed.png": "apple-touch-icon.png",
    "apple-touch-icon-180x180.png": "apple-touch-icon.png",
    "favicon-32x32.png": "favicon-32.png",
    "favicon-16x16.png": "favicon-32.png",
}


_ICON_FILE_MAP = {
    "favicon.ico": "ledger.ico",
    "favicon-32.png": "ledger-32.png",
    "apple-touch-icon.png": "ledger-180.png",
    "icon-192.png": "ledger-192.png",
    "icon-512.png": "ledger-512.png",
    "ledger-512.png": "ledger-512.png",
    "ledger-192.png": "ledger-192.png",
    "ledger-touch.png": "ledger-180.png",
    "ledger-32.png": "ledger-32.png",
}


def _brand_stem():
    if PLUS_MODE:
        return "ledger-plus"
    _st = _read_json(SETTINGS_FILE, {}) or {}
    return "ledger-plus" if (os.environ.get("GT_PAID") == "1" or bool(_st.get("paid_mode"))) else "ledger"


def _icon_bytes(name):
    """PNG/ICO з assets (актуальний знак), base64 — лише якщо файлу немає."""
    _stem = _brand_stem()
    _key = _stem + ":" + name
    if _key not in _icons_cache:
        _paid_map = {
            "favicon.ico": _stem + ".ico",
            "favicon-32.png": _stem + "-32.png",
            "favicon-32x32.png": _stem + "-32.png",
            "favicon-16x16.png": _stem + "-32.png",
            "apple-touch-icon.png": _stem + "-180.png",
            "apple-touch-icon-precomposed.png": _stem + "-180.png",
            "apple-touch-icon-180x180.png": _stem + "-180.png",
            "icon-192.png": _stem + "-192.png",
            "icon-512.png": _stem + "-512.png",
            "ledger-512.png": _stem + "-512.png",
            "ledger-192.png": _stem + "-192.png",
            "ledger-touch.png": _stem + "-180.png",
            "ledger-32.png": _stem + "-32.png",
        }
        fn = _paid_map.get(name) or _ICON_FILE_MAP.get(name)
        if fn:
            fp = os.path.join(str(_ASSETS_DIR), fn)
            if os.path.exists(fp):
                ct = "image/x-icon" if fn.endswith(".ico") else "image/png"
                with open(fp, "rb") as fh:
                    _icons_cache[_key] = (ct, fh.read())
                return _icons_cache[_key]
        ct, b64 = _ICONS_B64[name]
        _icons_cache[_key] = (ct, base64.b64decode(b64))
    return _icons_cache[_key]


_CSP_TEMPLATE = (
    "default-src 'self'; "
    "script-src 'self'{nonce}; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com data:; "
    "img-src 'self' data:; connect-src 'self'; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)


def _csp_header(nonce):
    """CSP із одноразовим nonce для inline <script nonce="...">.

    'unsafe-inline' прибрано: скрипти виконуються лише з nonce (або 'self').
    """
    return _CSP_TEMPLATE.format(nonce=(" 'nonce-%s'" % nonce) if nonce else "")


def _csp_nonce():
    return os.urandom(16).hex()


_SECURITY_HEADERS = {
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    # Для HTML із __CSP_NONCE__ _send підставляє nonce і надсилає власний заголовок.
    "Content-Security-Policy": _CSP_TEMPLATE.format(nonce=""),
}


def _log_error(where, exc):
    print(f"  ⚠ {where}: {type(exc).__name__}: {exc}", flush=True)


# ── рольова модель (fail-closed) ───────────────────────────────────
# owner   — повний доступ;
# manager — читання/запис бізнес-даних (P&L, ELDORADO, склад, cashflow, черга
#           пошти) і незворотні дії під забороною;
# viewer  — лише GET бізнес-даних.
# Owner-only навмисно перелічує auth/секрети/запис налаштувань/експорти/
# бекапи/команду/ліцензію/імпорт — нові шляхи без явного дозволу сюди не потрапляють,
# але кожен новий бізнес-ендпоінт має бути доданий у матрицю тестів.
_ROLE_OWNER_ONLY = (
    "/api/auth", "/api/password", "/api/2fa", "/api/secrets", "/api/gmail",
    "/api/tg", "/api/tokens", "/api/team", "/api/license", "/api/backup",
    "/api/https", "/api/online", "/api/tunnel", "/api/diag", "/api/audit",
    "/api/import", "/api/export", "/api/lots/export", "/api/report/export",
    "/api/rate",
    "/api/demo", "/api/suppliers", "/api/taobao", "/api/inventory/secret",
    "/admin", "/hosting",
)
# Масові/незворотні дії — owner навіть для «бізнесових» префіксів.
_ROLE_DESTRUCTIVE = (
    "/api/mail/clear", "/api/import",
    "/api/inventory/delete", "/api/cashflow/delete",
)


class _BoundedHTTPServer(http.server.ThreadingHTTPServer):
    """ThreadingHTTPServer з обмеженням одночасних з'єднань.

    Кожне TCP-з'єднання = окремий потік, який тримається до 60 с; без ліміту
    кілька десятків idle-конектів виснажують пам'ять/потоки (DoS).
    GT_MAX_CONN регулює стелю (типово 48).
    """
    _max = max(16, int(os.environ.get("GT_MAX_CONN") or 128))
    _per_ip = max(4, int(os.environ.get("GT_MAX_CONN_IP") or 24))
    _slots = threading.BoundedSemaphore(_max)
    _ip_lock = threading.Lock()
    _ip_count = {}

    def _ip_take(self, ip):
        with self._ip_lock:
            n = _BoundedHTTPServer._ip_count.get(ip, 0)
            if n >= self._per_ip:
                return False
            _BoundedHTTPServer._ip_count[ip] = n + 1
            return True

    def _ip_drop(self, ip):
        with self._ip_lock:
            n = _BoundedHTTPServer._ip_count.get(ip, 0) - 1
            if n <= 0:
                _BoundedHTTPServer._ip_count.pop(ip, None)
            else:
                _BoundedHTTPServer._ip_count[ip] = n

    @staticmethod
    def _refuse(request):
        """Чесно відповісти 503, а не мовчки закрити сокет (інакше Caddy віддає 502)."""
        body = b'{"ok": false, "error": "server busy, retry"}'
        try:
            request.sendall(b"HTTP/1.1 503 Service Unavailable\r\n"
                            b"Content-Type: application/json; charset=utf-8\r\n"
                            b"Content-Length: " + str(len(body)).encode() + b"\r\n"
                            b"Retry-After: 2\r\nConnection: close\r\n\r\n" + body)
        except OSError:
            pass
        finally:
            # Клієнт уже надіслав запит — без вичитування RST знищить наш 503.
            try:
                request.shutdown(socket.SHUT_WR)
                request.settimeout(0.5)
                while request.recv(4096):
                    pass
            except OSError:
                pass
            try:
                request.close()
            except OSError:
                pass

    def process_request(self, request, client_address):
        ip = client_address[0] if client_address else ""
        if not self._ip_take(ip):
            self._refuse(request)
            return
        if not self._slots.acquire(blocking=False):
            self._ip_drop(ip)
            self._refuse(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            self._ip_drop(ip)
            raise

    def process_request_thread(self, request, client_address):
        ip = client_address[0] if client_address else ""
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()
            self._ip_drop(ip)


class Handler(HttpMixin, PostRoutes, GetRoutes, http.server.BaseHTTPRequestHandler):
    server_version = "Ledger"
    sys_version = ""
    html_bytes = b""

    # Ліміт тіла запиту та таймаут з'єднання (захист від «важких» POST і slowloris)
    MAX_BODY = 20 * 1024 * 1024
    timeout = 60

    _auth_fails = {}          # {ip: [кількість, до_коли_блокувати]}
    _auth_lock = threading.Lock()





    # ── admin/hosting cookie session (separate from the dashboard session) ──























    def do_GET(self):
        if not self._desktop_host_ok():
            return
        try:
            self._route_get()
        except Exception as e:
            _log_error("GET " + self.path, e)
            try:
                self._json({"ok": False, "error": "internal error"}, code=500)
            except Exception:
                pass


    def do_POST(self):
        if not self._desktop_host_ok():
            return
        try:
            self._route_post()
        except Exception as e:
            _log_error("POST " + self.path, e)
            try:
                self._json({"ok": False, "error": "internal error"}, code=500)
            except Exception:
                pass







# ─────────────────────────────────────────────────
# HTML DASHBOARD
# ─────────────────────────────────────────────────


def _render_html():
    """HTML + конфіг комісій з Python (єдине джерело істини)."""
    cfg = {"fees": PLATFORM_FEES, "payout": PAYOUT_FEES, "ed": ED_FEE, "zeusx_tiers": ZEUSX_TIERS,
           "marketplaces": MARKETPLACES}
    payload = json.dumps(cfg)
    if ui is None:
        return ("<h1>UI недоступний</h1><p>Не знайдено модуль ui.py — "
                "поклади його поруч із game_tracker.py</p>")
    _st = _read_json(SETTINGS_FILE, {}) or {}
    _lang = str(_st.get("lang") or "en")
    _html = ui.render_html(payload, _license_paid(), _lang, hosted=PLUS_MODE)
    try:
        _bp = os.path.join(str(_ASSETS_DIR), _brand_stem() + "-192.png")
        if os.path.exists(_bp):
            with open(_bp, "rb") as _bfh:
                _html = _html.replace("__BRANDICON__", "data:image/png;base64," + base64.b64encode(_bfh.read()).decode("ascii"))
    except Exception:
        pass
    return _html


_IID_CACHE = {"v": ""}


def _instance_id():
    if _IID_CACHE["v"]:
        return _IID_CACHE["v"]
    with _WRITE_LOCK:
        st = _read_json(SETTINGS_FILE, {}) or {}
        iid = str(st.get("instance_id") or "").strip()
        if not iid:
            iid = os.urandom(12).hex()
            st["instance_id"] = iid
            try:
                _atomic_dump(SETTINGS_FILE, st)
            except Exception:
                pass
        _IID_CACHE["v"] = iid
        return iid


def _license_private():
    path = os.environ.get("LEDGER_LICENSE_PRIVATE_FILE") or os.path.expanduser(
        "~/.ledger-license/private.b64")
    try:
        with open(path, encoding="ascii") as fh:
            return base64.b64decode(fh.read().strip())
    except Exception:
        return None


# ── license signing (the private key can live on a separate signer host) ──
_LICENSE_SIGNER_DEFAULT_SOCKET = "/run/ledger-signer/signer.sock"
_LICENSE_SIGNER_TIMEOUT = 5.0
_LICENSE_SIGNER_MAX_PAYLOAD = 4096


def _license_signer_path():
    """Return the signer socket to use, or "" to sign locally.

    LEDGER_SIGNER_SOCKET explicitly selects the remote signer. Without it, on
    POSIX hosts the default socket is auto-detected unless LEDGER_SIGNER_AUTO=0.
    Desktop/offline installs keep the local private-key fallback.
    """
    explicit = (os.environ.get("LEDGER_SIGNER_SOCKET") or "").strip()
    if explicit:
        return explicit
    if os.name == "nt" or not hasattr(socket, "AF_UNIX"):
        return ""
    if (os.environ.get("LEDGER_SIGNER_AUTO") or "").strip() == "0":
        return ""
    import stat as _stat
    try:
        if _stat.S_ISSOCK(os.stat(_LICENSE_SIGNER_DEFAULT_SOCKET).st_mode):
            return _LICENSE_SIGNER_DEFAULT_SOCKET
    except OSError:
        pass
    return ""


def _license_signer_connect(path):
    """Open a connected AF_UNIX socket to the signer (5 s timeout)."""
    if not hasattr(socket, "AF_UNIX"):
        raise ValueError("the license signer socket is not supported on this platform")
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(_LICENSE_SIGNER_TIMEOUT)
    try:
        s.connect(path)
    except Exception:
        try:
            s.close()
        except OSError:
            pass
        raise
    return s


def _license_sign_remote(payload, path):
    """Ask the isolated signer to sign payload bytes; return the raw signature."""
    if len(payload) > _LICENSE_SIGNER_MAX_PAYLOAD:
        raise ValueError("license payload too long for the signer")
    deadline = time.monotonic() + _LICENSE_SIGNER_TIMEOUT
    sock = _license_signer_connect(path)
    try:
        req = json.dumps({"payload_b64": base64.b64encode(payload).decode("ascii")},
                         separators=(",", ":")).encode("utf-8") + b"\n"
        sock.sendall(req)
        buf = b""
        while b"\n" not in buf:
            left = deadline - time.monotonic()
            if left <= 0:
                raise ValueError("license signer timed out")
            sock.settimeout(left)
            chunk = sock.recv(4096)
            if not chunk:
                break
            buf += chunk
            if len(buf) > 65536:
                raise ValueError("license signer response is too large")
    finally:
        try:
            sock.close()
        except OSError:
            pass
    line = buf.split(b"\n", 1)[0]
    if not line.strip():
        raise ValueError("license signer returned an empty response")
    try:
        resp = json.loads(line.decode("utf-8", "replace"))
    except ValueError:
        raise ValueError("license signer returned invalid JSON") from None
    if not isinstance(resp, dict):
        raise ValueError("license signer returned an unexpected response")
    if resp.get("error"):
        raise ValueError("license signer error: " + str(resp["error"])[:200])
    sig_b64 = resp.get("sig_b64")
    if not isinstance(sig_b64, str):
        raise ValueError("license signer response has no signature")
    try:
        sig = base64.b64decode(sig_b64, validate=True)
    except Exception:
        raise ValueError("license signer returned invalid signature encoding") from None
    if len(sig) != 64:
        raise ValueError("license signer returned a bad signature length")
    return sig


def _license_sign(payload):
    signer = _license_signer_path()
    if signer:
        return _license_sign_remote(payload, signer)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = _license_private()
    if not key:
        raise ValueError("license signing key is not configured on this server")
    return Ed25519PrivateKey.from_private_bytes(key).sign(payload)


def _lic_registry_path():
    return os.path.join(str(_BASE_DIR), ".gt_license_registry.json")


def _lic_registry():
    d = _read_json(_lic_registry_path(), {}) or {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("keys", {})
    return d


def _lic_registry_save(d):
    _atomic_dump(_lic_registry_path(), d)


# Серіалізує read-check-write реєстру ліцензій: без нього два паралельні
# activate одного ключа могли обидва пройти перевірку "not bound" (TOCTOU).
_LICENSE_LOCK = threading.RLock()


def _key_ids(code):
    """Усі ідентифікатори ключа: канонічний (за payload) + legacy (за рядком).

    Канонічний id не залежить від префікса й форми base64, тому підміна
    "LDG." на "X1." або додавання зайвих символів більше не створює новий
    запис реєстру (обхід 1-пристрою та відкликання).
    """
    raw = str(code or "").strip()
    ids = []
    try:
        if lic is not None:
            _pref, payload, _sig = lic.split_code(raw)
            ids.append(hashlib.sha256(b"ledger-license-payload-v1|" + payload).hexdigest()[:24])
    except Exception:
        pass
    if raw:
        ids.append(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24])
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def _key_id(code):
    _ids = _key_ids(code)
    if _ids:
        return _ids[0]
    return hashlib.sha256(str(code).strip().encode("utf-8")).hexdigest()[:24]


def _license_server_mode():
    if os.environ.get("GT_LICENSE_SERVER_MODE") == "1":
        return True
    return bool((_read_json(SETTINGS_FILE, {}) or {}).get("license_server_mode"))


def _license_server_url():
    url = os.environ.get("GT_LICENSE_SERVER") or         str((_read_json(SETTINGS_FILE, {}) or {}).get("license_server") or "")
    return (url or "https://ledger.70-34-243-50.sslip.io").rstrip("/")








# ── validation for host-controlled instance parameters (shell-injection guard) ──
_ID_RE = re.compile(r"^[0-9a-f]{8,16}$")
_SUBDOMAIN_LABEL_RE = re.compile(r"^[a-z0-9-]{1,40}$")
_CLIENT_NAME_RE = re.compile(r"^[\w .@+'\-]{1,80}$", re.UNICODE)


























def _monitor_loop():
    """Checks provisioned clients and alerts on up/down transitions."""
    while True:
        try:
            if _license_server_mode():
                _monitor_clients()
        except Exception as e:
            print("  ⚠ monitor: %s" % e, flush=True)
        time.sleep(300)


def _client_backup_loop():
    """Daily backup of provisioned clients; keeps 7 per client."""
    while True:
        try:
            if _license_server_mode() and os.name == "posix":
                st = _read_json(SETTINGS_FILE, {}) or {}
                last = float(st.get("client_backup_ts") or 0)
                if time.time() - last > 24 * 3600:
                    for c in _clients_load():
                        if c.get("id") and c.get("service"):
                            try:
                                _backup_client(c["id"])
                            except Exception as e:
                                print("  ⚠ client backup %s: %s" % (c["id"], e), flush=True)
                    st["client_backup_ts"] = time.time()
                    with _WRITE_LOCK:
                        _atomic_dump(SETTINGS_FILE, st)
        except Exception as e:
            print("  ⚠ backup loop: %s" % e, flush=True)
        time.sleep(3600)


_PRICING_TXT = {
    "uk": {
        "title": "Ledger — облік і автоматизація для перепродажу ігрових акаунтів",
        "sub": "Безкоштовний локальний облік. Ledger+ — хостинг, Taobao-агент, автододавання замовлень і команда.",
        "free": "Ledger", "freep": "$0", "solo": "Ledger+ Solo", "solop": "$7/міс",
        "team": "Ledger+ Team", "teamp": "$29/міс", "setup": "Налаштування під ключ", "setupp": "$29 разово",
        "feat": "Що входить", "plans": "Тарифи", "onreq": "за запитом", "pay": "Оплата", "tg": "Telegram: @ledger_os",
        "f1": "Угоди, P&L, аналітика", "f2": "Склад і сейф акаунтів", "f3": "Бекапи і Telegram-бот",
        "h1": "Хостинг на сервері", "h2": "Taobao-агент", "h3": "Автододавання замовлень",
        "h4": "Команда: owner / manager / viewer", "h5": "Оновлення і підтримка",
        "cta": "Перейти в Telegram-канал", "note": "Ключ прив’язується до одного пристрою; перенос — через деактивацію.",
    },
    "en": {
        "title": "Ledger — bookkeeping and automation for game account reselling",
        "sub": "Free local bookkeeping. Ledger+ adds hosting, the Taobao agent, automatic order import and a team.",
        "free": "Ledger", "freep": "$0", "solo": "Ledger+ Solo", "solop": "$7/mo",
        "team": "Ledger+ Team", "teamp": "$29/mo", "setup": "Done-for-you setup", "setupp": "$29 one-time",
        "feat": "What is included", "plans": "Plans", "onreq": "on request", "pay": "Payment", "tg": "Telegram: @ledger_os",
        "f1": "Deals, P&L, analytics", "f2": "Inventory and account vault", "f3": "Backups and Telegram bot",
        "h1": "Hosting on our server", "h2": "Taobao agent", "h3": "Automatic order import",
        "h4": "Team: owner / manager / viewer", "h5": "Updates and support",
        "cta": "Join the Telegram channel", "note": "A key is bound to one device; move it with deactivate.",
    },
    "ru": {
        "title": "Ledger — учёт и автоматизация для перепродажи игровых аккаунтов",
        "sub": "Бесплатный локальный учёт. Ledger+ — хостинг, Taobao-агент, автодобавление заказов и команда.",
        "free": "Ledger", "freep": "$0", "solo": "Ledger+ Solo", "solop": "$7/мес",
        "team": "Ledger+ Team", "teamp": "$29/мес", "setup": "Настройка под ключ", "setupp": "$29 разово",
        "feat": "Что входит", "plans": "Тарифы", "onreq": "по запросу", "pay": "Оплата", "tg": "Telegram: @ledger_os",
        "f1": "Сделки, P&L, аналитика", "f2": "Склад и сейф аккаунтов", "f3": "Бэкапы и Telegram-бот",
        "h1": "Хостинг на сервере", "h2": "Taobao-агент", "h3": "Автодобавление заказов",
        "h4": "Команда: owner / manager / viewer", "h5": "Обновления и поддержка",
        "cta": "Перейти в Telegram-канал", "note": "Ключ привязан к одному устройству; перенос — через деактивацию.",
    },
}


def _pricing_page(lang="uk"):
    t = _PRICING_TXT.get(lang if lang in _PRICING_TXT else "uk")
    st = _read_json(SETTINGS_FILE, {}) or {}
    usdt = str(st.get("pay_usdt") or t["onreq"])
    binance = str(st.get("pay_binance") or t["onreq"])
    payoneer = str(st.get("pay_payoneer") or t["onreq"])
    tg = str(st.get("pay_tg") or "@ledger_os")
    card = ("<div style='background:#151922;border:1px solid #2a2f37;border-radius:12px;padding:16px'>"
            "<b>%s</b><div style='font-size:26px;color:#7ad3a1;margin:6px 0'>%s</div>%s</div>")
    return ("<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Ledger+ — pricing</title><body style='font:14px system-ui;background:#0d1017;color:#e9ebf2;margin:0'>"
            "<div style='max-width:960px;margin:0 auto;padding:32px 20px'>"
            "<div style='display:flex;justify-content:space-between;align-items:center'>"
            "<h1 style='margin:0'>Ledger</h1><div><a href='?lang=uk' style='color:#7ad3a1'>UA</a> · "
            "<a href='?lang=en' style='color:#7ad3a1'>EN</a> · <a href='?lang=ru' style='color:#7ad3a1'>RU</a></div></div>"
            "<p style='color:#8b93a1;font-size:16px'>%s</p><h2>%s</h2>"
            "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px'>"
            "%s %s %s %s</div>"
            "<h3>%s</h3><ul style='line-height:1.8;color:#c8ccd4'>"
            "<li>%s</li><li>%s</li><li>%s</li>"
            "<li><b>Ledger+:</b> %s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>"
            "<h3>%s</h3><p style='line-height:1.8'>USDT (TRC20/BEP20): <code>%s</code><br>"
            "Binance Pay: <code>%s</code><br>Payoneer: <code>%s</code><br>%s</p>"
            "<p><a href='https://t.me/ledger_os' style='display:inline-block;background:#7ad3a1;color:#08110b;"
            "padding:10px 18px;border-radius:9px;text-decoration:none;font-weight:700'>%s</a> "
            "<a href='https://discord.gg/eMBXnKA3Pa' style='display:inline-block;background:#5865F2;color:#fff;"
            "padding:10px 18px;border-radius:9px;text-decoration:none;font-weight:700'>Discord</a></p>"
            "<p style='color:#8b93a1;font-size:12px'>%s</p>"
            "<p style='color:#8b93a1;font-size:12px'>Email: <a href='mailto:ledgeros.gg@gmail.com' style='color:#7ad3a1'>ledgeros.gg@gmail.com</a></p>"
            "<p style='color:#8b93a1;font-size:12px'>Free app: "
            "<a href='https://github.com/voidwhisperr/ledger/releases/latest' style='color:#7ad3a1'>GitHub releases</a></p>"
            "</div></body>"
            ) % (t["sub"], t["plans"], card % (t["free"], t["freep"], t["f1"]),
                 card % (t["solo"], t["solop"], t["h1"]),
                 card % (t["team"], t["teamp"], t["h4"]),
                 card % (t["setup"], t["setupp"], t["cta"]),
                 t["feat"], t["f1"], t["f2"], t["f3"],
                 t["h1"], t["h2"], t["h3"], t["h4"], t["h5"],
                 t["pay"], _html_mod.escape(usdt), _html_mod.escape(binance),
                 _html_mod.escape(payoneer), t["tg"], t["cta"], t["note"])


def _admin_login_page(back="/admin"):
    """Token bootstrap form: GET exchanges the token for a signed cookie once."""
    back = "/hosting" if back == "/hosting" else "/admin"
    title = "Hosting admin" if back == "/hosting" else "Ledger admin"
    return ("<!doctype html><meta charset='utf-8'><title>%s</title>"
            "<body style='font:14px system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
            "<h2>%s</h2><form method='post' action='%s'>"
            "<input name='token' type='password' placeholder='admin token' autocomplete='off' "
            "style='padding:8px;width:320px'>"
            "<button style='padding:8px 14px'>Open</button></form>"
            "<p style='color:#8b93a1;max-width:540px'>The token is sent in the POST body (never in "
            "the URL, where it would leak into proxies and browser history) and exchanged once "
            "for a signed, HttpOnly, SameSite=Strict session cookie.</p></body>"
            % (title, title, back))


def _hosting_page(csrf):
    """Rendered only for a valid admin cookie; every action is a POST form."""
    csrf = _html_mod.escape(str(csrf or ""))
    clients = _clients_load()
    import datetime as _dt
    today = _dt.date.today()
    rows, expiring = [], 0
    down = sum(1 for x in clients if x.get("last_ok") is False)
    row_action = ("<form method='post' action='%s' style='display:inline'>"
                  "<input type='hidden' name='csrf' value='%s'>"
                  "<input type='hidden' name='id' value='%s'>"
                  "<button style='color:%s;background:none;border:0;cursor:pointer;"
                  "font:inherit;padding:0 2px'>%s</button></form>")
    for c in sorted(clients, key=lambda x: str(x.get("paid_until") or "")):
        try:
            left = (_dt.date.fromisoformat(str(c.get("paid_until"))) - today).days
        except Exception:
            left = None
        if left is not None and 0 <= left <= 7:
            expiring += 1
        ok = c.get("last_ok")
        state = "—" if ok is None else ("up" if ok else "down")
        cid = _html_mod.escape(str(c.get("id") or ""))
        actions = " ".join((
            row_action % ("/hosting/check", csrf, cid, "#7ad3a1", "check"),
            row_action % ("/hosting/backup", csrf, cid, "#7ad3a1", "backup"),
            row_action % ("/hosting/restore", csrf, cid, "#e0b24a", "restore"),
            row_action % ("/hosting/delete", csrf, cid, "#ff7a59", "delete"),
        ))
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                    "<td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                    % (_html_mod.escape(str(c.get("name") or "")),
                       _html_mod.escape(str(c.get("plan") or "")),
                       _html_mod.escape(str(c.get("paid_until") or "")),
                       "—" if left is None else str(left),
                       _html_mod.escape(str(c.get("url") or "")),
                       _html_mod.escape(state),
                       _html_mod.escape(str(c.get("notes") or "")[:60]),
                       actions))
        if c.get("service") or c.get("port"):
            _bs = _client_backups(c.get("id"))
            rows.append("<tr><td colspan='8' style='color:#8b93a1;font-size:11px'>"
                        "service: <code>%s</code> · port: %s · password: "
                        "<em>shown once at creation; reset via re-provision</em>"
                        " · disk: %s · backups: %d%s</td></tr>"
                        % (_html_mod.escape(str(c.get("service") or "")),
                           _html_mod.escape(str(c.get("port") or "")),
                           _html_mod.escape(_client_disk(c.get("id"))),
                           len(_bs),
                           (" · last: " + _html_mod.escape(str(_bs[0]["name"]))) if _bs else ""))
    form = ("<h3>Provision new instance</h3><form method='post' action='/hosting/provision'>"
            "<input type='hidden' name='csrf' value='%s'>"
            "<input name='name' placeholder='Client name' required style='padding:6px;margin:2px'>"
            "<input name='subdomain' placeholder='client1.70-34-243-50.sslip.io' style='padding:6px;margin:2px;width:300px'>"
            "<input name='port' placeholder='port (auto)' style='padding:6px;margin:2px;width:90px'>"
            "<input name='plan' placeholder='solo/team' value='solo' style='padding:6px;margin:2px;width:90px'>"
            "<input name='paid_until' placeholder='YYYY-MM-DD' style='padding:6px;margin:2px;width:120px'>"
            "<button style='padding:7px 12px'>Provision</button></form>"
            "<p style='color:#8b93a1'>Creates /root/clients/&lt;id&gt;, a systemd unit gametracker-&lt;id&gt;.service, "
            "and (with subdomain) a Caddy reverse-proxy site. Client gets its own password shown after creation.</p>"
            "<h3>Manual record</h3><form method='post' action='/hosting/save'>"
            "<input type='hidden' name='csrf' value='%s'>"
            "<input name='name' placeholder='Name' required style='padding:6px;margin:2px'>"
            "<input name='contact' placeholder='Telegram/email' style='padding:6px;margin:2px'>"
            "<input name='plan' placeholder='solo/team' value='solo' style='padding:6px;margin:2px;width:90px'>"
            "<input name='url' placeholder='https://...' style='padding:6px;margin:2px;width:280px'>"
            "<input name='paid_until' placeholder='YYYY-MM-DD' style='padding:6px;margin:2px;width:120px'>"
            "<input name='notes' placeholder='notes' style='padding:6px;margin:2px'>"
            "<button style='padding:7px 12px'>Add</button></form>") % (csrf, csrf)
    monitor = ("<form method='post' action='/hosting/monitor' style='display:inline'>"
               "<input type='hidden' name='csrf' value='%s'>"
               "<button style='color:#7ad3a1;background:none;border:0;cursor:pointer;"
               "font:inherit;padding:0'>check all</button></form>" % csrf)
    hint = ("<p style='color:#8b93a1'>Suggested instance: <code>GT_DATA_DIR=/root/client-&lt;id&gt; PORT=&lt;port&gt; "
            "python3 game_tracker.py</code>, then a Caddy block for &lt;subdomain&gt;. Health check uses <code>/api/health</code>.</p>")
    return ("<!doctype html><meta charset='utf-8'><title>Hosting admin</title>"
            "<body style='font:13px system-ui;background:#0d1017;color:#e9ebf2;padding:24px'>"
            "<h2>Hosting clients</h2>"
            "<p>clients: <b>%d</b> · down: <b>%d</b> · expiring in 7 days: <b>%d</b> · "
            "%s · <a style='color:#7ad3a1' href='/admin'>keys/payments</a></p>"
            "%s<h3>Clients</h3><table border='1' cellpadding='6' style='border-collapse:collapse;border-color:#2a2f37'>"
            "<tr><th>name</th><th>plan</th><th>paid until</th><th>days left</th><th>url</th><th>health</th><th>notes</th><th></th></tr>%s</table>%s</body>"
            ) % (len(clients), down, expiring, monitor, form, "".join(rows), hint)


def _admin_page(csrf):
    """Rendered only for a valid admin cookie; revoke is a POST form."""
    csrf = _html_mod.escape(str(csrf or ""))
    d = _lic_registry()
    pays = _payments_load()
    bound = sum(1 for x in d["keys"].values() if x.get("instance"))
    revoked = sum(1 for x in d["keys"].values() if x.get("revoked"))
    total = {}
    for x in pays:
        cur = str(x.get("currency") or "?")
        total[cur] = total.get(cur, 0) + int(x.get("amount") or 0)
    revoke_form = ("<form method='post' action='/admin/revoke' style='display:inline'>"
                   "<input type='hidden' name='csrf' value='%s'>"
                   "<input type='hidden' name='key_id' value='%s'>"
                   "<button style='color:#ff7a59;background:none;border:0;cursor:pointer;"
                   "font:inherit;padding:0'>revoke</button></form>")
    rows = []
    for kid, rec in sorted(d["keys"].items(), key=lambda kv: kv[1].get("activated_at") or 0, reverse=True):
        state = "revoked" if rec.get("revoked") else ("bound" if rec.get("instance") else "free")
        rows.append("<tr><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                    "<td>%s</td></tr>"
                    % (_html_mod.escape(kid), _html_mod.escape(str(rec.get("plan"))),
                       _html_mod.escape(str(rec.get("exp"))), _html_mod.escape(state),
                       _html_mod.escape(str(rec.get("instance") or "")[:16]),
                       revoke_form % (csrf, _html_mod.escape(str(kid)))))
    prows = []
    for x in pays[-50:]:
        prows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><code>%s</code></td></tr>"
                     % (time.strftime("%Y-%m-%d %H:%M", time.localtime(int(x.get("ts") or 0))),
                        _html_mod.escape(str(x.get("platform"))), _html_mod.escape(str(x.get("plan"))),
                        "%s %s" % (_html_mod.escape(str(x.get("amount"))),
                                   _html_mod.escape(str(x.get("currency")))),
                        _html_mod.escape(str(x.get("key") or "")[:32] + "…")))
    return ("<!doctype html><meta charset='utf-8'><title>Ledger admin</title>"
            "<body style='font:13px system-ui;background:#0d1017;color:#e9ebf2;padding:24px'>"
            "<h2>Ledger admin</h2>"
            "<p>keys: <b>%d</b> · bound: <b>%d</b> · revoked: <b>%d</b> · revenue: <b>%s</b> · "
            "<a style='color:#7ad3a1' href='/hosting'>hosting clients</a></p>"
            "<h3>Keys</h3><table border='1' cellpadding='6' style='border-collapse:collapse;border-color:#2a2f37'>"
            "<tr><th>key id</th><th>plan</th><th>exp</th><th>state</th><th>instance</th><th></th></tr>%s</table>"
            "<h3>Payments</h3><table border='1' cellpadding='6' style='border-collapse:collapse;border-color:#2a2f37'>"
            "<tr><th>time</th><th>platform</th><th>plan</th><th>amount</th><th>key</th></tr>%s</table>"
            "</body>") % (len(d["keys"]), bound, revoked,
                          _html_mod.escape(str(total)), "".join(rows), "".join(prows))










def _license_register_remote(key, instance_id):
    """Ask the license server (our VPS) to bind this key to this instance."""
    import urllib.request
    url = _license_server_url() + "/api/license/register"
    data = json.dumps({"key": key, "instance_id": instance_id}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            body = {"ok": False, "error": "HTTP %s" % e.code}
        return body


def _license_release_remote(key, instance_id):
    import urllib.request
    url = _license_server_url() + "/api/license/release"
    data = json.dumps({"key": key, "instance_id": instance_id}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            body = {"ok": False, "error": "HTTP %s" % e.code}
        return body


def _license_register_local(key, instance_id):
    """Bind a claim key to one instance and return a bound signed license."""
    with _LICENSE_LOCK:
        info = lic.verify(str(key).strip()) if lic else None
        if not info or info.get("bound"):
            raise ValueError("invalid or already bound key")
        kid = _key_id(key)
        d = _lic_registry()
        rec, _old_kid = None, None
        for _cand in _key_ids(key):
            if _cand in d["keys"]:
                rec, _old_kid = d["keys"][_cand], _cand
                break
        if rec and rec.get("revoked"):
            raise ValueError("key revoked")
        if rec and rec.get("instance") and rec["instance"] != instance_id:
            raise ValueError("key is already activated on another device")
        if _old_kid and _old_kid != kid:
            d["keys"].pop(_old_kid, None)      # міграція legacy-id
        d["keys"][kid] = {
            "plan": info["plan"],
            "exp": info["exp"],
            "features": info["features"],
            "instance": instance_id,
            "activated_at": rec.get("activated_at") if rec else int(time.time()),
            "last_seen": int(time.time()),
            "revoked": bool(rec.get("revoked")) if rec else False,
        }
        _lic_registry_save(d)
        days = max(1, int(info.get("days_left") or 1))
        payload = lic.pack_payload_bound(info["plan"], days, info["features"], instance_id)
        code = lic.make_code(payload, _license_sign(payload), "LDG")
        return {"ok": True, "license": {"code": code, "info": lic.verify(code, instance_id)}}


def _license_release_local(key, instance_id):
    with _LICENSE_LOCK:
        kid = _key_id(key)
        d = _lic_registry()
        rec, _old_kid = None, None
        for _cand in _key_ids(key):
            if _cand in d["keys"]:
                rec, _old_kid = d["keys"][_cand], _cand
                break
        if not rec:
            raise ValueError("key not found")
        if _old_kid and _old_kid != kid:
            d["keys"].pop(_old_kid, None)
            d["keys"][kid] = rec
        if rec.get("instance") and rec["instance"] != instance_id:
            raise ValueError("key belongs to another device")
        rec["instance"] = ""
        rec["released_at"] = int(time.time())
        _lic_registry_save(d)
        return {"ok": True, "released": True}


def _license_info():
    if lic is None:
        return None
    try:
        return lic.load(_BASE_DIR, _instance_id())
    except Exception:
        return None


def _license_store(bound, claim):
    path = os.path.join(str(_BASE_DIR), ".gt_license.json")
    _atomic_dump(path, {"code": str(bound), "claim": str(claim),
                        "activated_at": int(time.time())})
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _license_claim():
    try:
        with open(os.path.join(str(_BASE_DIR), ".gt_license.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("claim") or "")
    except Exception:
        return ""


def _license_make_claim(plan="plus", days=30):
    """Create a claim key (to be bound on activation)."""
    if plan == "trial":
        feats = ["auto_orders", "taobao", "hosted"]
    elif plan == "team":
        feats = ["auto_orders", "taobao", "hosted", "team"]
    else:
        feats = ["auto_orders", "taobao", "hosted"]
    payload = lic.pack_payload(plan, int(days), feats)
    prefix = "TRIAL" if plan == "trial" else "LDG"
    return lic.make_code(payload, _license_sign(payload), prefix)


def _payments_load():
    d = _read_json(PAYMENTS_FILE, []) or []
    return d if isinstance(d, list) else []


def _payment_add(rec):
    data = _payments_load()
    data.append(rec)
    _atomic_dump(PAYMENTS_FILE, data[-1000:])


def _stars_price(plan):
    st = _read_json(SETTINGS_FILE, {}) or {}
    if plan == "team":
        return max(1, int(st.get("stars_team") or 1500))
    return max(1, int(st.get("stars_solo") or 500))


def _tg_send_invoice(chat, plan="solo"):
    plan = "team" if str(plan).lower().startswith("team") else "solo"
    amount = _stars_price(plan)
    title = "Ledger+ Team — 30 days" if plan == "team" else "Ledger+ Solo — 30 days"
    return _tg_api("sendInvoice", {
        "chat_id": chat,
        "title": title,
        "description": "Hosting, Taobao agent, automatic order import, backups and support for 30 days.",
        "payload": "ledger:%s:30" % plan,
        "currency": "XTR",
        "prices": [{"label": title, "amount": amount}],
    })


def _tg_stars_fulfilled(msg):
    try:
        sp = msg.get("successful_payment") or {}
        chat = str((msg.get("chat") or {}).get("id") or "")
        _allowed = str((_tg_cfg() or {}).get("chat_id") or "")
        if not _allowed or chat != _allowed:
            print("  ⚠ Stars: payment from a foreign/unknown chat ignored", flush=True)
            return
        payload = str(sp.get("invoice_payload") or "")
        parts = payload.split(":")
        if len(parts) < 3 or parts[0] != "ledger":
            return
        _cur = str(sp.get("currency") or "")
        _amount = int(sp.get("total_amount") or 0)
        _charge = str(sp.get("telegram_payment_charge_id") or "")
        if _cur != "XTR" or not _charge:
            print("  ⚠ Stars: wrong currency or missing charge_id", flush=True)
            return
        _plan_key = "team" if parts[1] == "team" else "solo"
        _expected = _stars_price(_plan_key)
        if _amount != _expected:
            print("  ⚠ Stars: amount %s != expected %s" % (_amount, _expected), flush=True)
            return
        if str(parts[2]) != "30":
            print("  ⚠ Stars: unexpected days in payload", flush=True)
            return
        plan = "team" if parts[1] == "team" else "plus"
        days = 30
        # читаємо/пишемо payments під локом: інакше два паралельні апдейти
        # з тим самим charge_id видавали два ключі (fail-open except)
        with _WRITE_LOCK:
            try:
                _pays = _read_json_strict(PAYMENTS_FILE, [])
            except Exception:
                print("  ⚠ Stars: payments file unreadable - refusing", flush=True)
                return
            if not isinstance(_pays, list):
                return
            for _p in _pays:
                if isinstance(_p, dict) and str(_p.get("charge_id") or "") == _charge:
                    print("  ⚠ Stars: duplicate charge ignored", flush=True)
                    return
            key = _license_make_claim(plan, days)
            _payment_add({"ts": int(time.time()), "platform": "telegram_stars",
                          "plan": plan, "days": days, "amount": sp.get("total_amount"),
                          "currency": sp.get("currency"), "chat": chat,
                          "charge_id": _charge or "",
                          "key": key})
        text = ("✅ <b>Оплату отримано</b>\n\n"
                "Ключ Ledger+ (%s, %d днів):\n<code>%s</code>\n\n"
                "Встав його у Ledger → Ledger+ → Активувати ключ.\n"
                "Ключ прив’язується до одного пристрою." % (plan, days, key))
        _tg_api("sendMessage", {"chat_id": chat, "text": text, "parse_mode": "HTML"})
        print("  ⭐ Stars payment: %s %s" % (plan, sp.get("total_amount")), flush=True)
    except Exception as e:
        print("  ⚠ Stars payment: %s" % e, flush=True)


def _license_admin_token():
    s = _read_json(SECRETS_FILE, {}) or {}
    tok = str(s.get("license_admin_token") or "")
    if not tok:
        tok = os.urandom(16).hex()
        _save_secrets({"license_admin_token": tok})
    return tok


def _license_has(feature):
    if os.environ.get("GT_PAID") == "1":
        return True
    try:
        if bool((_read_json(SETTINGS_FILE, {}) or {}).get("paid_mode")):
            return True
    except Exception:
        pass
    info = _license_info()
    return bool(info and feature in (info.get("features") or []))


def _license_paid():
    return (_license_has("auto_orders") or _license_has("taobao")
            or _license_has("hosted") or _license_has("team"))


_TOKEN_CHECK = {"ts": 0.0, "data": None}


def _tokens_check():
    """Реальна перевірка токенів: valid / expired / missing / error."""
    now = time.time()
    if _TOKEN_CHECK["data"] and now - _TOKEN_CHECK["ts"] < 30:
        return _TOKEN_CHECK["data"]
    sec = _read_json(SECRETS_FILE, {}) or {}
    out = {"ok": True, "ts": int(now), "states": {}, "details": {}}

    def funpay():
        if not sec.get("funpay_cookie"):
            return "missing", ""
        try:
            d = _platform_funpay() or {}
            if d.get("ok"):
                return "valid", ""
            err = str(d.get("error") or "")
            code = str(d.get("error_code") or "")
        except Exception as e:
            err, code = str(e), ""
        low = err.lower()
        expired = (code == "funpay_cookie_expired" or "cookie" in low
                   or "expired" in low or "login" in low)
        return ("expired" if expired else "error"), err[:160]

    def zeusx():
        if not sec.get("zeusx_cookie"):
            return "missing", ""
        try:
            d = _platform_zeusx() or {}
            if d.get("ok"):
                return "valid", ""
            err = str(d.get("error") or "")
            code = str(d.get("error_code") or "")
        except Exception as e:
            err, code = str(e), ""
        low = err.lower()
        expired = (code in ("zeusx_auth_failed", "zeusx_not_connected")
                   or "token" in low or "cookie" in low or "401" in low or "unauth" in low)
        return ("expired" if expired else "error"), err[:160]

    def gmail():
        user, pwd = _gmail_cfg()
        if not user or not pwd:
            return "missing", ""
        try:
            import imaplib, ssl as _ssl
            box = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=10,
                                    ssl_context=_ssl.create_default_context())
            try:
                box.login(user, pwd)
            finally:
                try:
                    box.logout()
                except Exception:
                    pass
            return "valid", ""
        except imaplib.IMAP4.error as e:
            return "expired", str(e)[:160]
        except Exception as e:
            return "error", str(e)[:160]

    def telegram():
        try:
            cfg = _tg_cfg() or {}
        except Exception:
            cfg = {}
        tok = str(cfg.get("token") or "").strip()
        if not tok:
            return "missing", ""
        try:
            with urllib.request.urlopen("https://api.telegram.org/bot" + tok + "/getMe", timeout=10) as r:
                d = json.loads(r.read().decode("utf-8", "replace") or "{}")
            if d.get("ok"):
                return "valid", ""
            return "expired", str(d.get("description") or "")[:160]
        except Exception as e:
            return "error", str(e)[:160]

    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {"funpay": ex.submit(funpay), "zeusx": ex.submit(zeusx),
                    "gmail": ex.submit(gmail), "telegram": ex.submit(telegram)}
            for name, fut in futs.items():
                try:
                    state, msg = fut.result(timeout=18)
                except Exception as e:
                    state, msg = "error", str(e)[:160]
                out["states"][name] = state
                out["details"][name] = msg
    except Exception:
        for name, fn in (("funpay", funpay), ("zeusx", zeusx), ("gmail", gmail), ("telegram", telegram)):
            state, msg = fn()
            out["states"][name] = state
            out["details"][name] = msg
    _TOKEN_CHECK["ts"] = now
    _TOKEN_CHECK["data"] = out
    return out




def _maybe_auto_add_order(item):
    # Auto-create a deal from a recognized order when the user enabled it.
    try:
        st = _read_json(SETTINGS_FILE, {}) or {}
        if not st.get('auto_add_orders'):
            return False
        if not _license_has('auto_orders'):
            return False
        if not isinstance(item, dict):
            return False
        oid = str(item.get('id') or '')
        if not oid or oid.startswith('demo-'):
            return False
        if item.get('status') in ('added', 'auto_added'):
            return False
        try:
            price = round(float(item.get('price') or 0), 2)
        except (TypeError, ValueError):
            price = 0.0
        if price <= 0:
            return False
        orig_price = price
        # замовлення FunPay/ZeusX можуть бути в EUR/RUB: у трекер пишемо USD
        _cur = str(item.get('currency') or 'USD').upper()[:3] or 'USD'
        if _cur not in ('', 'USD'):
            try:
                _rate = _usd_per_unit(_cur)
            except Exception:
                _rate = 0.0
            if _rate > 0:
                price = round(price * _rate, 2)
            else:
                return False      # невідомий курс: не пишемо чужу суму як USD
        platform = str(item.get('platform') or '')
        today = datetime.date.today().isoformat()
        title = str(item.get('game') or item.get('subject') or platform or 'Продаж')[:200]
        with _WRITE_LOCK:
            if platform == 'Eldorado':
                fee = round(price * ED_FEE, 2)
                rec = {'id': int(time.time() * 1000), 'date': today, 'title': title,
                       'price': price, 'buy': 0.0, 'fee': fee,
                       'profit': round(price - fee, 2),
                       'orderId': item.get('orderId') or '',
                       'origPrice': orig_price, 'origCurrency': _cur,
                       'category': platform}
                data = _read_json(ED_FILE, []) or []
                if not isinstance(data, list):
                    data = []
                data.append(rec)
                _atomic_dump(ED_FILE, _clean_ed(data))
                item['added_to'] = 'ELDORADO'
            else:
                src = {'ZeusX': 'zeusx', 'FunPay': 'funpay'}.get(platform, 'other')
                rec = {'id': int(time.time() * 1000), 'date': today, 'title': title,
                       'src': src, 'srcName': platform or 'Інше',
                       'buy': 0.0, 'sell': price,
                       'orderId': item.get('orderId') or '',
                       'origPrice': orig_price, 'origCurrency': _cur,
                       'qty': 1, 'platform': src}
                data = _read_json(PL_FILE, []) or []
                if not isinstance(data, list):
                    data = []
                data.append(rec)
                _atomic_dump(PL_FILE, _clean_pl(data))
                item['added_to'] = 'P&L'
        item['status'] = 'auto_added'
        item['auto_added_at'] = int(time.time())
        _mailq_save()
        try:
            _imported_mark([oid])
        except Exception:
            pass
        _audit('orders.auto_add', id=oid, platform=platform, price=price)
        print('  🤖 Auto-added order ' + oid + ' -> ' + str(item.get('added_to')) + ' ($' + str(price) + ')', flush=True)
        return True
    except Exception as e:
        print('  ⚠ Auto-add order: ' + str(e), flush=True)
        return False


def _restock_insights(days=30):
    # Simple restock hints: games that sell but have no stock left.
    try:
        days = max(7, min(180, int(days)))
        cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
        pl = _read_json(PL_FILE, []) or []
        ed = _read_json(ED_FILE, []) or []
        inv = _read_json(INVENTORY_FILE, []) or []
        if not isinstance(pl, list): pl = []
        if not isinstance(ed, list): ed = []
        if not isinstance(inv, list): inv = []
        games = {}
        for x in inv:
            g = str(x.get('game') or '').strip()
            if g:
                games.setdefault(g, {'stock': 0, 'sold': 0, 'profit': 0.0, 'revenue': 0.0})
                if x.get('status') == 'in_stock':
                    games[g]['stock'] += 1
        def norm(s):
            return re.sub(r'[^a-z0-9а-яіїєґ]+', ' ', str(s or '').lower()).strip()
        for r in pl:
            if str(r.get('date') or '')[:10] < cutoff:
                continue
            title = norm(r.get('title') or r.get('game') or '')
            if not title:
                continue
            for g in games:
                if norm(g) and norm(g) in title:
                    games[g]['sold'] += 1
                    games[g]['revenue'] += float(r.get('sell') or 0)
                    games[g]['profit'] += float(r.get('afterFee') or 0) - float(r.get('expenses') or 0)
                    break
        for r in ed:
            if str(r.get('date') or '')[:10] < cutoff:
                continue
            title = norm(r.get('title') or '')
            if not title:
                continue
            for g in games:
                if norm(g) and norm(g) in title:
                    games[g]['sold'] += 1
                    games[g]['revenue'] += float(r.get('price') or 0)
                    games[g]['profit'] += float(r.get('profit') or 0)
                    break
        items = []
        for g, s in games.items():
            if s['sold'] <= 0:
                continue
            margin = (s['profit'] / s['revenue'] * 100) if s['revenue'] > 0 else 0
            score = s['profit'] * (1.0 if s['stock'] == 0 else 0.5)
            reason = 'out_of_stock' if s['stock'] == 0 else ('low_stock' if s['stock'] <= 1 else '')
            items.append({'game': g, 'sold': s['sold'], 'stock': s['stock'],
                          'profit': round(s['profit'], 2), 'revenue': round(s['revenue'], 2),
                          'margin': round(margin, 1), 'reason': reason, 'score': round(score, 2)})
        items = [x for x in items if x['reason']]
        items.sort(key=lambda x: -x['score'])
        return {'ok': True, 'days': days, 'items': items[:5]}
    except Exception as e:
        return {'ok': False, 'error': str(e)[:200]}


ledger_reports.bind(globals(), ['CASHFLOW_FILE', 'ED_FEE', 'ED_FILE', 'INVENTORY_FILE', 'INV_STATUSES', 'MAX_RECORDS', 'PAYOUT_DAYS_DEFAULT', 'PLATFORM_FEES', 'PL_FILE', 'SETTINGS_FILE', 'ZEUSX_TIERS', '_DATE_RE', '_EMOJI_RE', '_SETTINGS_IMPORT_BOOLS', '_SETTINGS_IMPORT_NUMS', '_SETTINGS_IMPORT_STRINGS', '_TG_DEFAULTS', '_read_json', '_supplier_cache', '_taobao', '_vault_available', 'io'])


ledger_backup.bind(globals(), ['APP_VERSION', 'CASHFLOW_FILE', 'ED_FILE', 'ENC_MAGIC', 'GOAL_FILE', 'IMPORTED_FILE', 'INVENTORY_FILE', 'MAIL_QUEUE_FILE', 'NEWS_STATE_FILE', 'PL_FILE', 'SCRAPER_STATE_FILE', 'SETTINGS_FILE', 'TAOBAO_FILE', 'TEAM_FILE'])


ledger_telegram.bind(globals(), ['SECRETS_FILE', 'SETTINGS_FILE', 'TG_FILE', '_DEFAULT_TG', '_TG_DEFAULTS', '_URL_RE', '_read_json'])


ledger_provision.bind(globals(), ['CLIENTS_FILE', '_BASE_DIR', '_CLIENT_NAME_RE', '_ID_RE', '_SUBDOMAIN_LABEL_RE', '_atomic_dump', '_read_json'])




if __name__ == "__main__":
    sys.exit(main())