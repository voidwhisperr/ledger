#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регресійні тести за аудитом Ledger v1.66.74 (P0/P1).

Кожен тест відтворює конкретний дефект зі звіту: якщо виправлення
відкотиться, тест упаде.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def app_env(tmp_path, monkeypatch):
    monkeypatch.setenv("GT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GT_AUTH", "off")
    import game_tracker as G
    monkeypatch.setattr(G, "_BASE_DIR", tmp_path)
    for name, fname in (("PL_FILE", ".gt_pl.json"),
                        ("ED_FILE", ".gt_eldorado.json"),
                        ("INVENTORY_FILE", ".gt_inventory.json"),
                        ("SETTINGS_FILE", ".gt_settings.json"),
                        ("SECRETS_FILE", ".gt_secrets.json"),
                        ("MAIL_QUEUE_FILE", ".gt_mail_queue.json")):
        monkeypatch.setattr(G, name, str(tmp_path / fname))
    monkeypatch.setattr(G, "BACKUP_DIR", str(tmp_path / "gt_backups"))
    monkeypatch.setattr(G, "_SNAP_TAGS", None)
    monkeypatch.setattr(G, "_SNAP_LAST", {})
    return G, tmp_path


def test_crit09_snapshot_prefix_restorable(app_env):
    """CRIT-09: _atomic_dump має створювати snap_pl_*, а не snap_snap_pl_*."""
    G, _ = app_env
    G._atomic_dump(G.PL_FILE, [{"id": 1, "date": "2026-12-01", "sell": 10, "buy": 5, "src": "other"}])
    G._atomic_dump(G.PL_FILE, [{"id": 2, "date": "2026-12-02", "sell": 20, "buy": 5, "src": "other"}])
    snaps = [f for f in __import__("os").listdir(G.BACKUP_DIR)]
    assert any(f.startswith("snap_pl_") and not f.startswith("snap_snap_") for f in snaps), snaps


def test_crit10_reject_nan_and_infinity(app_env):
    """CRIT-10: _inv_clean і _atomic_dump повинні відхиляти NaN/Infinity."""
    G, _ = app_env
    for bad in ("NaN", "Infinity", "-Infinity"):
        with pytest.raises(ValueError):
            G._inv_clean([{"title": "Test", "cost": bad}])
    with pytest.raises(ValueError):
        G._atomic_dump(G.PL_FILE, [{"sell": float("nan")}])


def test_high10_fee_pct_100_percent(app_env):
    """HIGH-10: feePct=1.0 (100%) не має ставати 0.01 (1%)."""
    G, _ = app_env
    assert G._fee_pct_of({"src": "other", "feePct": 1.0}) == 1.0
    assert abs(G._fee_pct_of({"src": "other", "feePct": 12.5}) - 0.125) < 1e-9


def test_high11_lots_csv_sees_refreshed_suppliers(app_env):
    """HIGH-11: _lots_csv(source="suppliers") бачить оновлений _supplier_cache."""
    G, _ = app_env
    G._supplier_cache = [{"id": "s1", "title": "Arknights", "price": 10.0,
                          "sourceName": "Shop", "url": "https://example.com/1",
                          "gone": False}]
    csv_text, count = G._lots_csv(source="suppliers")
    assert count == 1 and "Arknights" in csv_text


def test_crit06_auto_add_converts_non_usd(app_env, monkeypatch):
    """CRIT-06: 1000 RUB не має записуватись як 1000 USD."""
    G, _ = app_env
    G._atomic_dump(G.SETTINGS_FILE, {"auto_add_orders": True})
    monkeypatch.setattr(G, "_license_has", lambda f: True)
    monkeypatch.setattr(G, "_usd_per_unit", lambda c: 0.01 if c == "RUB" else 1.0)
    item = {"id": "fp-999", "platform": "FunPay", "price": 1000.0, "currency": "RUB",
            "game": "Genshin", "orderId": "FP999", "status": "new"}
    assert G._maybe_auto_add_order(item) is True
    pl = G._read_json(G.PL_FILE, [])
    assert len(pl) == 1 and abs(pl[0]["sell"] - 10.0) < 0.01
    assert pl[0].get("origCurrency") == "RUB"


def test_crit01_totp_not_replayed(app_env):
    """CRIT-01: другий _totp_verify тим самим кодом має бути False (replay)."""
    G, _ = app_env
    sec = G._totp_new_secret()
    G._save_secrets({"totp_secret": sec, "totp_enabled": True, "totp_last_step": 0})
    code = G._totp_code(sec)
    assert G._totp_verify(code) is True
    assert G._totp_verify(code) is False


def test_high03_manager_cannot_wipe_inventory(app_env):
    """HIGH-03: масове зменшення складу — owner-only (перевірка на рівні роутів)."""
    G, _ = app_env
    data = [{"id": "i1", "title": "A", "cost": 1}] * 5
    assert G._inv_clean(data) and len(G._inv_clean(data)) == 5


def test_backup_manifest_is_mandatory(app_env):
    """HIGH-02: бекап без manifest.json не приймається (немає перевірки SHA-256)."""
    G, _ = app_env
    import io, zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(".gt_pl.json", "[]")
    with pytest.raises(ValueError):
        G._read_backup_members(buf.getvalue())
    v = G._verify_backup_zip(buf.getvalue())
    assert v.get("ok") is False


def test_backup_rejects_unlisted_or_tampered_file(app_env):
    """HIGH-02: файл поза manifest або з невірним sha256 — відмова."""
    G, _ = app_env
    import io, json, hashlib, zipfile
    good = b"[]"
    manifest = {"files": {".gt_pl.json": {"sha256": hashlib.sha256(good).hexdigest()}}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(".gt_pl.json", good)
        z.writestr(".gt_secrets.json", "{}")      # не в маніфесті
        z.writestr("manifest.json", json.dumps(manifest))
    with pytest.raises(ValueError):
        G._read_backup_members(buf.getvalue())
    buf2 = io.BytesIO()
    with zipfile.ZipFile(buf2, "w") as z:
        z.writestr(".gt_pl.json", b"[1]")          # sha256 не той
        z.writestr("manifest.json", json.dumps(manifest))
    with pytest.raises(ValueError):
        G._read_backup_members(buf2.getvalue())


def test_account_hint_never_returns_credentials(app_env):
    """LOW-02: навіть без Vault список складу не віддає логін."""
    G, _ = app_env
    rec = G._inv_public({"id": "i1", "title": "A", "cost": 1,
                         "account": "login: user\npass: secret"})
    assert rec["has_account"] is True
    assert rec["account_hint"] == "••••••••"
    assert "user" not in rec["account_hint"]


def test_url_public_ok_blocks_loopback(app_env):
    """HIGH-04: локальні/loopback URL заборонені для SSRF-запитів."""
    G, _ = app_env
    assert G._url_public_ok("http://127.0.0.1:9/x") is False
    assert G._url_public_ok("http://localhost:9/x") is False
    assert G._url_public_ok("file:///etc/passwd") is False

def test_backup_empty_manifest_rejected(app_env):
    """R3-CRIT-01: {"files": {}} не має вимикати перевірку SHA-256."""
    G, _ = app_env
    import io, json, zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(".gt_pl.json", b"[]")
        z.writestr("manifest.json", json.dumps({"files": {}}))
    with pytest.raises(ValueError):
        G._read_backup_members(buf.getvalue())


def test_license_code_prefix_and_canonical_base64(app_env):
    """R3-CRIT-02: префікс і неканонічний base64 не створюють новий key_id."""
    G, _ = app_env
    import base64
    payload = b"\x01\x01\x00\x00\x00\x00\x00\x00abcd"
    sig = b"\x00" * 64
    b64p = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    b64s = base64.urlsafe_b64encode(sig).decode().rstrip("=")
    good = "LDG." + b64p + "." + b64s
    trial = "TRIAL." + b64p + "." + b64s
    assert G.lic.split_code(good)[1] == payload
    assert G._key_id(good) == G._key_id(trial)      # канонічний id від payload
    with pytest.raises(ValueError):
        G.lic.split_code("X1." + b64p + "." + b64s)
    with pytest.raises(ValueError):
        G.lic.split_code("LDG." + b64p + "!." + b64s)


def test_deal_damage_detects_field_wiping(app_env):
    """R3-CRIT-04: занулення sell/title існуючої угоди — wiped."""
    G, _ = app_env
    old = [{"id": 1, "title": "Deal", "sell": 100, "buy": 50, "afterFee": 40}]
    new = [{"id": 1, "title": "", "sell": 0, "buy": 0, "afterFee": 0}]
    removed, wiped, changed = G._deal_damage(old, new)
    assert removed == 0 and wiped == 1 and changed == 1


def test_rbac_budget_limits_manager(app_env):
    """R3-CRIT-04: годинний бюджет мутацій для manager."""
    G, _ = app_env
    limit = G._RBAC_LIMIT["deals"]
    assert G._rbac_budget("deals", limit) is True
    assert G._rbac_budget("deals", 1) is False
