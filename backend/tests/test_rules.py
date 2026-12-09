"""ทดสอบกฎเพิ่ม: ปฏิกิริยาระหว่างยา, ข้อจำกัดตามอายุ, ขนาดยาตามน้ำหนัก, ราคาต่อหน่วย, ตัวเลือกทดแทน, API เลือกจ่ายยา
ชุดแรกไม่ใช้ DB; ชุดหลังใช้ข้อมูลใน PostgreSQL (ข้ามถ้ายังไม่มี DATABASE_URL)"""
import os

import pytest

from app import connection, recommendation as logic
from app import repository as repo
from app.pack_parser import parse_pack

RULES = {
    "interactions": [
        {"a_kind": "ingredient", "a_key": "warfarin", "b_kind": "group", "b_key": "nsaid", "severity": "major", "note": "bleeding"},
        {"a_kind": "ingredient", "a_key": "clopidogrel", "b_kind": "ingredient", "b_key": "omeprazole", "severity": "moderate", "note": "weaker"},
    ],
    "age_rules": [
        {"scope_kind": "ingredient", "scope_key": "aspirin", "min_age": 16.0, "max_age": None, "level": "block", "note": "Reye"},
        {"scope_kind": "group", "scope_key": "nsaid", "min_age": None, "max_age": 65.0, "level": "warn", "note": "elderly"},
    ],
}


def ing(id="x", groups=(), cross=(), cautions=(), category="แก้ปวด"):
    return {"id": id, "groups": list(groups), "cross": list(cross), "cautions": list(cautions), "category": category}


def prod(id, price, cost, **kw):
    return {"id": id, "brand": id, "price": price, "cost": cost, "stock": 10, "exp_days": 400, "returnable": True, **kw}


def person(age=40, meds=(), weight=70.0):
    return {"age": age, "allergies": [], "conditions": [], "weight_kg": weight,
            "current_meds": [{"id": i, "name_en": i.title(), "groups": list(g)} for i, g in meds]}


def test_major_interaction_tags_and_moderate_only_warns():
    r = logic.recommend(ing("ibuprofen", groups=["nsaid"]), [prod("A", 100, 50)], person(meds=[("warfarin", [])]), rules=RULES)
    assert r["top"] and r["top"][0]["watch_rank"] == 3  # รุนแรง = tag เฝ้าระวัง ไม่ตัดยา
    assert not r["safety"]["blocked"] and any(x["level"] == "interaction" for x in r["safety"]["reasons"])
    r = logic.recommend(ing("omeprazole"), [prod("B", 100, 50)], person(meds=[("clopidogrel", [])]), rules=RULES)
    assert r["top"] and r["warnings"] and not r["top"][0]["watch"]  # ปานกลาง = เตือนเฉยๆ ไม่ติด tag


def test_interaction_matches_either_side_and_via_group():
    # ตัวยาที่ค้นคือ warfarin (ฝั่ง A ของกฎ) ผู้ป่วยกิน ibuprofen ซึ่งอยู่กลุ่ม nsaid (ฝั่ง B)
    r = logic.recommend(ing("warfarin"), [prod("W", 100, 50)], person(meds=[("ibuprofen", ["nsaid"])]), rules=RULES)
    assert r["top"][0]["watch_rank"] == 3 and r["safety"]["reasons"]


def test_age_block_tags_and_warn():
    aspirin = ing("aspirin", groups=["nsaid"])
    child = logic.recommend(aspirin, [prod("A", 10, 5)], person(age=10), rules=RULES)
    assert child["top"] and child["top"][0]["watch_rank"] == 3 and any(f["level"] == "age" for f in child["safety"]["reasons"])
    old = logic.recommend(aspirin, [prod("A", 10, 5)], person(age=70), rules=RULES)
    assert not old["top"][0]["watch"] and any("elderly" in w["text"] for w in old["warnings"])
    assert not logic.recommend(aspirin, [prod("A", 10, 5)], person(age=30), rules=RULES)["warnings"]


def test_dose_hint_by_weight():
    para = ing("paracetamol")
    child = person(age=5, weight=15.0)
    liquid = logic.dose_hint(para, {"strength": "120MG/5ML"}, child)
    assert "150-225" in liquid and "6.2-9.4 มล." in liquid
    assert "สูงเกินไป" in logic.dose_hint(para, {"strength": "500MG"}, child)
    assert logic.dose_hint(para, {"strength": "500MG"}, person(age=30, weight=70.0)) is None  # ผู้ใหญ่ไม่แสดง
    assert logic.dose_hint(ing("amoxicillin"), {"strength": "250MG"}, child) is None  # ไม่มีสูตร


def test_pack_parsing_and_unit_price():
    a = parse_pack("SARA 500MG.(เม็ดกลม) 100'S.", "ขวด", "500MG", 125.0)
    assert (a["form_group"], a["pack_qty"], a["unit_price"]) == ("solid", 100, 1.25)
    assert parse_pack("SARA 500MG. 10'S.", "แผง", "500MG", 12.0)["unit_price"] == 1.2
    c = parse_pack("SARA 120MG/5ML.(รสทับทิม) 60ML.", "ขวด", "120MG/5ML", 45.0)
    assert (c["form_group"], c["pack_qty"], c["unit_price"]) == ("liquid", 60.0, 0.75)  # ไม่นับ 5ML ในความแรง
    d = parse_pack("TETRACYCLINE 250MG. 1000'S", "เม็ด", "250MG", 3.0)
    assert (d["pack_qty"], d["unit_price"]) == (1, 3.0)  # หน่วยฐานเป็นเม็ดอยู่แล้ว
    assert parse_pack("FLUDIZOL 200 MG. 10X5'S", "กล่อง", "200MG", 100.0)["pack_qty"] == 50


def test_lowcost_compares_whole_sale_unit_price_within_form_group():
    big = prod("big", 125, 60, form_group="solid", unit_price=0.8)       # ขวดถูกกว่าต่อเม็ด แต่ขายยกขวด 125 บาท
    small = prod("small", 12, 6, form_group="solid", unit_price=1.2)      # แผงขายยกแผง 12 บาท
    syrup = prod("syrup", 45, 25, form_group="liquid", unit_price=0.75)
    r = logic.recommend(ing(), [big, small, syrup], None, "lowcost")
    cheap = {t["product"]["id"] for t in r["top"] if any(l["kind"] == "cheap" for l in t["labels"])}
    # เทียบราคาหน่วยขายทั้งชิ้นของแต่ละชนิด ไม่เทียบข้ามชนิด; ยาน้ำมีตัวเดียว = ไม่มีตัวเทียบ จึงไม่ได้ป้ายราคาประหยัด (ลูกค้าเลือกทางเลือก ก)
    assert cheap == {"small"}
    syrup_item = next(t for t in r["top"] if t["product"]["id"] == "syrup")
    assert syrup_item["parts"]["price"] == logic.MODES["lowcost"]["w_price"] * logic.NEUTRAL_PRICE_SCORE
    assert r["forms"] == {"solid": 2, "liquid": 1}
    only_liquid = logic.recommend(ing(), [big, small, syrup], None, "lowcost", form="liquid")
    assert [t["product"]["id"] for t in only_liquid["top"]] == ["syrup"]


# ---------- ใช้ DB จริง ----------
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="ไม่มี DATABASE_URL")


@needs_db
def test_atomic_stock_decrement_rolls_back_cleanly():
    """ตรวจคำสั่งตัดสต็อกกับ PostgreSQL จริง แต่ rollback เพื่อไม่เปลี่ยนข้อมูลทดสอบ"""
    from datetime import date
    from sqlalchemy import select, update
    from app.models import Product

    with connection.SessionLocal() as s:
        p = s.scalar(select(Product).where(Product.stock > 0, Product.expiry_date > date.today()).limit(1))
        assert p is not None
        product_id, stock_before = p.id, p.stock
        remaining = s.scalar(
            update(Product)
            .where(Product.id == product_id, Product.stock >= 1)
            .values(stock=Product.stock - 1)
            .returning(Product.stock)
        )
        assert remaining == stock_before - 1
        s.rollback()

    with connection.SessionLocal() as s:
        assert s.get(Product, product_id).stock == stock_before


@needs_db
def test_member_has_body_data_and_current_meds():
    with connection.SessionLocal() as s:
        members = repo.list_members(s, with_history=False)
    assert all(m["sex"] in ("M", "F") and m["weight_kg"] and m["height_cm"] and m["bmi"] for m in members)
    assert any(m["current_meds"] for m in members)
    # ตั้งครรภ์เฉพาะเพศหญิง
    assert all(m["sex"] == "F" for m in members if "ตั้งครรภ์" in m["conditions"])


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@needs_db
def test_dispense_allows_flagged_drug_with_tags_and_logs_safe_choice(client):
    with connection.SessionLocal() as s:
        members = repo.list_members(s, with_history=False)
        rules = repo.get_rules(s)
        allergic = next(x for x in members if any(a["key"] == "penicillin" for a in x["allergies"]))
        amox = next(p for p in repo.products_by_ingredients(s, ["amoxicillin"], "cw")["amoxicillin"] if p["stock"] > 0 and p["exp_days"] > 0)
        para_ing = repo.get_ingredient(s, "paracetamol")
        safe = next(x for x in members if not logic.watch_flags(para_ing, x, rules) and 20 <= x["age"] <= 60)
        para = next(p for p in repo.products_by_ingredients(s, ["paracetamol"], "cw")["paracetamol"] if p["stock"] > 0 and p["exp_days"] > 0)
        stock_before = para["stock"]
    # แพ้เพนิซิลลิน -> อะม็อกซีซิลลินไม่ถูกบล็อก เภสัชกรพิจารณาเอง แต่ตรวจตะกร้าแล้วต้องมี tag เฝ้าระวังกำกับ (ไม่ตัดสต็อกในเทสต์นี้)
    r = client.post("/api/basket/check", json={"member_id": allergic["id"], "items": [{"product_id": amox["id"], "quantity": 1}]})
    assert r.status_code == 200 and r.json()["ok"] and r.json()["items"][0]["reasons"]
    assert r.json()["items"][0]["watch_rank"] >= 2
    from sqlalchemy import delete
    from app.models import CwProduct, DispenseLog
    log_id = None
    try:
        r = client.post("/api/dispense", json={
            "product_id": para["id"], "quantity": 1, "member_id": safe["id"], "dispensed_by": "pytest", "searched_ingredient_id": "paracetamol",
            "mode": "profit", "unit": "solid", "exp": "3", "rank": 1, "score": 0.7, "note": "pytest",
        })
        assert r.status_code == 200, r.text
        log_id = r.json()["id"]
        assert r.json()["remaining_stock"] == stock_before - 1
        log = client.get("/api/dispense").json()
        assert any(x["id"] == log_id and x["dispensed_by"] == "pytest" and x["note"] == "pytest" for x in log)
        with connection.SessionLocal() as s:
            saved = s.get(DispenseLog, log_id)
            assert saved.form_filter == "solid"
            assert saved.expiry_window == "3"
        assert client.post("/api/dispense", json={"product_id": "NOPE"}).status_code == 404
    finally:
        with connection.SessionLocal() as s:  # คืนข้อมูลจริงเสมอ แม้ assertion จะล้มเหลว
            if log_id is not None:
                s.execute(delete(DispenseLog).where(DispenseLog.id == log_id))
            s.get(CwProduct, para["id"]).stock = stock_before
            s.commit()


@needs_db
def test_recommend_api_has_form_counts_and_unit_prices(client):
    d = client.get("/api/recommend", params={"ingredient_id": "paracetamol", "form": "all"}).json()
    assert d["forms"] and d["top"]
    assert any(t["product"]["unit_price"] is not None for t in d["top"])
    liquid = client.get("/api/recommend", params={"ingredient_id": "paracetamol", "form": "liquid"}).json()
    assert all(t["product"]["form_group"] == "liquid" for t in liquid["top"])
    assert client.get("/api/recommend", params={"ingredient_id": "paracetamol", "form": "bogus"}).status_code == 422
