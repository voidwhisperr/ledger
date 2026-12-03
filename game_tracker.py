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
APP_VERSION = "1.66.68"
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


def _id_sort_key(rec):
    """Сортувальний ключ, стійкий до рядкових id (ed-12345)."""
    try:
        return int(str((rec or {}).get("id") or 0)[:18] or 0)
    except (TypeError, ValueError):
        return 0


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

def _atomic_write(path, text):
    """Атомарний запис: унікальний tmp + fsync + os.replace під блокуванням.

    Унікальний tmp потрібен, бо два потоки (напр. /api/settings/save і
    оновлення курсу) писали один і той самий path.tmp і псували файл.
    """
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with _WRITE_LOCK:
        try:
            with open(tmp, "w", encoding="utf-8") as f:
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
    """Версія файлу для optimistic-lock: mtime + size."""
    try:
        st = os.stat(path)
        return "%d-%d" % (int(st.st_mtime), int(st.st_size))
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
        _SNAP_TAGS = {PL_FILE: "snap_pl", ED_FILE: "snap_ed",
                      INVENTORY_FILE: "snap_inv", SETTINGS_FILE: "snap_settings",
                      MAIL_QUEUE_FILE: "snap_mail"}
    _tag = _SNAP_TAGS.get(path)
    if _tag:
        _snapshot_before_save(path, _tag)
    _atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2))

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
PLATFORM_FEES = {"zeusx": 0.10, "funpay": 0.10, "eldorado": 0.10, "other": 0.0,
                 "g2g": 0.08, "gameflip": 0.10, "pa": 0.13}
PAYOUT_FEES   = {"zeusx": 0.015, "funpay": 0.055, "g2g": 0.02, "gameflip": 0.0, "pa": 0.02}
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
    {"id": "funpay",   "name": "FunPay",           "emoji": "🔵", "fee": 0.10,  "payout": 0.055, "note": "залежить від розділу; для акаунтів зазвичай 10%"},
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


def _is_date(s, allow_empty=False):
    """YYYY-MM-DD. Порожній рядок — лише якщо явно дозволено."""
    global _DATE_RE
    if not s:
        return bool(allow_empty)
    if _DATE_RE is None:
        import re
        _DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    try:
        datetime.date.fromisoformat(s)
    except Exception:
        return False
    return bool(_DATE_RE.match(s))


def _fnum(value, field, minimum=0.0, maximum=1e9, default=0.0):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError(f"{field}: очікується число")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field}: очікується число")
    if num != num or num in (float("inf"), float("-inf")):
        raise ValueError(f"{field}: некоректне число")
    if num < minimum or num > maximum:
        raise ValueError(f"{field}: поза межами ({minimum}…{maximum})")
    return num


def _json_safe(value, depth=0):
    """Рекурсивно приводить довільне значення до JSON-безпечного вигляду.

    NaN/±Infinity → 0.0 (json.dumps з allow_nan=True писав би невалідний JSON,
    який не читають strict-парсери), рядки/колекції обмежуються за розміром.
    Використовується для «зайвих» полів, які UI зберігає разом із записом.
    """
    if depth > 5:
        return None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else 0.0
    if isinstance(value, str):
        return value[:2000]
    if isinstance(value, dict):
        out = {}
        for _i, (_k, _v) in enumerate(value.items()):
            if _i >= 100:
                break
            out[str(_k)[:100]] = _json_safe(_v, depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [_json_safe(_v, depth + 1) for _v in list(value)[:200]]
    return str(value)[:300]


def _fee_pct_of(rec, default=None):
    """Частка комісії для запису P&L (0…1).

    Нові записи зберігають feePct. Для старих записів без feePct
    відновлюємо частку з afterFee, щоб історія не змінювалася після
    зміни дефолтних ставок. Якщо нічого не відомо — беремо default.
    """
    if not isinstance(rec, dict):
        return 0.0 if default is None else default
    raw = rec.get("feePct")
    if raw not in (None, ""):
        try:
            v = float(raw)
            if v >= 1.0 and v <= 100.0:
                v /= 100.0
            if 0.0 <= v <= 1.0:
                return v
        except (TypeError, ValueError):
            pass
    src = str(rec.get("src") or "")
    base = PLATFORM_FEES.get(src, 0.0) if default is None else default
    after = rec.get("afterFee")
    if after in (None, ""):
        return base
    try:
        sell = float(rec.get("sell") or 0)
        buy = float(rec.get("buy") or 0)
        aft = float(after)
    except (TypeError, ValueError):
        return base
    if sell <= 0:
        return base
    v = (sell - buy - aft) / sell
    if 0.0 <= v <= 1.0:
        return v
    return base


_EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]+\s*")


def _strip_emoji(t):
    """Прибирає емодзі з назв платформ («🔵 FunPay» → «FunPay»)."""
    return _EMOJI_RE.sub("", str(t or "")).strip()


def _clean_pl(data):
    """Валідація/нормалізація P&L. Кидає ValueError з людським текстом."""
    if not isinstance(data, list):
        raise ValueError("purchases має бути списком")
    if len(data) > MAX_RECORDS:
        raise ValueError(f"забагато записів (>{MAX_RECORDS})")
    out, now_ms = [], int(time.time() * 1000)
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = rec.get("id")
        if not isinstance(rid, (int, str)) or isinstance(rid, bool) or rid == "":
            rid = now_ms + i
        if isinstance(rid, str):
            rid = re.sub(r"[^A-Za-z0-9_.:-]", "", rid)[:64] or (now_ms + i)
        buy  = _fnum(rec.get("buy"), f"запис #{i + 1} buy")
        sell = _fnum(rec.get("sell"), f"запис #{i + 1} sell")
        expenses = _fnum(rec.get("expenses"), f"запис #{i + 1} expenses")
        currency = str(rec.get("currency") or "USD").upper()[:3]
        if not currency.isalpha():
            currency = "USD"
        fx_rate = _fnum(rec.get("fxRate"), f"запис #{i + 1} fxRate", 0.000001, 1e6, 1) or 1
        src  = str(rec.get("src") or "other").strip()[:32]
        # src підставляється у data-key/атрибути в UI -> дозволяємо лише
        # ідентифікатор майданчика, інакше HTML-інʼєкція через назву (Bug 2026-12-02).
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,32}", src):
            src = "other"
        date = str(rec.get("date") or "")[:10]
        if not _is_date(date):
            raise ValueError(f"запис #{i + 1}: дата має бути YYYY-MM-DD")
        fee_pct = _fee_pct_of({**rec, "src": src, "sell": sell, "buy": buy},
                              PLATFORM_FEES.get(src, 0.0))
        after = round(sell * (1 - fee_pct) - buy, 6)
        out.append({
            # «зайві» поля зберігаємо, але чистимо: NaN/Infinity та вкладені
            # структури довільної глибини не мають потрапляти у файл даних.
            **_json_safe({k: v for k, v in rec.items() if k not in
               ("id", "title", "src", "srcName", "buy", "sell", "afterFee", "feePct", "expenses", "qty", "date", "platform")}),
            "id": rid,
            "title": str(rec.get("title") or "")[:500],
            "src": src,
            "srcName": _strip_emoji(str(rec.get("srcName") or src))[:64],
            "buy": round(buy, 6),
            "sell": round(sell, 6),
            "feePct": round(fee_pct, 6),
            "afterFee": after,
            "expenses": round(expenses, 6),
            "currency": currency,
            "fxRate": round(fx_rate, 6),
            "qty": int(_fnum(rec.get("qty"), "qty", 0, 1e6, 1) or 1),
            "date": date,
            "platform": str(rec.get("platform") or src)[:32],
        })
    return out


def _clean_ed(data):
    if not isinstance(data, list):
        raise ValueError("sales має бути списком")
    if len(data) > MAX_RECORDS:
        raise ValueError(f"забагато записів (>{MAX_RECORDS})")
    out, now_ms = [], int(time.time() * 1000)
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = rec.get("id")
        if not isinstance(rid, (int, str)) or isinstance(rid, bool) or rid == "":
            rid = now_ms + i
        if isinstance(rid, str):
            rid = re.sub(r"[^A-Za-z0-9_.:-]", "", rid)[:64] or (now_ms + i)
        if rec.get("price") in (None, ""):
            raise ValueError(f"запис #{i + 1}: price обовʼязковий")
        price = _fnum(rec.get("price"), f"запис #{i + 1} price")
        if price <= 0:
            raise ValueError(f"запис #{i + 1}: price має бути > 0")
        buy   = _fnum(rec.get("buy"), f"запис #{i + 1} buy")
        fee   = rec.get("fee")
        fee   = round(price * ED_FEE, 6) if fee is None else _fnum(fee, "fee")
        profit = rec.get("profit")
        profit = (round(price - fee - buy, 6) if profit is None
                  else _fnum(profit, "profit", -1e9))
        date = str(rec.get("date") or "")[:10]
        if not _is_date(date):
            raise ValueError(f"запис #{i + 1}: дата обовʼязкова, формат YYYY-MM-DD")
        out.append({
            **_json_safe({k: v for k, v in rec.items() if k not in
               ("id", "date", "title", "price", "buy", "fee", "profit", "orderId", "category")}),
            "id": rid,
            "date": date,
            "title": str(rec.get("title") or "")[:500],
            "price": round(price, 6),
            "buy": round(buy, 6),
            "fee": round(fee, 6),
            "profit": profit,
            "orderId": str(rec.get("orderId") or "")[:120],
            "category": str(rec.get("category") or "")[:80],
        })
    # нові записи — зверху (імпорт історичних даних ішов за спаданням дат)
    out.sort(key=lambda r: (str(r.get("date") or ""),
                            _id_sort_key(r)), reverse=True)
    return out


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


def _hash_password(pw):
    import hashlib as _h
    salt = os.urandom(16)
    it = 200000
    dk = _h.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), salt, it)
    return "pbkdf2_sha256$%d$%s$%s" % (it, base64.b64encode(salt).decode("ascii"),
                                       base64.b64encode(dk).decode("ascii"))


def _verify_password(pw):
    if AUTH_HASH:
        try:
            algo, it, salt_b64, hash_b64 = AUTH_HASH.split("$", 3)
            if algo != "pbkdf2_sha256":
                return False
            import hashlib as _h
            salt = base64.b64decode(salt_b64)
            want = base64.b64decode(hash_b64)
            got = _h.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), salt, int(it))
            return hmac.compare_digest(got, want)
        except Exception:
            return False
    return bool(AUTH_PASS) and hmac.compare_digest(str(pw).encode("utf-8"),
                                                   AUTH_PASS.encode("utf-8"))


def _load_secrets():
    """Пароль дашборда і ключ ScraperAPI — поза кодом: .gt_secrets.json."""
    global AUTH_USER, AUTH_PASS, AUTH_HASH, SCRAPER_API_KEY
    if not os.path.exists(SECRETS_FILE):
        return
    try:
        s = json.loads(open(SECRETS_FILE, encoding="utf-8").read())
    except Exception as e:
        print(f"⚠ .gt_secrets.json: {e}")
        return
    AUTH_USER       = s.get("auth_user")       or AUTH_USER
    AUTH_HASH       = s.get("auth_hash")       or AUTH_HASH
    AUTH_PASS       = s.get("auth_pass")       or AUTH_PASS
    if not AUTH_HASH and AUTH_PASS:
        AUTH_HASH = _hash_password(AUTH_PASS)
        AUTH_PASS = ""
        s["auth_hash"] = AUTH_HASH
        s.pop("auth_pass", None)
        try:
            _atomic_dump(SECRETS_FILE, s)
        except Exception:
            pass
        print("🔐 Password migrated to PBKDF2 hash")
    SCRAPER_API_KEY = s.get("scraper_api_key") or SCRAPER_API_KEY
    print("🔐 Secrets loaded from .gt_secrets.json")

_load_secrets()

def _save_secrets(updates):
    """Оновлює .gt_secrets.json, не втрачаючи інші ключі.

    read-modify-write під _WRITE_LOCK (RLock): інакше два паралельні запити
    (напр. зміна пароля + активація ліцензії) могли затерти оновлення один одного.
    """
    with _WRITE_LOCK:
        s = {}
        if os.path.exists(SECRETS_FILE):
            try:
                s = json.loads(open(SECRETS_FILE, encoding="utf-8").read())
            except Exception:
                s = {}
        s.update(updates)
        _atomic_dump(SECRETS_FILE, s)
        try:
            os.chmod(SECRETS_FILE, 0o600)      # на Linux — тільки власнику
        except OSError:
            pass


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


def _vault_available():
    try:
        import cryptography.fernet  # noqa: F401
        return True
    except Exception:
        return False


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
def _totp_secret():
    return str((_read_json(SECRETS_FILE, {}) or {}).get("totp_secret") or "")


def _totp_enabled():
    s = _read_json(SECRETS_FILE, {}) or {}
    return bool(s.get("totp_enabled") and s.get("totp_secret"))


def _totp_code(secret, at=None):
    """6-значний TOTP (RFC 6238, SHA-1, 30 с) без зовнішніх залежностей."""
    try:
        key = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8), casefold=True)
        counter = int((time.time() if at is None else at) // 30)
        digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
        off = digest[-1] & 0x0F
        num = struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF
        return str(num % 1000000).zfill(6)
    except Exception:
        return ""


def _totp_verify_secret(secret, code):
    code = re.sub(r"\D", "", str(code or ""))[-6:]
    if len(code) != 6 or not secret:
        return False
    now = time.time()
    return any(hmac.compare_digest(code, _totp_code(secret, now + d))
               for d in (-30, 0, 30))


def _totp_verify(code):
    secret = _totp_secret()
    if not (_totp_enabled() and secret):
        return True
    code = re.sub(r"\D", "", str(code or ""))[-6:]
    if len(code) != 6:
        return False
    step = int(time.time() // 30)
    try:
        used = int((_read_json(SECRETS_FILE, {}) or {}).get("totp_last_step") or 0)
    except Exception:
        used = 0
    for off in (-1, 0, 1):
        st = step + off
        if hmac.compare_digest(code, _totp_code(secret, st * 30)):
            if st <= used:
                return False          # код уже використано — replay
            _save_secrets({"totp_last_step": st})
            return True
    return False


def _device_version():
    try:
        return str(int((_read_json(SECRETS_FILE, {}) or {}).get("device_version") or 0))
    except Exception:
        return "0"


def _totp_new_secret():
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _totp_uri(secret):
    label = urllib.parse.quote("Ledger:" + str(AUTH_USER or "admin"))
    return ("otpauth://totp/%s?secret=%s&issuer=Ledger&digits=6&period=30"
            % (label, secret))


def _recovery_norm(code):
    return re.sub(r"[^A-Z0-9]", "", str(code or "").upper())


def _recovery_hash(code):
    return hashlib.sha256(_recovery_norm(code).encode("utf-8")).hexdigest()


def _recovery_generate(count=8):
    """Генерує одноразові recovery-коди; у файлі зберігаються лише хеші."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codes, hashes = [], []
    for _ in range(count):
        raw = "".join(secrets.choice(alphabet) for _ in range(8))
        code = raw[:4] + "-" + raw[4:]
        codes.append(code)
        hashes.append(_recovery_hash(code))
    _save_secrets({"totp_recovery": hashes})
    return codes


def _recovery_consume(code):
    norm = _recovery_norm(code)
    if len(norm) != 8:
        return False
    h = _recovery_hash(code)
    s = _read_json(SECRETS_FILE, {}) or {}
    rows = list(s.get("totp_recovery") or [])
    if h not in rows:
        return False
    rows.remove(h)
    _save_secrets({"totp_recovery": rows})
    return True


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
def _auth_from_settings():
    """Вирішує режим входу: env GT_AUTH > налаштування auth_enabled > без пароля."""
    global AUTH_MODE
    env = (os.environ.get("GT_AUTH") or "").strip().lower()
    if env in ("off", "basic", "cloudflare"):
        AUTH_MODE = env
        return
    try:
        _st = _read_json(SETTINGS_FILE, {}) or {}
    except Exception:
        _st = {}
    if "auth_enabled" in _st:
        AUTH_MODE = "basic" if _st.get("auth_enabled") else "off"
        return
    # Старі інсталяції не мали auth_enabled: якщо пароль уже заданий у
    # .gt_secrets.json, вхід лишається обовʼязковим (інакше оновлення
    # відкривало б дані в інтернет без пароля).
    try:
        _sec = _read_json(SECRETS_FILE, {}) or {}
    except Exception:
        _sec = {}
    _has_pass = bool((os.environ.get("GT_AUTH_PASS") or "").strip()) or bool(_sec.get("auth_pass") or _sec.get("auth_hash"))
    AUTH_MODE = "basic" if _has_pass else "off"


# ВАЖЛИВО: виклик _auth_from_settings() перенесено ПІСЛЯ визначення _read_json()
# (див. нижче). Раніше NameError ковтався, і на холодному старті AUTH_MODE ставав
# "off" — свіжий інстал з паролем/2FA відкривався без авторизації.


def _load_file_cache():
    global _supplier_seen
    try:
        if os.path.exists(_CACHE_FILE):
            d = json.loads(open(_CACHE_FILE, encoding="utf-8").read())
            _supplier_seen = d.get("sup_seen", {}) or {}
            if _supplier_seen:
                print(f"  📦 Supplier cache: {len(_supplier_seen)} products", flush=True)
    except Exception as e:
        print(f"  ⚠ Cache read failed: {e}")

def _save_file_cache():
    try:
        _atomic_dump(_CACHE_FILE, {"sup_seen": _supplier_seen})
    except Exception as e:
        print(f"  ⚠ Cache save failed: {e}")

def _load_sup_cache():
    """Кеш products постачальників на диску — щоб перезапуск не обнуляв вкладку."""
    global _supplier_cache
    try:
        if os.path.exists(SUP_CACHE_FILE):
            d = json.loads(open(SUP_CACHE_FILE, encoding="utf-8").read())
            if isinstance(d, list) and d:
                _supplier_cache = d
                print(f"  📦 Product cache: {len(_supplier_cache)}", flush=True)
    except Exception as e:
        print(f"  ⚠ Product cache read failed: {e}")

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

def _tg_cfg():
    cfg = dict(_DEFAULT_TG)
    cfg.update(_read_json(TG_FILE, {}) or {})
    # Сумісність зі старими .gt_secrets.json (tg_token / tg_chat_id)
    if not cfg.get("token") or not cfg.get("chat_id"):
        s = _read_json(SECRETS_FILE, {}) or {}
        if not cfg.get("token"):
            cfg["token"] = s.get("tg_token") or ""
        if not cfg.get("chat_id"):
            cfg["chat_id"] = str(s.get("tg_chat_id") or "")
    return cfg

_TG_DEFAULTS = {
    "order": True, "message": True, "watchdog": True,
    "agent": False, "digest": False, "new": False,
    "price": False, "restock": False, "deal": False,
    "deadstock": False,
}


def _tg_flag(kind):
    """Чи надсилати цей тип сповіщень (перемикачі в ⚙️ Налаштування)."""
    try:
        st = _read_json(SETTINGS_FILE, {}) or {}
        key = "notify_" + kind
        return bool(st.get(key, _TG_DEFAULTS.get(kind, False)))
    except Exception:
        return bool(_TG_DEFAULTS.get(kind, False))


def _tg_send(text, force=False):
    """Надсилає повідомлення в Telegram. Ніколи не кидає виняток.

    force=True — для кнопки «Тест»: ігнорує enabled, але токен/chat_id все одно
    мусять бути задані.
    """
    cfg = _tg_cfg()
    token = (cfg.get("token") or "").strip()
    chat  = str(cfg.get("chat_id") or "").strip()
    if not cfg.get("enabled") and not force:
        return {"ok": False, "error_code": "tg_disabled",
                "error": "Telegram notifications are disabled"}
    if not token or not chat:
        return {"ok": False, "error_code": "tg_not_configured",
                "error": "Telegram token or chat_id is not set"}
    try:
        payload = urllib.parse.urlencode({
            "chat_id": chat,
            "text": text[:3900],
            "parse_mode": "HTML",
            "disable_web_page_preview": "true",
        }).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=12) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
        return {"ok": bool(res.get("ok")),
                "error": None if res.get("ok") else res.get("description", "Telegram error")}
    except Exception as e:
        return {"ok": False, "error": str(e)}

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


def _gmail_cfg():
    """(user, app_password) з .gt_secrets.json. Пробіли в App Password прибираємо."""
    s = _read_json(SECRETS_FILE, {}) or {}
    user = str(s.get("gmail_user") or "").strip()
    pwd = "".join(str(s.get("gmail_pass") or "").split())
    return user, pwd


def _gmail_configured():
    user, pwd = _gmail_cfg()
    return bool(user and pwd)


def _load_gmail_state():
    d = _read_json(GMAIL_STATE_FILE, {}) or {}
    if isinstance(d, dict):
        for k in list(_gmail_state):
            if k in d and d[k] is not None:
                _gmail_state[k] = d[k]
    if not isinstance(_gmail_state.get("seen"), list):
        _gmail_state["seen"] = []


def _save_gmail_state():
    _gmail_state["seen"] = [str(x) for x in (_gmail_state.get("seen") or [])][-3000:]
    try:
        _atomic_dump(GMAIL_STATE_FILE, _gmail_state)
    except Exception as e:
        print(f"  ⚠ Gmail state save failed: {e}", flush=True)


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


def _html_to_text(s):
    import re as _re, html as _html
    s = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    s = _re.sub(r"(?is)<br\s*/?>", "\n", s)
    s = _re.sub(r"(?is)</(p|div|tr|li|h[1-6]|table)>", "\n", s)
    s = _re.sub(r"(?is)<[^>]+>", " ", s)
    s = _html.unescape(s)
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def _mail_body(msg, limit=1400):
    """Текст листа: спершу text/plain, інакше HTML без тегів. Обрізає до limit."""
    chunks, html_chunks = [], []
    try:
        parts = msg.walk() if msg.is_multipart() else [msg]
        for part in parts:
            if part.get_content_disposition() == "attachment":
                continue
            ctype = part.get_content_type()
            if ctype not in ("text/plain", "text/html"):
                continue
            try:
                raw = part.get_payload(decode=True) or b""
            except Exception:
                continue
            text = raw.decode(part.get_content_charset() or "utf-8", "replace")
            (chunks if ctype == "text/plain" else html_chunks).append(text)
    except Exception:
        pass
    text = "\n".join(chunks).strip()
    html_text = _html_to_text("\n".join(html_chunks)) if html_chunks else ""
    # Eldorado: у plain лише трекінгове посилання — сума/гра є тільки в HTML.
    # Тягнемо з HTML тільки змістовні рядки, а не весь документ.
    frag = ""
    if html_text:
        keep = []
        for line in html_text.splitlines():
            low = line.lower()
            if any(k in low for k in ("order price", "order total", "total:", "amount",
                                      "game:", "category:", "order id", "order#")):
                line = " ".join(line.split())
                if line and line not in keep:
                    keep.append(line[:420])   # «Order ID: <uuid> … Game: … Order price: …»
        frag = "\n".join(keep)[:700]
    if not text and html_text:
        text = html_text
    elif frag:
        text = text + "\n" + frag
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text[:limit]


def _classify_mail(sender, subject, body):
    """('order'|'message'|'other', платформа).

    Тема листа — сильніший сигнал, ніж текст: у листах про повідомлення майже
    завжди згадується «order», і раніше вони приходили як «НОВЕ ЗАМОВЛЕННЯ».
    """
    s = (sender or "").lower()
    subj = (subject or "").lower()
    text = f"{subject or ''}\n{body or ''}".lower()
    if "funpay" in s:
        platform = "FunPay"
    elif "zeusx" in s:
        platform = "ZeusX"
    elif "eldorado" in s or "talkjs" in s:
        platform = "Eldorado"
    else:
        platform = "?"

    order_words = ("new order", "new sale", "you have a new order", "order #",
                   "order id", "you sold", "sold your", "has been purchased",
                   "item has been purchased", "замовлення", "продано",
                   "оплачено", "purchased", "paid")
    msg_words = ("new message", "message from", "you received a message",
                 "sent you a message", "new chat", "повідомлення", "написав",
                 "написала", "новое сообщение", "chat")

    # Покупки самого продавця (Eldorado "Your new order" / "You bought from…")
    # — не додаємо в трекер замовлень: це видатки, а не продаж.
    buyer_words = ("you bought from", "you bought ", "we collected your payment",
                   "your order is ready", "a seller on eldorado")
    if any(w in text[:1600] for w in buyer_words):
        return "status", platform

    # статусні листи ("order marked as Received", "funds released", "payout")
    # — це НЕ нова покупка і НЕ повідомлення: не сповіщаємо взагалі
    status_words = ("marked as", "is now", "has been marked", "status changed",
                    "payment received", "funds released", "funds have been",
                    "payout", "payouts", "completed", "shipped", "delivered",
                    "cancelled", "canceled", "refund", "dispute", "on hold",
                    "отримано", "позначено", "завершено", "виконано", "виплат",
                    "зараховано", "зараховані", "кошти", "withdrawal", "withdrew")
    new_order_markers = ("new order", "new sale", "you have a new order", "you sold",
                         "order placed", "has been purchased", "item has been purchased",
                         "нове замовлення", "продано", "куплено")
    subj_status = any(w in subj for w in status_words)
    subj_new = any(w in subj for w in new_order_markers)
    if subj_status and not subj_new:
        return "status", platform
    if not subj_new and any(w in text[:600] for w in ("marked as received",
                                                      "funds released", "payout processed")):
        return "status", platform

    subj_msg = any(w in subj for w in msg_words)
    subj_order = any(w in subj for w in order_words)
    if subj_msg and not subj_order:
        return "message", platform
    if any(w in text for w in order_words):
        return "order", platform
    if subj_msg or any(w in text for w in msg_words):
        return "message", platform
    return "other", platform


def _parse_order_fields(body):
    """Order ID / сума / гра з тексту листа (структуровано)."""
    import re as _re
    out = {"orderId": "", "price": None, "game": ""}
    m = _re.search(r"(?:\border\s*(?:id|#)|номер\s*замовлення|замовлення)\s*[:#№]?\s*"
                   r"([A-Za-z0-9][A-Za-z0-9\-]{5,40})", body or "", _re.I)
    if m:
        out["orderId"] = m.group(1)
    body_s = body or ""
    pats = [
        r"amount\s*sold\s*[:\-]?\s*\*?\s*(?:\$|USD|EUR|€)?\s*(\d+(?:[.,]\d{1,2})?)",
        r"(?:order\s*price|order\s*total|total|amount|sum|сума)\s*[:\-]?\s*"
        r"(?:\$|USD|EUR|€)?\s*(\d+(?:[.,]\d{1,2})?)",
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:USD|EUR|€|\$)",
        r"(?:\$|USD\s*)(\d+(?:[.,]\d{1,2})?)",
    ]
    for pat in pats:
        m = _re.search(pat, body_s, _re.I)
        if m:
            try:
                val = float(m.group(1).replace(",", "."))
            except ValueError:
                continue
            if 0 < val < 1e6:
                out["price"] = val
                break
    # \b обов'язковий: без нього «pro_gamer» давав «🎮 r_2026»
    m = _re.search(r"\b(?:game|гра|item|товар|product)\b\s*[:#]?\s*([^\n]{3,60})",
                   body or "", _re.I)
    if m:
        out["game"] = " ".join(m.group(1).split())
    return out


def _mail_details(body):
    """Рядки-деталі для Telegram-сповіщення."""
    f = _parse_order_fields(body)
    out = []
    if f["orderId"]:
        out.append("🆔 " + f["orderId"])
    if f["price"] is not None:
        out.append("💵 $%.2f" % f["price"])
    if f["game"]:
        out.append("🎮 " + f["game"])
    return out


def _gmail_folders(mail):
    """INBOX + локальні Gmail-папки з оновленнями/промо (назви бувають локалізовані)."""
    cand = ["INBOX"]
    try:
        typ, data = mail.list()
        if typ == "OK":
            for raw in data or []:
                line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
                name = line.split('"')[-2] if line.count('"') >= 2 else ""
                low = name.lower()
                if name and name.upper() != "INBOX" and any(h in low for h in _MAIL_FOLDER_HINTS):
                    if name not in cand:
                        cand.append(name)
    except Exception:
        pass
    return cand[:6]


def _gmail_login_test(user=None, pwd=None):
    """Перевіряє логін/App Password, нічого не надсилає і не змінює стан."""
    if user is None or pwd is None:
        user, pwd = _gmail_cfg()
    if not user or not pwd:
        return {"ok": False, "error_code": "gmail_credentials_required",
                "error": "Gmail address or App Password is not set"}
    try:
        import imaplib
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=25)
        try:
            mail.login(user, pwd)
            typ, data = mail.select("INBOX", True)
            total = int((data[0] or b"0")) if typ == "OK" and data and data[0] else 0
        finally:
            try:
                mail.logout()
            except Exception:
                pass
        return {"ok": True, "msg_code": "gmail_connected",
                "msg": f"Gmail connected ({user}); messages in INBOX: {total}"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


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


def _strip_urls(text):
    """Прибирає посилання (трекінгові редиректи) з тексту листа."""
    t = _URL_RE.sub("", str(text or ""))
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


def _tg_short(text, limit=160):
    """Перший змістовний рядок: без картинок, таблиць, посилань і сміття."""
    raw = str(text or "")
    raw = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", raw)          # ![alt](url)
    raw = re.sub(r"\[[^\]]{0,40}\]\([^)]*\)", " ", raw)       # [text](url) — геть
    raw = re.sub(r"https?://\S+", " ", raw)
    best = ""
    for line in raw.splitlines():
        t = re.sub(r"[|_*`>#~\[\]()]+", " ", line)
        t = re.sub(r"\s+", " ", t).strip(" -·•:;,.")
        if len(re.findall(r"[A-Za-zА-Яа-яІіЇїЄєґҐ0-9]", t)) < 6:
            continue
        if t.lower().startswith(("eldorado", "zeusx", "funpay", "reply now")):
            continue
        if len(t) > len(best):
            best = t
        if len(best) >= limit:
            break
    return (best or "")[:limit]


def _mail_who(subject):
    """Імʼя співрозмовника з теми листа («X wants to chat…»)."""
    m = re.search(r"^(.{2,40}?)\s+(?:wants to chat|sent you|is asking|написав|пише)",
                  subject or "", re.I)
    return m.group(1).strip() if m else ""


def _mail_notification(kind, platform, subject, body, test=False):
    """Короткий Telegram-текст листа: хто, про що, без сміття й посилань."""
    prefix = "🧪 <b>СИМУЛЯЦІЯ</b>\n" if test else ""
    raw_body = body
    clean_subj = _strip_urls(subject)[:140]
    clean_body = _strip_urls(body)

    if kind == "message":
        who = _mail_who(clean_subj)
        lines = ["%s💬 <b>%s</b> · %s" % (prefix, _html_mod.escape(who or "Повідомлення"), platform)]
        snippet = _tg_short(raw_body, 160)
        if snippet:
            lines.append("> " + _html_mod.escape(snippet))
        return "\n".join(lines)

    details = _mail_details(body)
    lines = ["%s💰 <b>НОВЕ ЗАМОВЛЕННЯ</b> · %s" % (prefix, platform),
             "📌 " + _html_mod.escape(clean_subj or "(без теми)")]
    lines += details
    if not details:
        short = _tg_short(clean_body, 200)
        if short:
            lines.append("<i>" + _html_mod.escape(short) + "</i>")
    return "\n".join(lines)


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
                prof += float(r.get(profit_key) or 0)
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
                    _ok = str(_q.get("invoice_payload") or "").startswith("ledger:")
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
                    try:
                        _tg_send_invoice(str((_msg.get("chat") or {}).get("id") or allowed),
                                         "team" if "team" in _txt else "solo")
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


def _inv_clean(items):
    """Валідація списку закупівель."""
    if not isinstance(items, list):
        raise ValueError("items має бути списком")
    if len(items) > 5000:
        raise ValueError("забагато записів (>5000)")
    out = []
    for i, r in enumerate(items):
        if not isinstance(r, dict):
            raise ValueError(f"запис #{i + 1}: очікується об'єкт")
        rid = r.get("id") or f"inv-{int(time.time() * 1000)}-{i}"
        rid = re.sub(r"[^A-Za-z0-9_.:-]", "", str(rid))[:64] or f"inv-{int(time.time() * 1000)}-{i}"
        title = str(r.get("title") or "").strip()[:200]
        if not title:
            raise ValueError(f"запис #{i + 1}: порожня назва")
        try:
            cost = round(float(r.get("cost") or 0), 2)
        except (TypeError, ValueError):
            raise ValueError(f"запис #{i + 1}: собівартість не число")
        if cost < 0 or cost > 1e6:
            raise ValueError(f"запис #{i + 1}: собівартість поза межами")
        status = str(r.get("status") or "in_stock")
        if status not in INV_STATUSES:
            status = "in_stock"
        out.append({
            "id": str(rid)[:64], "date": str(r.get("date") or datetime.date.today().isoformat())[:10],
            "title": title, "game": str(r.get("game") or "")[:60],
            "cost": cost, "source": str(r.get("source") or "")[:60],
            "status": status, "sale_id": r.get("sale_id") or "",
            "sold_at": int(r.get("sold_at") or 0),
            "note": str(r.get("note") or "")[:300],
            "account": str(r.get("account") or "")[:4000],
            "ts": int(r.get("ts") or time.time()),
        })
    return out


def _inv_public(x):
    """Запис без паролів: тільки підказка (перший рядок) і прапорець."""
    out = {k: v for k, v in x.items() if k != "account"}
    acc = str(x.get("account") or "")
    hint = acc.strip().splitlines()[0][:40] if acc.strip() else ""
    out["has_account"] = bool(acc.strip())
    out["account_hint"] = ("••••••••" if (_vault_enabled() and acc.strip()) else hint)
    return out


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
        else:
            row["stock"] += 1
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
    """Прибрати з черги те, що вже імпортовано або вже є в P&L."""
    dropped = []
    with _mail_q_lock:
        keep = []
        for x in _mail_queue:
            iid = str(x.get("id") or "")
            if iid and iid in _imported_ids:
                dropped.append(iid)
                continue
            if _pl_order_exists(x):
                if iid:
                    dropped.append(iid)
                continue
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


def check_gmail(dry=False):
    """Один прохід по Gmail. Повертає {ok, found, sent, error}. Ніколи не кидає."""
    user, pwd = _gmail_cfg()
    if not user or not pwd:
        return {"ok": False, "found": 0, "sent": 0,
                "error_code": "gmail_not_configured",
                "error": "Gmail is not configured (Settings → Gmail)"}
    tg = _tg_cfg()
    can_notify = bool(tg.get("enabled") and tg.get("token") and tg.get("chat_id")
                      and tg.get("notify_mail", True))
    if not can_notify and not dry:
        return {"ok": False, "skipped": True, "found": 0, "sent": 0,
                "error_code": "gmail_notifications_disabled",
                "error": "Mail notifications are disabled: enable Telegram "
                         "and the Mail checkbox in Settings"}
    if not _gmail_lock.acquire(blocking=False):
        return {"ok": False, "found": 0, "sent": 0, "error_code": "check_in_progress",
                "error": "A check is already running"}
    found = sent = skipped = 0
    try:
        import imaplib, email as _email
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30)
        try:
            mail.login(user, pwd)
            now = time.time()
            since_ts = int(_gmail_state.get("last_check") or 0)
            if not since_ts or since_ts > now:
                since_ts = now - 3 * 86400
            # запас 1 година, але не глибше 3 діб; last_check міг відстати після простою
            since_ts = max(min(since_ts - 3600, now), now - 3 * 86400)
            since = time.strftime("%d-%b-%Y", time.gmtime(since_ts))
            seen = set(str(x) for x in (_gmail_state.get("seen") or []))
            folders = _gmail_folders(mail)

            for folder in folders:
                try:
                    if mail.select('"' + folder.replace('"', '') + '"', True)[0] != "OK":
                        continue
                except Exception:
                    continue
                ids = set()
                for sender in _MAIL_SENDERS:
                    try:
                        typ, data = mail.search(None, "SINCE", since, "FROM", f'"{sender}"')
                        if typ == "OK" and data and data[0]:
                            ids.update(data[0].split())
                    except Exception:
                        continue
                for uid in ids:
                    uid_s = uid.decode() if isinstance(uid, bytes) else str(uid)
                    key = f"{folder}:{uid_s}"
                    if key in seen:
                        continue
                    try:
                        ftyp, fdata = mail.fetch(uid, "(RFC822)")
                        raw = fdata[0][1]
                    except Exception:
                        continue
                    msg = _email.message_from_bytes(raw)
                    subject = _mail_hdr(msg.get("Subject"))
                    sender_hdr = _mail_hdr(msg.get("From"))
                    body = _mail_body(msg)
                    mid = _mail_key(msg, subject, sender_hdr, body)
                    if mid in seen:
                        seen.add(key)      # той самий лист в іншій папці
                        skipped += 1
                        continue
                    found += 1
                    kind, platform = _classify_mail(sender_hdr, subject, body)
                    if kind in ("other", "status"):
                        seen.update({key, mid})
                        skipped += 1
                        continue

                    text = _mail_notification(kind, platform, subject, body)
                    if dry:
                        seen.update({key, mid})
                        continue
                    # у чергу — ЛИШЕ замовлення; повідомлення йдуть тільки в Telegram
                    fld = _parse_order_fields(body)
                    if kind == "order":
                        _mailq_add({"id": mid, "ts": int(time.time()), "platform": platform,
                                    "kind": kind, "subject": subject[:200],
                                    "body": _strip_urls(body)[:800],
                                    "orderId": fld["orderId"], "price": fld["price"],
                                    "game": fld["game"], "status": "new"})
                    if not _tg_flag("order" if kind == "order" else "message"):
                        seen.update({key, mid})
                        continue
                    res = _tg_send(text)
                    if res.get("ok"):
                        seen.update({key, mid})
                        sent += 1
                        print(f"  📧 Gmail → TG: [{platform}] {subject[:60]}", flush=True)
                    else:
                        # не позначаємо як оброблений — спробуємо наступного разу
                        skipped += 1
                        print(f"  ⚠ Gmail → TG not sent: {res.get('error')}", flush=True)

            _gmail_state.update({"seen": list(seen), "last_check": int(now),
                                 "last_ok": int(now), "last_error": "",
                                 "last_found": found, "last_sent": sent,
                                 "runs": int(_gmail_state.get("runs") or 0) + 1})
            return {"ok": True, "found": found, "sent": sent, "skipped": skipped,
                    "error": None, "folders": folders}
        finally:
            try:
                mail.logout()
            except Exception:
                pass
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        _gmail_state["last_error"] = err
        # друкуємо помилку не частіше ніж раз на 30 хв
        if _gmail_last_log["error"] != err or time.time() - _gmail_last_log["at"] > 1800:
            print(f"  ⚠ Gmail: {err}", flush=True)
            _gmail_last_log.update({"error": err, "at": time.time()})
        return {"ok": False, "found": found, "sent": sent, "error": err}
    finally:
        _save_gmail_state()
        _gmail_lock.release()


def _gmail_loop():
    """Фон: перевірка пошти кожні 2 хв (тільки якщо налаштована)."""
    time.sleep(15)
    while True:
        try:
            if _gmail_configured():
                check_gmail()
        except Exception as e:
            print(f"  ⚠ Gmail loop: {e}", flush=True)
        time.sleep(GMAIL_CHECK_INTERVAL)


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

RATE_TTL = 6 * 3600

def _get_rate(force=False):
    """Курс USD→UAH: кеш у .gt_settings.json, оновлення з НБУ раз на 6 годин."""
    force = bool(force)
    st   = _read_json(SETTINGS_FILE, {}) or {}
    rate = float(st.get("usd_uah") or 0)
    ts   = float(st.get("rate_ts") or 0)
    cur  = str(st.get("currency") or "USD").upper()[:3]
    rate_cur = str(st.get("rate_currency") or "").upper()[:3]
    # Кеш валідний лише для тієї валюти, для якої його отримали: інакше після
    # зміни мови/валюти баланс перераховувався за курсом попередньої валюти.
    if rate and not force and (time.time() - ts) < RATE_TTL and rate_cur == cur:
        return rate, ts, "cache"
    try:
        _st0 = _read_json(SETTINGS_FILE, {}) or {}
        cur = str(_st0.get("currency") or "USD").upper()[:3]
        if cur == "USD":
            return 1.0, time.time(), "base"
        if cur == "UAH":
            url = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode=USD&json"
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            rate = float(data[0]["rate"])
            src = "nbu"
        else:
            rate = 0.0
            src = "frankfurter"
            try:
                url = ("https://api.frankfurter.app/latest?from=USD&to=" + cur)
                with urllib.request.urlopen(url, timeout=10) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                rate = float((data.get("rates") or {}).get(cur) or 0)
            except Exception:
                rate = 0.0
            if not rate:
                url2 = "https://open.er-api.com/v6/latest/USD"
                with urllib.request.urlopen(url2, timeout=10) as r:
                    data2 = json.loads(r.read().decode("utf-8", "replace"))
                rate = float((data2.get("rates") or {}).get(cur) or 0)
                src = "er-api"
            if not rate:
                return rate or 0.0, time.time(), "manual"
        ts = time.time()
        with _WRITE_LOCK:
            st = _read_json(SETTINGS_FILE, {}) or {}
            st["usd_uah"] = rate
            st["rate_ts"] = ts
            st["rate_source"] = src
            st["rate_currency"] = cur
            _atomic_dump(SETTINGS_FILE, st)
        return rate, ts, src
    except Exception:
        return rate, ts, ("manual" if rate else "none")

# ── конвертація валют замовлень (FunPay: € / $ / ₽) ───────────────
_FX_MEM = {}
_FX_TTL = 6 * 3600
FX_SYMBOLS = {"USD": "$", "EUR": "€", "RUB": "₽"}


def _usd_per_unit(cur):
    """Скільки USD коштує 1 одиниця валюти cur (USD -> 1.0; невідомо -> 0.0).

    Курс кешується у .gt_settings.json (fx_rates) на 6 годин; джерела —
    open.er-api.com і frankfurter.app (ECB). Для USD конвертація не потрібна.
    """
    cur = str(cur or "USD").upper()[:3]
    if cur in ("", "USD"):
        return 1.0
    now = time.time()
    hit = _FX_MEM.get(cur)
    if hit and (now - hit[1]) < _FX_TTL:
        return hit[0]
    st = _read_json(SETTINGS_FILE, {}) or {}
    ent = (st.get("fx_rates") or {}).get(cur) or {}
    try:
        cached = float(ent.get("usd_per_unit") or 0)
        if cached > 0 and (now - float(ent.get("ts") or 0)) < _FX_TTL:
            _FX_MEM[cur] = (cached, now)
            return cached
    except Exception:
        pass
    rate = 0.0
    for url in ("https://open.er-api.com/v6/latest/USD",
                "https://api.frankfurter.app/latest?from=USD&to=" + cur):
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            per_usd = float((data.get("rates") or {}).get(cur) or 0)
            if per_usd > 0:
                rate = 1.0 / per_usd
                break
        except Exception:
            continue
    if rate > 0:
        try:
            with _WRITE_LOCK:
                st = _read_json(SETTINGS_FILE, {}) or {}
                cache = dict(st.get("fx_rates") or {})
                cache[cur] = {"usd_per_unit": round(rate, 8), "ts": now}
                st["fx_rates"] = cache
                _atomic_dump(SETTINGS_FILE, st)
        except Exception:
            pass
        _FX_MEM[cur] = (rate, now)
    return rate


def _fx_rates():
    """Курси для UI: {валюта: usd_per_unit} (USD -> 1.0)."""
    out = {"USD": 1.0}
    for cur in ("EUR", "RUB"):
        r = _usd_per_unit(cur)
        if r > 0:
            out[cur] = round(r, 6)
    return out


def _currency_rate_loop():
    """Оновлює курс обраної валюти кожні 6 годин, навіть якщо сторінка закрита."""
    while True:
        try:
            _get_rate(True)
        except Exception as e:
            print(f"  ⚠ currency rate: {e}", flush=True)
        time.sleep(RATE_TTL)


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
        return {"ok": True, "cert": cert, "key": key}
    except Exception as e:
        msg = str(e)
        try:
            msg = e.stderr.decode("utf-8", "replace") if getattr(e, "stderr", None) else msg
        except Exception:
            pass
        return {"ok": False, "error": msg[:500]}


def _dpapi_protect(text):
    """Windows DPAPI: шифрує пароль під поточного користувача. None поза Windows."""
    if os.name != "nt" or not text:
        return None
    try:
        import ctypes, base64
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
        data = text.encode("utf-8")
        buf = ctypes.create_string_buffer(data)
        inb = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        outb = DATA_BLOB()
        if not ctypes.windll.crypt32.CryptProtectData(
                ctypes.byref(inb), None, None, None, None, 1, ctypes.byref(outb)):
            return None
        try:
            raw = ctypes.string_at(outb.pbData, outb.cbData)
            return base64.b64encode(raw).decode("ascii")
        finally:
            ctypes.windll.kernel32.LocalFree(outb.pbData)
    except Exception:
        return None


def _dpapi_unprotect(b64):
    if os.name != "nt" or not b64:
        return None
    try:
        import ctypes, base64
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
        raw = base64.b64decode(b64)
        buf = ctypes.create_string_buffer(raw)
        inb = DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        outb = DATA_BLOB()
        if not ctypes.windll.crypt32.CryptUnprotectData(
                ctypes.byref(inb), None, None, None, None, 1, ctypes.byref(outb)):
            return None
        try:
            return ctypes.string_at(outb.pbData, outb.cbData).decode("utf-8")
        finally:
            ctypes.windll.kernel32.LocalFree(outb.pbData)
    except Exception:
        return None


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
    """Backups are encrypted by default; create a local key if none exists."""
    pw = _backup_password()
    if pw:
        return pw
    import secrets as _secrets
    pw = _secrets.token_urlsafe(24)
    sec = _read_json(SECRETS_FILE, {}) or {}
    sec["backup_password"] = pw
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
                    with open(os.path.join(BACKUP_DIR, _ename), "wb") as _f:
                        _f.write(_enc)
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
                    print(f"  ⚠ Encrypted backup: {e}", flush=True)
        if made:
            print(f"  💾 Backup: {', '.join(made)}", flush=True)
    except Exception as e:
        print(f"  ⚠ Backup: {e}", flush=True)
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


def _refresh_suppliers(reason=""):
    """Оновлює кеш постачальників. Збій одного не стирає дані інших.

    Раніше `_supplier_cache = new_cache` затирав усе, навіть якщо 1 з 4 сайтів
    відповів помилкою — товари цього постачальника зникали з UI і з кешу.
    """
    global _supplier_cache
    if not _refresh_lock.acquire(blocking=False):
        print("  ⏳ Refresh already running — skipped", flush=True)
        return {"count": len(_supplier_cache), "failed": {}, "sale": 0, "gone": 0,
                "busy": True}
    try:
        return _refresh_suppliers_inner(reason)
    finally:
        _refresh_lock.release()


def _refresh_suppliers_inner(reason=""):
    global _supplier_cache
    if not SUPPLIERS:
        print("  ⚠ No suppliers configured — keeping cached products", flush=True)
        return {"count": len(_supplier_cache), "failed": {},
                "sale": sum(1 for p in _supplier_cache if p.get("isOnSale") and not p.get("gone")),
                "gone": sum(1 for p in _supplier_cache if p.get("gone"))}
    if reason:
        print(f"\n  📦 " + _cl(f"Оновлення постачальників ({reason})...", f"Supplier refresh ({reason})...", f"Обновление поставщиков ({reason})..."), flush=True)
    _price_drops.clear()
    _new_products.clear()
    fresh, ok_keys, failed = [], set(), {}
    for key in SUPPLIERS:
        try:
            fresh.extend(fetch_supplier(key, is_first_run=False))
            ok_keys.add(key)
        except Exception as ex:
            failed[key] = str(ex)
            print(f"  ⚠ {key}: {ex}", flush=True)
        time.sleep(15)     # не бити по всіх сайтах одночасно; дати лімітам відпочити
    merged = _merge_supplier_cache(fresh, ok_keys)
    _sup_mark(bool(ok_keys))
    try:
        if merged:
            _save_sup_cache()
        _save_file_cache()
    except Exception as e:
        print(f"  ⚠ Supplier cache: {e}", flush=True)
    _notify_new_products()
    print("  💳 " + _cl("ScraperAPI сьогодні: ", "ScraperAPI today: ", "ScraperAPI сегодня: ") + f"{_scraper_state.get('used', 0)}"
          f"/{_scraper_state.get('limit', 30)}", flush=True)
    sale = sum(1 for p in _supplier_cache if p.get("isOnSale") and not p.get("gone"))
    gone = sum(1 for p in _supplier_cache if p.get("gone"))
    _notify_price_drops()
    tail = f" | ⚠ не оновлено: {', '.join(failed)}" if failed else ""
    print("  ✅ " + _cl("Постачальники: ", "Suppliers: ", "Поставщики: ") + f"{len(_supplier_cache)} " + _cl("товарів", "products", "товаров")
          + " | " + _cl("знижки", "on sale", "скидки") + f": {sale} | " + _cl("зникли", "gone", "исчезли") + f": {gone}{tail}", flush=True)
    return {"count": len(_supplier_cache), "failed": failed, "sale": sale, "gone": gone}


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
             + sum(float(r.get("profit") or 0) for r in ed_t)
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
            with urllib.request.urlopen(req, timeout=20) as r:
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


def _sup_status():
    d = _read_json(SUP_TS_FILE, {}) or {}
    return {"ts": int(d.get("ts") or 0),
            "attempt": int(d.get("attempt") or d.get("ts") or 0)}


def _sup_hours():
    st = _read_json(SETTINGS_FILE, {}) or {}
    try:
        return max(1.0, float(st.get("sup_hours") or 8))
    except Exception:
        return 8.0


def _sup_due():
    s = _sup_status()
    return (time.time() - s["attempt"]) >= _sup_hours() * 3600 or not _supplier_cache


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


def _sup_mark(ok):
    d = _read_json(SUP_TS_FILE, {}) or {}
    now = int(time.time())
    if ok:
        d["ts"] = now
    d["attempt"] = now
    d["ok"] = bool(ok)
    try:
        _atomic_dump(SUP_TS_FILE, d)
    except Exception:
        pass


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


_safe_opener = urllib.request.build_opener(_SafeRedirectHandler)


def _smart_get(url, timeout=40, allow_scraper=True):
    """GET: спершу напряму (безкоштовно), інакше через ScraperAPI з ротацією ключів.

    Для новинок викликаємо з allow_scraper=False — перевірка має бути безкоштовною.
    """
    # анти-SSRF: жодних file://, localhost чи приватних IP — лише публічний http(s)
    if not _url_public_ok(url):
        raise ValueError("unsafe URL: дозволено лише публічний http(s)")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
        with _safe_opener.open(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        if not allow_scraper:
            raise
    if not _scraper_allow():
        raise RuntimeError("денний ліміт ScraperAPI")
    key = _scraper_key()
    if not key:
        raise RuntimeError("немає ключів з квотою")
    _scraper_take()
    u = ("https://api.scraperapi.com?api_key=%s&url=%s"
         % (key, urllib.parse.quote(url, safe="")))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}),
                                    timeout=90) as r:
            return r.read()
    except Exception:
        _ban_key(key, 900, "news")
        raise


def _sitemap_handles(base):
    """{handle: lastmod} із sitemap_products_*.xml (1–2 запити на магазин)."""
    if not _url_public_ok(base):
        raise ValueError("unsafe supplier URL")
    xml = _smart_get(base.rstrip("/") + "/sitemap.xml",
                     allow_scraper=False).decode("utf-8", "replace")
    subs = re.findall(r"<loc>\s*([^<]*sitemap_products[^<]*)</loc>", xml)
    if not subs:
        subs = [base.rstrip("/") + "/sitemap_products_1.xml"]
    out = {}
    for sm in subs[:3]:
        try:
            # <loc> приходить із чужого XML — перевіряємо його окремо (SSRF)
            if not _url_public_ok(sm):
                print(f"  ⚠ sitemap: пропущено небезпечний <loc> {str(sm)[:80]}",
                      flush=True)
                continue
            body = _smart_get(sm, allow_scraper=False).decode("utf-8", "replace")
        except Exception:
            continue
        for m in re.finditer(r"<loc>\s*[^<]*/products/([^<]+?)\s*</loc>"
                             r"(?:\s*<lastmod>([^<]+)</lastmod>)?", body):
            out[m.group(1)] = m.group(2) or ""
    return out


def _notify_news(new_items):
    if not _tg_flag("new"):
        return 0
    """Одне повідомлення: що нового з'явилось у магазинах."""
    if not new_items:
        return 0
    cfg = _tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_new", True)):
        return 0
    lines = ["🆕 <b>Нові акаунти у постачальників</b> (%d)" % len(new_items)]
    for it in new_items[:10]:
        lines.append("• <b>%s</b> — %s\n  %s"
                     % (_html_mod.escape(it["title"][:70]),
                        _html_mod.escape(it["source"]),
                        it["url"]))
    _tg_send("\n".join(lines))
    return min(len(new_items), 10)


def _notify_new_products():
    if not _tg_flag("new"):
        return 0
    """Алерт про новинки, знайдені під час повного оновлення."""
    global _new_products
    items, _new_products = _new_products, []
    if not items:
        return 0
    st0 = _read_json(SETTINGS_FILE, {}) or {}
    if st0.get("alerts_only_my_games", True):
        allowed = _my_games()
        items = [x for x in items if _alert_relevant(x.get("title"), allowed)]
        if not items:
            return 0
    items.sort(key=lambda x: x.get("price") or 0)
    cfg = _tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_new", True)):
        return 0
    lines = ["🆕 <b>Нові акаунти</b> (%d)" % len(items)]
    for it in items[:10]:
        lines.append("• <b>%s</b> — $%.2f · %s\n  %s"
                     % (_html_mod.escape(it["title"][:60]), float(it.get("price") or 0),
                        _html_mod.escape(it["source"]), it["url"]))
    _tg_send("\n".join(lines))
    return min(len(items), 10)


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


def fetch_supplier(key, is_first_run=False):
    src = SUPPLIERS[key]; products = []; page = 1
    # «база» може прийти з налаштувань/бандла — перевіряємо перед мережею
    if not _url_public_ok(src.get("base")):
        raise RuntimeError(f"{src['name']}: небезпечна адреса постачальника "
                           "(дозволено лише публічний http/https)")
    blocked = _direct_blocked(key)
    print(f"  {src['emoji']} {src['name']}...{' (blocked directly)' if blocked else ''}",
          end="", flush=True)
    while True:
        raw_url = f"{src['base']}/products.json?limit=250&page={page}"
        items = None
        modes = []
        if not blocked:
            modes.append("direct")
        modes.append("scraper")
        for mode in modes:
            is_scraper = mode == "scraper"
            if mode == "direct":
                _pace_direct()
            url = raw_url
            used_key = None
            if is_scraper:
                if not _scraper_allow():
                    print(" ⛔ ScraperAPI daily limit", end="", flush=True)
                    if page == 1:
                        raise RuntimeError(f"{src['name']}: денний ліміт ScraperAPI")
                    break
                used_key = _scraper_key()
                if not used_key:
                    print(" ⛔ no keys with quota left", end="", flush=True)
                    if page == 1:
                        raise RuntimeError(f"{src['name']}: усі ключі ScraperAPI вичерпані")
                    break
                _scraper_take()
                url = ("https://api.scraperapi.com?api_key=%s&url=%s"
                       % (used_key, urllib.parse.quote(raw_url, safe="")))
            try:
                headers = {"User-Agent": UA, "Accept": "application/json"}
                req = urllib.request.Request(url, headers=headers)
                with _safe_opener.open(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode())
                    items = data.get("products", [])
                if is_scraper:
                    try:
                        st = _scraper_state.setdefault("keys", {})
                        if not isinstance(st, dict):
                            st = _scraper_state["keys"] = {}
                        info = st.setdefault(used_key[-6:], {})
                        info["used"] = int(info.get("used") or 0) + 1
                        _scraper_save()
                    except Exception as _e:
                        print(f" [key-stat {_e}]", end="", flush=True)
                break
            except urllib.error.HTTPError as ex:
                if not is_scraper and ex.code == 429:
                    # 429 тримається довше за Retry-After — не чекаємо, а
                    # блокуємо сайт на 20 хв і йдемо через ScraperAPI.
                    # Повернення на прямий доступ робить _probe_direct() кожні 5 хв.
                    _mark_direct_blocked(key, 1200)
                    blocked = True
                if is_scraper and ex.code in (401, 403, 429):
                    _ban_key(used_key, 1800, "HTTP %s" % ex.code)
                print(f" ⚠{'[ScraperAPI]' if is_scraper else '[direct]'}HTTP {ex.code}",
                      end="", flush=True)
            except Exception as ex:
                # бан лише за мережеві збої, не за помилки обліку
                if is_scraper and isinstance(ex, (urllib.error.URLError, TimeoutError,
                                                  ConnectionError, OSError)):
                    _ban_key(used_key, 900, str(ex)[:40])
                print(f" ⚠{'[ScraperAPI]' if is_scraper else '[direct]'}{str(ex)[:40]}",
                      end="", flush=True)
        if items is None:
            print(f" ❌ page {page} failed", end="", flush=True)
            # ANY failed page means this supplier scan is incomplete. Never mark
            # the remaining catalogue as "gone" just because page 3 failed
            # (429 / ScraperAPI daily limit). This caused 254 Genshin products
            # to disappear on 2026-11-28.
            raise RuntimeError(f"{src['name']}: сторінка {page} не завантажилась (блок/ScraperAPI)")
        if not items: break
        for p in items:
            v = (p.get("variants") or [{}])[0]
            try: price = round(float(str(v.get("price","0")).replace(",",".")), 2)
            except Exception: price = 0.0
            try: comp = round(float(str(v.get("compare_at_price","0") or "0").replace(",",".")), 2)
            except Exception: comp = 0.0
            sale  = comp > 0 and comp > price
            avail = any(x.get("available") for x in p.get("variants", []))
            raw_id = p.get("id") or p.get("handle") or p.get("title") or "?"
            pid = f"{key}_{raw_id}"
            now_ts = int(time.time())
            prev = _supplier_seen.get(pid)
            if not prev:
                if not is_first_run:
                    _new_products.append({
                        "title": (p.get("title") or "")[:70], "price": price,
                        "source": src["name"],
                        "url": f"{src['base']}/products/{p.get('handle','')}"})
                # Новий товар: якщо перший запуск — seen_at=0 (не показуємо як нове)
                _supplier_seen[pid] = {
                    "seen_at": now_ts if not is_first_run else 0,
                    "updated_at": 0,
                    "price": price, "available": avail
                }
            else:
                if prev.get("price") != price or prev.get("available") != avail:
                    prev["updated_at"] = now_ts
                    old_price = float(prev.get("price") or 0)
                    if old_price and price != old_price:
                        hist = prev.get("history") or []
                        hist.append([now_ts, price])
                        prev["history"] = hist[-20:]
                        if price < old_price * 0.9:       # падіння ≥10%
                            _price_drops.append({
                                "id": pid, "title": p.get("title", "")[:70],
                                "old": round(old_price, 2), "new": round(price, 2),
                                "pct": (price / old_price - 1) * 100,
                                "source": src["name"], "url": f"{src['base']}/products/{p.get('handle','')}",
                            })
                    prev["price"] = price
                    prev["available"] = avail
            seen_info = _supplier_seen[pid]
            products.append({
                "id": pid, "title": p.get("title",""),
                "url": f"{src['base']}/products/{p.get('handle','')}",
                "source": key, "sourceName": src["name"],
                "sourceColor": src["color"], "sourceEmoji": src["emoji"],
                "price": price, "comparePrice": comp,
                "isOnSale": sale,
                "discount": max(0, min(99, round((1-price/comp)*100))) if sale and comp else 0,
                "available": avail,
                "seen_at": seen_info["seen_at"],
                "updated_at": seen_info["updated_at"],
                "last_seen": now_ts,
                "gone": False,
            })
        print(".", end="", flush=True)
        if len(items) < 250: break
        page += 1
        if page > 15: break
        time.sleep(4.0 + random.uniform(0, 1.5))   # повільніше = менше 429
    print(f" ✓{len(products)}")
    return products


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


def _supplier_counts():
    """Кількість products по джерелах (без «зниклих»)."""
    return {k: sum(1 for x in _supplier_cache
                   if x.get("source") == k and not x.get("gone")) for k in SUPPLIERS}


def _supplier_sort(items, sort):
    if sort == "pa":
        return sorted(items, key=lambda p: p.get("price") or 0)
    if sort == "pd":
        return sorted(items, key=lambda p: -(p.get("price") or 0))
    if sort == "sale":
        return sorted(items, key=lambda p: -(1 if p.get("isOnSale") else 0))
    if sort == "new":
        return sorted(items, key=lambda p: -(p.get("seen_at") or 0))
    if sort == "updated":
        return sorted(items, key=lambda p: -(p.get("updated_at") or 0))
    return items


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


def _build_compare_index():
    """Індекс «та сама гра» + карта «де дешевше» — після кожного оновлення.

    Без індексу порівняння 1571 товару було б O(n²) на кожен запит; з індексом
    по першому слову назви — кілька тисяч порівнянь.
    """
    global _cheaper_map, _cmp_index, _cmp_parts
    index, parts = {}, {}
    for p in (_supplier_cache or []):
        if p.get("gone"):
            continue
        r, core = _title_parts(p.get("title"))
        if len(core) < 2:
            continue
        parts[p.get("id")] = (r, core)
        index.setdefault(core[0], []).append(p)
    cheaper = {}
    for p in (_supplier_cache or []):
        pid = p.get("id")
        info = parts.get(pid)
        if not info or p.get("gone"):
            continue
        r_me, core_me = info
        p_me = float(p.get("price") or 0)
        if p_me <= 0:
            continue
        best = None
        for q in index.get(core_me[0], []):
            if q is p or q.get("source") == p.get("source"):
                continue
            info_q = parts.get(q.get("id"))
            if not info_q:
                continue
            r_q, core_q = info_q
            if r_me and r_q and r_me != r_q:
                continue
            inter = len(set(core_me) & set(core_q))
            score = inter / max(1, len(set(core_me) | set(core_q)))
            if inter < 3 or score < 0.5:
                continue
            p_q = float(q.get("price") or 0)
            if p_q <= 0 or max(p_me, p_q) / min(p_me, p_q) > 1.8:
                continue
            if best is None or p_q < best[0]:
                best = (p_q, q.get("sourceName"), q.get("id"))
        if best and best[0] < p_me - 0.01:
            cheaper[pid] = {"price": round(best[0], 2), "sourceName": best[1] or "",
                            "id": best[2], "diff": round(best[0] - p_me, 2)}
    _cmp_index, _cmp_parts, _cheaper_map = index, parts, cheaper
    return len(cheaper)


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


def _notify_price_drops():
    if not _tg_flag("price"):
        return 0
    """Одне агреговане повідомлення про зниження цін після оновлення."""
    global _price_drops
    drops, _price_drops = _price_drops, []
    if not drops:
        return 0
    cfg = _tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_price", True)):
        return 0
    st = _read_json(SETTINGS_FILE, {}) or {}
    if st.get("alerts_only_my_games", True):
        allowed = _my_games()
        before = len(drops)
        drops = [d for d in drops if _alert_relevant(d.get("title"), allowed)]
        if before != len(drops):
            print(f"  💸 price drops: {before} → {len(drops)} (my games filter)", flush=True)
    if not drops:
        return 0
    top = sorted(drops, key=lambda d: d.get("pct", 0))[:10]
    lines = [f"💸 <b>Ціна впала</b> ({len(drops)} шт.)"]
    for d in top:
        lines.append("• %s: $%.2f → $%.2f (%+.0f%%) — %s"
                     % (_html_mod.escape(d.get("title", "")[:60]), d.get("old", 0),
                        d.get("new", 0), d.get("pct", 0),
                        _html_mod.escape(d.get("source", ""))))
    res = _tg_send("\n".join(lines))
    if res.get("ok"):
        print(f"  📉 TG: {len(top)} price drops", flush=True)
    return len(top)


def _compare_products(pid, limit=12):
    """Той самий товар в інших магазинах: та сама гра, регіон і схожа ціна.

    Поріг підібрано на реальному каталозі (2116 products): без нього 95%
    «збігів» були різними іграми через спільні слова-маркетинг.
    """
    me = next((p for p in (_supplier_cache or []) if p.get("id") == pid), None)
    if not me:
        return {"ok": False, "error": "товар не знайдено"}
    r_me, core_me = _cmp_core(pid)
    if len(core_me) < 2:
        return {"ok": True, "product": _cmp_product(me), "matches": [], "best": None}
    p_me = float(me.get("price") or 0)
    candidates = _cmp_index.get(core_me[0]) if _cmp_index else (_supplier_cache or [])
    scored = []
    for p in candidates or []:
        if p.get("id") == me.get("id") or p.get("gone"):
            continue
        if p.get("source") == me.get("source"):
            continue                       # шукаємо саме в інших магазинах
        r_p, core_p = _cmp_core(p.get("id"))
        if len(core_p) < 2:
            continue
        if r_me and r_p and r_me != r_p:
            continue
        if not (core_me[0] == core_p[0] or core_me[0] in " ".join(core_p[:2])
                or core_p[0] in " ".join(core_me[:2])):
            continue
        inter = len(set(core_me) & set(core_p))
        score = inter / max(1, len(set(core_me) | set(core_p)))
        if inter < 3 or score < 0.5:
            continue
        p_p = float(p.get("price") or 0)
        if p_me > 0 and p_p > 0 and max(p_me, p_p) / min(p_me, p_p) > 1.8:
            continue                       # $1 і $50 — це різні товари
        scored.append((score, p))
    scored.sort(key=lambda x: (-x[0], x[1].get("price") or 0))
    matches = []
    for score, p in scored[:limit]:
        m = _cmp_product(p)
        m["match"] = round(score * 100)
        m["diff"] = round((p.get("price") or 0) - p_me, 2)
        matches.append(m)
    best = min(matches, key=lambda m: m.get("price") or 0) if matches else None
    return {"ok": True, "product": _cmp_product(me), "matches": matches, "best": best}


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


def _merge_supplier_cache(fresh, ok_keys):
    """Свіжі дані + старі для тих сайтів, що не відповіли, + маркери зниклих."""
    global _supplier_cache
    if not SUPPLIERS:
        return _supplier_cache or []
    now = int(time.time())
    old = _supplier_cache or []
    old_by_key = {k: [p for p in old if p.get("source") == k] for k in SUPPLIERS}
    fresh_ids = {p.get("id") for p in fresh}
    restocked = [p for k in SUPPLIERS for p in old_by_key.get(k) or []
                 if p.get("gone") and p.get("id") in fresh_ids]
    merged = list(fresh)
    for key in SUPPLIERS:
        for p in old_by_key.get(key) or []:
            if p.get("id") in fresh_ids:
                continue
            if key not in ok_keys:
                merged.append(p)              # сайт не відповів — не вважаємо зниклим
                continue
            if p.get("gone"):
                if now - int(p.get("gone_at") or now) <= GONE_TTL:
                    merged.append(p)          # ще показуємо як «зникло»
                continue
            last_seen = int(p.get("last_seen") or p.get("seen_at") or 0)
            if last_seen and now - last_seen > 30 * 86400:
                continue                      # давно не бачили — не маркуємо
            merged.append({**p, "gone": True, "gone_at": now, "available": False,
                           "was_price": p.get("price"), "last_seen": last_seen or now})
    _supplier_cache = merged
    if restocked:
        _notify_restock(restocked)
    try:
        _build_compare_index()
    except Exception as e:
        print(f"  ⚠ Compare index: {e}", flush=True)
    return merged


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
        add(_game_of(r.get("title")), str(r.get("date") or "")[:7] or "?", price, prof)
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


def _csv_cell(value):
    s = "" if value is None else str(value)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return s


def _lots_csv(markup=30.0, source="inventory", limit=50, game=""):
    """CSV для заливки лотів: назва, ціна з націнкою, опис, джерело.

    Дані акаунтів (логін/пароль) у файл НЕ потрапляють.
    """
    try:
        markup = max(0.0, min(500.0, float(markup)))
    except (TypeError, ValueError):
        markup = 30.0
    game_l = str(game or "").lower().strip()
    rows = []
    if source == "inventory":
        for r in (_read_json(INVENTORY_FILE, []) or []):
            if r.get("status") != "in_stock":
                continue
            if game_l and game_l not in (str(r.get("game") or "") + str(r.get("title") or "")).lower():
                continue
            cost = float(r.get("cost") or 0)
            rows.append({
                "title": str(r.get("title") or "")[:180],
                "price": round(cost * (1 + markup / 100), 2),
                "game": str(r.get("game") or ""),
                "description": ("Server: see title. Instant delivery. "
                                "Fast response. Cost basis not included."),
                "source": "inventory",
                "cost": cost,
                "url": "",
            })
    elif source == "suppliers":
        for p in (_supplier_cache or []):
            if p.get("gone"):
                continue
            title = str(p.get("title") or "")
            if game_l and game_l not in title.lower():
                continue
            try:
                price = float(p.get("price") or 0)
            except (TypeError, ValueError):
                continue
            rows.append({
                "title": title[:180],
                "price": round(price * (1 + markup / 100), 2),
                "game": str(p.get("sourceName") or ""),
                "description": ("Instant delivery. Fast response. Source: %s"
                                % (p.get("sourceName") or "")),
                "source": str(p.get("sourceName") or ""),
                "cost": price,
                "url": str(p.get("url") or ""),
            })
    else:
        for x in (_taobao.get("items") or []):
            title = str(x.get("title_en") or x.get("title_cn") or "")
            if game_l and game_l not in title.lower():
                continue
            try:
                price = float(x.get("price_usd") or 0)
            except (TypeError, ValueError):
                continue
            rows.append({
                "title": title[:180],
                "price": round(price * (1 + markup / 100), 2),
                "game": str(x.get("game") or ""),
                "description": "Instant delivery. Fast response.",
                "source": "taobao",
                "cost": price,
                "url": str(x.get("href") or ""),
            })
    rows.sort(key=lambda r: r["price"])
    rows = rows[:max(1, min(500, int(limit or 50)))]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["title", "price", "game", "description", "source", "cost", "url"])
    for r in rows:
        w.writerow([_csv_cell(r["title"]), r["price"], _csv_cell(r["game"]),
                    _csv_cell(r["description"]), _csv_cell(r["source"]),
                    r["cost"], _csv_cell(r["url"])])
    return "\ufeff" + buf.getvalue(), len(rows)


def _month_report(month=""):
    """Місячний звіт: продажі, закупівлі, комісії, касовий потік, прибуток."""
    month = (month or datetime.date.today().strftime("%Y-%m"))[:7]
    pl = [r for r in (_read_json(PL_FILE, []) or [])
          if str(r.get("date") or "").startswith(month)]
    ed = [r for r in (_read_json(ED_FILE, []) or [])
          if str(r.get("date") or "").startswith(month)]
    inv = [r for r in (_read_json(INVENTORY_FILE, []) or [])
           if str(r.get("date") or "").startswith(month)]

    def num(x):
        try:
            return float(x or 0)
        except (TypeError, ValueError):
            return 0.0

    pl_sell = round(sum(num(r.get("sell")) for r in pl), 2)
    pl_after = round(sum(num(r.get("afterFee")) for r in pl), 2)
    pl_buy = round(sum(num(r.get("buy")) for r in pl), 2)
    # afterFee вже = sell - fee - buy, тому комісію НЕ можна рахувати як sell - afterFee
    # (інакше в комісії опиняється закупівля, а прибуток зменшується вдвічі).
    pl_fee = round(sum(num(r.get("sell")) * _fee_pct_of(r) for r in pl), 2)
    pl_expenses = round(sum(num(r.get("expenses")) for r in pl), 2)
    pl_profit = round(pl_after - pl_expenses, 2)

    ed_rev = round(sum(num(r.get("price")) for r in ed), 2)
    ed_fee = round(sum(num(r.get("fee")) for r in ed), 2)
    ed_buy = round(sum(num(r.get("buy")) for r in ed), 2)
    ed_profit = round(sum(num(r.get("profit")) for r in ed), 2)

    purchases = round(sum(num(r.get("cost")) for r in inv), 2)
    sold_inv = [r for r in (_read_json(INVENTORY_FILE, []) or [])
                if r.get("status") == "sold"]
    inv_value = round(sum(num(r.get("cost")) for r in
                         (_read_json(INVENTORY_FILE, []) or [])
                         if r.get("status") == "in_stock"), 2)

    revenue = round(pl_sell + ed_rev, 2)
    fees = round(pl_fee + ed_fee, 2)
    cogs = round(pl_buy + ed_buy, 2)
    profit = round(pl_profit + ed_profit, 2)
    cash = round(revenue - fees - purchases, 2)

    items = []
    for r in pl:
        items.append({"date": str(r.get("date") or "")[:10], "title": str(r.get("title") or ""),
                      "platform": str(r.get("srcName") or r.get("src") or ""),
                      "sell": round(num(r.get("sell")), 2), "fee": round(num(r.get("sell")) * _fee_pct_of(r), 2),
                      "buy": round(num(r.get("buy")), 2),
                      "profit": round(num(r.get("afterFee")) - num(r.get("expenses")), 2),
                      "currency": str(r.get("currency") or "USD")})
    for r in ed:
        items.append({"date": str(r.get("date") or "")[:10], "title": str(r.get("title") or ""),
                      "platform": "Eldorado", "sell": round(num(r.get("price")), 2),
                      "fee": round(num(r.get("fee")), 2), "buy": round(num(r.get("buy")), 2),
                      "profit": round(num(r.get("profit")), 2), "currency": "USD"})
    items.sort(key=lambda x: (x["date"], x["title"]), reverse=True)
    cf_month = [x for x in (_read_json(CASHFLOW_FILE, []) or [])
                if isinstance(x, dict) and str(x.get("date") or "").startswith(month)]
    cf_tot = {"hold": 0.0, "available": 0.0, "withdrawn": 0.0}
    for x in cf_month:
        st = str(x.get("status") or "hold")
        if st in cf_tot:
            cf_tot[st] += num(x.get("amount"))
    _st = _read_json(SETTINGS_FILE, {}) or {}
    tax_rate = float(_st.get("tax_rate") if _st.get("tax_rate") is not None else 5)
    tax_base = round(max(0.0, profit), 2)
    tax_est = round(tax_base * tax_rate / 100.0, 2)

    by_day = {}
    for r in pl:
        d = str(r.get("date") or "")[:10]
        if d:
            by_day[d] = round(by_day.get(d, 0) + num(r.get("sell")), 2)
    for r in ed:
        d = str(r.get("date") or "")[:10]
        if d:
            by_day[d] = round(by_day.get(d, 0) + num(r.get("price")), 2)

    return {
        "ok": True, "month": month,
        "sales": {"pl_count": len(pl), "ed_count": len(ed), "count": len(pl) + len(ed),
                  "revenue": revenue, "fees": fees, "cogs": cogs, "profit": profit},
        "pl": {"count": len(pl), "sell": pl_sell, "after_fee": pl_after,
               "buy": pl_buy, "fee": pl_fee, "expenses": pl_expenses, "profit": pl_profit},
        "ed": {"count": len(ed), "revenue": ed_rev, "fee": ed_fee,
               "buy": ed_buy, "profit": ed_profit},
        "items": items[:500],
        "cashflow": {k: round(v, 2) for k, v in cf_tot.items()},
        "tax": {"rate": tax_rate, "base": tax_base, "estimate": tax_est},
        "purchases": {"count": len(inv), "cost": purchases},
        "stock": {"in_stock_value": inv_value, "sold_total": len(sold_inv)},
        "cash": cash,
        "by_day": [{"date": k, "revenue": v} for k, v in sorted(by_day.items())],
    }


def _report_csv(rep, lang="uk"):
    """CSV місячного звіту (Excel: BOM + ;). lang = uk/en/ru."""
    T = {
        "uk": {
            "month": "Місяць", "metric": "Показник", "value": "Значення",
            "sales": "Продажів усього", "revenue": "Виторг",
            "fees": "Комісії майданчиків", "cogs": "Собівартість проданого",
            "profit": "Прибуток", "purchases": "Закупівлі цього місяця",
            "cash": "Касовий потік (виторг-комісії-закупівлі)",
            "plcols": ["P&L", "продажів", "виторг", "після комісії",
                       "собівартість", "комісія", "прибуток"],
            "edcols": ["ELDORADO", "продажів", "виторг", "комісія",
                       "собівартість", "прибуток"],
            "day": "День", "dayrev": "Виторг",
        },
        "en": {
            "month": "Month", "metric": "Metric", "value": "Value",
            "sales": "Total sales", "revenue": "Revenue",
            "fees": "Marketplace fees", "cogs": "Cost of goods sold",
            "profit": "Profit", "purchases": "Purchases this month",
            "cash": "Cash flow (revenue-fees-purchases)",
            "plcols": ["P&L", "deals", "revenue", "after fee",
                       "cost", "fee", "profit"],
            "edcols": ["ELDORADO", "deals", "revenue", "fee",
                       "cost", "profit"],
            "day": "Day", "dayrev": "Revenue",
        },
        "ru": {
            "month": "Месяц", "metric": "Показатель", "value": "Значение",
            "sales": "Продаж всего", "revenue": "Выручка",
            "fees": "Комиссии площадок", "cogs": "Себестоимость проданного",
            "profit": "Прибыль", "purchases": "Закупки за месяц",
            "cash": "Денежный поток (выручка-комиссии-закупки)",
            "plcols": ["P&L", "продаж", "выручка", "после комиссии",
                       "себестоимость", "комиссия", "прибыль"],
            "edcols": ["ELDORADO", "продаж", "выручка", "комиссия",
                       "себестоимость", "прибыль"],
            "day": "День", "dayrev": "Выручка",
        },
    }
    t = T.get(str(lang or "uk")[:2], T["uk"])
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([t["month"], rep.get("month")])
    w.writerow([])
    w.writerow([t["metric"], t["value"]])
    for name, key in ((t["sales"], ("sales", "count")),
                      (t["revenue"], ("sales", "revenue")),
                      (t["fees"], ("sales", "fees")),
                      (t["cogs"], ("sales", "cogs")),
                      (t["profit"], ("sales", "profit")),
                      (t["purchases"], ("purchases", "cost")),
                      (t["cash"], ("cash",))):
        v = rep
        for k in key:
            v = (v or {}).get(k) if isinstance(v, dict) else v
        w.writerow([name, v])
    w.writerow([])
    w.writerow(t["plcols"])
    p = rep.get("pl") or {}
    w.writerow(["", p.get("count"), p.get("sell"), p.get("after_fee"),
                p.get("buy"), p.get("fee"), p.get("profit")])
    w.writerow(t["edcols"])
    e = rep.get("ed") or {}
    w.writerow(["", e.get("count"), e.get("revenue"), e.get("fee"),
                e.get("buy"), e.get("profit")])
    w.writerow([])
    w.writerow([t["day"], t["dayrev"]])
    for d in rep.get("by_day") or []:
        w.writerow([d.get("date"), d.get("revenue")])
    return "\ufeff" + buf.getvalue()


ENC_MAGIC = b"LEDGER-ENC-1\n"


def _encrypt_backup(raw, password):
    if len(str(password or "")) < 8:
        raise ValueError("пароль закороткий (мін. 4)")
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
_SETTINGS_IMPORT_STRINGS = {"cloud_dir": 500, "currency": 3, "app_name": 32,
                            "lang": 2, "zeusx_tier": 16, "https_cert": 1000,
                            "https_key": 1000, "rate_source": 16,
                            "pay_usdt": 300, "pay_binance": 300,
                            "pay_payoneer": 300, "pay_tg": 300, "pay_note": 300}


def _clean_cashflow(data):
    """Валідація cashflow із бекапу: жодного невалідного запису у файл."""
    if not isinstance(data, list):
        raise ValueError("cashflow у бекапі має бути списком")
    if len(data) > 5000:
        raise ValueError("cashflow: забагато записів (>5000)")
    out = []
    for i, rec in enumerate(data):
        if not isinstance(rec, dict):
            raise ValueError(f"cashflow #{i + 1}: очікується об'єкт")
        rid = re.sub(r"[^A-Za-z0-9_.:-]", "",
                     str(rec.get("id") or ("cf-%d-%d" % (int(time.time() * 1000), i))))[:64]
        platform = str(rec.get("platform") or "other")[:24]
        status = str(rec.get("status") or "hold").lower()
        if status not in ("hold", "available", "withdrawn"):
            status = "hold"
        amount = _fnum(rec.get("amount"), f"cashflow #{i + 1} amount", 0, 1e9)
        date = str(rec.get("date") or "")[:10]
        if date and not _is_date(date):
            date = ""
        ad = str(rec.get("availableDate") or "")[:10]
        if ad and not _is_date(ad):
            ad = ""
        try:
            ts = int(rec.get("ts") or 0)
        except (TypeError, ValueError):
            ts = 0
        out.append({"id": rid, "platform": platform, "amount": round(amount, 2),
                    "status": status, "date": date,
                    "note": str(rec.get("note") or "")[:200], "ts": ts,
                    "saleId": str(rec.get("saleId") or "")[:80],
                    "order": str(rec.get("order") or "")[:80],
                    "availableDate": ad})
    return out


def _clean_team(data):
    """Валідація team із бекапу: відомі поля, ролі лише manager/viewer."""
    if not isinstance(data, dict):
        raise ValueError("team у бекапі має бути об'єктом")
    members = data.get("members") or []
    invites = data.get("invites") or []
    if not isinstance(members, list) or not isinstance(invites, list):
        raise ValueError("team: members/invites мають бути списками")
    def _iv(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0
    out_m = []
    for m in members[:200]:
        if not isinstance(m, dict):
            continue
        mid = re.sub(r"[^A-Za-z0-9_.:-]", "", str(m.get("id") or ""))[:64]
        if not mid:
            continue
        role = str(m.get("role") or "viewer")
        if role not in ("manager", "viewer"):
            role = "viewer"
        out_m.append({"id": mid, "name": str(m.get("name") or "Team member")[:60],
                      "role": role, "created": _iv(m.get("created")),
                      "last_seen": _iv(m.get("last_seen")),
                      "active": bool(m.get("active"))})
    out_i = []
    for inv in invites[:200]:
        if not isinstance(inv, dict):
            continue
        tok = re.sub(r"[^A-Za-z0-9_-]", "", str(inv.get("token") or ""))[:80]
        if not tok:
            continue
        role = str(inv.get("role") or "viewer")
        if role not in ("manager", "viewer"):
            role = "viewer"
        out_i.append({"token": tok, "role": role,
                      "name": str(inv.get("name") or "Team member")[:60],
                      "created": _iv(inv.get("created")),
                      "expires": _iv(inv.get("expires")),
                      "used_at": _iv(inv.get("used_at")),
                      "used_by": re.sub(r"[^A-Za-z0-9_.:-]", "",
                                        str(inv.get("used_by") or ""))[:64]})
    return {"members": out_m, "invites": out_i}


def _clean_audit(data):
    """Валідація audit із бекапу: лише list[dict], останні 500 подій."""
    if not isinstance(data, list):
        raise ValueError("audit у бекапі має бути списком")
    out = []
    for rec in data[-500:]:
        if isinstance(rec, dict):
            out.append(_json_safe(rec))
    return out


def _clean_settings_import(data):
    """Валідація налаштувань із бекапу: відомі ключі з перевіркою ТИПІВ.

    Невалідний тип → ValueError (імпорт відхиляється цілком), інакше після
    restore налаштування з 'NaN'/рядків у числах давали вічні 500.
    """
    if not isinstance(data, dict):
        raise ValueError("налаштування у бекапі мають бути об'єктом")
    out = {}
    for key, (lo, hi) in _SETTINGS_IMPORT_NUMS.items():
        if key not in data:
            continue
        v = data.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"налаштування {key}: очікується число")
        try:
            fv = _fnum(v, key, lo, hi)
        except ValueError as e:
            raise ValueError(f"налаштування {key}: {e}")
        out[key] = fv
    for key in _SETTINGS_IMPORT_BOOLS:
        if key in data:
            if not isinstance(data[key], bool):
                raise ValueError(f"налаштування {key}: очікується true/false")
            out[key] = data[key]
    if out.get("vault_enabled") and not _vault_available():
        out["vault_enabled"] = False
    for key, lim in _SETTINGS_IMPORT_STRINGS.items():
        if key not in data:
            continue
        v = data.get(key)
        if not isinstance(v, str):
            raise ValueError(f"налаштування {key}: очікується рядок")
        out[key] = v.strip()[:lim]
    if "lang" in out and out["lang"].lower() not in ("uk", "en", "ru"):
        raise ValueError("налаштування lang: очікується uk/en/ru")
    if "currency" in out:
        _c = out["currency"].upper()
        if not (_c.isalpha() and len(_c) == 3):
            raise ValueError("налаштування currency: очікується код з 3 літер")
        out["currency"] = _c
    if "app_name" in out and not out["app_name"]:
        out["app_name"] = "Ledger"
    if "zeusx_tier" in out:
        _zt = out["zeusx_tier"].lower()
        out["zeusx_tier"] = _zt if _zt in {t["id"] for t in ZEUSX_TIERS} else "iron"
    if "fee_profiles" in data:
        fp = data.get("fee_profiles")
        if not isinstance(fp, dict):
            raise ValueError("налаштування fee_profiles: очікується об'єкт")
        clean = {}
        for k in ("funpay", "eldorado", "other"):
            if k not in fp:
                continue
            v = fp.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"fee_profiles.{k}: очікується число")
            clean[k] = round(_fnum(v, "fee_profiles." + k, 0.0, 1.0), 6)
        games = {}
        gsrc = fp.get("games")
        if gsrc is not None:
            if not isinstance(gsrc, dict):
                raise ValueError("fee_profiles.games: очікується об'єкт")
            for g, row in list(gsrc.items())[:200]:
                if not isinstance(row, dict):
                    continue
                r = {}
                for pk in ("funpay", "eldorado", "other"):
                    if pk not in row:
                        continue
                    pv = row.get(pk)
                    if isinstance(pv, bool) or not isinstance(pv, (int, float)):
                        raise ValueError(
                            f"fee_profiles.games.{g}.{pk}: очікується число")
                    r[pk] = round(_fnum(pv, "fee", 0.0, 1.0), 6)
                if r:
                    games[str(g)[:80]] = r
        if clean:
            out["fee_profiles"] = {**clean, "games": games}
    if "payout_days" in data:
        pd = data.get("payout_days")
        if not isinstance(pd, dict):
            raise ValueError("налаштування payout_days: очікується об'єкт")
        clean = {}
        for k in PAYOUT_DAYS_DEFAULT:
            if k not in pd:
                continue
            v = pd.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"payout_days.{k}: очікується число")
            clean[k] = int(_fnum(v, "payout_days." + k, 0, 90))
        if clean:
            out["payout_days"] = clean
    for kind in _TG_DEFAULTS:
        key = "notify_" + kind
        if key in data:
            if not isinstance(data[key], bool):
                raise ValueError(f"налаштування {key}: очікується true/false")
            out[key] = data[key]
    if "keep_online" in data:
        if not isinstance(data["keep_online"], dict):
            raise ValueError("налаштування keep_online: очікується об'єкт")
        out["keep_online"] = _json_safe(data["keep_online"])
    if "price_targets" in data:
        if not isinstance(data["price_targets"], list):
            raise ValueError("налаштування price_targets: очікується список")
        out["price_targets"] = _json_safe(data["price_targets"])
    return out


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


def _import_backup_zip(raw, password=""):
    """Відновлення з zip: manifest/sha256 → валідація ВСІХ файлів → бекап →
    атомарний запис; будь-яка помилка запису відкочує вже змінені файли."""
    if not raw:
        raise ValueError("порожній файл")
    raw = _decrypt_backup(raw, password)
    if len(raw) > 50 * 1024 * 1024:
        raise ValueError("файл завеликий (>50 МБ)")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except Exception as e:
        raise ValueError(f"це не zip-бекап: {e}")
    with zf:
        names = set(zf.namelist())
        if not names:
            raise ValueError("zip порожній")
        # Ліміти РАНІШЕ за будь-яке читання: zf.read() розпаковує повністю,
        # тому 700 МБ manifest.json у 700 КБ файлі давав 1.1 ГБ RSS (Bug 2026-12-02).
        _infos = zf.infolist()
        total_unpacked = sum(int(i.file_size or 0) for i in _infos)
        if total_unpacked > 80 * 1024 * 1024:
            raise ValueError("zip розпаковується занадто сильно (>80 МБ)")
        if any(int(i.file_size or 0) > 40 * 1024 * 1024 for i in _infos):
            raise ValueError("файл у zip більший за 40 МБ")
        manifest = {}
        if "manifest.json" in names:
            try:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            except Exception:
                manifest = {}
        # 1) читання + перевірка sha256
        loaded_raw = {}
        for name in names:
            if name not in _BACKUP_IMPORT_MAP:
                continue
            data = zf.read(name)
            want = ((manifest.get("files") or {}).get(name) or {}).get("sha256")
            if want and hashlib.sha256(data).hexdigest() != want:
                raise ValueError(f"{name}: sha256 не збігається — файл пошкоджено")
            loaded_raw[name] = data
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


def _url_public_ok(url):
    """Чи безпечно робити HTTP-запит на цей URL (анти-SSRF).

    Дозволені лише схеми http/https, без userinfo; хост не може бути
    localhost/приватним/loopback/link-local/metadata IP (у т.ч. після DNS).
    """
    try:
        u = urllib.parse.urlsplit(str(url or "").strip())
    except Exception:
        return False
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    if u.username or u.password:
        return False
    try:
        host = u.hostname.strip().lower().rstrip(".")
    except Exception:
        return False
    if not host or host in _BLOCKED_HOSTNAMES:
        return False
    if host.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        ipaddress.ip_address(host)
        return not _ip_is_blocked(host)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except Exception:
        return False
    if not infos:
        return False
    return all(not _ip_is_blocked(info[4][0]) for info in infos)


_SESSION_KEY_CACHE = ""
_RECOVERY_LOCK = threading.Lock()
_RECOVERY_REQUESTS = {}
_RECOVERY_CONFIRMS = {}     # невдалі /confirm-спроби (окремо від /request)


def _csrf_key():
    """Random persisted key for CSRF/device/team cookies (not the password)."""
    global _SESSION_KEY_CACHE
    if _SESSION_KEY_CACHE:
        return _SESSION_KEY_CACHE.encode("utf-8")
    sec = _read_json(SECRETS_FILE, {}) or {}
    key = str(sec.get("session_key") or "")
    if not key:
        import secrets as _secrets
        key = _secrets.token_urlsafe(32)
        sec["session_key"] = key
        _atomic_dump(SECRETS_FILE, sec)
        try:
            os.chmod(SECRETS_FILE, 0o600)
        except OSError:
            pass
    _SESSION_KEY_CACHE = key
    return key.encode("utf-8")


def _revoke_sessions(extra=None):
    """Інвалідує ВСІ gt_device/gt_member сесії: +1 device_version + новий session_key.

    Використовується при зміні пароля, виході та відновленні пароля. Повертає
    новий session_key. Викликати з-під _WRITE_LOCK (він RLock — вкладеність ок).
    """
    global _SESSION_KEY_CACHE
    with _WRITE_LOCK:
        sec = _read_json(SECRETS_FILE, {}) or {}
        try:
            ver = int(sec.get("device_version") or 0) + 1
        except (TypeError, ValueError):
            ver = 1
        key = os.urandom(32).hex()
        upd = {"device_version": ver, "session_key": key}
        if extra:
            upd.update(extra)
        _save_secrets(upd)
        _SESSION_KEY_CACHE = key
        return key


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


def _lan_ips():
    ips = set()
    try:
        import socket as _sock
        for info in _sock.getaddrinfo(_sock.gethostname(), None):
            ip = info[4][0]
            if "." in ip and not ip.startswith(("127.", "169.254.")):
                ips.add(ip)
    except Exception:
        pass
    try:
        import socket as _sock
        s = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return sorted(ips)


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


class Handler(http.server.BaseHTTPRequestHandler):
    timeout = 30   # обриваємо повільні/завислі з'єднання (slowloris)
    server_version = "Ledger"
    sys_version = ""
    html_bytes = b""

    # Ліміт тіла запиту та таймаут з'єднання (захист від «важких» POST і slowloris)
    MAX_BODY = 20 * 1024 * 1024
    timeout = 60

    _auth_fails = {}          # {ip: [кількість, до_коли_блокувати]}
    _auth_lock = threading.Lock()

    def _cookie(self, name):
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k.strip() == name:
                return v.strip()
        return ""

    def _is_https(self):
        if _SCHEME == "https":
            return True
        try:
            peer = self.client_address[0] if self.client_address else ""
        except Exception:
            peer = ""
        if peer in ("127.0.0.1", "::1") and os.environ.get("GT_TRUST_PROXY", "1") == "1":
            # send_error() може викликатись до parse_request() — тоді self.headers
            # ще не існує (інакше AttributeError + подвійна відповідь, Bug 2026-12-02).
            hdrs = getattr(self, "headers", None) or {}
            try:
                proto = (hdrs.get("X-Forwarded-Proto") or "").strip().lower()
            except Exception:
                proto = ""
            return proto == "https"
        return False

    def _csrf_token_ok(self, token):
        """Чи підписаний токен поточним ключем (пароль/секрет процесу)."""
        token = str(token or "")
        raw, _, sig = token.partition(".")
        if not raw or not sig:
            return False
        want = hmac.new(_csrf_key(), raw.encode("utf-8"), "sha256").hexdigest()[:16]
        return hmac.compare_digest(sig, want)

    def _csrf_check(self):
        """Подвійна відправка токена: cookie + X-GT-CSRF, підпис HMAC на паролі.

        Працює за будь-яким доменом/проксі (на відміну від allowlist Host, який
        ламав усі POST на Vultr за доменом). Підпис не дає підробити cookie.
        """
        cookie = self._cookie("gt_csrf")
        header = (self.headers.get("X-GT-CSRF") or "").strip()
        if not cookie or not header:
            return False
        if not hmac.compare_digest(cookie.encode("utf-8"), header.encode("utf-8")):
            return False
        return self._csrf_token_ok(cookie)

    # ── admin/hosting cookie session (separate from the dashboard session) ──
    def _admin_cookie_raw(self):
        return _admin_cookie_parse(self._cookie(_ADMIN_COOKIE))

    def _admin_csrf_ok(self, csrf):
        """CSRF value must be the random nonce signed inside the admin cookie."""
        raw = self._admin_cookie_raw()
        if not raw:
            return False
        try:
            return hmac.compare_digest(str(csrf).encode("utf-8"),
                                       raw.encode("utf-8"))
        except Exception:
            return False

    def _send_admin_cookie(self, location):
        hdr = ("%s=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Strict"
               % (_ADMIN_COOKIE, _admin_cookie_value(), _ADMIN_COOKIE_TTL))
        if self._is_https():
            hdr += "; Secure"
        self._send(302, "text/html", b"",
                   extra={"Location": location, "Set-Cookie": hdr})

    def _admin_action_error(self, code, title, detail=""):
        back = "/hosting" if self.path.split("?")[0].startswith("/hosting") else "/admin"
        body = ("<!doctype html><meta charset='utf-8'><title>%s</title>"
                "<body style='font:14px system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                "<h2>%s</h2><pre style='white-space:pre-wrap'>%s</pre>"
                "<p><a style='color:#7ad3a1' href='%s'>back</a></p></body>"
                % (_html_mod.escape(title), _html_mod.escape(title),
                   _html_mod.escape(str(detail)[:800]), back))
        self._send(code, "text/html; charset=utf-8", body.encode("utf-8"))

    def _admin_action(self, p):
        """POST-only admin/hosting action: cookie required, URL token ignored.

        The CSRF value is the nonce embedded in the signed, HttpOnly cookie, so
        it cannot be guessed or replayed without that cookie. SameSite=Strict and
        the Origin/Host check defend the browser-reachable endpoints as well.
        """
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                netloc = urllib.parse.urlsplit(origin).netloc.lower()
            except Exception:
                netloc = ""
            host = (self.headers.get("Host") or "").strip().lower()
            if not host or netloc != host:
                self._send(403, "text/plain", b"403 forbidden")
                return
        csrf = self._admin_cookie_raw()
        if not csrf:
            self._send(403, "text/plain",
                       b"403 forbidden - admin login required (open /admin or /hosting with the token once)")
            return
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n < 0 or n > 64 * 1024:
            self._send(413, "text/plain", b"413 payload too large")
            return
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype not in ("", "application/x-www-form-urlencoded"):
            self._send(415, "text/plain", b"415 unsupported media type")
            return
        raw_body = self.rfile.read(n) if n else b""
        try:
            form = urllib.parse.parse_qs(raw_body.decode("utf-8", "replace"),
                                         keep_blank_values=True)
        except Exception:
            form = {}
        got = str((form.get("csrf") or [""])[0])
        if not self._admin_csrf_ok(got):
            self._send(403, "text/plain", b"403 invalid CSRF token")
            return

        def _f(name, default=""):
            return str((form.get(name) or [default])[0])

        try:
            if p == "/admin/revoke":
                kid = _f("key_id").strip()[:64]
                if kid:
                    d = _lic_registry()
                    rec = d["keys"].get(kid)
                    if rec:
                        rec["revoked"] = True
                        rec["instance"] = ""
                        _lic_registry_save(d)
                        _audit("license.revoke", key_id=kid)
                self._send(303, "text/html", b"", extra={"Location": "/admin"})
                return
            if p == "/hosting/monitor":
                try:
                    _monitor_clients(alert=False)
                except Exception as e:
                    print("  ⚠ monitor: %s" % e, flush=True)
                self._send(303, "text/html", b"", extra={"Location": "/hosting"})
                return
            clients = _clients_load()
            cid = _f("id").strip()
            if p in ("/hosting/check", "/hosting/backup", "/hosting/restore",
                     "/hosting/delete"):
                if not _valid_client_id(cid):
                    self._admin_action_error(400, "Invalid client id")
                    return
            if p in ("/hosting/backup", "/hosting/restore"):
                try:
                    if p.endswith("backup"):
                        bk = _backup_client(cid)
                        _audit("hosting.backup", client=cid, file=bk.get("name"))
                    else:
                        rs = _restore_client(cid)
                        _audit("hosting.restore", client=cid, file=rs)
                except Exception as e:
                    self._admin_action_error(500, "Operation failed", str(e))
                    return
            elif p == "/hosting/save":
                if cid and not _valid_client_id(cid):
                    self._admin_action_error(400, "Invalid client id")
                    return
                rec = next((c for c in clients if c.get("id") == cid), None)
                if not rec:
                    rec = {"id": os.urandom(6).hex(), "created": int(time.time())}
                    clients.append(rec)
                for k in ("name", "contact", "plan", "url", "paid_until", "notes"):
                    if _f(k):
                        rec[k] = _f(k)[:300]
                _clients_save(clients)
                _audit("hosting.save", client=rec.get("id"))
            elif p == "/hosting/provision":
                try:
                    name, port, sub = _validate_instance_params(
                        _f("name").strip() or "Client", _f("port"), _f("subdomain"))
                except ValueError as e:
                    self._admin_action_error(400, "Invalid provisioning data", str(e))
                    return
                plan = (_f("plan").strip() or "solo")[:40]
                try:
                    rec = _provision_instance(name, port, sub, plan,
                                              _f("paid_until"))
                except Exception as e:
                    self._admin_action_error(500, "Provision failed", str(e))
                    return
                clients.append(rec)
                _clients_save(clients)
                _audit("hosting.provision", client=rec.get("id"),
                       port=rec.get("port"))
            elif p == "/hosting/delete":
                rec = next((c for c in clients if c.get("id") == cid), None)
                if rec and rec.get("service"):
                    try:
                        _deprovision_instance(cid, purge=str(_f("purge")).strip().lower() in ("1", "true", "yes", "on"))
                    except Exception as e:
                        print("  ⚠ deprovision: %s" % e, flush=True)
                _clients_save([c for c in clients if c.get("id") != cid])
                _audit("hosting.delete", client=cid)
            else:  # /hosting/check
                for c in clients:
                    if c.get("id") == cid:
                        ok, ver = _client_health(c.get("url"))
                        c["last_ok"] = ok
                        c["last_check"] = int(time.time())
                        c["version"] = ver
                        c["status"] = "active" if ok else "down"
                _clients_save(clients)
            self._send(303, "text/html", b"", extra={"Location": "/hosting"})
        except Exception as e:
            _log_error("POST " + p, e)
            self._admin_action_error(500, "Admin action failed",
                                     "%s: %s" % (type(e).__name__, e))

    def _origin_ok(self):
        """CSRF-захист: мутація з браузера мусить нести токен із cookie.

        Запити без Origin (curl, скрипти, старі клієнти з Basic-auth) лишаються
        дозволеними — вони не підпадають під CSRF.
        """
        origin = (self.headers.get("Origin") or "").strip()
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if not origin:
            # Браузер завжди додає Origin до POST і Sec-Fetch-Site до кожного
            # запиту. Тому: cross-site/same-site -> відмова; запит із cookie-
            # сесією, але без Origin -> мусить мати CSRF-токен і бути same-origin
            # (адресний рядок). Без cookie (curl, Basic, CLI) CSRF не застосовний.
            if site in ("cross-site", "same-site"):
                return False
            if (self._cookie("gt_device") or self._cookie("gt_member")
                    or self._cookie("gt_admin")):
                return bool(self._csrf_check()) and site in ("same-origin", "none", "")
            return True
        if not self._csrf_check():
            return False
        try:
            netloc = urllib.parse.urlsplit(origin).netloc.lower()
        except Exception:
            return False
        host = (self.headers.get("Host") or "").strip().lower()
        return bool(host) and netloc == host

    def _cross_site(self):
        """True, якщо запит ініційовано з іншого сайту (браузер сам це каже)."""
        return (self.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site")

    def _device_token(self):
        """Підписаний токен пристрою (щоб не вводити пароль щоразу)."""
        ts = str(int(time.time()))
        ver = _device_version()
        sig = hmac.new(_csrf_key(), ("v1|" + ver + "|" + ts).encode("utf-8"), "sha256").hexdigest()[:24]
        return ts + "." + sig

    def _device_ok_owner(self):
        c = (self._cookie("gt_device") or "").strip()
        if not c or "." not in c:
            return False
        ts, _, sig = c.partition(".")
        if not ts.isdigit():
            return False
        try:
            age = time.time() - int(ts)
        except Exception:
            return False
        if age < 0 or age > 365 * 86400:
            return False
        want = hmac.new(_csrf_key(), ("v1|" + _device_version() + "|" + ts).encode("utf-8"), "sha256").hexdigest()[:24]
        return hmac.compare_digest(sig, want)

    def _device_ok(self):
        if self._device_ok_owner():
            return True
        return _team_member_from_cookie(self) is not None

    def _member(self):
        return _team_member_from_cookie(self)

    def _role(self):
        if AUTH_MODE == "off":
            return "owner"
        if self._device_ok_owner() or self._auth_ok():
            return "owner"
        m = self._member()
        return str(m.get("role")) if m else "guest"

    def _role_gate(self):
        _p0 = self.path.split("?")[0]
        if _p0.startswith("/api/license/admin/") and _admin_token_ok(self.headers.get("X-Admin-Token")):
            return True
        p = self.path.split("?")[0]
        # Collector agent authenticates with X-GT-TOKEN only (no browser session).
        if ((p.startswith("/api/taobao")
             or p in ("/api/secrets/request", "/api/secrets/status"))
                and "X-GT-TOKEN" in self.headers and self._collector_ok()):
            return True
        if (p in ("/join", "/pricing", "/api/license/register", "/api/license/release",
                 "/api/auth/recovery/request", "/api/auth/recovery/confirm",
                 "/manifest.json", "/favicon.ico", "/favicon-32.png", "/apple-touch-icon.png",
                 "/sw.js", "/icon.svg", "/icon.png", "/ledger.svg", "/demo", *_ICON_ALIASES)
                or p.startswith("/admin") or p.startswith("/hosting")
                or p.startswith("/app-icon") or p.startswith("/assets/") or p.startswith("/logo/")
                or p.startswith("/docs/") or p.lstrip("/") in _ICONS_B64
                or p.lstrip("/") in _ICON_ALIASES or p.lstrip("/") in _ICON_VERSIONED):
            return True
        role = self._role()
        if role == "owner":
            return True
        if role not in ("manager", "viewer"):
            self._json({"ok": False, "error": "auth required"}, code=401)
            return False
        # auth/секрети/запис налаштувань/експорти/бекапи/команда/ліцензія/імпорт
        if any(p.startswith(x) for x in _ROLE_OWNER_ONLY):
            self._json({"ok": False, "error": "owner only"}, code=403)
            return False
        # масове очищення/видалення — лише owner
        if any(p.startswith(x) for x in _ROLE_DESTRUCTIVE):
            self._json({"ok": False, "error": "owner only (destructive action)"},
                       code=403)
            return False
        # reader бачить налаштування, але змінювати їх може лише owner
        if p.startswith("/api/settings") and self.command not in ("GET", "HEAD"):
            self._json({"ok": False, "error": "owner only"}, code=403)
            return False
        if role == "viewer":
            if self.command not in ("GET", "HEAD"):
                self._json({"ok": False, "error": "read-only access"}, code=403)
                return False
            # налаштування — не бізнес-дані: viewer їх не читає
            if p.startswith("/api/settings"):
                self._json({"ok": False, "error": "read-only access"}, code=403)
                return False
            return True
        # manager: читання/запис бізнес-даних; руйнівні дії відсічені вище
        # і в хендлерах (force-clear, mail remove, очищення складу).
        return True

    def _step_up_ok(self, body, otp_key="otp"):
        """Require the current password and (if enabled) a current TOTP code."""
        if self._rate_limited():
            return False
        cur = str((body or {}).get("current") or "")
        if not _verify_password(cur):
            self._note_auth_fail()
            return False
        if _totp_enabled():
            code = str((body or {}).get(otp_key) or (body or {}).get("otp") or "")
            if not _totp_verify(code):
                return False
        return True

    def _auth_ok(self):
        """Basic-auth: без пароля дашборд не віддається навіть у локальній мережі."""
        if _totp_enabled():
            return False        # 2FA: тільки форма входу з кодом, Basic не обходить
        if not AUTH_PASS and not AUTH_HASH:
            return False          # порожній пароль = застосунок не працює (див. main)
        hdr = self.headers.get("Authorization", "")
        if not hdr.startswith("Basic "):
            return False
        try:
            raw = base64.b64decode(hdr[6:].strip(), validate=True)
            decoded = raw.decode("utf-8", "replace")
            user, _, pwd = decoded.partition(":")
            # compare_digest працює з bytes: str з не-ASCII кидав TypeError
            return (hmac.compare_digest(user.encode("utf-8"), AUTH_USER.encode("utf-8"))
                    and _verify_password(pwd))
        except Exception:
            return False

    def _client_ip(self):
        """Real client IP behind Caddy (X-Forwarded-For), else socket peer."""
        try:
            peer = self.client_address[0] if self.client_address else "?"
            if peer in ("127.0.0.1", "::1") and os.environ.get("GT_TRUST_PROXY", "1") == "1":
                # Caddy appends the real peer; the left-most value is user-controlled.
                xff = (self.headers.get("X-Forwarded-For") or "").split(",")
                real = xff[-1].strip() if xff else ""
                if real:
                    return real
            return peer
        except Exception:
            return "?"

    def _rate_limited(self):
        """Блокування IP після багатьох невдалих спроб Basic-auth.

        GT_AUTH_NO_LIMIT=1 — вимкнути (коли браузер надсилає старий пароль
        і людина не може достукатись).
        """
        if os.environ.get("GT_AUTH_NO_LIMIT") == "1":
            return False
        ip = self._client_ip()
        now = time.time()
        with Handler._auth_lock:
            fails, until = Handler._auth_fails.get(ip, (0, 0.0))
            if until > now:
                return True
            if fails >= 20 and until <= now:
                Handler._auth_fails[ip] = (0, now + 120)
                return True
            return False

    def _note_auth_fail(self):
        ip = self._client_ip()
        with Handler._auth_lock:
            fails, until = Handler._auth_fails.get(ip, (0, 0.0))
            Handler._auth_fails[ip] = (fails + 1, until if until > time.time() else 0.0)

    def _collector_ok(self):
        """Колектор на ПК автентифікується токеном, а не паролем/сесією."""
        try:
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_read_json(SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(self.headers.get("X-GT-TOKEN") or "")
            return bool(tok) and bool(got) and hmac.compare_digest(got, tok)
        except Exception:
            return False

    def _basic_ok_quiet(self):
        """Чи прийшли валідні Basic-дані (без відправки 401)."""
        if AUTH_MODE == "off":
            return False
        if self._device_ok():
            return True
        return self._auth_ok()

    def _require_auth(self):
        if (self.path in ("/manifest.json", "/favicon.ico", "/favicon-32.png",
                          "/apple-touch-icon.png", "/sw.js",
                          "/icon.svg", "/icon.png", "/ledger.svg")
                or self.path.split("?")[0].lstrip("/") in _ICONS_B64
                or self.path.split("?")[0] in ("/icon.svg", "/icon.png", "/ledger.svg")
                or self.path.startswith("/logo/") or self.path.startswith("/app-icon") or self.path.split("?")[0] == "/demo"
                or self.path.split("?")[0] in ("/docs/cookie-block-ua.html",
                                                  "/docs/cookie-block-ru.html",
                                                  "/docs/cookie-block.png", "/docs/DEMO.html")
                or self.path.split("?")[0].startswith("/docs/demo/")
                or self.path.split("?")[0].startswith("/app-icon")
                or self.path.split("?")[0] in ("/manifest.json", "/favicon.ico", "/favicon-32.png")
                or self.path.split("?")[0].lstrip("/") in _ICON_ALIASES
                or self.path.split("?")[0].lstrip("/") in _ICON_VERSIONED
                or self.path.split("?")[0] in ("/api/license/register", "/api/license/release",
                                                 "/api/auth/recovery/request", "/api/auth/recovery/confirm",
                                                "/admin", "/admin/revoke", "/join", "/hosting",
                                                "/hosting/save", "/hosting/check", "/hosting/delete",
                                                "/hosting/provision", "/hosting/backup", "/hosting/restore",
                                                "/hosting/monitor",
                                                "/pricing",
                                                "/api/license/admin/list", "/api/license/admin/revoke")):
            return True      # публічні статичні файли
        if (self.path.startswith("/api/taobao")
                or self.path.split("?")[0] in ("/api/secrets/request", "/api/secrets/status")) and self._collector_ok():
            return True
        if AUTH_MODE != "off" and self._device_ok():
            return True          # вже входили з цього пристрою
        # Режим «за Cloudflare Access»: пароль не питаємо, але (за бажанням)
        # вимагаємо заголовок, який Cloudflare додає лише після входу в Access.
        if AUTH_MODE in ("off", "cloudflare"):
            if REQUIRE_ACCESS or AUTH_MODE == "cloudflare":
                email = (self.headers.get("Cf-Access-Authenticated-User-Email") or "").strip()
                if not email:
                    self._send(403, "text/plain",
                               b"403 Forbidden - only via Cloudflare Access")
                    return False
            email = (self.headers.get("Cf-Access-Authenticated-User-Email") or "").strip()
            if email and email not in _access_seen:
                _access_seen.add(email)
                print(f"  🌐 Cloudflare Access: login {email}", flush=True)
            return True
        if self._rate_limited():
            ip = self._client_ip()
            with Handler._auth_lock:
                until = Handler._auth_fails.get(ip, (0, 0.0))[1]
            left = max(1, int(until - time.time()))
            self._send(429, "text/plain",
                       ("429 Too Many Requests — забагато спроб пароля. "
                        "Спробуйте через %d с." % left).encode("utf-8"))
            return False
        if self._auth_ok():
            self._device_cookie = True       # запам'ятати пристрій
            ip = self._client_ip()
            with Handler._auth_lock:
                Handler._auth_fails.pop(ip, None)   # успішний вхід скидає лічильник
            return True
        # рахуємо ЛИШЕ реальні спроби з паролем (браузерний запит пароля — ні)
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        if auth_hdr:
            self._note_auth_fail()
            try:
                import base64 as _b64
                _u = _b64.b64decode(auth_hdr[6:] or "").decode("utf-8", "replace").split(":")[0]
                print(f"  🔐 failed login: user «{_u[:32]}» · IP {self.client_address[0]}",
                      flush=True)
            except Exception:
                pass
        self._send(401, "text/plain", b"401 Unauthorized",
                   extra={"WWW-Authenticate": 'Basic realm="Game Tracker"'})
        return False

    def _desktop_host_ok(self):
        if os.environ.get("GT_DESKTOP") != "1":
            return True
        host = (self.headers.get("Host") or "").strip().lower()
        ok = {"127.0.0.1:%d" % PORT, "localhost:%d" % PORT, "[::1]:%d" % PORT}
        if host not in ok:
            self._send(403, "text/plain", b"403 forbidden host")
            return False
        return True

    def do_HEAD(self):
        self._head_only = True
        if not self._desktop_host_ok():
            return
        try:
            self._route_get()
        except Exception as e:
            _log_error("HEAD " + self.path, e)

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

    def _route_get(self):
        p = self.path.split("?")[0]
        # GET не має змінювати стан: ?refresh=1 ходить у мережу й пише кеші,
        # /api/backup/export створював backup_password, /api/taobao/agent-config —
        # collector_token. Посилання з чужого сайту (SameSite=Lax шле cookie при
        # топ-навігації) не повинно це запускати (Bug 2026-12-02).
        if p.startswith("/api/") and p != "/api/health" and self._cross_site():
            self._json({"ok": False, "error": "cross-site запит відхилено"}, code=403)
            return
        # health — без пароля: для uptime-моніторингу (жодних даних не віддає)
        if p == "/api/health":
            self._json({"ok": True, "version": APP_VERSION,
                        "uptime": int(time.time() - _START_TS)})
            return
        if p.startswith("/assets/"):
            _name = p[len("/assets/"):].split("?")[0]
            if _name in ("chart.umd.min.js", "xlsx.full.min.js"):
                _fp = os.path.join(str(_ASSETS_DIR), _name)
                try:
                    with open(_fp, "rb") as _fh:
                        _data = _fh.read()
                    self._send(200, "application/javascript; charset=utf-8", _data,
                               extra={"Cache-Control": "public, max-age=86400"})
                except OSError:
                    self._send(404, "text/plain", b"404")
                return
            # Статичні ресурси дашборда: assets/web/{index.html?,app.css,*.js}.
            # Лише ця тека, лише .js/.css — реальний шлях перевіряємо після realpath.
            if _name.startswith("web/"):
                _base = os.path.realpath(os.path.join(str(_ASSETS_DIR), "web"))
                _fp = os.path.realpath(os.path.join(str(_ASSETS_DIR), _name))
                if _fp.startswith(_base + os.sep) and _fp.lower().endswith((".js", ".css")):
                    try:
                        with open(_fp, "rb") as _fh:
                            _data = _fh.read()
                        _ct = ("text/css; charset=utf-8" if _fp.lower().endswith(".css")
                               else "application/javascript; charset=utf-8")
                        self._send(200, _ct, _data,
                                   extra={"Cache-Control": "public, max-age=300"})
                    except OSError:
                        self._send(404, "text/plain", b"404")
                    return
            self._send(404, "text/plain", b"404")
            return

        if p in ("/api/license/register", "/api/license/release",
                 "/api/auth/recovery/request", "/api/auth/recovery/confirm"):
            pass  # public endpoints: public, protected by the key signature
        elif (p in ("/manifest.json", "/favicon.ico", "/favicon-32.png",
                  "/apple-touch-icon.png", "/sw.js", "/icon.svg", "/icon.png", "/ledger.svg")
                or p.lstrip("/") in _ICON_ALIASES or p.lstrip("/") in _ICON_VERSIONED
                or p.split("?")[0].lstrip("/") in _ICONS_B64
                or p.startswith("/logo/") or p.startswith("/assets/") or p.startswith("/app-icon")):
            pass  # публічні статичні файли (без них PWA/іконки ламаються)
        elif (AUTH_MODE != "off"
                and (p.startswith("/api/taobao")
                     or p in ("/api/secrets/request", "/api/secrets/status"))
                and "X-GT-TOKEN" in self.headers and self._collector_ok()):
            pass  # колектор з валідним токеном
        elif (p.startswith("/admin") or p == "/join" or p.startswith("/hosting")
              or p == "/pricing"
              or p in ("/docs/cookie-block-ua.html", "/docs/cookie-block-ru.html",
                       "/docs/cookie-block.png", "/docs/DEMO.html")
              or p.startswith("/docs/demo/")
              or p == "/demo"
              or p.startswith("/app-icon") or p.startswith("/assets/") or p == "/manifest.json"
              or p in _ICON_ALIASES):
            pass  # admin token / public icons and manifest
        elif AUTH_MODE != "off" and not self._device_ok() and self._rate_limited():
            self._send(429, "text/plain", b"429 Too Many Requests")
            return
        elif AUTH_MODE != "off" and not self._device_ok() and not self._basic_ok_quiet():
            if (self.headers.get("Authorization") or "").strip():
                self._note_auth_fail()
                if self._rate_limited():
                    self._send(429, "text/plain", b"429 Too Many Requests")
                    return
            if p == "/login":
                self._send(200, "text/html", _login_html().encode("utf-8"),
                           extra={"Cache-Control": "no-store, max-age=0"})
                return
            if not p.startswith("/api/"):
                self._send(200, "text/html", _login_html().encode("utf-8"),
                           extra={"Cache-Control": "no-store, max-age=0"})
                return
            # API без входу → 401 (JS на сторінці входу його не викликає)
            self._send(401, "application/json", b'{"ok":false,"error":"auth required"}')
            return
        if not self._require_auth():
            return
        if not self._role_gate():
            return
        if p == "/":
            token = self._cookie("gt_csrf")
            if not token or not self._csrf_token_ok(token):
                token = _csrf_token()
            cookie = f"gt_csrf={token}; Path=/; SameSite=Strict"
            if self._is_https():
                cookie += "; Secure"
            self._send(200, "text/html", Handler.html_bytes,
                       extra={"Set-Cookie": cookie, "Cache-Control": "no-store, max-age=0"})
        elif p == "/manifest.json":
            _nm, _letter, _tag = _app_brand()
            manifest = {
                "name": _nm + " — Game Account Tracker",
                "short_name": _nm,
                "description": _nm + ": deals, stock, fees and profit for game-account resale",
                "start_url": "/?source=pwa",
                "scope": "/",
                "display": "standalone",
                "background_color": "#0d1017",
                "theme_color": "#0d1017",
                "icons": [
                    {"src": "/app-icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                    {"src": "/app-icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                    {"src": "/app-icon-maskable-192-v6.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
                    {"src": "/app-icon-maskable-512-v6.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                    {"src": "/app-icon.svg", "sizes": "any", "type": "image/svg+xml"},
                ],
            }
            self._send(200, "application/json", json.dumps(manifest))
        elif p == "/sw.js":
            sw = """
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
// без кешу: локальний трекер має завжди віддавати свіжий UI
self.addEventListener('fetch', e => {});
self.addEventListener('push', e => {
  const d = e.data ? e.data.json() : {};
  e.waitUntil(self.registration.showNotification(d.title||'GameTracker', {
    body: d.body||'', icon: '/app-icon-192.png', badge: '/app-icon-32.png', vibrate: [200,100,200]
  }));
});
self.addEventListener('notificationclick', e => { e.notification.close(); clients.openWindow('/'); });
"""
            self._send(200, "application/javascript", sw)
        elif p == "/brand-icon.png":
            _f = os.path.join(str(_ASSETS_DIR), _brand_stem() + "-192.png")
            if not os.path.exists(_f):
                self._send(404, "text/plain", b"404"); return
            with open(_f, "rb") as _fh:
                _data = _fh.read()
            self._send(200, "image/png", _data, extra={"Cache-Control": "no-store"})
        elif p in ("/app-icon.svg", "/app-icon-32.png", "/app-icon-180.png",
                     "/app-icon-192.png", "/app-icon-512.png"):
            _nm, _letter, _tag = _app_brand()
            _stem = _brand_stem()
            if p == "/app-icon.svg":
                _f = os.path.join(str(_ASSETS_DIR), f"{_stem}.svg")
                _ct = "image/svg+xml"
            else:
                _sz = p.rsplit("-", 1)[1].split(".")[0]
                _f = os.path.join(str(_ASSETS_DIR), f"{_stem}-{_sz}.png")
                _ct = "image/png"
            if not os.path.exists(_f):
                _alt = os.path.join(_BASE_DIR, os.path.basename(_f))
                if os.path.exists(_alt):
                    _f = _alt
            if not os.path.exists(_f):
                self._send(404, "text/plain", b"404"); return
            with open(_f, "rb") as _fh:
                _data = _fh.read()
            self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=60"})
        elif p in ("/app-icon-maskable-192-v6.png", "/app-icon-maskable-512-v6.png"):
            _sz = "512" if "512" in p else "192"
            _mf = os.path.join(str(_ASSETS_DIR), _brand_stem() + "-maskable-" + _sz + ".png")
            try:
                with open(_mf, "rb") as _fh:
                    _data = _fh.read()
                self._send(200, "image/png", _data,
                           extra={"Cache-Control": "public, max-age=300"})
            except Exception:
                self._send(404, "text/plain", b"404")
        elif p.split("?")[0].lstrip("/") in _ICON_VERSIONED:
            _n = _ICON_VERSIONED[p.split("?")[0].lstrip("/")]
            if _n.endswith(".svg"):
                _sf = os.path.join(str(_ASSETS_DIR), _brand_stem() + ".svg")
                try:
                    with open(_sf, "rb") as _fh:
                        _data = _fh.read()
                    self._send(200, "image/svg+xml", _data,
                               extra={"Cache-Control": "public, max-age=300"})
                except Exception:
                    self._send(404, "text/plain", b"404")
            else:
                _ct, _data = _icon_bytes(_n)
                self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=300"})
        elif p.split("?")[0].lstrip("/") in _ICONS_B64 or p.split("?")[0].lstrip("/") in _ICON_ALIASES:
            _n = p.split("?")[0].lstrip("/")
            _n = _ICON_ALIASES.get(_n, _n)
            ct, data = _icon_bytes(_n)
            # короткий кеш: іконки оновлюються разом з релізом
            self._send(200, ct, data, extra={"Cache-Control": "public, max-age=300"})
        elif p == "/demo" or p.startswith("/docs/"):
            _base = os.path.realpath(str(_DOCS_DIR))
            if p == "/demo":
                _f = os.path.join(_base, "DEMO.html")
            else:
                _rel = urllib.parse.unquote(p.split("?")[0][len("/docs/"):])
                if "\x00" in _rel or _rel.startswith(("/", "\\")):
                    self._send(404, "text/plain", b"404")
                    return
                _f = os.path.realpath(os.path.join(_base, _rel))
                if _f != _base and not _f.startswith(_base + os.sep):
                    self._send(404, "text/plain", b"404")
                    return
                if os.path.splitext(_f)[1].lower() not in (".html", ".md", ".png", ".jpg", ".jpeg", ".svg", ".pdf", ".txt", ".cer"):
                    self._send(404, "text/plain", b"404")
                    return
            if not os.path.isfile(_f):
                if p == "/demo":
                    # Демо-сторінки немає в цій збірці — не віддаємо 404,
                    # а показуємо посилання на актуальні скріншоти.
                    _page = ("<!doctype html><meta charset=utf-8><title>Ledger — screenshots</title>"
                             "<body style='font:16px Manrope,system-ui;background:#0d1017;color:#e9ebf2;padding:40px'>"
                             "<h2>Скріншоти функцій</h2><p style='color:#8b95a9'>У цій збірці немає локальної демо-сторінки.</p>"
                             "<p><a style='color:#d9a05b' href='https://github.com/voidwhisperr/ledger#screenshots'>"
                             "Відкрити скріншоти на GitHub</a></p></body>")
                    self._send(200, "text/html; charset=utf-8", _page.encode("utf-8"))
                else:
                    self._send(404, "text/plain", b"404")
            else:
                with open(_f, "rb") as _fh:
                    _data = _fh.read()
                _ext = _f.lower().rsplit(".", 1)[-1] if "." in _f else ""
                _ct = {
                    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                    "svg": "image/svg+xml", "pdf": "application/pdf",
                    "md": "text/markdown; charset=utf-8", "txt": "text/plain; charset=utf-8",
                    "html": "text/html; charset=utf-8", "cer": "application/x-x509-ca-cert",
                }.get(_ext, "application/octet-stream")
                self._send(200, _ct, _data)
        elif p.startswith("/logo/") and p.endswith(".png"):
            nm = p[6:-4]
            data = _LOGOS.get(nm)
            if not data:
                self._send(404, "text/plain", b"404")
            else:
                self._send(200, "image/png", __import__("base64").b64decode(data),
                           extra={"Cache-Control": "max-age=86400"})
        elif p in ("/icon.png", "/icon.svg", "/ledger.svg"):
            if p == "/icon.png":
                _f = os.path.join(str(_ASSETS_DIR), "ledger-192.png"); _ct = "image/png"
            else:
                _f = os.path.join(str(_ASSETS_DIR), "ledger.svg"); _ct = "image/svg+xml"
            if os.path.exists(_f):
                with open(_f, "rb") as _fh:
                    _data = _fh.read()
            else:
                _data = (_LEDGER_SVG if p != "/icon.png" else b"")
            if not _data:
                self._send(404, "text/plain", b"404"); return
            self._send(200, _ct, _data, extra={"Cache-Control": "public, max-age=604800"})
        elif p == "/api/backup/run":
            # мутація через GET = CSRF без перевірки Origin → тільки POST
            self._json({"ok": False, "error": "use POST /api/backup/run"}, code=405)
        elif p == "/api/export/csv":
            what = "ed" if "what=ed" in self.path else "pl"
            rows = []
            if what == "pl":
                data = _read_json(PL_FILE, []) or []
                head = ["date", "title", "platform", "buy", "sell", "qty", "afterFee", "profit"]
                for r in (data if isinstance(data, list) else []):
                    try:
                        sell = float(r.get("sell") or 0)
                        buy = float(r.get("buy") or 0)
                        aft = r.get("afterFee")
                        exp = float(r.get("expenses") or 0)
                        pr = ((float(aft) if aft not in (None, "")
                               else round(sell * (1 - _fee_pct_of(r)) - buy, 2)) - exp)
                    except Exception:
                        sell = buy = 0
                        pr = 0
                    # CSV formula injection: title/platform/date приходять від
                    # користувача (або з імпорту) — кожну комірку екрануємо.
                    rows.append([_csv_cell(r.get("date", "")),
                                 _csv_cell(r.get("title", "")),
                                 _csv_cell(r.get("srcName") or r.get("platform") or ""),
                                 _csv_cell(r.get("buy", 0)), _csv_cell(r.get("sell", 0)),
                                 _csv_cell(r.get("qty", 1)),
                                 _csv_cell(r.get("afterFee", 0)), _csv_cell(round(pr, 2))])
            else:
                data = _read_json(ED_FILE, []) or []
                head = ["date", "title", "price", "buy", "fee", "profit", "orderId"]
                for r in (data if isinstance(data, list) else []):
                    rows.append([_csv_cell(r.get("date", "")), _csv_cell(r.get("title", "")),
                                 r.get("price", 0), r.get("buy", 0), r.get("fee", 0),
                                 r.get("profit", 0), _csv_cell(r.get("orderId", ""))])
            buf = io.StringIO()
            w = csv.writer(buf, delimiter=";")
            w.writerow(head)
            w.writerows(rows)
            self._send(200, "text/csv",
                       ("\ufeff" + buf.getvalue()).encode("utf-8"),
                       extra={"Content-Disposition":
                              'attachment; filename="tracker_%s_%s.csv"'
                              % (what, datetime.date.today())})
        elif p == "/api/offers":
            now = time.time()
            if (_offers_cache["data"] is None or now - _offers_cache["ts"] > 300
                    or "refresh=1" in self.path):
                res = my_offers()
                if res.get("ok"):
                    idx = _taobao_sup_index()
                    for o in res.get("items") or []:
                        sup = _supplier_match(o.get("title"), o.get("game")) or {}
                        o["supplier"] = sup or None
                        if sup and o.get("price"):
                            base = sup.get("median") or sup.get("min") or 0
                            o["diff_usd"] = round(o["price"] - base, 2)
                            o["diff_x"] = round(o["price"] / base, 1) if base else None
                    res["supplier_games"] = len(idx)
                _offers_cache.update({"ts": now, "data": res})
            self._json(_offers_cache["data"] or {"ok": False, "error_code": "no_data",
                                                 "error": "No data"})
        elif p == "/api/inventory":
            self._json(inventory_data())
        elif p == "/api/inventory/secret":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            iid = (qs.get("id") or [""])[0]
            _inv_load()
            it = next((x for x in _inventory if x.get("id") == iid), None)
            if not it:
                self._json({"ok": False, "error": "запис не знайдено"}, code=404)
                return
            if _vault_enabled():
                _audit("vault.reveal", id=iid)
            self._json({"ok": True, "id": iid, "title": it.get("title"),
                        "game": it.get("game"), "account": it.get("account") or ""})
        elif p == "/api/inventory/match":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json({"ok": True, "matches": _inv_match((qs.get("title") or [""])[0])})
        elif p == "/api/lots/export":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _src = (qs.get("source") or ["inventory"])[0]
            if _src not in ("inventory", "suppliers", "taobao"):
                _src = "inventory"
            data, n = _lots_csv((qs.get("markup") or ["30"])[0],
                                _src,
                                (qs.get("limit") or ["50"])[0],
                                (qs.get("game") or [""])[0])
            self._send(200, "text/csv", data.encode("utf-8"), extra={
                "Content-Disposition": 'attachment; filename="lots_%s.csv"' % _src})
        elif p == "/api/insights/restock":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                _d = int((qs.get("days") or ["30"])[0])
            except ValueError:
                _d = 30
            self._json(_restock_insights(_d))
        elif p == "/api/buy-list":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_buy_list((qs.get("limit") or ["20"])[0],
                                 int((qs.get("days") or ["90"])[0] or 90)))
        elif p == "/api/report":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_month_report((qs.get("month") or [""])[0]))
        elif p == "/api/report/export":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            rep = _month_report((qs.get("month") or [""])[0])
            data = _report_csv(rep, (qs.get("lang") or ["uk"])[0]).encode("utf-8")
            self._send(200, "text/csv", data, extra={
                "Content-Disposition":
                'attachment; filename="report_%s.csv"'
                % re.sub(r"[^0-9A-Za-z_-]", "", str(rep.get("month") or ""))[:20]})
        elif p == "/api/taobao/agent-config":
            _sec = _read_json(SECRETS_FILE, {}) or {}
            tok = os.environ.get("GT_COLLECTOR_TOKEN") or str(_sec.get("collector_token") or "")
            if not tok:
                tok = os.urandom(16).hex()
                _sec["collector_token"] = tok
                try:
                    _atomic_dump(SECRETS_FILE, _sec)
                except Exception:
                    pass
            host = str(self.headers.get("Host") or "localhost:8766")
            proto = str(self.headers.get("X-Forwarded-Proto") or "http").split(",")[0].strip() or "http"
            self._json({"ok": True, "server": f"{proto}://{host}", "token": tok})
        elif p == "/api/supplier_roi":
            self._json(supplier_roi())
        elif p == "/api/cashflow":
            self._json(_cashflow_data())
        elif p == "/api/analytics":
            self._json(_analytics())
        elif p == "/api/backup/export":
            # GET не має створювати секретів: інакше будь-яке посилання з чужого
            # сайту (SameSite=Lax шле cookie при топ-навігації) генерує новий
            # backup_password у .gt_secrets.json (Bug 2026-12-02).
            if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                self._json({"ok": False, "error": "cross-site запит відхилено"}, code=403)
                return
            try:
                data, _manifest = _build_backup_zip()
                _st_exp = _read_json(SETTINGS_FILE, {}) or {}
                _ext = ".zip"
                if bool(_st_exp.get("backup_encrypt", True)):
                    _pw_exp = _backup_password()
                    if not _pw_exp:
                        self._json({"ok": False, "error":
                                    "бекап-пароль ще не створено — зроби бекап у "
                                    "Налаштуваннях (експорт по GET його не створює)"}, code=409)
                        return
                    data = _encrypt_backup(data, _pw_exp)
                    _ext = ".zip.enc"
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500); return
            name = ("game_tracker_backup_%s%s"
                    % (datetime.datetime.now().strftime('%Y-%m-%d_%H%M'), locals().get("_ext", ".zip")))
            self._send(200, "application/zip", data,
                       extra={"Content-Disposition": f'attachment; filename="{name}"',
                              # явна відповідь-попередження: чутливі дані не вивезено
                              "X-Backup-Excluded":
                                  ".gt_audit.json; .gt_team.json invite tokens"})
        elif p == "/api/backup/list":
            files = sorted(os.listdir(BACKUP_DIR), reverse=True) if os.path.exists(BACKUP_DIR) else []
            self._json({"ok": True, "files": files[:15]})
        elif p == "/api/pl":
            try:
                data = _read_json_strict(PL_FILE, [])
            except Exception as e:
                _log_error("read " + PL_FILE, e)
                _quarantine(PL_FILE)
                self._json({"ok": False,
                            "error": "Файл P&L пошкоджено — його збережено як .corrupt, "
                                     "дані не перезаписані. Відновіть з gt_backups.",
                            "purchases": [], "corrupt": True}, code=500)
                return
            if not isinstance(data, list):
                self._json({"ok": False, "error": "P&L має бути списком", "purchases": []},
                           code=500)
                return
            self._json({"ok": True, "purchases": data, "rev": _file_rev(PL_FILE)})
        elif p == "/api/eldorado":
            try:
                data = _read_json_strict(ED_FILE, [])
            except Exception as e:
                _log_error("read " + ED_FILE, e)
                _quarantine(ED_FILE)
                self._json({"ok": False, "sales": [], "corrupt": True,
                            "error": "Файл ELDORADO пошкоджено — збережено як .corrupt"}, code=500)
                return
            sales = data if isinstance(data, list) else []
            # нові — зверху (історичний імпорт ішов у зворотному порядку)
            sales = sorted(sales, key=lambda r: (str(r.get("date") or ""),
                                                 str(r.get("id") or "")), reverse=True)
            self._json({"ok": True, "sales": sales, "rev": _file_rev(ED_FILE)})
        elif p == "/api/update/check":
            try:
                req = urllib.request.Request(
                    "https://api.github.com/repos/voidwhisperr/ledger/releases/latest",
                    headers={"User-Agent": "Ledger-update-check",
                             "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    rel = json.loads(r.read().decode("utf-8", "replace"))
                self._json({"ok": True, "current": APP_VERSION,
                            "latest": rel.get("tag_name") or "",
                            "name": rel.get("name") or "",
                            "url": rel.get("html_url") or "",
                            "body": rel.get("body") or "",
                            "published_at": rel.get("published_at") or ""})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:300]}, code=502)
        elif p == "/api/audit":
            rows = _read_json(AUDIT_FILE, []) or []
            if not isinstance(rows, list):
                rows = []
            self._json({"ok": True, "rows": list(reversed(rows[-200:]))})
        elif p == "/api/2fa/status":
            self._json({"ok": True, "enabled": _totp_enabled(),
                        "available": AUTH_MODE != "off"})
        elif p == "/join":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _token = (qs.get("token") or [""])[0]
            d = _team_load()
            inv = next((x for x in d["invites"]
                        if x.get("token") == _token and not x.get("used_at")), None)
            if inv and int(inv.get("expires") or 0) and int(inv["expires"]) < int(time.time()):
                inv = None
            if not inv:
                self._send(400, "text/html; charset=utf-8",
                           b"<h3>Invite is invalid or already used</h3>")
            else:
                mid = os.urandom(8).hex()
                role = inv.get("role") if inv.get("role") in ("manager", "viewer") else "viewer"
                d["members"].append({"id": mid, "name": str(inv.get("name") or "Team member")[:60],
                                     "role": role, "created": int(time.time()),
                                     "last_seen": int(time.time()), "active": True})
                inv["used_at"] = int(time.time())
                inv["used_by"] = mid
                _team_save(d)
                cookie = ("gt_member=" + _team_cookie_for(mid) +
                          "; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax")
                if self._is_https():
                    cookie += "; Secure"
                _audit("team.join", member=mid, role=role)
                self._send(302, "text/html", b"", extra={"Location": "/", "Set-Cookie": cookie})
        elif p in _ADMIN_ACTION_PATHS:
            # State-changing admin/hosting endpoints are POST-only (cookie+CSRF).
            self._send(405, "text/plain", b"405 Method Not Allowed - use POST",
                       extra={"Allow": "POST"})
        elif p == "/pricing":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _lang = (qs.get("lang") or [""])[0] or str((_read_json(SETTINGS_FILE, {}) or {}).get("lang") or "uk")
            self._send(200, "text/html; charset=utf-8", _pricing_page(_lang).encode("utf-8"))
        elif p == "/hosting":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _tok = (qs.get("token") or [""])[0]
            if _tok:
                if not _admin_token_ok(_tok):
                    self._send(403, "text/plain", b"403 forbidden")
                    return
                self._send_admin_cookie("/hosting")
                return
            _csrf = self._admin_cookie_raw()
            if not _csrf:
                self._send(200, "text/html; charset=utf-8",
                           _admin_login_page("/hosting").encode("utf-8"))
                return
            self._send(200, "text/html; charset=utf-8",
                       _hosting_page(_csrf).encode("utf-8"))
        elif p == "/admin":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            _tok = (qs.get("token") or [""])[0]
            if _tok:
                if not _admin_token_ok(_tok):
                    self._send(403, "text/plain", b"403 forbidden")
                    return
                self._send_admin_cookie("/admin")
                return
            _csrf = self._admin_cookie_raw()
            if not _csrf:
                self._send(200, "text/html; charset=utf-8",
                           _admin_login_page("/admin").encode("utf-8"))
                return
            self._send(200, "text/html; charset=utf-8",
                       _admin_page(_csrf).encode("utf-8"))
        elif p == "/api/team":
            if self._role() != "owner":
                self._json({"ok": False, "error": "owner only"}, code=403)
            elif not (_license_has("team") or _license_has("hosted")):
                self._json({"ok": False, "error": "team plan required"})
            else:
                d = _team_load()
                self._json({"ok": True, "members": d["members"],
                            "invites": [x for x in d["invites"] if not x.get("used_at")]})
        elif p == "/api/mobile/info":
            self._json(_mobile_info(self))
        elif p == "/api/mobile/qr":
            try:
                import qrcode
                import io as _io
                _qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
                _url = (_qs.get("url") or [""])[0]
                if not _url.startswith(("http://", "https://")) or len(_url) > 300:
                    self._json({"ok": False, "error": "bad url"}, code=400)
                else:
                    _img = qrcode.make(_url)
                    _buf = _io.BytesIO()
                    _img.save(_buf, format="PNG")
                    self._send(200, "image/png", _buf.getvalue(),
                               extra={"Cache-Control": "no-store"})
            except Exception as e:
                self._json({"ok": False, "error": "QR unavailable: " + str(e)[:120]}, code=503)
        elif p == "/api/license/status":
            _inf = _license_info()
            _pm = bool((_read_json(SETTINGS_FILE, {}) or {}).get("paid_mode")) or os.environ.get("GT_PAID") == "1"
            self._json({"ok": True, "paid": _license_paid(), "license": _inf,
                        "features": (_inf or {}).get("features") or (["hosted", "auto_orders", "taobao"] if _pm else []),
                        "plan": (_inf or {}).get("plan") or ("plus" if _pm else "free"),
                        "days_left": (_inf or {}).get("days_left")})
        elif p == "/api/settings":
            st = _read_json(SETTINGS_FILE, {}) or {}
            tg = _tg_cfg()
            rate = float(st.get("usd_uah") or 0)
            ts   = float(st.get("rate_ts") or 0)
            src  = st.get("rate_source") or ("cache" if rate else "none")
            cloud = _cloud_dir()
            g_user, g_pwd = _gmail_cfg()
            _is_owner = self._role() == "owner"
            self._json({
                "ok": True,
                "taobao_min_cny": float(st.get("taobao_min_cny") or 5),
                "digest_hour": int(st.get("digest_hour") if st.get("digest_hour") is not None else 9),
                "deal_x": float(st.get("deal_x") or 5),
                "price_targets": st.get("price_targets") or [],
                "payout_days": {**PAYOUT_DAYS_DEFAULT, **(st.get("payout_days") or {})},
                "tax_rate": float(st.get("tax_rate") if st.get("tax_rate") is not None else 5),
                "backup_hours": float(st.get("backup_hours") or 24),
                "backup_keep": int(st.get("backup_keep") or 30),
                "backup_last_ts": int(st.get("backup_last_ts") or 0),
                "backup_last_status": str(st.get("backup_last_status") or ""),
                "backup_encrypt": bool(st.get("backup_encrypt", True)),
                "backup_last_verify": str(st.get("backup_last_verify") or ""),
                "backup_last_restore_test": str(st.get("backup_last_restore_test") or ""),
                "backup_password_protected": bool((_read_json(SECRETS_FILE, {}) or {}).get("backup_password_dpapi")),
                "digest_last": str(st.get("digest_last") or ""),
                "alerts_only_my_games": bool(st.get("alerts_only_my_games", True)),
                "notify": {k: bool(st.get("notify_" + k, v))
                           for k, v in _TG_DEFAULTS.items()},
                "lang": str(st.get("lang") or "en")[:2],
                "onboarded": bool(st.get("onboarded", bool(st.get("lang") and st.get("currency")))),
                "app_name": str(st.get("app_name") or "Ledger")[:32],
                "zeusx_tier": str(st.get("zeusx_tier") or "iron")[:16],
                "fee_profiles": {
                    "funpay": round(float(st.get("fee_profiles", {}).get("funpay", PLATFORM_FEES["funpay"])), 6),
                    "eldorado": round(float(st.get("fee_profiles", {}).get("eldorado", PLATFORM_FEES["eldorado"])), 6),
                    "other": round(float(st.get("fee_profiles", {}).get("other", PLATFORM_FEES["other"])), 6),
                    "games": st.get("fee_profiles", {}).get("games", {}) or {},
                },
                "auth_enabled": AUTH_MODE != "off",
                "sup_hours": float(st.get("sup_hours") or _sup_hours()),
                "news_hours": float(st.get("news_hours") or 1),
                "scraper_limit": int(st.get("scraper_limit") or _scraper_state.get("limit") or 30),
                "scraper_keys_count": len((_read_json(SECRETS_FILE, {}) or {}).get("scraper_api_keys") or []),
                "usd_uah": rate,
                "currency": str((_read_json(SETTINGS_FILE, {}) or {}).get("currency") or "USD").upper()[:3],
                "currency_manual": bool(st.get("currency_manual")),
                "auto_add_orders": bool(st.get("auto_add_orders")),
                "vault_enabled": bool(st.get("vault_enabled")),
                "pay_usdt": st.get("pay_usdt") or "",
                "pay_binance": st.get("pay_binance") or "",
                "pay_payoneer": st.get("pay_payoneer") or "",
                "pay_tg": st.get("pay_tg") or "",
                "pay_note": st.get("pay_note") or "",
                "vault_available": _vault_available(),
                "rate_ts": ts,
                "rate_source": src,
                "cloud_dir": (st.get("cloud_dir") or "") if _is_owner else "",
                "cloud_effective": cloud if _is_owner else "",
                "cloud_exists": bool(cloud) and os.path.isdir(cloud) if _is_owner else False,
                "auth": {"mode": AUTH_MODE, "access_required": REQUIRE_ACCESS,
                         "bind": BIND},
                "https": {
                    "enabled": bool(st.get("https_enabled")),
                    "cert": st.get("https_cert", "") if _is_owner else "",
                    "key": st.get("https_key", "") if _is_owner else "",
                    "active": bool(_https_opts()),
                },
                "tg": {
                    "configured": bool(tg.get("token") and tg.get("chat_id")),
                    "has_token": bool(tg.get("token")),
                    "chat_id": tg.get("chat_id", "") if _is_owner else "",
                    "enabled": bool(tg.get("enabled")),
                    "notify_mail": bool(tg.get("notify_mail", True)),
                    "notify_price": bool(tg.get("notify_price", True)),
                    "notify_new": bool(tg.get("notify_new", True)),
                },
                "recovery_email": (str((_read_json(SECRETS_FILE, {}) or {}).get("recovery_email") or st.get("recovery_email") or "") if _is_owner else ""),
                "gmail": {
                    "configured": bool(g_user and g_pwd),
                    "user": g_user if _is_owner else ("***" if g_user else ""),
                    "has_pass": bool(g_pwd),
                    "last_check": int(_gmail_state.get("last_check") or 0),
                    "last_ok": int(_gmail_state.get("last_ok") or 0),
                    "last_error": _gmail_state.get("last_error") or "",
                    "last_found": int(_gmail_state.get("last_found") or 0),
                    "last_sent": int(_gmail_state.get("last_sent") or 0),
                    "seen": len(_gmail_state.get("seen") or []),
                    "interval": GMAIL_CHECK_INTERVAL,
                },
            })
        elif p == "/api/gmail/status":
            g_user, g_pwd = _gmail_cfg()
            self._json({
                "ok": True,
                "configured": bool(g_user and g_pwd),
                "user": g_user,
                "has_pass": bool(g_pwd),
                "last_check": int(_gmail_state.get("last_check") or 0),
                "last_ok": int(_gmail_state.get("last_ok") or 0),
                "last_error": _gmail_state.get("last_error") or "",
                "last_found": int(_gmail_state.get("last_found") or 0),
                "last_sent": int(_gmail_state.get("last_sent") or 0),
                "seen": len(_gmail_state.get("seen") or []),
                "interval": GMAIL_CHECK_INTERVAL,
            })
        elif p == "/api/rate":
            rate, ts, src = _get_rate("refresh=1" in self.path)
            self._json({"ok": bool(rate), "usd_uah": rate, "rate_ts": ts, "source": src})
        elif p == "/api/suppliers/compare":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            self._json(_compare_products((qs.get("id") or [""])[0]))
        elif p == "/api/suppliers/history":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            pid = (qs.get("id") or [""])[0]
            pr = next((x for x in _supplier_cache if x.get("id") == pid), None)
            if not pr:
                self._json({"ok": False, "error": "товар не знайдено"}, code=404)
            else:
                self._json({"ok": True, "id": pid, "title": pr.get("title"),
                            "price": pr.get("price"), "sourceName": pr.get("sourceName"),
                            "url": pr.get("url"),
                            "history": ((_supplier_seen.get(pid) or {}).get("history") or [])})
        elif p == "/api/tokens/check":
            self._json(_tokens_check())
        elif p == "/api/diag":
            _sec = _read_json(SECRETS_FILE, {}) or {}
            def fsize(path):
                try:
                    return os.path.getsize(path)
                except Exception:
                    return 0
            self._json({"ok": True, "version": APP_VERSION,
                        "uptime": int(time.time() - _START_TS),
                        "counts": {"purchases": len(_read_json(PL_FILE, []) or []),
                                   "eldorado": len(_read_json(ED_FILE, []) or []),
                                   "inventory": len(_read_json(INVENTORY_FILE, []) or []),
                                   "suppliers": len(_supplier_cache),
                                   "suppliers_configured": len(SUPPLIERS)},
                        "files_kb": {"pl": round(fsize(PL_FILE) / 1024, 1),
                                     "ed": round(fsize(ED_FILE) / 1024, 1),
                                     "inv": round(fsize(INVENTORY_FILE) / 1024, 1),
                                     "settings": round(fsize(SETTINGS_FILE) / 1024, 1)},
                        "tokens": {"funpay": bool(_sec.get("funpay_cookie")),
                                   "zeusx": bool(_sec.get("zeusx_cookie")),
                                   "gmail": bool(_sec.get("gmail_user"))},
                        "lang": (_read_json(SETTINGS_FILE, {}) or {}).get("lang", "en"),
                        "theme": "—"})
        elif p == "/api/secrets/status":
            _s = _read_json(SECRETS_FILE, {}) or {}
            self._json({"ok": True,
                        "funpay_cookie": bool(_s.get("funpay_cookie")),
                        "zeusx_cookie": bool(_s.get("zeusx_cookie")),
                        "eldorado_client_id": bool(_s.get("eldorado_client_id")),
                        "eldorado_client_secret": bool(_s.get("eldorado_client_secret"))})
        elif p == "/api/mail/queue":
            _mailq_load()
            items = [x for x in _mail_queue if (x.get("kind") or "order") == "order"][-100:]
            out = []
            for x in items:
                y = dict(x)
                if str(y.get("game") or "") in ("", "Other"):
                    g = _game_of((y.get("subject") or "") + " " + (y.get("body") or ""))
                    if g and g != "Other":
                        y["game"] = g
                out.append(y)
            self._json({"ok": True, "items": out,
                        "new": sum(1 for x in out if x.get("status") == "new")})
        elif p == "/api/taobao":
            if "agent=1" in self.path:
                # колектор на ПК смикає цей endpoint — так бачимо, що він живий
                now_ts = time.time()
                if now_ts - int(_taobao.get("agent_seen") or 0) > 10:
                    _taobao["agent_seen"] = now_ts
                    _taobao_save()
            _td = taobao_data()
            _td["games"] = _taobao_games_list()
            _td["scan_games"] = list(_taobao.get("scan_games") or [])
            _td["scan"] = list(_taobao.get("scan") or [])
            _cr = _taobao.get("cookie_request") or {}
            if _cr and time.time() - int(_cr.get("ts") or 0) < 180:
                _td["cookie_request"] = _cr
            elif _cr:
                _taobao.pop("cookie_request", None)
                _taobao_save()
            self._json(_td)
        elif p == "/api/platforms":
            self._json({"ok": True, **platforms_data(force=("refresh=1" in self.path))})
        elif p == "/api/tunnel":
            self._json({"ok": True, "url": _tunnel_url(), "log": _tunnel_log_path()})
        elif p == "/api/online":
            self._json(_online_payload())
        elif p == "/api/suppliers/status":
            st = _sup_status()
            now = time.time()
            hrs = _sup_hours()
            self._json({"ok": True, "count": len(_supplier_cache),
                "suppliers": [{"key": _k, "name": _v["name"],
                  "color": _v.get("color", ""), "emoji": _v.get("emoji", ""),
                  "count": _supplier_counts().get(_k, 0)}
                for _k, _v in SUPPLIERS.items()],
                        "last_ok": st["ts"], "last_attempt": st["attempt"],
                        "next_in": max(0, int(st["attempt"] + hrs * 3600 - now)),
                        "hours": hrs, "busy": _refresh_lock.locked(),
                        "scraper": {"used": int(_scraper_state.get("used") or 0),
                                    "limit": int(_scraper_state.get("limit") or 30),
                                    "day": _scraper_state.get("day") or "",
                                    "keys": [dict({"tail": k[-6:]}, **_scraper_quota(k),
                                                  banned=int((_scraper_state.get("keys", {})
                                                              .get(k[-6:], {}) or {}).get("until") or 0))
                                             for k in _scraper_keys()]},
                        "blocked": [k for k in SUPPLIERS if _direct_blocked(k)],
                        "news": {"checked": int(_news_state.get("checked") or 0),
                                 "last_new": int(_news_state.get("last_new") or 0),
                                 "suppliers": len(_news_state.get("by_supplier") or {})}})
        elif p == "/api/suppliers":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            def q1(k, d=""):
                v = (qs.get(k) or [d])[0]
                return v if isinstance(v, str) else d
            counts = _supplier_counts()
            if not _cmp_index and _supplier_cache:      # кеш із диска — індекс ще не збудовано
                try:
                    _build_compare_index()
                except Exception as e:
                    print(f"  ⚠ Compare index: {e}", flush=True)
            sale = sum(1 for x in _supplier_cache if x.get("isOnSale") and not x.get("gone"))
            gone_total = sum(1 for x in _supplier_cache if x.get("gone"))
            if not q1("page"):
                # legacy: повний список (для скриптів), тепер стиснутий gzip+ETag
                self._json({"products": _supplier_cache, "counts": counts,
                            "sale": sale, "gone": gone_total, "cheaper": len(_cheaper_map)})
                return
            try:
                page = max(1, int(q1("page", "1")))
                per = min(200, max(1, int(q1("per", "50"))))
            except ValueError:
                page, per = 1, 50
            q = q1("q").strip().lower()
            src = q1("src")
            only_avail = q1("avail") in ("1", "true", "on")
            show_gone = q1("gone") in ("1", "true", "on")
            only_cheaper = q1("cheaper") in ("1", "true", "on")
            items = [x for x in _supplier_cache
                     if (not src or x.get("source") == src)
                     and (bool(x.get("gone")) if show_gone else not x.get("gone"))
                     and (not only_avail or x.get("available"))
                     and (not only_cheaper or x.get("id") in _cheaper_map)
                     and (not q or q in (x.get("title") or "").lower())]
            items = _supplier_sort(items, q1("sort"))
            total = len(items)
            start = (page - 1) * per
            page_items = []
            for x in items[start:start + per]:
                y = dict(x)
                c = _cheaper_map.get(x.get("id"))
                if c:
                    y["cheaper"] = c
                page_items.append(y)
            self._json({"ok": True, "items": page_items, "total": total,
                        "page": page, "per": per, "counts": counts,
                        "sale": sale, "gone": gone_total,
                        "cheaper": len(_cheaper_map)})
        else:
            self._send(404, "text/plain", b"404")

    def do_POST(self):
        if not self._desktop_host_ok():
            return
        try:
            self._route_post()
        except Exception as e:
            _log_error("POST " + self.path, e)
            try:
                _log_error("POST " + self.path, e)
                self._json({"ok": False, "error": "internal error"}, code=500)
            except Exception:
                pass

    def _recovery_handler(self):
        import secrets as _secrets, smtplib, ssl
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        if n < 0 or n > 64 * 1024:
            self._json({"ok": False, "error": "request too large"}, code=413); return
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self._json({"ok": False, "error": "invalid JSON"}, code=400); return
        email = str(body.get("email") or "").strip().lower()[:200]
        sec = _read_json(SECRETS_FILE, {}) or {}
        configured = str(sec.get("recovery_email") or (_read_json(SETTINGS_FILE, {}) or {}).get("recovery_email") or "").strip().lower()
        if not configured:
            self._json({"ok": False, "error_code": "recovery_not_configured",
                        "error": "Recovery email is not configured"}, code=400); return
        if email != configured:
            # не розкриваємо, чи існує такий recovery-email
            self._json({"ok": True, "sent": True}); return
        ip = self._client_ip()
        now = time.time()
        if self.path.split("?")[0].endswith("/request"):
            # ліміт 3/15 хв — ТІЛЬКИ для /request; /confirm має власний лічильник
            with _RECOVERY_LOCK:
                rows = [t for t in _RECOVERY_REQUESTS.get(ip, []) if now - t < 900]
                if len(rows) >= 3:
                    self._json({"ok": False, "error_code": "too_many_requests",
                                "error": "Too many recovery requests"}, code=429); return
                rows.append(now); _RECOVERY_REQUESTS[ip] = rows
            # 8-значний код (простір 10^8) замість 6-значного: TTL 10 хв і
            # ліміти спроб ті самі, але перебір дорожчий у 100 разів.
            code = "%08d" % _secrets.randbelow(100000000)
            exp = int(now + 600)
            sig = hmac.new(_csrf_key(), ("recovery|" + email + "|" + code + "|" + str(exp)).encode("utf-8"), "sha256").hexdigest()
            _save_secrets({"recovery_code_hash": sig, "recovery_exp": exp, "recovery_tries": 0})
            user = str(sec.get("smtp_user") or sec.get("gmail_user") or configured)
            pw = str(sec.get("smtp_pass") or sec.get("gmail_pass") or "")
            try:
                msg = ("From: " + user + "\r\nTo: " + email + "\r\nSubject: Ledger recovery code\r\n\r\n"
                       + "Your Ledger recovery code: " + code + "\r\nIt expires in 10 minutes.")
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context()) as sm:
                    sm.login(user, pw)
                    sm.sendmail(user, [email], msg)
            except Exception:
                self._json({"ok": False, "error_code": "email_send_failed",
                            "error": "Failed to send the recovery email"}, code=502); return
            self._json({"ok": True, "sent": True}); return
        # confirm: окремий ліміт лише на НЕВДАЛІ спроби; валідний код ніколи
        # не блокується лічильником (раніше спільний bucket /request + tries>=5
        # «отруювали» правильний код після кількох невдалих спроб).
        code = str(body.get("code") or "").strip()[:12]
        new = str(body.get("new_password") or "")
        try:
            exp = int(sec.get("recovery_exp") or 0)
            tries = int(sec.get("recovery_tries") or 0)
        except Exception:
            exp, tries = 0, 99
        if tries >= 10:
            self._json({"ok": False, "error_code": "too_many_attempts",
                        "error": "Too many recovery attempts"}, code=429)
            return
        want = hmac.new(_csrf_key(), ("recovery|" + email + "|" + code + "|" + str(exp)).encode("utf-8"), "sha256").hexdigest()
        code_ok = (exp >= now and
                   hmac.compare_digest(want, str(sec.get("recovery_code_hash") or "")))
        if not code_ok:
            with _RECOVERY_LOCK:
                fails = [t for t in _RECOVERY_CONFIRMS.get(ip, []) if now - t < 900]
                if len(fails) >= 10:
                    self._json({"ok": False, "error_code": "too_many_attempts",
                                "error": "Too many recovery attempts"}, code=429); return
                fails.append(now); _RECOVERY_CONFIRMS[ip] = fails
            _save_secrets({"recovery_tries": tries + 1})
            self._json({"ok": False, "error_code": "invalid_code",
                        "error": "Invalid or expired code"}, code=401); return
        if len(new) < 8:
            self._json({"ok": False, "error_code": "password_too_short",
                        "error": "Password must be at least 8 characters"}, code=400); return
        with _RECOVERY_LOCK:
            _RECOVERY_CONFIRMS.pop(ip, None)
        _new_hash = _hash_password(new)
        # інвалідуємо всі старі сесії (+1 device_version + новий session_key)
        _revoke_sessions({"auth_hash": _new_hash, "auth_pass": "",
                          "totp_secret": "", "totp_enabled": False, "totp_pending": "",
                          "totp_recovery": [], "recovery_code_hash": "", "recovery_exp": 0,
                          "recovery_tries": 0})
        globals()["AUTH_HASH"] = _new_hash
        globals()["AUTH_PASS"] = ""
        globals()["AUTH_MODE"] = "basic"
        self._json({"ok": True, "reset": True})

    def _route_post(self):
        global AUTH_PASS, AUTH_HASH
        # маршрути в POST порівнюються з чистим шляхом: ?query більше не дає 404
        if "?" in self.path:
            self.path = self.path.split("?", 1)[0]
        if self.path in ("/api/auth/recovery/request", "/api/auth/recovery/confirm"):
            self._recovery_handler(); return
        # вхід/вихід — публічні (без пароля й без CSRF-токена)
        if self.path in ("/api/login", "/api/logout"):
            try:
                n = int(self.headers.get("Content-Length", 0) or 0)
            except Exception:
                n = 0
            raw = self.rfile.read(n) if 0 < n <= 64 * 1024 else b""
            try:
                body = json.loads(raw) if raw else {}
            except Exception:
                body = {}
            if self.path == "/api/logout":
                # Hapus cookie selalu; revoke global HANYA jika pemanggil punya sesi
                # yang valid. Endpoint ini publik, jadi tanpa cek ini siapa pun bisa
                # melogout semua perangkat (nuisance/DoS).
                # Глобальний відклик — лише власник. Учасник команди (viewer)
                # інакше міг викинути власника з усіх пристроїв (Bug 2026-12-02).
                _is_owner = False
                try:
                    _is_owner = (bool(self._device_ok() or self._auth_ok())
                                 and self._role() == "owner")
                except Exception:
                    _is_owner = False
                if _is_owner:
                    try:
                        _revoke_sessions()
                        _audit("auth.logout", revoke_all=True)
                    except Exception as _le:
                        print(f"  ⚠ logout revoke: {_le}", flush=True)
                self._json({"ok": True}, extra={"Set-Cookie": [
                    "gt_device=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
                    "gt_member=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"]})
                return
            if self._rate_limited():
                self._json({"ok": False, "error_code": "too_many_attempts",
                            "error": "Too many attempts - try again later"}, code=429)
                return
            pw = str((body or {}).get("password") or "")
            if not ((AUTH_PASS or AUTH_HASH) and _verify_password(pw)):
                self._note_auth_fail()
                print(f"  🔐 failed login (form) · IP {self._client_ip()}", flush=True)
                self._json({"ok": False, "error_code": "invalid_password",
                            "error": "Invalid password"}, code=401)
                return
            otp = str((body or {}).get("otp") or "").strip()
            if _totp_enabled() and not _totp_verify(otp) and not _recovery_consume(otp):
                self._note_auth_fail()
                self._json({"ok": False,
                            "error_code": "invalid_otp" if otp else "otp_required",
                            "error": "Invalid 2FA code" if otp else "Enter the 2FA code"},
                           code=401)
                return
            ip = self._client_ip()
            with Handler._auth_lock:
                Handler._auth_fails.pop(ip, None)
            cookie = ("gt_device=" + self._device_token()
                      + "; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
            if self._is_https():
                cookie += "; Secure"
            self._json({"ok": True}, extra={"Set-Cookie": cookie})
            _audit("auth.login", ip=ip)
            print(f"  🔑 device login · IP {ip}", flush=True)
            return
        _admin_p = self.path.split("?")[0]
        if _admin_p in _ADMIN_ACTION_PATHS:
            # Separate cookie session: do not fall through to dashboard CSRF.
            self._admin_action(_admin_p)
            return
        if not self._require_auth():
            return
        if not self._role_gate():
            return
        if not self._origin_ok():
            self._json({"ok": False, "error_code": "csrf_token_missing",
                        "error": "CSRF: reload the page (Ctrl+F5) - the browser did not send the token"},
                       code=403); return
        _auth_change_paths = ("/api/auth/toggle", "/api/auth/password",
                              "/api/2fa/setup", "/api/2fa/enable",
                              "/api/2fa/disable", "/api/2fa/recovery")
        if (os.environ.get("GT_ALLOW_AUTH_CHANGES") == "0"
                and self.path.split("?")[0] in _auth_change_paths):
            self._json({"ok": False,
                        "error": "auth changes are disabled on this hosted instance"},
                       code=403)
            return
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except Exception:
            n = 0
        body_limit = 60 * 1024 * 1024 if self.path in ("/api/backup/import", "/api/backup/inspect") else self.MAX_BODY
        if n < 0 or n > body_limit:
            self._json({"ok": False, "error": "request body too large"}, code=413); return
        raw_body = self.rfile.read(n) if n else b""
        if self.path == "/api/backup/inspect":
            try:
                self._json(_inspect_backup_zip(raw_body, self.headers.get("X-Backup-Password", "")))
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/import":
            try:
                self._json(_import_backup_zip(raw_body, self.headers.get("X-Backup-Password", "")))
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                _log_error("POST " + self.path, e)
                self._json({"ok": False, "error": "internal error"}, code=500)
            return
        try:
            body = json.loads(raw_body) if raw_body else {}
        except Exception as ex:
            self._json({"ok": False, "error": f"invalid JSON: {ex}"}, code=400); return
        if not isinstance(body, dict):
            self._json({"ok": False, "error": "JSON must be an object"}, code=400); return
        if self.path == "/api/auth/toggle":
            try:
                enabled = bool(body.get("enabled"))
                if not (enabled and AUTH_MODE == "off") and not self._step_up_ok(body):
                    self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403)
                    return
                st = _read_json(SETTINGS_FILE, {}) or {}
                if enabled:
                    new = str(body.get("new") or "")
                    if len(new) < 8:
                        self._json({"ok": False, "error_code": "password_too_short",
                            "error": "Password must be at least 8 characters"}, code=400)
                        return
                    _save_secrets({"auth_hash": _hash_password(new), "auth_pass": ""})
                    globals()["AUTH_HASH"] = _hash_password(new)
                    globals()["AUTH_PASS"] = ""
                    globals()["AUTH_MODE"] = "basic"
                else:
                    globals()["AUTH_MODE"] = "off"
                st["auth_enabled"] = enabled
                _atomic_dump(SETTINGS_FILE, st)
                self._json({"ok": True, "auth_enabled": enabled})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/auth/password":
            if AUTH_MODE == "off":
                self._json({"ok": False, "reason": "auth_off", "error_code": "password_disabled",
                            "error": "Password sign-in is disabled (GT_AUTH=off). Use Cloudflare Access."},
                           code=400)
                return
            old = str(body.get("old") or "")
            new = str(body.get("new") or "")
            if not _verify_password(old):
                self._json({"ok": False, "error_code": "invalid_password",
                        "error": "Invalid current password"}); return
            if _totp_enabled() and not _totp_verify(str(body.get("otp") or "")):
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401); return
            if len(new) < 8:
                self._json({"ok": False, "error_code": "password_too_short",
                        "error": "New password must be at least 8 characters"}); return
            if _verify_password(new):
                self._json({"ok": False, "error_code": "password_same",
                        "error": "New password is the same as the current one"}); return
            try:
                _new_hash = _hash_password(new)
                # ротація ключа сесії + +1 device_version: інші пристрої/вкрадені
                # cookies розлогінюються, а поточний пристрій отримує свіжий gt_device.
                _revoke_sessions({"auth_hash": _new_hash, "auth_pass": ""})
                AUTH_HASH = _new_hash
                AUTH_PASS = ""
                # поточний пристрій лишається залогіненим: _send() додасть
                # свіжий gt_device (новий device_version + session_key).
                self._device_cookie = True
                _audit("auth.password_change", revoke_other_devices=True)
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/https/save":
            try:
                with _WRITE_LOCK:
                    st = _read_json(SETTINGS_FILE, {}) or {}
                    if "enabled" in body:
                        st["https_enabled"] = bool(body.get("enabled"))
                    if "cert" in body:
                        st["https_cert"] = str(body.get("cert") or "").strip()
                    if "key" in body:
                        st["https_key"] = str(body.get("key") or "").strip()
                    _atomic_dump(SETTINGS_FILE, st)
                self._json({"ok": True, "active": bool(_https_opts()), "restart": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/https/generate":
            self._json(_https_gen())
            return
        if self.path == "/api/backup/restore":
            try:
                raw = str(body.get("file") or "")
                name = os.path.basename(raw)
                if not raw or name != raw:
                    raise ValueError("invalid file name")
                prefix_map = (
                    ("gt_pl_", PL_FILE, "pl"), ("gt_eldorado_", ED_FILE, "ed"),
                    ("gt_goal_", GOAL_FILE, "goal"),
                    ("snap_pl_", PL_FILE, "pl"), ("snap_ed_", ED_FILE, "ed"),
                    ("snap_settings_", SETTINGS_FILE, "settings"),
                    ("snap_inv_", INVENTORY_FILE, "inv"),
                    ("snap_mail_", MAIL_QUEUE_FILE, "mail"),
                )
                found = next(((t, k) for pref, t, k in prefix_map
                              if name.startswith(pref)), None)
                if not found:
                    raise ValueError("unknown backup type")
                target, kind = found
                src = os.path.join(BACKUP_DIR, name)
                if not os.path.isfile(src):
                    raise ValueError("backup not found")
                with open(src, encoding="utf-8") as f:
                    data = json.load(f)
                # страховка: копія поточного стану перед відновленням
                if os.path.exists(target):
                    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                    pref = {"pl": "gt_pl", "ed": "gt_eldorado", "goal": "gt_goal",
                            "settings": "gt_settings", "inv": "gt_inventory",
                            "mail": "gt_mail"}.get(kind, "gt_backup")
                    shutil.copy2(target, os.path.join(BACKUP_DIR, f"{pref}_before_restore_{ts}.json"))
                if kind == "pl":
                    data = _clean_pl(data)
                elif kind == "ed":
                    data = _clean_ed(data)
                elif kind == "inv":
                    data = _inv_clean(data)
                elif kind in ("goal", "settings"):
                    if not isinstance(data, dict):
                        raise ValueError("backup must be an object")
                elif kind == "mail":
                    if not isinstance(data, list):
                        raise ValueError("mail backup must be a list")
                _atomic_write(target, json.dumps(data, ensure_ascii=False, indent=2))
                self._json({"ok": True, "file": name, "kind": kind,
                            "count": len(data) if isinstance(data, list) else None})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/backup/export/encrypted":
            try:
                pw = str(body.get("password") or "")
                raw, _m = _build_backup_zip()
                enc = _encrypt_backup(raw, pw)
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
                return
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
                return
            name = "ledger_backup_%s.ledger.enc" % datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
            self._send(200, "application/octet-stream", enc,
                       extra={"Content-Disposition": f'attachment; filename="{name}"',
                              # те саме для зашифрованого експорту
                              "X-Backup-Excluded":
                                  ".gt_audit.json; .gt_team.json invite tokens"})
            return
        if self.path == "/api/backup/restore-test":
            try:
                names = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("gt_enc_") and f.endswith(".ledger.enc"))
                if not names:
                    self._json({"ok": True, "encrypted": False, "note": "немає encrypted-бекапів"}); return
                pw = _backup_password()
                if not pw:
                    self._json({"ok": False, "error": "немає пароля шифрування"}); return
                with open(os.path.join(BACKUP_DIR, names[-1]), "rb") as f:
                    data = f.read()
                v = _restore_test_backup(data, pw)
                v["encrypted"] = True; v["file"] = names[-1]
                self._json(v)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/verify":
            try:
                names = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("gt_enc_") and f.endswith(".ledger.enc"))
                if not names:
                    self._json({"ok": True, "encrypted": False, "note": "немає encrypted-бекапів"}); return
                pw = _backup_password()
                if not pw:
                    self._json({"ok": False, "error": "немає пароля шифрування"}); return
                with open(os.path.join(BACKUP_DIR, names[-1]), "rb") as f:
                    data = f.read()
                v = _verify_backup_zip(data, pw)
                v["encrypted"] = True
                v["file"] = names[-1]
                self._json(v)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
        if self.path == "/api/backup/encrypt":
            try:
                enable = bool(body.get("enabled"))
                pw = str(body.get("password") or "")
                with _WRITE_LOCK:
                    st = _read_json(SETTINGS_FILE, {}) or {}
                    st["backup_encrypt"] = enable
                    _atomic_dump(SETTINGS_FILE, st)
                    sec = _read_json(SECRETS_FILE, {}) or {}
                    if enable and pw:
                        protected = _dpapi_protect(pw)
                        if protected:
                            sec["backup_password_dpapi"] = protected
                            sec.pop("backup_password", None)
                        else:
                            sec["backup_password"] = pw
                            sec.pop("backup_password_dpapi", None)
                    elif not enable:
                        sec.pop("backup_password", None)
                        sec.pop("backup_password_dpapi", None)
                    _atomic_dump(SECRETS_FILE, sec)
                self._json({"ok": True, "enabled": enable,
                            "has_password": bool(os.environ.get("GT_BACKUP_PASSWORD") or pw),
                            "protected": bool(_dpapi_protect(pw)) if (enable and pw) else False})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/backup/run":
            res = do_backup()
            files = sorted(os.listdir(BACKUP_DIR)) if os.path.exists(BACKUP_DIR) else []
            self._json({"ok": True, "files": files[-10:], "cloud": res.get("cloud")})
            return
        if self.path == "/api/logout/all":
            if self._role() != "owner":
                self._json({"ok": False, "error": "лише власник може скинути всі сесії"}, code=403)
                return
            _revoke_sessions()
            _audit("auth.logout_all")
            self._json({"ok": True}, extra={"Set-Cookie":
                       "gt_device=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"})
            return
        if self.path == "/api/2fa/setup":
            if not self._step_up_ok(body):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            if AUTH_MODE == "off":
                self._json({"ok": False, "error_code": "enable_password_first",
                            "error": "Enable a login password first"}, code=400)
                return
            secret = _totp_new_secret()
            _save_secrets({"totp_pending": secret})
            _audit("2fa.setup")
            self._json({"ok": True, "secret": secret, "uri": _totp_uri(secret)})
            return
        if self.path == "/api/2fa/enable":
            if not self._step_up_ok(body):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            secret = str((_read_json(SECRETS_FILE, {}) or {}).get("totp_pending") or "")
            if not secret:
                self._json({"ok": False, "error_code": "setup_secret_first",
                            "error": "Generate the 2FA secret first"}, code=400)
                return
            if not _totp_verify_secret(secret, body.get("code")):
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401)
                return
            _save_secrets({"totp_secret": secret, "totp_enabled": True, "totp_pending": ""})
            _revoke_sessions()
            self._device_cookie = True
            codes = _recovery_generate()
            _audit("2fa.enabled")
            self._json({"ok": True, "enabled": True, "recovery": codes})
            return
        if self.path == "/api/2fa/recovery":
            if not self._step_up_ok(body, otp_key="code"):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            if not _totp_enabled() or not _totp_verify(body.get("code")):
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401)
                return
            codes = _recovery_generate()
            _audit("2fa.recovery")
            self._json({"ok": True, "recovery": codes})
            return
        if self.path == "/api/2fa/disable":
            if not self._step_up_ok(body, otp_key="code"):
                self._json({"ok": False, "error_code": "step_up_required",
                            "error": "Current password and 2FA code required"}, code=403); return
            if _totp_enabled() and not _totp_verify(body.get("code")):
                self._json({"ok": False, "error_code": "invalid_otp",
                            "error": "Invalid 2FA code"}, code=401)
                return
            _save_secrets({"totp_secret": "", "totp_enabled": False, "totp_pending": "", "totp_recovery": []})
            _audit("2fa.disabled")
            self._json({"ok": True, "enabled": False})
            return
        if self.path == "/api/license/activate":
            try:
                # read-check-write під локом: інакше два одночасні activate
                # одного ключа могли обидва пройти перевірку "not bound" (TOCTOU).
                with _LICENSE_LOCK:
                    _key = str(body.get("code") or "").strip()
                    _iid = _instance_id()
                    if _license_server_mode() or _license_server_url() == "local":
                        _res = _license_register_local(_key, _iid)
                    else:
                        _res = _license_register_remote(_key, _iid)
                    if not _res.get("ok"):
                        raise ValueError(_res.get("error") or "activation failed")
                    _bound = _res["license"]["code"]
                    _inf = lic.verify(_bound, _iid) if lic else None
                    if not _inf:
                        raise ValueError("license server returned an invalid token")
                    _license_store(_bound, _key)
                try:
                    Handler.html_bytes = _render_html().encode("utf-8")
                except Exception:
                    pass
                _audit("license.activate", plan=_inf.get("plan"), exp=_inf.get("exp"),
                       instance=_iid[:8], features=",".join(_inf.get("features") or []))
                self._json({"ok": True, "license": _inf, "paid": _license_paid()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/license/deactivate":
            try:
                _claim = _license_claim()
                _iid = _instance_id()
                if _claim:
                    try:
                        if _license_server_mode() or _license_server_url() == "local":
                            _license_release_local(_claim, _iid)
                        else:
                            _license_release_remote(_claim, _iid)
                    except Exception as _re:
                        print(f"  ⚠ license release: {_re}", flush=True)
                if lic:
                    lic.clear(_BASE_DIR)
                try:
                    Handler.html_bytes = _render_html().encode("utf-8")
                except Exception:
                    pass
                _audit("license.deactivate")
                self._json({"ok": True, "paid": _license_paid()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path in ("/api/license/register", "/api/license/release"):
            try:
                if not _license_server_mode():
                    self._json({"ok": False, "error": "not a license server"}, code=404)
                    return
                _key = str(body.get("key") or body.get("code") or "").strip()
                _iid = str(body.get("instance_id") or "").strip()[:64]
                if not _key or not _iid:
                    self._json({"ok": False, "error": "key and instance_id required"}, code=400)
                    return
                if self.path.endswith("/register"):
                    _res = _license_register_local(_key, _iid)
                else:
                    _res = _license_release_local(_key, _iid)
                self._json(_res)
            except ValueError as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=409)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=500)
            return
        if self.path in ("/api/license/admin/list", "/api/license/admin/revoke"):
            try:
                if not hmac.compare_digest((self.headers.get("X-Admin-Token") or "").strip(),
                                           _license_admin_token()):
                    self._json({"ok": False, "error": "admin token required"}, code=401)
                    return
                _d = _lic_registry()
                if self.path.endswith("/revoke"):
                    _kid = str(body.get("key_id") or _key_id(body.get("key") or ""))
                    _rec = _d["keys"].get(_kid)
                    if not _rec:
                        self._json({"ok": False, "error": "key not found"}, code=404)
                        return
                    _rec["revoked"] = True
                    _rec["instance"] = ""
                    _lic_registry_save(_d)
                    _audit("license.revoke", key_id=_kid)
                    self._json({"ok": True, "revoked": _kid})
                    return
                _rows = [dict(k=v, key_id=k) for k, v in _d["keys"].items()]
                _rows.sort(key=lambda x: x.get("activated_at") or 0, reverse=True)
                self._json({"ok": True, "count": len(_rows), "keys": _rows,
                            "admin_token_hint": ""})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=500)
            return
        if self.path in ("/api/team/invite", "/api/team/remove", "/api/team/revoke"):
            try:
                if self._role() != "owner":
                    self._json({"ok": False, "error": "owner only"}, code=403)
                    return
                if not (_license_has("team") or _license_has("hosted")):
                    self._json({"ok": False, "error": "team plan required"}, code=402)
                    return
                d = _team_load()
                if self.path.endswith("/invite"):
                    _role = str(body.get("role") or "viewer")
                    _role = _role if _role in ("manager", "viewer") else "viewer"
                    _name = str(body.get("name") or "Team member")[:60]
                    _days = max(1, min(365, int(body.get("days") or 30)))
                    _tok = os.urandom(16).hex()
                    d["invites"].append({"token": _tok, "role": _role, "name": _name,
                                         "created": int(time.time()),
                                         "expires": int(time.time()) + _days * 86400})
                    _team_save(d)
                    _host = (self.headers.get("Host") or "127.0.0.1:8766").strip()
                    _scheme = "https" if self._is_https() else "http"
                    _link = "%s://%s/join?token=%s" % (_scheme, _host, _tok)
                    _audit("team.invite", role=_role, name=_name)
                    self._json({"ok": True, "link": _link, "token": _tok, "role": _role})
                elif self.path.endswith("/remove"):
                    _mid = str(body.get("id") or "")
                    for m in d["members"]:
                        if m.get("id") == _mid:
                            m["active"] = False
                    _team_save(d)
                    _audit("team.remove", member=_mid)
                    self._json({"ok": True})
                else:
                    _tok = str(body.get("token") or "")
                    for inv in d["invites"]:
                        if inv.get("token") == _tok:
                            inv["used_at"] = int(time.time())
                    _team_save(d)
                    _audit("team.revoke_invite", token=_tok[:8])
                    self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/online/config":
            try:
                _key = str(body.get("platform") or "").lower()
                if _key not in ("zeusx", "funpay", "eldorado"):
                    self._json({"ok": False, "error_code": "unknown_platform",
                                "error": "Unknown platform"}, code=400)
                    return
                _st = _read_json(SETTINGS_FILE, {}) or {}
                _ko = _st.get("keep_online") or {}
                _ko[_key] = {
                    "enabled": bool(body.get("enabled")),
                    "start": str(body.get("start") or "")[:5],
                    "end": str(body.get("end") or "")[:5],
                    "tz": int(body.get("tz") if body.get("tz") is not None else 120),
                }
                _st["keep_online"] = _ko
                with _WRITE_LOCK:
                    _atomic_dump(SETTINGS_FILE, _st)
                threading.Thread(target=_online_check_once,
                                 kwargs={"force": True}, daemon=True).start()
                self._json({"ok": True, "online": _online_payload()})
            except Exception as e:
                self._json({"ok": False, "error_code": "bad_request",
                            "error": str(e)[:200]}, code=400)
            return
        if self.path == "/api/settings/save":
            try:
                _SENSITIVE = ("cloud_dir", "https_cert", "https_key", "data_dir", "backup_dir", "license_private")
                if self._role() != "owner" and any(k in body for k in _SENSITIVE):
                    self._json({"ok": False, "error": "лише власник може змінювати шляхи/сертифікати"}, code=403)
                    return
                usd = body.get("usd_uah")
                cloud_dir = body.get("cloud_dir")
                with _WRITE_LOCK:
                    st = _read_json(SETTINGS_FILE, {}) or {}
                    if "sup_hours" in body:
                        st["sup_hours"] = max(1, min(48, _fnum(body.get("sup_hours"), "sup_hours", 1, 48)))
                    if "news_hours" in body:
                        st["news_hours"] = max(0.25, min(24, _fnum(body.get("news_hours"), "news_hours", 0.25, 24)))
                    if "digest_hour" in body:
                        st["digest_hour"] = int(_fnum(body.get("digest_hour"), "digest_hour", 0, 23))
                    if "onboarded" in body:
                        st["onboarded"] = bool(body.get("onboarded"))
                    if "auto_add_orders" in body:
                        st["auto_add_orders"] = bool(body.get("auto_add_orders"))
                    if "recovery_email" in body:
                        _rem = str(body.get("recovery_email") or "").strip().lower()[:200]
                        if _rem and ("@" not in _rem or "." not in _rem.split("@")[-1]):
                            self._json({"ok": False, "error": "invalid recovery email"}, code=400); return
                        st["recovery_email"] = _rem
                        _save_secrets({"recovery_email": _rem})
                    for _pk in ("pay_usdt", "pay_binance", "pay_payoneer", "pay_tg", "pay_note"):
                        if _pk in body:
                            st[_pk] = str(body.get(_pk) or "").strip()[:300]
                    if "vault_enabled" in body:
                        _want_vault = bool(body.get("vault_enabled"))
                        st["vault_enabled"] = bool(_want_vault and _vault_available())
                        globals()["_vault_changed"] = True
                    if "currency" in body:
                        _c = str(body.get("currency") or "USD").upper()[:3]
                        if _c.isalpha():
                            if _c != str(st.get("currency") or "").upper()[:3]:
                                st["rate_ts"] = 0   # курс іншої валюти не використовувати
                            st["currency"] = _c
                    if "currency_manual" in body:
                        st["currency_manual"] = bool(body.get("currency_manual"))
                    if "app_name" in body:
                        st["app_name"] = (str(body.get("app_name") or "").strip()[:32] or "Ledger")
                    if "zeusx_tier" in body:
                        _zt = str(body.get("zeusx_tier") or "iron").lower()[:16]
                        st["zeusx_tier"] = _zt if _zt in {t["id"] for t in ZEUSX_TIERS} else "iron"
                    if isinstance(body.get("fee_profiles"), dict):
                        _fp = body["fee_profiles"]
                        _clean = {}
                        for _k in ("funpay", "eldorado", "other"):
                            try:
                                _v = float(_fp.get(_k))
                                if 0.0 <= _v <= 1.0:
                                    _clean[_k] = round(_v, 6)
                            except (TypeError, ValueError):
                                pass
                        _games = {}
                        if isinstance(_fp.get("games"), dict):
                            for _g, _pv in list(_fp["games"].items())[:200]:
                                if not isinstance(_pv, dict):
                                    continue
                                _row = {}
                                for _pk in ("funpay", "eldorado", "other"):
                                    try:
                                        _v = float(_pv.get(_pk))
                                        if 0.0 <= _v <= 1.0:
                                            _row[_pk] = round(_v, 6)
                                    except (TypeError, ValueError):
                                        pass
                                if _row:
                                    _games[str(_g)[:80]] = _row
                        if _clean:
                            st["fee_profiles"] = {**_clean, "games": _games}
                            _apply_fee_profiles(st)
                    if "lang" in body:
                        _l = str(body.get("lang")).lower()
                        st["lang"] = "en" if _l.startswith("en") else ("ru" if _l.startswith("ru") else "uk")
                    if isinstance(body.get("notify"), dict):
                        for _k, _v in body["notify"].items():
                            if _k in _TG_DEFAULTS:
                                st["notify_" + _k] = bool(_v)
                    if "taobao_min_cny" in body:
                        st["taobao_min_cny"] = round(_fnum(body.get("taobao_min_cny"), "taobao_min_cny", 0, 10000), 2)
                    if "deal_x" in body:
                        st["deal_x"] = round(_fnum(body.get("deal_x"), "deal_x", 1, 100), 1)
                    if "backup_hours" in body:
                        st["backup_hours"] = round(max(1, min(168, _fnum(body.get("backup_hours"), "backup_hours", 1, 168, 24))), 1)
                    if "backup_keep" in body:
                        st["backup_keep"] = int(max(1, min(365, _fnum(body.get("backup_keep"), "backup_keep", 1, 365, 30))))
                    if "tax_rate" in body:
                        st["tax_rate"] = round(max(0, min(50, _fnum(body.get("tax_rate"), "tax_rate", 0, 50, 5))), 2)
                    if isinstance(body.get("payout_days"), dict):
                        pd = {}
                        for k in PAYOUT_DAYS_DEFAULT:
                            try:
                                pd[k] = max(0, min(90, int(body["payout_days"].get(k, PAYOUT_DAYS_DEFAULT[k]))))
                            except (TypeError, ValueError):
                                pd[k] = PAYOUT_DAYS_DEFAULT[k]
                        st["payout_days"] = pd
                    if isinstance(body.get("price_targets"), list):
                        old_last = {str(t.get("q")): t.get("last") for t in (st.get("price_targets") or [])
                                    if isinstance(t, dict)}
                        clean = []
                        for item in body["price_targets"][:50]:
                            if not isinstance(item, dict):
                                continue
                            q = str(item.get("q") or "").strip()[:80]
                            try:
                                mx = round(float(item.get("max") or 0), 2)
                            except (TypeError, ValueError):
                                continue
                            if q and mx > 0:
                                clean.append({"q": q, "max": mx, "last": old_last.get(q, "")})
                        st["price_targets"] = clean
                    if "scraper_limit" in body:
                        st["scraper_limit"] = int(_fnum(body.get("scraper_limit"), "scraper_limit", 1, 5000))
                    if "usd_uah" in body:
                        r = _fnum(usd, "usd_uah", 0, 1e6)
                        st["usd_uah"] = round(r, 4)
                        st["rate_ts"] = time.time() if r else 0
                        st["rate_source"] = "manual" if r else "none"
                    if "cloud_dir" in body:
                        _cd = str(cloud_dir or "").strip()[:500]
                        if _cd:
                            _bad = False
                            if ".." in _cd or not os.path.isabs(_cd):
                                _bad = True
                            else:
                                _norm = os.path.normpath(_cd)
                                for _pfx in ("/etc", "/root", "/usr", "/bin", "/sbin", "/boot",
                                             "/dev", "/proc", "/sys", "/lib", "/var/run"):
                                    if _norm == _pfx or _norm.startswith(_pfx + "/"):
                                        _bad = True
                                        break
                            if _bad:
                                self._json({"ok": False, "error": "неприпустимий cloud_dir"}, code=400)
                                return
                        st["cloud_dir"] = _cd
                    _atomic_dump(SETTINGS_FILE, st)
                    if globals().pop("_vault_changed", False):
                        try:
                            _inv_load()
                            _inv_save()
                        except Exception as _ve:
                            print(f"  ⚠ Vault migrate: {_ve}", flush=True)
                    _audit("settings.save", keys=",".join(sorted(str(k) for k in body.keys()))[:400])
                self._json({"ok": True, "cloud_effective": _cloud_dir()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/rate/refresh":
            rate, ts, src = _get_rate(True)
            self._json({"ok": bool(rate), "usd_uah": rate, "rate_ts": ts, "source": src})
            return
        if self.path == "/api/tg/save":
            try:
                cfg = _tg_cfg()
                if body.get("clear"):
                    cfg["token"] = ""
                    cfg["chat_id"] = ""
                    cfg["enabled"] = False
                    _atomic_dump(TG_FILE, cfg)
                    self._json({"ok": True, "configured": False, "cleared": True})
                    return
                token = str(body.get("token") or "").strip()
                if token:
                    cfg["token"] = token          # порожнє поле = не змінювати токен
                if "chat_id" in body:
                    cfg["chat_id"] = str(body.get("chat_id") or "").strip()
                for k in ("enabled", "notify_mail", "notify_price", "notify_new"):
                    if k in body:
                        cfg[k] = bool(body.get(k))
                _atomic_dump(TG_FILE, cfg)
                self._json({"ok": True,
                            "configured": bool(cfg.get("token") and cfg.get("chat_id"))})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
            return
        if self.path == "/api/tg/test":
            self._json(_tg_send("🎮 <b>Game Tracker</b>\nТестове сповіщення — все працює!", force=True))
            return
        if self.path == "/api/gmail/save":
            try:
                if body.get("clear"):
                    _save_secrets({"gmail_user": "", "gmail_pass": ""})
                    self._json({"ok": True, "configured": False, "cleared": True})
                    return
                user = str(body.get("user") or "").strip()
                pwd  = "".join(str(body.get("password") or "").split())
                if user and ("@" not in user or " " in user):
                    self._json({"ok": False, "error_code": "gmail_invalid_address",
                                "error": "Invalid Gmail address"}, code=400); return
                if not user and not pwd:
                    self._json({"ok": False, "error_code": "gmail_nothing_to_save",
                                "error": "Nothing to save"}, code=400); return
                old_user, old_pwd = _gmail_cfg()
                cand_user = user or old_user
                cand_pwd  = pwd or old_pwd
                if not cand_user or not cand_pwd:
                    self._json({"ok": False, "error_code": "gmail_credentials_required",
                                "error": "Enter both the address and the 16-character App Password"},
                               code=400)
                    return
                # перевіряємо кандидата ДО запису, щоб не зберігати «мертвий» пароль
                test = _gmail_login_test(cand_user, cand_pwd)
                if not test.get("ok"):
                    self._json({"ok": False, "test": test, "error_code": "gmail_login_failed",
                                "error": test.get("error") or "Gmail did not connect"},
                               code=400)
                    return
                updates = {}
                if user:
                    updates["gmail_user"] = user
                if pwd:
                    updates["gmail_pass"] = pwd
                _save_secrets(updates)
                self._json({"ok": True, "test": test,
                            "configured": _gmail_configured(), "error": None})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/gmail/test":
            self._json(_gmail_login_test())
            return
        if self.path == "/api/gmail/check":
            self._json(check_gmail())
            return
        if self.path == "/api/suppliers/news":
            self._json({"ok": True, **news_check(force=True)})
            return
        if self.path == "/api/suppliers/refresh":
            if _refresh_lock.locked():
                self._json({"ok": False, "error": "оновлення вже виконується"}, code=409)
                return
            threading.Thread(target=_refresh_suppliers,
                             kwargs={"reason": "manual"}, daemon=True).start()
            self._json({"ok": True, "started": True})
            return
        if self.path == "/api/platforms/refresh":
            self._json({"ok": True, **platforms_data(force=True)})
            return
        if self.path == "/api/taobao/games":
            try:
                act = str((body or {}).get("action") or "add")
                name = str((body or {}).get("name") or "").strip()[:60]
                query = str((body or {}).get("query") or "").strip()[:120]
                cur = _taobao_custom_games()
                if act == "add":
                    if not name or not query:
                        self._json({"ok": False, "error": "потрібні name і query"}, code=400)
                        return
                    cur = [x for x in cur if str((x or {}).get("name") or "") != name]
                    cur.append({"name": name, "query": query})
                elif act in ("remove", "delete"):
                    cur = [x for x in cur if str((x or {}).get("name") or "") != name]
                else:
                    self._json({"ok": False, "error": "невідома дія"}, code=400)
                    return
                _atomic_dump(GAMES_FILE, cur)
                self._json({"ok": True, "games": _taobao_games_list()})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]}, code=500)
            return
        if self.path == "/api/taobao/request":
            now = time.time()
            last = int(_taobao.get("last_run") or 0)
            left = int(last + TAOBAO_COOLDOWN - now)
            if left > 0 and not body.get("force"):
                self._json({"ok": False, "error": "зарано", "next_in": left,
                            "message": "наступний збір через %d хв" % (left // 60)},
                           code=429)
                return
            _sel = body.get("games")
            _scan, _used = _taobao_scan(_sel if isinstance(_sel, list) else None)
            _taobao["scan"] = _scan
            _taobao["scan_games"] = _used
            _taobao["request"] = int(now)
            _taobao_save()
            seen = int(_taobao.get("agent_seen") or 0)
            online = bool(seen and (now - seen) < 45)
            if online:
                msg = "запит надіслано (%d категорій, %d ігор) — агент онлайн, почне за ~20 с" % (len(_scan), len(_used))
            else:
                msg = ("⚠ агент не підключений (немає звʼязку). "
                       "Запустіть taobao_agent.bat і натисніть ще раз")
            self._json({"ok": True, "queued": True, "agent_online": online,
                        "agent_ago": (int(now - seen) if seen else None),
                        "message": msg})
            return
        if self.path == "/api/import/csv":
            try:
                import csv as _csv, io as _io
                raw = str(body.get("csv") or "")
                if not raw.strip():
                    self._json({"ok": False, "error": "порожній файл"}, code=400)
                    return
                rows = list(_csv.DictReader(_io.StringIO(raw)))
                cur = _read_json(PL_FILE, []) or []
                added, skipped, errs = 0, 0, []
                alias = {"date": ("date", "дата", "день"),
                         "title": ("title", "назва", "название", "name", "гра", "игра"),
                         "buy": ("buy", "купів", "купил", "закупка", "cost"),
                         "sell": ("sell", "продав", "продал", "price", "ціна", "цена"),
                         "platform": ("platform", "платформа", "src", "канал"),
                         "feePct": ("feepct", "fee_pct", "fee%", "fee", "комісія", "комиссия", "ставка"),
                         "afterFee": ("afterfee", "after_fee", "після комісії", "после комиссии")}
                def pick(row, key):
                    for k, v in row.items():
                        if not k:
                            continue
                        if str(k).strip().lower() in alias[key]:
                            return (v or "").strip()
                    return ""
                for i, row in enumerate(rows, start=2):
                    try:
                        d_ = pick(row, "date").replace(".", "-").replace("/", "-")
                        parts = [x for x in d_.split("-") if x]
                        if len(parts) == 3 and len(parts[0]) <= 2:
                            d_ = "%s-%02d-%02d" % (parts[2], int(parts[1]), int(parts[0]))
                        if not _is_date(d_):
                            skipped += 1
                            continue
                        buy = float(str(pick(row, "buy")).replace(",", ".").replace("$", "") or 0)
                        sell = float(str(pick(row, "sell")).replace(",", ".").replace("$", "") or 0)
                        if sell <= 0 and buy <= 0:
                            skipped += 1
                            continue
                        plat_raw = pick(row, "platform").lower()
                        plat = ("zeusx" if "zeus" in plat_raw else
                                "funpay" if "fun" in plat_raw else
                                "eldorado" if "eld" in plat_raw or "ель" in plat_raw else "other")
                        src_name = {"zeusx": "ZeusX", "funpay": "FunPay",
                                    "eldorado": "Eldorado", "other": "Інше"}[plat]
                        fee_pct = None
                        fee_raw = pick(row, "feePct").replace("%", "").replace(",", ".").strip()
                        if fee_raw:
                            try:
                                fee_pct = float(fee_raw)
                                if fee_pct >= 1:
                                    fee_pct /= 100.0
                                fee_pct = max(0.0, min(1.0, fee_pct))
                            except ValueError:
                                fee_pct = None
                        after_raw = pick(row, "afterFee").replace(",", ".").replace("$", "").strip()
                        after_fee = None
                        if after_raw:
                            try:
                                after_fee = float(after_raw)
                            except ValueError:
                                after_fee = None
                        if fee_pct is None and after_fee is None:
                            fee_pct = PLATFORM_FEES.get(plat, 0.0)
                        cur.append({"id": int(time.time() * 1000) + i, "date": d_,
                                    "title": pick(row, "title")[:120] or "—",
                                    "src": plat, "srcName": src_name, "qty": 1,
                                    "platform": plat, "buy": buy, "sell": sell,
                                    **({"feePct": round(fee_pct, 6)} if fee_pct is not None else {}),
                                    **({"afterFee": round(after_fee, 4)} if after_fee is not None else {})})
                        added += 1
                    except Exception as e:
                        errs.append("рядок %d: %s" % (i, str(e)[:40]))
                _atomic_dump(PL_FILE, _clean_pl(cur))
                self._json({"ok": True, "added": added, "skipped": skipped,
                            "errors": errs[:5], "total": len(cur)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/suppliers/add":
            try:
                nm = str(body.get("name") or "").strip()[:40]
                base = str(body.get("base") or "").strip()[:200]
                if not _url_public_ok(base):
                    self._json({"ok": False, "error":
                                "URL має бути публічним http(s):// без логіна/пароля "
                                "(localhost, приватні IP і file:// заборонені)"}, code=400)
                    return
                if not nm:
                    self._json({"ok": False, "error": "вкажіть назву"}, code=400)
                    return
                key = re.sub(r"[^a-z0-9]+", "", nm.lower())[:16] or ("s%d" % int(time.time()))
                st = _read_json(SETTINGS_FILE, {}) or {}
                extra = [x for x in (st.get("suppliers_extra") or []) if x.get("key") != key]
                extra.append({"key": key, "name": nm, "base": base,
                              "color": "#7c8f6a", "emoji": "\u25cf"})
                st["suppliers_extra"] = extra[:20]
                _atomic_dump(SETTINGS_FILE, st)
                SUPPLIERS[key] = {"name": nm, "base": base,
                                  "color": "#7c8f6a", "emoji": "\u25cf"}
                self._json({"ok": True, "key": key, "suppliers": len(SUPPLIERS)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/demo/load":
            try:
                import random
                today = datetime.date.today()
                games = ["Arknights", "Zenless Zone Zero", "Identity V", "Epic Seven",
                         "Blue Archive", "Nikke", "FGO", "Cookie Run"]
                pl = []
                for i in range(20):
                    d = (today - datetime.timedelta(days=i * 2)).isoformat()
                    sell = round(random.uniform(6, 40), 2)
                    buy = round(sell * random.uniform(0.35, 0.7), 2)
                    src = random.choice(["funpay", "funpay", "zeusx", "eldorado"])
                    fee = {"funpay": 0.015, "zeusx": 0.095, "eldorado": 0.10}[src]
                    pl.append({"id": int(time.time() * 1000) + i, "date": d,
                               "title": random.choice(games), "src": src,
                               "srcName": {"funpay": "FunPay", "zeusx": "ZeusX",
                                           "eldorado": "Eldorado"}[src],
                               "buy": buy, "sell": sell, "qty": 1, "platform": src,
                               "afterFee": round(sell * (1 - fee) - buy, 4)})
                _atomic_dump(PL_FILE, _clean_pl(pl))
                inv = []
                for i in range(4):
                    inv.append({"id": "demo-%d" % (time.time() + i), "date": today.isoformat(),
                                "title": random.choice(games) + " starter", "game": "Demo",
                                "cost": round(random.uniform(3, 15), 2), "source": "Demo",
                                "status": "in_stock", "account": "login: demo\npass: demo"})
                with _inv_lock:
                    _inventory.clear()
                    _inventory.extend(_inv_clean(inv))
                _inv_save()
                self._json({"ok": True, "purchases": len(pl), "inventory": len(inv)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/demo/clear":
            try:
                _atomic_dump(PL_FILE, [])
                _atomic_dump(ED_FILE, [])
                with _inv_lock:
                    _inventory.clear()
                _inv_save()
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/secrets/request":
            what = str(body.get("what") or "both")[:10]
            if body.get("clear"):
                _taobao.pop("cookie_request", None)
            else:
                _taobao["cookie_request"] = {"what": what, "ts": int(time.time())}
            _taobao_save()
            self._json({"ok": True, "requested": None if body.get("clear") else what})
            return
        if self.path == "/api/secrets/status":
            _s = _read_json(SECRETS_FILE, {}) or {}
            self._json({"ok": True,
                        "funpay_cookie": bool(_s.get("funpay_cookie")),
                        "zeusx_cookie": bool(_s.get("zeusx_cookie")),
                        "eldorado_client_id": bool(_s.get("eldorado_client_id")),
                        "eldorado_client_secret": bool(_s.get("eldorado_client_secret"))})
            return
        if self.path == "/api/secrets/save":
            allowed = ("funpay_cookie", "zeusx_cookie", "eldorado_client_id", "eldorado_client_secret", "scraper_api_keys")
            if body.get("clear"):
                keys = body.get("keys") if isinstance(body.get("keys"), list) else list(allowed)
                keys = [k for k in allowed if k != "scraper_api_keys" and k in keys]
                _save_secrets({k: "" for k in keys})
                try:
                    _platforms_mod._platform_cache["ts"] = 0
                except Exception:
                    pass
                self._json({"ok": True, "cleared": keys})
                return
            upd = {}
            for _k in allowed:
                if _k not in body:
                    continue
                if _k == "scraper_api_keys":
                    _raw = body.get(_k)
                    if isinstance(_raw, list):
                        _vals = [str(x).strip() for x in _raw]
                    else:
                        _vals = [x.strip() for x in str(_raw or "").replace(",", "\n").splitlines()]
                    _vals = [x for x in _vals if x]
                    if _vals and (len(_vals) > 20 or any(not re.fullmatch(r"[0-9a-fA-F]{32}", x) for x in _vals)):
                        self._json({"ok": False, "error_code": "invalid_scraper_key",
                                    "error": "ScraperAPI keys must be 32 hex characters, max 20"}, code=400)
                        return
                    upd[_k] = _vals
                    continue
                if _k in body:
                    _v = str(body.get(_k) or "").strip()
                    if len(_v) > 8000:
                        self._json({"ok": False, "error_code": "cookie_too_long",
                                    "error": "The cookie is too long (max 8000 characters)"},
                                   code=400)
                        return
                    upd[_k] = _v
            if not upd:
                self._json({"ok": False, "error_code": "nothing_to_save",
                            "error": "Nothing to save"}, code=400)
                return
            # не даємо затерти робочий cookie токеном без access_token
            _old = _read_json(SECRETS_FILE, {}) or {}
            if ("zeusx_cookie" in upd and "access_token=" not in upd["zeusx_cookie"]
                    and "access_token=" in str(_old.get("zeusx_cookie") or "")):
                self._json({"ok": False, "error_code": "zeusx_cookie_missing_token",
                            "error": "The new ZeusX cookie has no access_token, so the working "
                                     "cookie was not replaced. Sign in at zeusx.com in the "
                                     "agent window and click 'Take from browser'."},
                           code=409)
                return
            _save_secrets(upd)
            try:
                _platforms_mod._platform_cache["ts"] = 0
            except Exception:
                pass
            self._json({"ok": True, "saved": sorted(upd)})
            return
        if self.path == "/api/taobao/mark":
            self._json(_taobao_mod._taobao_mark(
                str(body.get("href") or ""),
                body.get("card_pay") if "card_pay" in body else None,
                body.get("options") if "options" in body else None,
                body.get("cart") if "cart" in body else None))
            return
        if self.path == "/api/taobao/manual":
            self._json(_taobao_mod._taobao_manual(body))
            return
        if self.path == "/api/taobao/cart-clear":
            for _x in _taobao.get("items") or []:
                _x.pop("cart", None)
            _taobao_save()
            self._json({"ok": True})
            return
        if self.path == "/api/taobao/enrich":
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_read_json(SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and got != tok:
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            self._json(_taobao_mod._taobao_enrich(body.get("rows") or [],
                                                 body.get("blocked") or 0,
                                                 body.get("requested") or 0))
            return
        if self.path == "/api/taobao/enrich-request":
            _taobao["enrich_request"] = int(time.time())
            _taobao_save()
            self._json({"ok": True, "message": "запит на перевірку оплати/варіантів надіслано"})
            return
        if self.path == "/api/taobao/progress":
            tok = (os.environ.get("GT_COLLECTOR_TOKEN")
                   or (_read_json(SECRETS_FILE, {}) or {}).get("collector_token") or "")
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and got != tok:
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            _taobao["agent_seen"] = time.time()
            _taobao["progress"] = {
                "done": int(body.get("done") or 0),
                "total": int(body.get("total") or 0),
                "found": int(body.get("found") or 0),
                "current": str(body.get("current") or "")[:80],
                "ts": int(time.time()),
                "finished": bool(body.get("finished")),
            }
            _taobao_save()
            self._json({"ok": True})
            return
        if self.path == "/api/taobao/import":
            tok = os.environ.get("GT_COLLECTOR_TOKEN") or \
                  (_read_json(SECRETS_FILE, {}) or {}).get("collector_token") or ""
            got = str(body.get("token") or self.headers.get("X-GT-TOKEN") or "")
            if tok and got != tok:
                self._json({"ok": False, "error": "bad token"}, code=403)
                return
            res = _taobao_upsert(body)
            _taobao["agent_seen"] = time.time()
            pg = dict(_taobao.get("progress") or {})
            if pg.get("total"):          # не скидаємо смугу прогресу, лише оновлюємо «found»
                pg["found"] = int(res.get("total") or pg.get("found") or 0)
                pg["finished"] = False
                pg["ts"] = int(time.time())
                _taobao["progress"] = pg
            _taobao_save()
            self._json(res)
            return
        if self.path == "/api/inventory/save":
            try:
                data = _inv_clean(body.get("items"))
                # зберігаємо секрети/службові поля, яких немає у клієнтській формі
                with _inv_lock:
                    _old = {str((x or {}).get("id")): x for x in list(_inventory) if isinstance(x, dict)}
                for rec in data:
                    prev = _old.get(str(rec.get("id")) or "")
                    if not prev:
                        continue
                    for k in ("account", "sold_at", "sale_id"):
                        if not rec.get(k) and prev.get(k):
                            rec[k] = prev.get(k)
                # порожній POST не має стирати склад у manager'а (як у P&L).
                if not data and self._role() != "owner":
                    old_items = _read_json(INVENTORY_FILE, []) or []
                    if isinstance(old_items, list) and old_items:
                        self._json({"ok": False, "error":
                                    "очищення складу — лише owner"}, code=403)
                        return
                with _inv_lock:
                    _inventory.clear()
                    _inventory.extend(data)
                if not _inv_save_http(self):
                    return
                self._json({"ok": True, "count": len(data), "rev": _file_rev(PL_FILE)})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/cashflow/add":
            try:
                try:
                    amount = round(float(body.get("amount") or 0), 2)
                except (TypeError, ValueError):
                    amount = 0
                if amount <= 0:
                    self._json({"ok": False, "error": "amount > 0"}); return
                platform = str(body.get("platform") or "other")[:24]
                status = str(body.get("status") or "hold").lower()
                if status not in ("hold", "available", "withdrawn"):
                    status = "hold"
                _date = str(body.get("date") or datetime.date.today().isoformat())[:10]
                _ad = str(body.get("availableDate") or "")[:10]
                if not _ad and status == "hold":
                    try:
                        _pd = (_read_json(SETTINGS_FILE, {}) or {}).get("payout_days") or {}
                        _days = int(_pd.get(platform, PAYOUT_DAYS_DEFAULT.get(platform, 3)))
                        _ad = (datetime.date.fromisoformat(_date) + datetime.timedelta(days=max(0, min(90, _days)))).isoformat()
                    except Exception:
                        _ad = ""
                rec = {"id": "cf-" + str(int(time.time() * 1000)),
                       "platform": platform, "amount": amount, "status": status,
                       "date": _date,
                       "note": str(body.get("note") or "")[:200], "ts": int(time.time()),
                       "saleId": str(body.get("saleId") or "")[:80],
                       "order": str(body.get("order") or "")[:80],
                       "availableDate": _ad}
                with _WRITE_LOCK:
                    items = _read_json(CASHFLOW_FILE, []) or []
                    if not isinstance(items, list):
                        items = []
                    if rec["saleId"] and any(str(x.get("saleId") or "") == rec["saleId"] for x in items if isinstance(x, dict)):
                        self._json(_cashflow_data()); return
                    items.append(rec)
                    _atomic_dump(CASHFLOW_FILE, items[:5000])
                self._json(_cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/cashflow/status":
            try:
                with _WRITE_LOCK:
                    items = _read_json(CASHFLOW_FILE, []) or []
                    for x in items:
                        if str(x.get("id")) == str(body.get("id")):
                            st = str(body.get("status") or "").lower()
                            if st in ("hold", "available", "withdrawn"):
                                x["status"] = st
                    _atomic_dump(CASHFLOW_FILE, items)
                self._json(_cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/cashflow/delete":
            try:
                with _WRITE_LOCK:
                    items = [x for x in (_read_json(CASHFLOW_FILE, []) or [])
                             if str(x.get("id")) != str(body.get("id"))]
                    _atomic_dump(CASHFLOW_FILE, items)
                self._json(_cashflow_data())
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/inventory/add":
            try:
                _inv_load()
                rec = _inv_clean([body])[0]
                with _inv_lock:
                    if len(_inventory) >= INV_LIMIT:
                        self._json({"ok": False, "error": "склад заповнений (%d)" % INV_LIMIT}, code=400)
                        return
                    _inventory.append(rec)
                if not _inv_save_http(self):
                    return
                _audit("inventory.add", id=rec.get("id"), title=rec.get("title"), cost=rec.get("cost"))
                self._json({"ok": True, "item": rec})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            return
        if self.path == "/api/inventory/status":
            iid = str(body.get("id") or "")
            status = str(body.get("status") or "")
            if status not in INV_STATUSES:
                self._json({"ok": False, "error": "невірний статус"}, code=400)
                return
            with _inv_lock:
                _inv_load()
                item = next((x for x in _inventory if x.get("id") == iid), None)
                if not item:
                    self._json({"ok": False, "error": "запис не знайдено"}, code=404)
                    return
                item["status"] = status
                if status == "sold" and not item.get("sold_at"):
                    item["sold_at"] = int(time.time())
                if body.get("sale_id"):
                    item["sale_id"] = body.get("sale_id")
                public = _inv_public(item)
            if not _inv_save_http(self):
                return
            _audit("inventory.status", id=iid, status=status)
            self._json({"ok": True, "item": public})
            return
        if self.path == "/api/inventory/delete":
            iid = str(body.get("id") or "")
            _inv_load()
            with _inv_lock:
                n = len(_inventory)
                _inventory[:] = [x for x in _inventory if x.get("id") != iid]
                removed = n - len(_inventory)
            if not _inv_save_http(self):
                return
            _audit("inventory.delete", id=iid, removed=removed)
            self._json({"ok": True, "removed": removed})
            return
        if self.path == "/api/mail/clear":
            _mailq_load()
            with _mail_q_lock:
                ids = [x.get("id") for x in _mail_queue if x.get("id")]
                n = len(_mail_queue)
                _mail_queue.clear()
            _imported_mark(ids)
            _mailq_save()
            self._json({"ok": True, "removed": n})
            return
        if self.path == "/api/mail/demo":
            try:
                _lg = str(body.get("lang") or "").lower()[:2]
                if _lg not in ("uk", "en", "ru"):
                    _lg = _console_lang()
                _demo = {
                    "uk": ("[ДЕМО] Genshin Impact · AR60 · EU",
                           "Це тестове замовлення. Перевір анімацію, favicon, звук і браузерне сповіщення."),
                    "en": ("[DEMO] Genshin Impact · AR60 · EU",
                           "This is a test order. Check the animation, favicon, sound and browser notification."),
                    "ru": ("[ДЕМО] Genshin Impact · AR60 · EU",
                           "Это тестовый заказ. Проверь анимацию, favicon, звук и браузерное уведомление."),
                }[_lg]
                item = {"id": "demo-" + str(int(time.time() * 1000)),
                        "ts": int(time.time()), "platform": "ZeusX", "kind": "order",
                        "subject": _demo[0], "body": _demo[1],
                        "orderId": "DEMO-" + str(int(time.time()))[-6:],
                        "price": 19.99, "game": "Genshin Impact", "status": "new"}
                _mailq_add(item)
                self._json({"ok": True, "item": item})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
            return
        if self.path == "/api/mail/action":
            try:
                qid = str(body.get("id") or "")
                action = str(body.get("action") or "")
                # /api/mail/* тепер доступний manager'у, але видалення з черги —
                # руйнівна дія: не даємо обійти owner-only через цей side door.
                if action == "remove" and self._role() != "owner":
                    self._json({"ok": False, "error": "owner only (remove)"}, code=403)
                    return
                item = _mailq_get(qid)
                if not item:
                    self._json({"ok": False, "error": "запис не знайдено"}, code=404); return
                if action == "ignore":
                    item["status"] = "ignored"
                elif action == "remove":
                    with _mail_q_lock:
                        if item in _mail_queue:
                            _mail_queue.remove(item)
                    _mailq_save()
                    self._json({"ok": True, "removed": True}); return
                elif action in ("add_ed", "add_pl"):
                    if action == "add_ed" and (item.get("platform") or "") in ("FunPay", "ZeusX"):
                        self._json({"ok": False, "error":
                                    "Це замовлення %s — додавайте його в P&L "
                                    "(кнопка ➕ P&L), а не в ELDORADO"
                                    % item.get("platform")}, code=400)
                        return
                    if action == "add_pl" and (item.get("platform") or "") == "Eldorado":
                        self._json({"ok": False, "error":
                                    "Це замовлення Eldorado — додавайте його в "
                                    "вкладку ELDORADO (кнопка ➕ ELDORADO)"}, code=400)
                        return
                    if item.get("status") in ("added", "auto_added"):
                        self._json({"ok": False, "error": "цей лист уже додано"},
                                   code=400)
                        return
                    price = item.get("price")
                    try:
                        price = float(price) if price is not None else 0.0
                    except (TypeError, ValueError):
                        price = 0.0
                    if price <= 0:
                        # у листі немає суми — беремо введену manual
                        try:
                            price = float(body.get("price") or 0)
                        except (TypeError, ValueError):
                            price = 0.0
                    if price <= 0:
                        # серверний fallback: дістаємо суму з тексту листа
                        try:
                            _fld = _parse_order_fields(item.get("body") or "")
                            if _fld.get("price") and _fld["price"] > 0:
                                price = round(float(_fld["price"]), 2)
                                print(f"  💰 amount from email body: ${price}", flush=True)
                        except Exception:
                            pass
                    if price <= 0 and (item.get("platform") or "") == "ZeusX" \
                            and item.get("orderId"):
                        # у листі ZeusX суми немає — беремо з API по коду офера
                        try:
                            d = _zx_call("/v1/earning/ongoing-earning",
                                         _sec_get("zeusx_cookie"), method="POST",
                                         body={"pageIndex": 0})
                            for e in ((d or {}).get("data") or {}).get("earnings") or []:
                                if str(e.get("offer_code") or "") == str(item["orderId"]):
                                    price = round(float(e.get("listed_price") or 0), 2)
                                    print(f"  💰 ZeusX: amount from API ${price}", flush=True)
                                    break
                        except Exception as ex:
                            print(f"  ⚠ ZeusX price: {ex}", flush=True)
                    if price <= 0:
                        self._json({"ok": False,
                                    "error": "у листі не знайдено суму — вкажіть manual"},
                                   code=400)
                        return
                    price = round(price, 2)
                    # Валюта замовлення (FunPay показує € / $ / ₽). У P&L/ELDORADO
                    # зберігаємо USD, тож перераховуємо за курсом, а оригінал
                    # лишаємо в origPrice/origCurrency для історії.
                    _orig_price, _orig_cur = price, str(item.get("currency") or "USD").upper()[:3] or "USD"
                    _usd_override = body.get("price_usd")
                    if _usd_override is not None:
                        try:
                            price = round(float(_usd_override), 2)
                        except (TypeError, ValueError):
                            price = 0.0
                        if price <= 0:
                            self._json({"ok": False, "error": "некоректна сума в USD"}, code=400)
                            return
                    elif _orig_cur != "USD":
                        _fx = _usd_per_unit(_orig_cur)
                        if _fx <= 0:
                            self._json({"ok": False, "fx_unavailable": True,
                                        "error": "немає курсу %s→USD — введіть суму в USD вручну"
                                                 % _orig_cur}, code=400)
                            return
                        price = round(price * _fx, 2)
                    try:
                        buy = round(float(body.get("buy") or 0), 2)
                    except (TypeError, ValueError):
                        buy = 0.0
                    buy = max(0.0, min(buy, 1e6))
                    today = datetime.date.today().isoformat()
                    _g = str(body.get("game") or "").strip()[:60]
                    if _g:
                        item["game"] = _g
                    title = (item.get("game") or item.get("subject")
                             or item.get("platform") or "Продаж")[:200]
                    if action == "add_ed":
                        fee = round(price * ED_FEE, 2)
                        rec = {"id": int(time.time() * 1000), "date": today, "title": title,
                               "price": price, "buy": buy, "fee": fee,
                               "profit": round(price - fee - buy, 2),
                               "orderId": item.get("orderId") or "",
                               "category": item.get("platform") or "",
                               "origPrice": _orig_price, "origCurrency": _orig_cur}
                        data = _read_json_strict(ED_FILE, [])
                        if not isinstance(data, list):
                            data = []
                        data.append(rec)
                        data = _clean_ed(data)
                        _atomic_dump(ED_FILE, data)
                        item["added_to"] = "ELDORADO"
                    else:
                        src = {"ZeusX": "zeusx", "FunPay": "funpay"}.get(
                            item.get("platform"), "other")
                        rec = {"id": int(time.time() * 1000), "date": today, "title": title,
                               "src": src, "srcName": item.get("platform") or "Інше",
                               "buy": buy, "sell": price,
                               "orderId": item.get("orderId") or "",
                               "origPrice": _orig_price, "origCurrency": _orig_cur,
                               "qty": 1, "platform": src}
                        data = _read_json_strict(PL_FILE, [])
                        if not isinstance(data, list):
                            data = []
                        data.append(rec)
                        data = _clean_pl(data)
                        _atomic_dump(PL_FILE, data)
                        item["added_to"] = "P&L"
                    item["status"] = "added"
                else:
                    self._json({"ok": False, "error": "unknown action"}, code=400); return
                if action in ("add_ed", "add_pl"):
                    with _mail_q_lock:
                        _mail_queue[:] = [x for x in _mail_queue
                                          if x.get("id") != item.get("id")]
                        _atomic_dump(MAIL_QUEUE_FILE, _mail_queue[-200:])
                    _imported_mark([item.get("id")])
                else:
                    with _mail_q_lock:
                        _atomic_dump(MAIL_QUEUE_FILE, _mail_queue[-200:])
                self._json({"ok": True, "item": item})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/pl/save":
            try:
                data = _clean_pl(body.get("purchases"))
                if not data and body.get("force") and self._role() != "owner":
                    self._json({"ok": False, "error":
                                "очищення P&L — лише owner"}, code=403)
                    return
                if not data and not body.get("force"):
                    old = _read_json(PL_FILE, []) or []
                    if isinstance(old, list) and old:
                        self._json({"ok": False, "error":
                                    "порожній список відхилено — дані не стерто. "
                                    "Для навмисного очищення надішліть force:true"},
                                   code=409)
                        return
                _rev = str(body.get("rev") or "").strip()
                if _rev and _rev != _file_rev(PL_FILE):
                    self._json({"ok": False, "stale": True,
                                "error": "дані змінилися на іншому пристрої — перезавантажте"},
                               code=409)
                    return
                _old_pl = _read_json(PL_FILE, []) or []
                if (self._role() != "owner" and isinstance(_old_pl, list) and len(_old_pl) >= 10
                        and len(data) < max(1, len(_old_pl) // 2)):
                    self._json({"ok": False, "error": "масове видалення угод — лише власник"}, code=403)
                    return
                _snapshot_before_save(PL_FILE, "gt_pl")
                _atomic_dump(PL_FILE, data)
                _audit("deals.save", count=len(data))
                self._json({"ok": True, "count": len(data), "rev": _file_rev(PL_FILE)})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        if self.path == "/api/eldorado/save":
            try:
                data = _clean_ed(body.get("sales"))
                if not data and body.get("force") and self._role() != "owner":
                    self._json({"ok": False, "error":
                                "очищення ELDORADO — лише owner"}, code=403)
                    return
                if not data and not body.get("force"):
                    old = _read_json(ED_FILE, []) or []
                    if isinstance(old, list) and old:
                        self._json({"ok": False, "error":
                                    "порожній список відхилено — дані не стерто. "
                                    "Для навмисного очищення надішліть force:true"},
                                   code=409)
                        return
                _rev = str(body.get("rev") or "").strip()
                if _rev and _rev != _file_rev(ED_FILE):
                    self._json({"ok": False, "stale": True,
                                "error": "дані змінилися на іншому пристрої — перезавантажте"},
                               code=409)
                    return
                _old_ed = _read_json(ED_FILE, []) or []
                if (self._role() != "owner" and isinstance(_old_ed, list) and len(_old_ed) >= 10
                        and len(data) < max(1, len(_old_ed) // 2)):
                    self._json({"ok": False, "error": "масове видалення продажів — лише власник"}, code=403)
                    return
                _snapshot_before_save(ED_FILE, "gt_eldorado")
                _atomic_dump(ED_FILE, data)
                _audit("eldorado.save", count=len(data))
                self._json({"ok": True, "count": len(data), "rev": _file_rev(ED_FILE)})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, code=400)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, code=500)
            return
        else:
            self._send(404, "text/plain", b"404")

    def _send(self, code, ct, data, extra=None):
        if isinstance(data, str): data = data.encode()
        nonce = ""
        # Підстановка nonce — ТІЛЬКИ для HTML: інакше випадковий рядок
        # __CSP_NONCE__ у даних (назва угоди, .md у /docs, CSV) переписувався б
        # у кожній відповіді й зберігався б назад у файли (Bug 2026-12-02).
        if "text/html" in (ct or "").lower() and b"__CSP_NONCE__" in data:
            nonce = _csp_nonce()
            data = data.replace(b"__CSP_NONCE__", nonce.encode("ascii"))
            extra = dict(extra or {})
            extra["Content-Security-Policy"] = _csp_header(nonce)
        dev_cookie = None
        if getattr(self, "_device_cookie", False) and code == 200:
            self._device_cookie = False
            dev_cookie = ("gt_device=" + self._device_token()
                          + "; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
            if self._is_https():
                dev_cookie += "; Secure"
        try:
            self.send_response(code)
            if code != 304:
                # для бінарних типів charset не потрібен
                bin_type = ct.startswith(("image/", "font/", "application/zip",
                                          "application/octet-stream", "application/x-icon",
                                          "application/pdf", "application/x-x509-ca-cert"))
                if bin_type or "charset=" in ct.lower():
                    self.send_header("Content-Type", ct)
                else:
                    self.send_header("Content-Type", ct + "; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
            self.send_header("Connection", "close")
            if dev_cookie:
                self.send_header("Set-Cookie", dev_cookie)
            for k, v in _SECURITY_HEADERS.items():
                if k == "Cache-Control" and extra and "Cache-Control" in extra:
                    continue          # іконкам дозволяємо кеш
                if k == "Content-Security-Policy" and extra and "Content-Security-Policy" in extra:
                    continue          # HTML-відповідь несе власний CSP із nonce
                self.send_header(k, v)
            if self._is_https():
                self.send_header("Strict-Transport-Security", "max-age=31536000")
            for k, v in (extra or {}).items():
                if "\r" in str(v) or "\n" in str(v) or "\r" in str(k) or "\n" in str(k):
                    continue
                self.send_header(k, v)
            self.end_headers()
            if data and not getattr(self, "_head_only", False):
                self.wfile.write(data)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def send_error(self, code, message=None, explain=None):
        """Стандартні сторінки помилок (501 unsupported method, 400 malformed,
        414/431 від parse_request) теж мусять нести security-заголовки.

        Пишемо відповідь руками: на етапі помилки розбору запиту частина
        атрибутів BaseHTTPRequestHandler ще не існує, а stdlib-шлях через
        send_response()/log_request() падає або дублює заголовки (Bug 2026-12-02).
        """
        try:
            code_i = int(code)
        except Exception:
            code_i = 500
        try:
            reason = self.responses.get(code_i, ("Error",))[0]
        except Exception:
            reason = "Error"
        body = (message or ("HTTP %d %s" % (code_i, reason))).encode("utf-8", "replace")
        if getattr(self, "_head_only", False):
            body = b""
        try:
            head = ("HTTP/1.1 %d %s\r\n" % (code_i, reason)).encode("latin-1", "replace")
            head += b"Content-Type: text/plain; charset=utf-8\r\n"
            head += ("Content-Length: %d\r\n" % len(body)).encode("latin-1")
            head += b"Connection: close\r\n"
            for _k, _v in _SECURITY_HEADERS.items():
                try:
                    head += ("%s: %s\r\n" % (_k, _v)).encode("latin-1", "replace")
                except Exception:
                    continue
            self.wfile.write(head + b"\r\n" + body)
            self.wfile.flush()
        except Exception:
            try:
                super().send_error(code, message, explain)
            except Exception:
                pass

    def _json(self, obj, code=200, extra=None):
        """JSON + gzip + ETag: 970 КБ відповіді стискаються в ~8 разів,
        а повторні запити без змін отримують 304."""
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        etag = '"' + hashlib.sha1(raw, usedforsecurity=False).hexdigest()[:20] + '"'
        inm = (self.headers.get("If-None-Match") or "").strip()
        if code == 200 and inm and etag in [t.strip() for t in inm.split(",")]:
            self._send(304, "application/json", b"", extra={"ETag": etag})
            return
        extra = dict(extra or {})
        extra.update({"ETag": etag, "Vary": "Accept-Encoding"})
        if len(raw) > 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():
            raw = gzip.compress(raw, 5)
            extra["Content-Encoding"] = "gzip"
        self._send(code, "application/json", raw, extra=extra)

    def log_message(self, *a): pass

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


def _key_id(code):
    return hashlib.sha256(str(code).strip().encode("utf-8")).hexdigest()[:24]


def _license_server_mode():
    if os.environ.get("GT_LICENSE_SERVER_MODE") == "1":
        return True
    return bool((_read_json(SETTINGS_FILE, {}) or {}).get("license_server_mode"))


def _license_server_url():
    url = os.environ.get("GT_LICENSE_SERVER") or         str((_read_json(SETTINGS_FILE, {}) or {}).get("license_server") or "")
    return (url or "https://ledger.70-34-243-50.sslip.io").rstrip("/")


def _clients_load():
    d = _read_json(CLIENTS_FILE, []) or []
    return d if isinstance(d, list) else []


def _clients_save(d):
    _atomic_dump(CLIENTS_FILE, d[-500:])


def _client_health(url):
    try:
        import urllib.request
        base = str(url or "").rstrip("/")
        _h = (urllib.parse.urlsplit(base).hostname or "").lower()
        if _h not in ("127.0.0.1", "localhost", "::1"):
            return False, "non-local host refused"
        with urllib.request.urlopen(base + "/api/health", timeout=8) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        return bool(d.get("ok")), str(d.get("version") or "")
    except Exception as e:
        return False, str(e)[:80]


# ── validation for host-controlled instance parameters (shell-injection guard) ──
_ID_RE = re.compile(r"^[0-9a-f]{8,16}$")
_SUBDOMAIN_LABEL_RE = re.compile(r"^[a-z0-9-]{1,40}$")
_CLIENT_NAME_RE = re.compile(r"^[\w .@+'\-]{1,80}$", re.UNICODE)


def _valid_client_id(cid):
    """Client ids are generated as 8..16 lowercase hex chars (os.urandom().hex())."""
    return bool(_ID_RE.match(str(cid or "")))


def _validate_instance_params(name, port, subdomain):
    """Validate every client-controlled provision field before use.

    Commands below are argument lists executed with shell=False, so validated
    values are never parsed by a shell. A subdomain may be a single label
    matching ^[a-z0-9-]{1,40}$ or a dotted FQDN whose labels match it (the
    documented client1.<host> form); uppercase, whitespace, ';', '$', quotes
    and '..' are rejected.
    """
    name = str(name or "").strip()
    if not name or not _CLIENT_NAME_RE.match(name):
        raise ValueError("invalid client name (letters, digits, space, . _ @ + ' - only)")
    try:
        port = int(port or 0)
    except (TypeError, ValueError):
        raise ValueError("invalid port (integer required)")
    if port and (port < 1024 or port > 65535):
        raise ValueError("port must be between 1024 and 65535")
    sub = str(subdomain or "").strip()
    if sub:
        labels = sub.split(".")
        if len(sub) > 253 or any(not _SUBDOMAIN_LABEL_RE.match(x) for x in labels):
            raise ValueError("invalid subdomain (lowercase letters, digits, '-' only)")
    return name, port, sub


def _run(cmd, timeout=90):
    """Run a command WITHOUT a shell; `cmd` must be an argument list.

    No shell is used on this path: client-controlled id/name/subdomain
    values are validated and passed as argv entries, never interpolated into a
    command string.
    """
    import subprocess
    try:
        if isinstance(cmd, str):
            cmd = shlex.split(cmd)   # legacy callers only; never evaluated by a shell
        else:
            cmd = [str(x) for x in cmd]
        p = subprocess.run(cmd, shell=False, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, (p.stdout or "")[-2000:], (p.stderr or "")[-2000:]
    except Exception as e:
        return 1, "", str(e)[:300]


def _caddyfile():
    return os.environ.get("GT_CADDYFILE") or "/etc/caddy/Caddyfile"


def _provision_instance(name, port, subdomain, plan, paid_until):
    """Create an isolated Ledger instance as a systemd service + Caddy site."""
    name, port, subdomain = _validate_instance_params(name, port, subdomain)
    if os.name != "posix" or not shutil.which("systemctl"):
        raise ValueError("provisioning requires Linux with systemd")
    cid = os.urandom(4).hex()
    if not _valid_client_id(cid):
        raise ValueError("internal id generation failed")
    if not port:
        port = 8800 + (int(cid[:4], 16) % 1000)
    root = os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients"
    app = os.path.join(root, cid, "app")
    data = os.path.join(root, cid, "data")
    os.makedirs(app, exist_ok=True)
    os.makedirs(data, exist_ok=True)
    src = str(_BASE_DIR)
    for f in ("game_tracker.py", "ui.py", "license.py", "platforms.py",
              "taobao.py", "taobao_core.py", "taobao_collector.py", "remote_proxy.py"):
        sp = os.path.join(src, f)
        if os.path.exists(sp):
            shutil.copy2(sp, os.path.join(app, f))
    if os.path.isdir(os.path.join(src, "assets")):
        shutil.copytree(os.path.join(src, "assets"), os.path.join(app, "assets"), dirs_exist_ok=True)
    password = os.urandom(9).hex()
    _env_dir = os.environ.get("GT_CLIENTS_ENV") or "/etc/ledger-clients"
    try:
        os.makedirs(_env_dir, exist_ok=True)
    except OSError:
        pass
    _env_path = os.path.join(_env_dir, cid + ".env")
    with open(_env_path, "w", encoding="utf-8") as _fh:
        _fh.write("GT_AUTH_PASS=%s\n" % password)
    try:
        os.chmod(_env_path, 0o600)
    except OSError:
        pass
    _run_user = os.environ.get("GT_CLIENT_USER") or ""
    if not _run_user:
        try:
            import pwd as _pwd
            _pwd.getpwnam("ledger")
            _run_user = "ledger"
        except Exception:
            _run_user = ""
    _user_block = ""
    if _run_user:
        _user_block = "User=%s\nGroup=%s\n" % (_run_user, _run_user)
        try:
            import pwd as _pwd2
            _uid = _pwd2.getpwnam(_run_user).pw_uid
            _gid = _pwd2.getpwnam(_run_user).pw_gid
            for _d in (app, data):
                for _root2, _dirs, _files in os.walk(_d):
                    os.chown(_root2, _uid, _gid)
                    for _fn in _files:
                        os.chown(os.path.join(_root2, _fn), _uid, _gid)
        except Exception:
            pass
    unit = ("[Unit]\nDescription=Ledger client %s\nAfter=network.target\n\n"
            "[Service]\nType=simple\nWorkingDirectory=%s\n"
            "Environment=PORT=%d GT_DATA_DIR=%s GT_BIND=127.0.0.1 GT_PAID=0 "
            "GT_AUTH=basic GT_NO_BROWSER=1 GT_LICENSE_SERVER_MODE=0\n"
            "EnvironmentFile=%s\n%s"
            "NoNewPrivileges=yes\nPrivateTmp=yes\nProtectSystem=full\nProtectHome=read-only\n"
            "ExecStart=/usr/bin/python3 %s/game_tracker.py\nRestart=always\nRestartSec=3\n\n"
            "[Install]\nWantedBy=multi-user.target\n"
            % (cid, app, port, data, _env_path, _user_block, app))
    upath = "/etc/systemd/system/gametracker-%s.service" % cid
    with open(upath, "w", encoding="utf-8") as fh:
        fh.write(unit)
    rc, out, err = _run(["systemctl", "daemon-reload"])
    if rc != 0:
        raise ValueError("systemd failed: " + (err or out))
    rc, out, err = _run(["systemctl", "enable", "--now",
                         "gametracker-%s" % cid])
    if rc != 0:
        raise ValueError("systemd failed: " + (err or out))
    url = "http://127.0.0.1:%d" % port
    caddy_done = False
    domain = (subdomain or "").strip()
    if domain:
        block = ("\n# ledger-client:%s\n%s {\n    reverse_proxy 127.0.0.1:%d\n}\n# /ledger-client:%s\n"
                 % (cid, domain, port, cid))
        cf = _caddyfile()
        backup = None
        try:
            with open(cf, encoding="utf-8") as fh:
                old = fh.read()
            backup = old
            with open(cf + ".ledger-bak", "w", encoding="utf-8") as fh:
                fh.write(old)
            with open(cf, "a", encoding="utf-8") as fh:
                fh.write(block)
            rc, out, err = _run(["caddy", "validate", "--config", cf])
            if rc != 0:
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(old)
                raise ValueError("caddy validate failed: " + (err or out))
            rc, out, err = _run(["systemctl", "reload", "caddy"])
            if rc != 0:
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(old)
                raise ValueError("caddy reload failed: " + (err or out))
            caddy_done = True
            url = "https://" + domain
        except Exception:
            if backup is not None:
                try:
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(backup)
                    _run(["systemctl", "reload", "caddy"])
                except Exception:
                    pass
            raise
    ok, ver = _client_health(url if not domain else "http://127.0.0.1:%d" % port)
    return {"id": cid, "name": name, "port": port, "url": url,
            "subdomain": domain, "plan": plan, "password": password,
            "service": "gametracker-%s" % cid, "created": int(time.time()),
            "paid_until": paid_until, "caddy": caddy_done,
            "last_ok": ok, "last_check": int(time.time()), "version": ver,
            "status": "active" if ok else "starting"}


def _deprovision_instance(cid, purge=False):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    if os.name != "posix":
        raise ValueError("deprovisioning requires Linux")
    _run(["systemctl", "disable", "--now", "gametracker-%s" % cid])
    try:
        os.remove("/etc/systemd/system/gametracker-%s.service" % cid)
    except OSError:
        pass
    _run(["systemctl", "daemon-reload"])
    cf = _caddyfile()
    try:
        with open(cf, encoding="utf-8") as fh:
            text = fh.read()
        start = text.find("# ledger-client:%s" % cid)
        end = text.find("# /ledger-client:%s" % cid)
        if start >= 0 and end > start:
            end += len("# /ledger-client:%s" % cid)
            with open(cf + ".ledger-bak", "w", encoding="utf-8") as fh:
                fh.write(text)
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(text[:start] + text[end:])
            _run(["systemctl", "reload", "caddy"])
    except OSError:
        pass
    if purge:
        root = os.environ.get("GT_CLIENTS_ROOT") or "/var/lib/ledger-clients"
        shutil.rmtree(os.path.join(root, cid), ignore_errors=True)


def _backup_root():
    return os.environ.get("GT_BACKUP_ROOT") or "/root/backups"


def _client_backups(cid):
    if not _valid_client_id(str(cid or "")):
        return []
    d = os.path.join(_backup_root(), cid)
    if not os.path.isdir(d):
        return []
    out = []
    for f in os.listdir(d):
        if f.endswith(".tar.gz"):
            p = os.path.join(d, f)
            try:
                out.append({"name": f, "size": os.path.getsize(p), "ts": os.path.getmtime(p)})
            except OSError:
                pass
    return sorted(out, key=lambda x: x["ts"], reverse=True)


def _backup_client(cid, keep=7):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/root/clients", cid, "data")
    if not os.path.isdir(data):
        raise ValueError("client data dir not found")
    dest = os.path.join(_backup_root(), cid)
    os.makedirs(dest, exist_ok=True)
    name = time.strftime("%Y%m%d-%H%M%S") + ".tar.gz"
    path = os.path.join(dest, name)
    rc, out, err = _run(["tar", "czf", path, "-C", data, "."], timeout=300)
    if rc != 0:
        raise ValueError("tar failed: " + (err or out))
    old = _client_backups(cid)
    for x in old[keep:]:
        try:
            os.remove(os.path.join(dest, x["name"]))
        except OSError:
            pass
    return {"name": name, "size": os.path.getsize(path), "ts": time.time()}


def _restore_client(cid):
    cid = str(cid or "").strip()
    if not _valid_client_id(cid):
        raise ValueError("invalid client id")
    backups = _client_backups(cid)
    if not backups:
        raise ValueError("no backups")
    rec = next((c for c in _clients_load() if c.get("id") == cid), None)
    if not rec:
        raise ValueError("client not found")
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/root/clients", cid, "data")
    if rec.get("service"):
        _run(["systemctl", "stop", "gametracker-%s" % cid])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if os.path.isdir(data):
        _run(["mv", data, "%s.before-restore-%s" % (data, stamp)])
    os.makedirs(data, exist_ok=True)
    path = os.path.join(_backup_root(), cid, backups[0]["name"])
    rc, out, err = _run(["tar", "xzf", path, "-C", data], timeout=300)
    if rec.get("service"):
        _run(["systemctl", "start", "gametracker-%s" % cid])
    if rc != 0:
        raise ValueError("restore failed: " + (err or out))
    return backups[0]["name"]


def _client_disk(cid):
    if not _valid_client_id(str(cid or "")):
        return "—"
    data = os.path.join(os.environ.get("GT_CLIENTS_ROOT") or "/root/clients", cid, "data")
    rc, out, err = _run(["du", "-sh", data], timeout=20)
    parts = out.split() if rc == 0 else []
    return parts[0] if parts else "—"


def _monitor_clients(alert=True):
    clients = _clients_load()
    changed = False
    for c in clients:
        if not c.get("service"):
            continue
        prev = c.get("last_ok")
        url = c.get("url") or ("http://127.0.0.1:%s" % c.get("port"))
        ok, ver = _client_health(url)
        c["last_ok"] = ok
        c["last_check"] = int(time.time())
        if ver:
            c["version"] = ver
        if prev is not None and bool(prev) != bool(ok):
            changed = True
            name = c.get("name") or c.get("id")
            if not ok and alert:
                _tg_send("🔴 <b>Клієнт недоступний</b>\n%s\n%s" % (_html_mod.escape(str(name)), _html_mod.escape(str(url))))
            elif ok and alert:
                _tg_send("🟢 <b>Клієнт знову працює</b>\n%s\n%s" % (_html_mod.escape(str(name)), _html_mod.escape(str(url))))
        if prev is None:
            changed = True
    if changed:
        _clients_save(clients)
    return clients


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
            "<h2>%s</h2><form method='get' action='%s'>"
            "<input name='token' type='password' placeholder='admin token' autocomplete='off' "
            "style='padding:8px;width:320px'>"
            "<button style='padding:8px 14px'>Open</button></form>"
            "<p style='color:#8b93a1;max-width:540px'>The token is exchanged once for a signed, "
            "HttpOnly, SameSite=Strict session cookie; later pages and all actions use only that "
            "cookie plus a CSRF token.</p></body>"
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
        if c.get("password"):
            _bs = _client_backups(c.get("id"))
            rows.append("<tr><td colspan='8' style='color:#8b93a1;font-size:11px'>"
                        "service: <code>%s</code> · port: %s · password: <code>%s</code>"
                        " · disk: %s · backups: %d%s</td></tr>"
                        % (_html_mod.escape(str(c.get("service") or "")),
                           _html_mod.escape(str(c.get("port") or "")),
                           _html_mod.escape(str(c.get("password"))),
                           _html_mod.escape(_client_disk(c.get("id"))),
                           len(_bs),
                           (" · last: " + _bs[0]["name"]) if _bs else ""))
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
                        "%s %s" % (x.get("amount"), x.get("currency")),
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
            "</body>") % (len(d["keys"]), bound, revoked, total, "".join(rows), "".join(prows))


def _team_load():
    d = _read_json(TEAM_FILE, {}) or {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("members", [])
    d.setdefault("invites", [])
    return d


def _team_save(d):
    _atomic_dump(TEAM_FILE, d)


def _team_member_from_cookie(handler):
    raw = (handler._cookie("gt_member") or "").strip()
    if not raw or raw.count(".") != 2:
        return None
    mid, ts, sig = raw.split(".")
    if not mid or not ts.isdigit():
        return None
    want = hmac.new(_csrf_key(), ("member|" + mid + "|" + ts).encode("utf-8"),
                    "sha256").hexdigest()[:24]
    if not hmac.compare_digest(sig, want):
        return None
    if time.time() - int(ts) > 30 * 86400:
        return None
    d = _team_load()
    m = next((x for x in d["members"] if x.get("id") == mid and x.get("active")), None)
    if m:
        _now = int(time.time())
        _prev = int(m.get("last_seen") or 0)
        if _now - _prev >= 300:          # не пишемо файл на кожен запит
            m["last_seen"] = _now
            try:
                _team_save(d)
            except Exception:
                pass
    return m


def _team_cookie_for(mid):
    ts = str(int(time.time()))
    sig = hmac.new(_csrf_key(), ("member|" + mid + "|" + ts).encode("utf-8"),
                   "sha256").hexdigest()[:24]
    return mid + "." + ts + "." + sig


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
        rec = d["keys"].get(kid)
        if rec and rec.get("revoked"):
            raise ValueError("key revoked")
        if rec and rec.get("instance") and rec["instance"] != instance_id:
            raise ValueError("key is already activated on another device")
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
        rec = d["keys"].get(kid)
        if not rec:
            raise ValueError("key not found")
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
        try:
            for _p in (_read_json(PAYMENTS_FILE, []) or []):
                if isinstance(_p, dict) and str(_p.get("charge_id") or "") == _charge:
                    print("  ⚠ Stars: duplicate charge ignored", flush=True)
                    return
        except Exception:
            pass
        plan = "team" if parts[1] == "team" else "plus"
        days = int(parts[2]) if str(parts[2]).isdigit() else 30
        key = _license_make_claim(plan, days)
        _payment_add({"ts": int(time.time()), "platform": "telegram_stars",
                      "plan": plan, "days": days, "amount": sp.get("total_amount"),
                      "currency": sp.get("currency"), "chat": chat,
                      "charge_id": sp.get("telegram_payment_charge_id") or "",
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
            import imaplib
            box = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=10)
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


def _startup_supplier_refresh(allow_network=True):
    """Оновлення постачальників у фоні — вже після старту сервера."""
    global _supplier_cache
    try:
        last_ts = 0
        try:
            with open(SUP_TS_FILE, encoding="utf-8") as f:
                last_ts = int(json.load(f).get("ts", 0) or 0)
        except Exception:
            pass
        now_ts = int(time.time())
        st = _sup_status()
        if not _sup_due() and _supplier_cache:
            print("  📦 " + _cl("Постачальники: кеш ", "Suppliers: cache ", "Поставщики: кэш ") + f"{len(_supplier_cache)} " + _cl("товарів", "products", "товаров") + " "
                  f"(оновлено {max(0, (now_ts - st['ts']) // 60)} хв тому, "
                  f"інтервал {int(_sup_hours())} год)", flush=True)
            return
        if not allow_network:
            return
        print("\n  📦 " + _cl("Завантажую постачальників у фоні (дашборд уже працює)...", "Loading suppliers in background (dashboard is ready)...", "Загружаю поставщиков в фоне (дашборд уже работает)..."), flush=True)
        is_first_run = len(_supplier_seen) == 0
        _price_drops.clear()
        fresh, ok_keys = [], set()
        for key in SUPPLIERS:
            try:
                fresh.extend(fetch_supplier(key, is_first_run))
                ok_keys.add(key)
            except Exception as ex:
                print(f"  ⚠ {key}: {ex}", flush=True)
        if ok_keys:
            _merge_supplier_cache(fresh, ok_keys)
            _sup_mark(True)
            _save_file_cache()
            _save_sup_cache()
        else:
            _sup_mark(False)
        _notify_price_drops()
        sale = sum(1 for p in _supplier_cache if p.get("isOnSale") and not p.get("gone"))
        gone = sum(1 for p in _supplier_cache if p.get("gone"))
        print(f"\n  ✅ Suppliers: {len(_supplier_cache)} products | 🔥 Sale: {sale}"
              f" | 🗑 gone: {gone}\n", flush=True)
    except Exception as e:
        print(f"  ⚠ Suppliers: {e}", flush=True)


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
        platform = str(item.get('platform') or '')
        today = datetime.date.today().isoformat()
        title = str(item.get('game') or item.get('subject') or platform or 'Продаж')[:200]
        if platform == 'Eldorado':
            fee = round(price * ED_FEE, 2)
            rec = {'id': int(time.time() * 1000), 'date': today, 'title': title,
                   'price': price, 'buy': 0.0, 'fee': fee,
                   'profit': round(price - fee, 2),
                   'orderId': item.get('orderId') or '',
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


def main():
    global AUTH_MODE, BIND
    # Старі інсталяції (без auth_enabled), але з паролем у .gt_secrets.json,
    # мусять лишатися закритими після оновлення.
    if not (os.environ.get("GT_AUTH") or "").strip():
        try:
            _st0 = _read_json(SETTINGS_FILE, {}) or {}
            _sec0 = _read_json(SECRETS_FILE, {}) or {}
            if "auth_enabled" not in _st0 and str(_sec0.get("auth_pass") or "").strip():
                AUTH_MODE = "basic"
        except Exception:
            pass
    try:
        _apply_fee_profiles(_read_json(SETTINGS_FILE, {}) or {})
    except Exception:
        pass
    _load_extra_suppliers()
    global _SCHEME
    # CLI для cron/обслуговування:
    #   python3 game_tracker.py --backup       (зробити бекап і вийти)
    #   python3 game_tracker.py --check-gmail  (одна перевірка пошти і вийти)
    if "--backup" in sys.argv:
        _load_file_cache()
        _load_sup_cache()
        res = do_backup()
        print(json.dumps({"files": res.get("files"), "cloud": res.get("cloud")},
                         ensure_ascii=False))
        return 0
    if "--check-gmail" in sys.argv:
        print(json.dumps(check_gmail(), ensure_ascii=False))
        return 0

    public_bind = BIND not in ("127.0.0.1", "localhost", "::1")
    if AUTH_MODE == "off" and public_bind:
        if os.environ.get("GT_ALLOW_OPEN") == "1":
            print("=" * 60)
            print("  ⚠  No password + GT_ALLOW_OPEN=1 on " + str(BIND) + " — anyone who reaches this port can open it.")
            print("     Use only on a trusted local network.")
            print("=" * 60)
        else:
            # Безпечний дефолт: без пароля назовні не слухаємо.
            BIND = "127.0.0.1"
            public_bind = False
            print("=" * 60)
            print("  ❌ No password + public bind requested — refusing to expose the dashboard.")
            print("     Listening on 127.0.0.1 only. Set a password in ⚙ → Password,")
            print("     or force open access on a trusted LAN with GT_ALLOW_OPEN=1.")
            print("=" * 60)
    elif not AUTH_PASS and not AUTH_HASH and AUTH_MODE != "off":
        print("  ❌ Empty password in .gt_secrets.json — that opens the dashboard to everyone.")
        print("     Set auth_pass (min 8 chars) and start again.")
        return 2

    weak_pass = (AUTH_PASS == "gametracker2026") or (not AUTH_HASH and len(AUTH_PASS) < 8)
    if AUTH_MODE != "off" and public_bind and weak_pass and os.environ.get("GT_ALLOW_WEAK_PASS") != "1":
        print("=" * 60)
        print("  ❌ Public access with a weak/default password — stopping.")
        print(f"     Listening on {BIND}:{PORT}, but the password is default or shorter than 8 chars.")
        print('     1) у .gt_secrets.json задай:  "auth_pass": "довгий-унікальний-пароль"')
        print("     2) start it again")
        print("     Temporarily allow: GT_ALLOW_WEAK_PASS=1")
        print("=" * 60)
        return 3

    print("=" * 60)
    print("  ▲  Ledger v" + APP_VERSION)
    print("  📊 " + _cl("Угоди · Канали · Склад · Аналітика · Бекапи",
                        "Deals · Channels · Stock · Analytics · Backups",
                        "Сделки · Каналы · Склад · Аналитика · Бэкапы"))
    print("=" * 60 + "\n")

    if AUTH_MODE == "off":
        _open_msg = (_cl("Без пароля — відкритий доступ (задай у ⚙ → Пароль)",
                         "No password — open access (set one in ⚙ → Password)",
                         "Без пароля — открытый доступ (задай в ⚙ → Пароль)")
                     if public_bind else
                     _cl("Без пароля — лише локально, назовні не слухаємо",
                         "No password — local access only, not exposed",
                         "Без пароля — только локально, наружу не слушаем"))
        print("  🔓 " + _open_msg
              + (" · " + _cl("заголовок Access обов'язковий", "Access header required", "заголовок Access обязателен") if REQUIRE_ACCESS else ""))
    else:
        print("  🔐 " + _cl("Пароль увімкнено — вхід лише після логіна",
                        "Password enabled — login required",
                        "Пароль включён — вход только после логина"))
    print()

    _load_file_cache()
    _load_sup_cache()
    _inv_load()
    _load_gmail_state()
    try:
        if _supplier_cache:
            n = _build_compare_index()
            print(f"  ⚖ Compare index: {len(_supplier_cache)} products, "
                  f"дешевше в інших: {n}", flush=True)
    except Exception as e:
        print(f"  ⚠ Compare index: {e}", flush=True)

    Handler.html_bytes = _render_html().encode("utf-8")
    if b"__CSP_NONCE__" not in Handler.html_bytes:
        print("  ❌ ui.py без nonce-плейсхолдера: script-src 'self' заблокує всі "
              "inline-скрипти (порожня сторінка). Перевір, що ui.py відповідає "
              "CSP-релізу.", flush=True)
    try:
        srv = _BoundedHTTPServer((BIND, PORT), Handler)
    except OSError as e:
        print(f"  ❌ Could not bind {BIND}:{PORT} — {e}")
        print("     Close the other tracker instance or set PORT=8766")
        return 1

    scheme = "http"
    opts = _https_opts()
    if opts:
        try:
            import ssl
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(opts[0], opts[1])
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
            scheme = "https"
        except Exception as e:
            print(f"  ⚠ HTTPS did not start: {e}", flush=True)
    elif (_read_json(SETTINGS_FILE, {}) or {}).get("https_enabled"):
        print("  ⚠ HTTPS enabled but cert/key not found — running over HTTP", flush=True)
    _SCHEME = scheme

    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=_backup_loop, daemon=True).start()
    threading.Thread(target=_bg_loop, daemon=True).start()
    threading.Thread(target=_gmail_loop, daemon=True).start()
    threading.Thread(target=_tg_bot_loop, daemon=True).start()
    threading.Thread(target=_watchdog_loop, daemon=True).start()
    threading.Thread(target=_agent_watchdog_loop, daemon=True).start()
    threading.Thread(target=_online_loop, daemon=True).start()
    threading.Thread(target=_fx_usd_cny_loop, daemon=True).start()
    threading.Thread(target=_currency_rate_loop, daemon=True).start()
    threading.Thread(target=_funpay_orders_loop, daemon=True).start()
    threading.Thread(target=_client_backup_loop, daemon=True).start()
    threading.Thread(target=_monitor_loop, daemon=True).start()
    threading.Thread(target=_startup_supplier_refresh,
                     kwargs={"allow_network": os.environ.get("GT_NO_SUPPLIERS") != "1"},
                     daemon=True).start()

    local_ip = _LOCAL_IP or "localhost"
    url = f"{scheme}://localhost:{PORT}"
    print(f"  🌐  {url}")
    if public_bind:
        print(f"  🌍  Listening on {BIND}:{PORT} — reachable from outside")
        if BIND not in ("127.0.0.1", "localhost", "::1"):
            print(f"  📱  Phone URL: {scheme}://{local_ip}:{PORT}")
    elif _is_private_ip(local_ip):
        if BIND not in ("127.0.0.1", "localhost", "::1"):
            print(f"  📱  Phone (WiFi): {scheme}://{local_ip}:{PORT}")
    else:
        print(f"  🖥  Local: {url} — expose it through nginx/domain")
    if public_bind and scheme == "https":
        print("  🔒  HTTPS enabled")
    elif public_bind:
        print("  ⚠  No HTTPS: password and data travel in clear text.")
        print("      Add nginx/Cloudflare with TLS in front, or enable HTTPS in ⚙ → Security.")
    if _gmail_configured():
        print("  📧  Gmail: enabled (checking every 2 min)")
    else:
        print("  📧  " + _cl("Gmail: не налаштовано (⚙ → Gmail)",
                        "Gmail: not configured (⚙ → Gmail)",
                        "Gmail: не настроен (⚙ → Gmail)"))
    print("  " + _cl("Ctrl+C — зупинити", "Ctrl+C — stop", "Ctrl+C — остановить") + "\n" + "-" * 60)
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


if __name__ == "__main__":
    sys.exit(main())