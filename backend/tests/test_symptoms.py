"""ทดสอบ: ค้นด้วยอาการ + จัดอันดับข้ามตัวยา (ด่านความปลอดภัยก่อนให้คะแนนทุกโหมด), คะแนนอธิบายได้, ข้อมูลอาการ/เบอร์โทร
ชุดแรกไม่ใช้ DB; ชุดหลังใช้ข้อมูลจริงใน PostgreSQL"""
import os

import pytest

from app import connection, recommendation as logic
from app import repository as repo

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL") and not (os.path.exists(".env")), reason="ไม่มี DATABASE_URL")
RULES = {"interactions": [], "age_rules": []}


def ing(id, groups=(), cautions=()):
    return {"id": id, "name_en": id.title(), "groups": list(groups), "cross": [], "cautions": list(cautions), "category": "x"}


def prod(id, price, cost, exp=300, returnable=True, stock=5):
    return {"id": id, "brand": id, "price": price, "cost": cost, "stock": stock, "exp_days": exp,
            "returnable": returnable, "unit": "แผง", "strength": "-"}


def person(allergies=(), conditions=()):
    return {"age": 40, "allergies": list(allergies), "conditions": list(conditions), "weight_kg": 70.0, "current_meds": []}


def test_pooled_score_parts_sum_to_score_and_rank_across_ingredients():
    entries = [
        (ing("a"), [prod("a1", 100, 50), prod("a2", 100, 80)]),
        (ing("b"), [prod("b1", 60, 20, exp=60, returnable=False)]),
    ]
    r = logic.recommend_multi(entries, None, "profit", RULES)
    assert r["safe_count"] == 3 and r["excluded_count"] == 0
    scores = [i["score"] for i in r["items"]]
    assert scores == sorted(scores, reverse=True)
    for i in r["items"]:
        assert abs(sum(i["parts"].values()) - i["score"]) < 1e-9
    assert r["items"][0]["labels"][0]["kind"] == "best"
    assert r["items"][0]["product"]["id"] == "b1"  # กำไรสูงสุด + ใกล้หมดอายุและคืนไม่ได้


def test_flagged_ingredient_is_tagged_and_ranked_last_in_every_mode():
    allergic = ing("bad", groups=["nsaid"])
    entries = [(allergic, [prod("bad1", 100, 10, exp=30, returnable=False)]), (ing("ok"), [prod("ok1", 100, 90)])]
    member = person(allergies=[{"kind": "group", "key": "nsaid", "label": "NSAIDs"}])
    for mode in logic.MODES:
        r = logic.recommend_multi(entries, member, mode, RULES)
        assert [i["product"]["id"] for i in r["items"]] == ["ok1", "bad1"], mode  # ไม่ตัด แต่ยามี tag อยู่ท้าย
        assert r["excluded_count"] == 0 and r["excluded"] == [] and r["watch_count"] == 1
        assert r["items"][1]["watch"] and r["items"][1]["watch_rank"] == 3 and not r["items"][0]["watch"]


def test_single_ingredient_pool_matches_old_recommend():
    i = ing("x")
    ps = [prod("p1", 100, 40), prod("p2", 90, 60, exp=80), prod("p3", 50, 20, exp=200, returnable=False)]
    old = logic.recommend(i, ps, None, "profit", "all", None, "all", RULES)["top"]
    new = logic.recommend_multi([(i, ps)], None, "profit", RULES)["items"]
    assert [(t["product"]["id"], round(t["score"], 9)) for t in old] == [(t["product"]["id"], round(t["score"], 9)) for t in new]


def test_sellable_only():
    r = logic.recommend_multi([(ing("a"), [prod("gone", 100, 50, stock=0), prod("old", 100, 50, exp=0), prod("ok", 100, 50)])],
                              None, "lowcost", RULES)
    assert [i["product"]["id"] for i in r["items"]] == ["ok"] and r["unsellable_count"] == 2


# ---------- DB / API ----------
@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@needs_db
def test_name_search_tags_flagged_ingredients_and_ranks_them_last_for_any_member():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    with connection.SessionLocal() as s:
        members = repo.list_members(s, with_history=False)
        rules = repo.get_rules(s)
        ings = {i["id"]: i for i in repo.list_ingredients(s)}
    checked = 0
    risky = [m for m in members if m['allergies'] or m['conditions'] or m['current_meds']]
    for m in risky[:6]:  # เลือกเฉพาะคนที่มีความเสี่ยง (แพ้/โรค/ยาประจำ) และจำกัดจำนวน เพราะ DB อยู่ไกล
        for mode, name in (("profit", "ibuprofen"), ("lowcost", "paracetamol"), ("clearance", "amoxicillin")):
            r = c.get("/api/recommend/search", params={"q": name, "member_id": m["id"], "mode": mode}).json()
            for it in r["items"]:
                flags = logic.watch_flags(ings[it["ingredient"]["id"]], m, rules)
                assert it["watch"] == flags and it["watch_rank"] == logic.watch_rank(flags), (m["id"], it["ingredient"]["id"])
                checked += 1
            ranks = [it["watch_rank"] for it in r["items"]]
            assert ranks == sorted(ranks)  # ยามี tag อยู่ท้ายรายการเสมอ
    assert checked > 5


@needs_db
def test_search_requires_a_drug_name(client):
    assert client.get("/api/recommend/search").status_code == 422
    assert client.get("/api/recommend/search", params={"symptoms": "fever"}).status_code == 422  # ไม่รับอาการแล้ว
    r = client.get("/api/recommend/search", params={"q": "paracetamol"}).json()
    assert r["items"] and {i["ingredient"]["id"] for i in r["items"]} == {"paracetamol"}
    assert "alternatives" not in r
    assert client.get("/api/recommend/search", params={"q": "cetirizine", "member_id": "NOPE"}).status_code == 404


@needs_db
def test_members_have_phone_and_history_quantity(client):
    ms = client.get("/api/members").json()
    assert all(m["phone"] for m in ms)
    m = next(x for x in ms)
    for h in client.get(f"/api/members/{m['id']}").json()["history"]:
        assert h["quantity"] >= 1


def test_price_score_is_compared_within_the_same_ingredient_only():
    """ราคาต่ำเทียบเฉพาะตัวยาเดียวกัน: ยาตัวอื่นที่ราคาต่างมากต้องไม่เปลี่ยนคะแนนราคาของตัวยานี้"""
    a = (ing("a"), [prod("a-cheap", 10, 5), prod("a-dear", 30, 15)])
    alone = logic.recommend_multi([a], None, "lowcost", RULES)["items"]
    with_other = logic.recommend_multi(
        [a, (ing("b"), [prod("b1", 500, 100), prod("b2", 5, 2)])], None, "lowcost", RULES
    )["items"]
    by_id = lambda items: {i["product"]["id"]: i for i in items}
    for pid in ("a-cheap", "a-dear"):
        assert abs(by_id(alone)[pid]["parts"]["price"] - by_id(with_other)[pid]["parts"]["price"]) < 1e-9
    assert by_id(with_other)["a-cheap"]["parts"]["price"] > by_id(with_other)["a-dear"]["parts"]["price"]


def test_cheapest_label_is_per_ingredient():
    entries = [(ing("a"), [prod("a1", 10, 5), prod("a2", 30, 15)]), (ing("b"), [prod("b1", 100, 40), prod("b2", 200, 80)])]
    items = logic.recommend_multi(entries, None, "lowcost", RULES)["items"]
    cheap = {i["product"]["id"] for i in items if any(l["kind"] == "cheap" for l in i["labels"])}
    assert cheap == {"a1", "b1"}


def test_lone_product_gets_neutral_price_score_and_no_cheapest_label():
    entries = [(ing("a"), [prod("a1", 10, 5), prod("a2", 30, 15)]), (ing("solo"), [prod("s1", 300, 100)])]
    items = {i["product"]["id"]: i for i in logic.recommend_multi(entries, None, "lowcost", RULES)["items"]}
    assert items["s1"]["parts"]["price"] == logic.MODES["lowcost"]["w_price"] * logic.NEUTRAL_PRICE_SCORE
    assert not any(l["kind"] == "cheap" for l in items["s1"]["labels"])
    assert items["a1"]["parts"]["price"] > items["s1"]["parts"]["price"] > items["a2"]["parts"]["price"]
    same = logic.recommend_multi([(ing("e"), [prod("e1", 10, 5), prod("e2", 10, 4)])], None, "lowcost", RULES)["items"]
    assert all(not any(l["kind"] == "cheap" for l in i["labels"]) for i in same)  # ราคาเท่ากันหมด = ไม่มีตัวเทียบ


# ---------- ยาที่เพิ่งจ่ายนับเป็นยาที่ใช้อยู่ตอนตรวจปฏิกิริยา ----------
WARFARIN_RULES = {"interactions": [
    {"a_kind": "ingredient", "a_key": "warfarin", "b_kind": "group", "b_key": "nsaid", "severity": "major", "note": "bleeding"},
    {"a_kind": "ingredient", "a_key": "warfarin", "b_kind": "ingredient", "b_key": "paracetamol", "severity": "moderate", "note": "inr"},
], "age_rules": []}


def _on_warfarin(recent_days=None):
    med = {"id": "warfarin", "name_en": "Warfarin", "groups": []}
    if recent_days is not None:
        med["recent_days"] = recent_days
    return {"age": 40, "allergies": [], "conditions": [], "weight_kg": 70.0, "current_meds": [med]}


def test_interaction_text_says_whether_med_is_regular_or_recently_dispensed():
    nsaid = ing("ibuprofen", groups=["nsaid"])
    regular = logic.watch_flags(nsaid, _on_warfarin(), WARFARIN_RULES)[0]["text"]
    assert "(ยาที่ใช้อยู่)" in regular
    recent = logic.watch_flags(nsaid, _on_warfarin(3), WARFARIN_RULES)[0]["text"]
    assert "ยาที่เพิ่งจ่ายเมื่อ 3 วันก่อน" in recent
    today = logic.watch_flags(nsaid, _on_warfarin(0), WARFARIN_RULES)[0]["text"]
    assert "ยาที่จ่ายวันนี้" in today
    para = logic.warnings(ing("paracetamol"), _on_warfarin(5), WARFARIN_RULES)[0]["text"]
    assert "เพิ่งจ่ายเมื่อ 5 วันก่อน" in para
    assert "ใช้อยู่" not in logic.warnings(ing("paracetamol"), _on_warfarin(), WARFARIN_RULES)[0]["text"]  # ยาประจำ: ข้อความเดิม


@needs_db
def test_recently_dispensed_med_tags_interacting_drug_but_old_dispense_does_not(client):
    from datetime import date, timedelta

    from sqlalchemy import delete

    from app.models import DispenseHistory
    with connection.SessionLocal() as s:
        base = repo.get_member_for_safety(s, "M012")
        warfarin = next(p for p in repo.products_of_ingredient(s, "warfarin"))
    assert not any(c.get("recent_days") is not None and c["id"] == "warfarin" for c in base["current_meds"])

    def add(days_ago):
        with connection.SessionLocal() as s, s.begin():
            row = DispenseHistory(member_id="M012", product_id=warfarin["id"], dispensed_on=date.today() - timedelta(days=days_ago), quantity=1)
            s.add(row)
            s.flush()
            return row.id

    ids = []
    try:
        ids.append(add(3))
        with connection.SessionLocal() as s:
            m = repo.get_member_for_safety(s, "M012")
            assert any(c["id"] == "warfarin" and c["recent_days"] == 3 for c in m["current_meds"])
        r = client.get("/api/recommend/search", params={"q": "ibuprofen", "member_id": "M012"}).json()
        tagged = {it["ingredient"]["name_en"]: it["watch"] for it in r["items"] if it["watch"]}
        assert "Ibuprofen" in tagged and any("เพิ่งจ่ายเมื่อ 3 วันก่อน" in x["text"] for x in tagged["Ibuprofen"])
        assert r["excluded_count"] == 0
        with connection.SessionLocal() as s:  # รายละเอียดผู้ป่วยในหน้าจอไม่เอายาที่เพิ่งจ่ายไปปนกับ "ยาที่ใช้ประจำ"
            assert not any(c["id"] == "warfarin" for c in repo.get_member(s, "M012", with_history=False)["current_meds"])
    finally:
        with connection.SessionLocal() as s, s.begin():
            s.execute(delete(DispenseHistory).where(DispenseHistory.id.in_(ids)))
    ids = []
    try:
        ids.append(add(40))  # เกินช่วง 30 วัน ไม่นับ
        r = client.get("/api/recommend/search", params={"q": "ibuprofen", "member_id": "M012"}).json()
        assert not any(it["watch"] for it in r["items"] if it["ingredient"]["name_en"] == "Ibuprofen")
    finally:
        with connection.SessionLocal() as s, s.begin():
            s.execute(delete(DispenseHistory).where(DispenseHistory.id.in_(ids)))
