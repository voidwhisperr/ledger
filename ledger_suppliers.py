#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Постачальники: скрейпінг, кеш, порівняння цін, сповіщення. Витягнуто з game_tracker.py."""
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



def _load_file_cache():
    try:
        if os.path.exists(_G()._CACHE_FILE):
            d = json.loads(open(_G()._CACHE_FILE, encoding="utf-8").read())
            _G()._supplier_seen = d.get("sup_seen", {}) or {}
            if _G()._supplier_seen:
                print(f"  📦 Supplier cache: {len(_G()._supplier_seen)} products", flush=True)
    except Exception as e:
        print(f"  ⚠ Cache read failed: {e}")


def _load_sup_cache():
    """Кеш products постачальників на диску — щоб перезапуск не обнуляв вкладку."""
    try:
        if os.path.exists(_G().SUP_CACHE_FILE):
            d = json.loads(open(_G().SUP_CACHE_FILE, encoding="utf-8").read())
            if isinstance(d, list) and d:
                # Mutate in place: other modules receive this list through
                # bind(), so rebinding would leave them with the stale empty one.
                _G()._supplier_cache[:] = d
                print(f"  📦 Product cache: {len(_G()._supplier_cache)}", flush=True)
    except Exception as e:
        print(f"  ⚠ Product cache read failed: {e}")


def _sup_status():
    d = _G()._read_json(_G().SUP_TS_FILE, {}) or {}
    return {"ts": int(d.get("ts") or 0),
            "attempt": int(d.get("attempt") or d.get("ts") or 0)}


def _sup_hours():
    st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
    try:
        return max(1.0, float(st.get("sup_hours") or 8))
    except Exception:
        return 8.0


def _sup_due():
    s = _G()._sup_status()
    return (time.time() - s["attempt"]) >= _G()._sup_hours() * 3600 or not _G()._supplier_cache


def _sup_mark(ok):
    d = _G()._read_json(_G().SUP_TS_FILE, {}) or {}
    now = int(time.time())
    if ok:
        d["ts"] = now
    d["attempt"] = now
    d["ok"] = bool(ok)
    try:
        _G()._atomic_dump(_G().SUP_TS_FILE, d)
    except Exception:
        pass


def _refresh_suppliers(reason=""):
    """Оновлює кеш постачальників. Збій одного не стирає дані інших.

    Раніше `_supplier_cache = new_cache` затирав усе, навіть якщо 1 з 4 сайтів
    відповів помилкою — товари цього постачальника зникали з UI і з кешу.
    """
    if not _G()._refresh_lock.acquire(blocking=False):
        print("  ⏳ Refresh already running — skipped", flush=True)
        return {"count": len(_G()._supplier_cache), "failed": {}, "sale": 0, "gone": 0,
                "busy": True}
    try:
        return _G()._refresh_suppliers_inner(reason)
    finally:
        _G()._refresh_lock.release()


def _refresh_suppliers_inner(reason=""):
    if not _G().SUPPLIERS:
        print("  ⚠ No suppliers configured — keeping cached products", flush=True)
        return {"count": len(_G()._supplier_cache), "failed": {},
                "sale": sum(1 for p in _G()._supplier_cache if p.get("isOnSale") and not p.get("gone")),
                "gone": sum(1 for p in _G()._supplier_cache if p.get("gone"))}
    if reason:
        print(f"\n  📦 " + _G()._cl(f"Оновлення постачальників ({reason})...", f"Supplier refresh ({reason})...", f"Обновление поставщиков ({reason})..."), flush=True)
    _G()._price_drops.clear()
    _G()._new_products.clear()
    fresh, ok_keys, failed = [], set(), {}
    for key in _G().SUPPLIERS:
        try:
            fresh.extend(_G().fetch_supplier(key, is_first_run=False))
            ok_keys.add(key)
        except Exception as ex:
            failed[key] = str(ex)
            print(f"  ⚠ {key}: {ex}", flush=True)
        time.sleep(15)     # не бити по всіх сайтах одночасно; дати лімітам відпочити
    merged = _G()._merge_supplier_cache(fresh, ok_keys)
    _G()._sup_mark(bool(ok_keys))
    try:
        if merged:
            _G()._save_sup_cache()
        _G()._save_file_cache()
    except Exception as e:
        print(f"  ⚠ Supplier cache: {e}", flush=True)
    _G()._notify_new_products()
    print("  💳 " + _G()._cl("ScraperAPI сьогодні: ", "ScraperAPI today: ", "ScraperAPI сегодня: ") + f"{_G()._scraper_state.get('used', 0)}"
          f"/{_G()._scraper_state.get('limit', 30)}", flush=True)
    sale = sum(1 for p in _G()._supplier_cache if p.get("isOnSale") and not p.get("gone"))
    gone = sum(1 for p in _G()._supplier_cache if p.get("gone"))
    _G()._notify_price_drops()
    tail = f" | ⚠ не оновлено: {', '.join(failed)}" if failed else ""
    print("  ✅ " + _G()._cl("Постачальники: ", "Suppliers: ", "Поставщики: ") + f"{len(_G()._supplier_cache)} " + _G()._cl("товарів", "products", "товаров")
          + " | " + _G()._cl("знижки", "on sale", "скидки") + f": {sale} | " + _G()._cl("зникли", "gone", "исчезли") + f": {gone}{tail}", flush=True)
    return {"count": len(_G()._supplier_cache), "failed": failed, "sale": sale, "gone": gone}


def _merge_supplier_cache(fresh, ok_keys):
    """Свіжі дані + старі для тих сайтів, що не відповіли, + маркери зниклих."""
    if not _G().SUPPLIERS:
        return _G()._supplier_cache or []
    now = int(time.time())
    old = _G()._supplier_cache or []
    old_by_key = {k: [p for p in old if p.get("source") == k] for k in _G().SUPPLIERS}
    fresh_ids = {p.get("id") for p in fresh}
    restocked = [p for k in _G().SUPPLIERS for p in old_by_key.get(k) or []
                 if p.get("gone") and p.get("id") in fresh_ids]
    merged = list(fresh)
    for key in _G().SUPPLIERS:
        for p in old_by_key.get(key) or []:
            if p.get("id") in fresh_ids:
                continue
            if key not in ok_keys:
                merged.append(p)              # сайт не відповів — не вважаємо зниклим
                continue
            if p.get("gone"):
                if now - int(p.get("gone_at") or now) <= _G().GONE_TTL:
                    merged.append(p)          # ще показуємо як «зникло»
                continue
            last_seen = int(p.get("last_seen") or p.get("seen_at") or 0)
            if last_seen and now - last_seen > 30 * 86400:
                continue                      # давно не бачили — не маркуємо
            merged.append({**p, "gone": True, "gone_at": now, "available": False,
                           "was_price": p.get("price"), "last_seen": last_seen or now})
    # In-place, so every module that bound this list (ledger_reports._lots_csv)
    # sees the merged products instead of the stale empty list.
    _G()._supplier_cache[:] = merged
    if restocked:
        _G()._notify_restock(restocked)
    try:
        _G()._build_compare_index()
    except Exception as e:
        print(f"  ⚠ Compare index: {e}", flush=True)
    return merged


def _supplier_counts():
    """Кількість products по джерелах (без «зниклих»)."""
    return {k: sum(1 for x in _G()._supplier_cache
                   if x.get("source") == k and not x.get("gone")) for k in _G().SUPPLIERS}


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


def _build_compare_index():
    """Індекс «та сама гра» + карта «де дешевше» — після кожного оновлення.

    Без індексу порівняння 1571 товару було б O(n²) на кожен запит; з індексом
    по першому слову назви — кілька тисяч порівнянь.
    """
    index, parts = {}, {}
    for p in (_G()._supplier_cache or []):
        if p.get("gone"):
            continue
        r, core = _G()._title_parts(p.get("title"))
        if len(core) < 2:
            continue
        parts[p.get("id")] = (r, core)
        # індекс по КОЖНОМУ слову: інакше пари з різним першим словом
        # (напр. "Genshin Impact" / "Impact ...") ніколи не порівнювались
        for _w in core:
            index.setdefault(_w, []).append(p)
    cheaper = {}
    for p in (_G()._supplier_cache or []):
        pid = p.get("id")
        info = parts.get(pid)
        if not info or p.get("gone"):
            continue
        r_me, core_me = info
        p_me = float(p.get("price") or 0)
        if p_me <= 0:
            continue
        best = None
        _cand = {}
        for _w in core_me:
            for _q in index.get(_w, []):
                if _q.get("id"):
                    _cand[_q.get("id")] = _q
        for q in _cand.values():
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
    _G()._cmp_index, _G()._cmp_parts, _G()._cheaper_map = index, parts, cheaper
    return len(cheaper)


def _notify_news(new_items):
    if not _G()._tg_flag("new"):
        return 0
    """Одне повідомлення: що нового з'явилось у магазинах."""
    if not new_items:
        return 0
    cfg = _G()._tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_new", True)):
        return 0
    lines = ["🆕 <b>Нові акаунти у постачальників</b> (%d)" % len(new_items)]
    for it in new_items[:10]:
        lines.append("• <b>%s</b> — %s\n  %s"
                     % (_html_mod.escape(it["title"][:70]),
                        _html_mod.escape(it["source"]),
                        _html_mod.escape(str(it.get("url") or ""), quote=True)))
    _G()._tg_send("\n".join(lines))
    return min(len(new_items), 10)


def _notify_new_products():
    if not _G()._tg_flag("new"):
        return 0
    """Алерт про новинки, знайдені під час повного оновлення."""
    items, _G()._new_products = _G()._new_products, []
    if not items:
        return 0
    st0 = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
    if st0.get("alerts_only_my_games", True):
        allowed = _G()._my_games()
        items = [x for x in items if _G()._alert_relevant(x.get("title"), allowed)]
        if not items:
            return 0
    items.sort(key=lambda x: x.get("price") or 0)
    cfg = _G()._tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_new", True)):
        return 0
    lines = ["🆕 <b>Нові акаунти</b> (%d)" % len(items)]
    for it in items[:10]:
        lines.append("• <b>%s</b> — $%.2f · %s\n  %s"
                     % (_html_mod.escape(it["title"][:60]), float(it.get("price") or 0),
                        _html_mod.escape(it["source"]),
                        _html_mod.escape(str(it.get("url") or ""), quote=True)))
    _G()._tg_send("\n".join(lines))
    return min(len(items), 10)


def _notify_price_drops():
    if not _G()._tg_flag("price"):
        return 0
    """Одне агреговане повідомлення про зниження цін після оновлення."""
    drops, _G()._price_drops = _G()._price_drops, []
    if not drops:
        return 0
    cfg = _G()._tg_cfg()
    if not (cfg.get("enabled") and cfg.get("token") and cfg.get("chat_id")
            and cfg.get("notify_price", True)):
        return 0
    st = _G()._read_json(_G().SETTINGS_FILE, {}) or {}
    if st.get("alerts_only_my_games", True):
        allowed = _G()._my_games()
        before = len(drops)
        drops = [d for d in drops if _G()._alert_relevant(d.get("title"), allowed)]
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
    res = _G()._tg_send("\n".join(lines))
    if res.get("ok"):
        print(f"  📉 TG: {len(top)} price drops", flush=True)
    return len(top)


def _compare_products(pid, limit=12):
    """Той самий товар в інших магазинах: та сама гра, регіон і схожа ціна.

    Поріг підібрано на реальному каталозі (2116 products): без нього 95%
    «збігів» були різними іграми через спільні слова-маркетинг.
    """
    me = next((p for p in (_G()._supplier_cache or []) if p.get("id") == pid), None)
    if not me:
        return {"ok": False, "error": "товар не знайдено"}
    r_me, core_me = _G()._cmp_core(pid)
    if len(core_me) < 2:
        return {"ok": True, "product": _G()._cmp_product(me), "matches": [], "best": None}
    p_me = float(me.get("price") or 0)
    candidates = _G()._cmp_index.get(core_me[0]) if _G()._cmp_index else (_G()._supplier_cache or [])
    scored = []
    for p in candidates or []:
        if p.get("id") == me.get("id") or p.get("gone"):
            continue
        if p.get("source") == me.get("source"):
            continue                       # шукаємо саме в інших магазинах
        r_p, core_p = _G()._cmp_core(p.get("id"))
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
        m = _G()._cmp_product(p)
        m["match"] = round(score * 100)
        m["diff"] = round((p.get("price") or 0) - p_me, 2)
        matches.append(m)
    best = min(matches, key=lambda m: m.get("price") or 0) if matches else None
    return {"ok": True, "product": _G()._cmp_product(me), "matches": matches, "best": best}


def fetch_supplier(key, is_first_run=False):
    src = _G().SUPPLIERS[key]; products = []; page = 1
    # «база» може прийти з налаштувань/бандла — перевіряємо перед мережею
    if not _G()._url_public_ok(src.get("base")):
        raise RuntimeError(f"{src['name']}: небезпечна адреса постачальника "
                           "(дозволено лише публічний http/https)")
    blocked = _G()._direct_blocked(key)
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
                _G()._pace_direct()
            url = raw_url
            used_key = None
            if is_scraper:
                if not _G()._scraper_allow():
                    print(" ⛔ ScraperAPI daily limit", end="", flush=True)
                    if page == 1:
                        raise RuntimeError(f"{src['name']}: денний ліміт ScraperAPI")
                    break
                used_key = _G()._scraper_key()
                if not used_key:
                    print(" ⛔ no keys with quota left", end="", flush=True)
                    if page == 1:
                        raise RuntimeError(f"{src['name']}: усі ключі ScraperAPI вичерпані")
                    break
                _G()._scraper_take()
                url = ("https://api.scraperapi.com?api_key=%s&url=%s"
                       % (used_key, urllib.parse.quote(raw_url, safe="")))
            try:
                headers = {"User-Agent": _G().UA, "Accept": "application/json"}
                req = urllib.request.Request(url, headers=headers)
                with _G()._safe_opener.open(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode())
                    items = data.get("products", [])
                if is_scraper:
                    try:
                        st = _G()._scraper_state.setdefault("keys", {})
                        if not isinstance(st, dict):
                            st = _G()._scraper_state["keys"] = {}
                        info = st.setdefault(used_key[-6:], {})
                        info["used"] = int(info.get("used") or 0) + 1
                        _G()._scraper_save()
                    except Exception as _e:
                        print(f" [key-stat {_e}]", end="", flush=True)
                break
            except urllib.error.HTTPError as ex:
                if not is_scraper and ex.code == 429:
                    # 429 тримається довше за Retry-After — не чекаємо, а
                    # блокуємо сайт на 20 хв і йдемо через ScraperAPI.
                    # Повернення на прямий доступ робить _probe_direct() кожні 5 хв.
                    _G()._mark_direct_blocked(key, 1200)
                    blocked = True
                if is_scraper and ex.code in (401, 403, 429):
                    _G()._ban_key(used_key, 1800, "HTTP %s" % ex.code)
                print(f" ⚠{'[ScraperAPI]' if is_scraper else '[direct]'}HTTP {ex.code}",
                      end="", flush=True)
            except Exception as ex:
                # бан лише за мережеві збої, не за помилки обліку
                if is_scraper and isinstance(ex, (urllib.error.URLError, TimeoutError,
                                                  ConnectionError, OSError)):
                    _G()._ban_key(used_key, 900, str(ex)[:40])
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
            prev = _G()._supplier_seen.get(pid)
            if not prev:
                if not is_first_run:
                    _G()._new_products.append({
                        "title": (p.get("title") or "")[:70], "price": price,
                        "source": src["name"],
                        "url": f"{src['base']}/products/{p.get('handle','')}"})
                # Новий товар: якщо перший запуск — seen_at=0 (не показуємо як нове)
                _G()._supplier_seen[pid] = {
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
                            _G()._price_drops.append({
                                "id": pid, "title": p.get("title", "")[:70],
                                "old": round(old_price, 2), "new": round(price, 2),
                                "pct": (price / old_price - 1) * 100,
                                "source": src["name"], "url": f"{src['base']}/products/{p.get('handle','')}",
                            })
                    prev["price"] = price
                    prev["available"] = avail
            seen_info = _G()._supplier_seen[pid]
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


def _startup_supplier_refresh(allow_network=True):
    """Оновлення постачальників у фоні — вже після старту сервера."""
    try:
        last_ts = 0
        try:
            with open(_G().SUP_TS_FILE, encoding="utf-8") as f:
                last_ts = int(json.load(f).get("ts", 0) or 0)
        except Exception:
            pass
        now_ts = int(time.time())
        st = _G()._sup_status()
        if not _G()._sup_due() and _G()._supplier_cache:
            print("  📦 " + _G()._cl("Постачальники: кеш ", "Suppliers: cache ", "Поставщики: кэш ") + f"{len(_G()._supplier_cache)} " + _G()._cl("товарів", "products", "товаров") + " "
                  f"(оновлено {max(0, (now_ts - st['ts']) // 60)} хв тому, "
                  f"інтервал {int(_G()._sup_hours())} год)", flush=True)
            return
        if not allow_network:
            return
        print("\n  📦 " + _G()._cl("Завантажую постачальників у фоні (дашборд уже працює)...", "Loading suppliers in background (dashboard is ready)...", "Загружаю поставщиков в фоне (дашборд уже работает)..."), flush=True)
        is_first_run = len(_G()._supplier_seen) == 0
        _G()._price_drops.clear()
        fresh, ok_keys = [], set()
        for key in _G().SUPPLIERS:
            try:
                fresh.extend(_G().fetch_supplier(key, is_first_run))
                ok_keys.add(key)
            except Exception as ex:
                print(f"  ⚠ {key}: {ex}", flush=True)
        if ok_keys:
            _G()._merge_supplier_cache(fresh, ok_keys)
            _G()._sup_mark(True)
            _G()._save_file_cache()
            _G()._save_sup_cache()
        else:
            _G()._sup_mark(False)
        _G()._notify_price_drops()
        sale = sum(1 for p in _G()._supplier_cache if p.get("isOnSale") and not p.get("gone"))
        gone = sum(1 for p in _G()._supplier_cache if p.get("gone"))
        print(f"\n  ✅ Suppliers: {len(_G()._supplier_cache)} products | 🔥 Sale: {sale}"
              f" | 🗑 gone: {gone}\n", flush=True)
    except Exception as e:
        print(f"  ⚠ Suppliers: {e}", flush=True)
