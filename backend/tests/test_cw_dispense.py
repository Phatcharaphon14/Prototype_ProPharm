"""จ่ายยาจากสินค้า CW: ตัดสต็อก cw_products + บันทึก log/ประวัติ (ใช้ DB จริง; คืนค่าเดิมหลังทดสอบ)"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not os.path.exists(
    os.path.join(os.path.dirname(__file__), "..", ".env")), reason="ไม่มี DATABASE_URL")


@pytest.fixture()
def env():
    from app.connection import SessionLocal
    from app.main import app
    from app.models import CwProduct, DispenseHistory, DispenseLog
    with SessionLocal() as s:
        prod = s.scalars(select(CwProduct).where(CwProduct.skip_reason.is_(None), CwProduct.stock >= 3)).first()
        if not prod:
            pytest.skip("ยังไม่ได้ sync CW")
        member_id = s.scalar(select(func.min(DispenseHistory.member_id)))
        log_max = s.scalar(select(func.coalesce(func.max(DispenseLog.id), 0)))
        hist_max = s.scalar(select(func.coalesce(func.max(DispenseHistory.id), 0)))
        pid, stock = prod.id, prod.stock
    yield TestClient(app), pid, stock, member_id
    with SessionLocal() as s:  # คืนสต็อกและลบแถวที่ทดสอบสร้าง
        s.execute(update(CwProduct).where(CwProduct.id == pid).values(stock=stock))
        s.execute(delete(DispenseLog).where(DispenseLog.id > log_max))
        s.execute(delete(DispenseHistory).where(DispenseHistory.id > hist_max))
        s.commit()


def stock_of(pid):
    from app.connection import SessionLocal
    from app.models import CwProduct
    with SessionLocal() as s:
        return s.get(CwProduct, pid).stock


def test_batch_dispense_cuts_cw_stock_and_writes_history(env):
    c, pid, stock, member_id = env
    chk = c.post("/api/basket/check", json={"member_id": member_id, "items": [{"product_id": pid, "quantity": 2}]})
    assert chk.status_code == 200 and chk.json()["ok"]
    r = c.post("/api/dispense/batch", json={"member_id": member_id, "items": [{"product_id": pid, "quantity": 2}]})
    assert r.status_code == 200, r.text
    assert r.json()["items"][0]["remaining_stock"] == stock - 2 == stock_of(pid)

    from app.connection import SessionLocal
    from app.models import DispenseHistory
    with SessionLocal() as s:
        h = s.scalars(select(DispenseHistory).where(DispenseHistory.product_id == pid).order_by(DispenseHistory.id.desc())).first()
        assert h.quantity == 2 and h.ingredient_id and h.brand  # ไม่พึ่งตาราง products


def test_over_quantity_is_rejected_without_cutting_stock(env):
    c, pid, stock, _ = env
    r = c.post("/api/dispense/batch", json={"items": [{"product_id": pid, "quantity": stock + 1}]})
    assert r.status_code == 409 and stock_of(pid) == stock


def test_single_dispense_endpoint(env):
    c, pid, stock, _ = env
    r = c.post("/api/dispense", json={"product_id": pid, "quantity": 1})
    assert r.status_code == 200, r.text
    assert r.json()["remaining_stock"] == stock - 1


def _live(monkeypatch, qty, exp):
    from datetime import date
    from app import cw_sync
    from app.services import dispense as main
    monkeypatch.setattr(main, "cw_configured", lambda: True)
    monkeypatch.setenv("CW_LIVE_CHECK", "1")
    monkeypatch.setattr(cw_sync, "fetch_live_lots", lambda client, ids, workers=6: {i: (qty, exp) for i in ids})
    monkeypatch.setattr(main, "CwClient", lambda: type("C", (), {"close": lambda self: None})())
    return date


def test_live_check_rejects_when_cw_has_less_stock(env, monkeypatch):
    from datetime import date, timedelta
    c, pid, stock, _ = env
    _live(monkeypatch, 0, date.today() + timedelta(days=300))
    r = c.post("/api/dispense/batch", json={"items": [{"product_id": pid, "quantity": 1}]})
    assert r.status_code == 409 and "CW" in r.json()["detail"]["message"]
    assert stock_of(pid) == 0  # อัปเดตตารางเราตาม CW สด (fixture คืนค่าเดิมให้หลังเทสต์)


def test_live_check_ok_syncs_stock_then_cuts(env, monkeypatch):
    from datetime import date, timedelta
    from app.connection import SessionLocal
    from app.models import CwProduct
    c, pid, stock, _ = env
    with SessionLocal() as s:
        old_exp = s.get(CwProduct, pid).expiry_date
    _live(monkeypatch, 50, date.today() + timedelta(days=400))
    try:
        r = c.post("/api/dispense/batch", json={"items": [{"product_id": pid, "quantity": 2}]})
        assert r.status_code == 200 and r.json()["live_check"] == "ok"
        assert r.json()["items"][0]["remaining_stock"] == 48
    finally:
        with SessionLocal() as s:
            s.execute(update(CwProduct).where(CwProduct.id == pid).values(expiry_date=old_exp))
            s.commit()


def test_live_check_unavailable_falls_back_to_synced_data(env, monkeypatch):
    from app import cw_sync
    from app.services import dispense as main
    c, pid, stock, _ = env
    monkeypatch.setattr(main, "cw_configured", lambda: True)
    monkeypatch.setenv("CW_LIVE_CHECK", "1")
    monkeypatch.setattr(main, "CwClient", lambda: type("C", (), {"close": lambda self: None})())

    def boom(*a, **k):
        raise RuntimeError("CW ล่ม")
    monkeypatch.setattr(cw_sync, "fetch_live_lots", boom)
    r = c.post("/api/dispense/batch", json={"items": [{"product_id": pid, "quantity": 1}]})
    assert r.status_code == 200 and r.json()["live_check"] == "unavailable" and r.json()["items"][0]["remaining_stock"] == stock - 1
