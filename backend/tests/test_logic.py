"""รัน: .venv/Scripts/python -m pytest backend -q
ชุดแรกไม่ใช้ DB; ชุดที่สองทดสอบกับข้อมูลใน PostgreSQL (ข้ามถ้ายังไม่มี DATABASE_URL)"""
import os
import re

import pytest

from app import connection, recommendation as logic
from app import repository as repo


def ing(id="amoxicillin", groups=("penicillin",), cross=(), cautions=()):
    return {"id": id, "groups": list(groups), "cross": list(cross), "cautions": list(cautions)}


def prod(id, price, cost, stock=10, exp=400, returnable=True):
    return {"id": id, "brand": id, "price": price, "cost": cost, "stock": stock, "exp_days": exp, "returnable": returnable}


PEN = {"kind": "group", "key": "penicillin", "label": "กลุ่มเพนิซิลลิน"}


def test_allergy_tags_but_never_cuts_in_every_mode():
    member = {"allergies": [PEN], "conditions": []}
    for mode in logic.MODES:
        r = logic.recommend(ing(), [prod("A", 100, 50)], member, mode)
        assert not r["safety"]["blocked"] and r["safety"]["reasons"]
        top = r["top"][0]
        assert top["watch_rank"] == 3 and {f["level"] for f in top["watch"]} == {"allergy"}
        assert "best" not in {l["kind"] for l in top["labels"]}  # ยามี tag ไม่ติดป้ายแนะนำ


def test_cross_allergy_reason_and_conditions_do_not_cut():
    c = ing("cephalexin", groups=["cephalosporin"], cross=["penicillin"], cautions=["โรคไต"])
    reasons = logic.watch_flags(c, {"allergies": [PEN], "conditions": ["โรคไต"]})
    assert {r["level"] for r in reasons} == {"cross"} and logic.watch_rank(reasons) == 2
    # โรคประจำตัวอย่างเดียวไม่ติด tag (ยังไม่มีข้อมูลอ้างอิงจริง)
    assert logic.watch_flags(c, {"allergies": [], "conditions": ["โรคไต"]}) == []


IBU = {"kind": "ingredient", "key": "ibuprofen", "label": "Ibuprofen", "groups": ["nsaid"], "class_id": "nsaids"}


def test_same_group_and_same_type_as_allergen_are_tagged_not_cut():
    member = {"allergies": [IBU], "conditions": []}
    direct = logic.watch_flags({"id": "ibuprofen", "groups": ["nsaid"], "cross": [], "class_id": "nsaids"}, member)
    assert [f["level"] for f in direct] == ["allergy"] and logic.watch_rank(direct) == 3  # แพ้ตรง ไม่ซ้อน tag กลุ่ม/ประเภท
    both = logic.watch_flags({"id": "naproxen", "groups": ["nsaid"], "cross": [], "class_id": "nsaids"}, member)
    assert {f["level"] for f in both} == {"group", "type"} and logic.watch_rank(both) == 2
    group_only = logic.watch_flags({"id": "aspirin", "groups": ["nsaid"], "cross": [], "class_id": "nsaids_other"}, member)
    assert [f["level"] for f in group_only] == ["group"] and logic.watch_rank(group_only) == 1
    assert logic.watch_flags({"id": "paracetamol", "groups": ["analgesic"], "cross": [], "class_id": "para"}, member) == []


def test_tagged_drugs_rank_below_untagged_regardless_of_score():
    member = {"allergies": [IBU], "conditions": []}
    entries = [
        (ing("ibuprofen", groups=["nsaid"]) | {"class_id": "nsaids"}, [prod("ibu", 1000, 10)]),  # กำไรสูงสุด แต่แพ้ตรง
        (ing("naproxen", groups=["nsaid"]) | {"class_id": "nsaids"}, [prod("nap", 500, 10)]),  # กลุ่ม+ประเภท
        (ing("aspirin", groups=["nsaid"]) | {"class_id": "nsaids_other"}, [prod("asp", 300, 10)]),  # กลุ่มอย่างเดียว
        (ing("para", groups=["analgesic"]), [prod("para", 50, 40)]),  # กำไรน้อยสุด แต่ไม่มี tag
    ]
    for mode in logic.MODES:
        r = logic.recommend_multi(entries, member, mode)
        assert [i["product"]["id"] for i in r["items"]] == ["para", "asp", "nap", "ibu"], mode
        assert r["excluded"] == [] and r["excluded_count"] == 0
        assert r["safe_count"] == 1 and r["watch_count"] == 3
        assert r["items"][0]["labels"][0]["kind"] == "best"
        assert not any(l["kind"] == "best" for i in r["items"][1:] for l in i["labels"])


def test_all_tagged_means_no_best_label():
    member = {"allergies": [PEN], "conditions": []}
    r = logic.recommend_multi([(ing(), [prod("A", 100, 50)])], member)
    assert len(r["items"]) == 1 and r["items"][0]["watch_rank"] == 3
    assert "best" not in {l["kind"] for l in r["items"][0]["labels"]}


def test_out_of_stock_and_expired_excluded():
    ps = [prod("ok", 100, 50), prod("zero", 100, 50, stock=0), prod("old", 100, 50, exp=-5)]
    r = logic.recommend(ing(groups=[]), ps, None)
    assert [t["product"]["id"] for t in r["top"]] == ["ok"] and r["unsellable_count"] == 2


def test_profit_prefers_margin_and_near_expiry_noreturn():
    ps = [prod("hi_margin", 100, 40), prod("near", 100, 60, exp=30, returnable=False)]
    r = logic.recommend(ing(groups=[]), ps, None, "clearance")
    assert r["top"][0]["product"]["id"] == "near"
    kinds = {l["kind"] for l in r["top"][0]["labels"]}
    assert {"best", "expiry", "noreturn"} <= kinds


def test_maxprofit_ranks_by_margin_only():
    ps = [
        prod("high_margin", 100, 30, exp=400),
        prod("near_expiry", 100, 60, exp=20, returnable=False),
    ]
    r = logic.recommend(ing(groups=[]), ps, None, "maxprofit")
    assert r["top"][0]["product"]["id"] == "high_margin"
    assert r["mode"]["w_margin"] == 1.0


def test_maxprofit_ranks_by_baht_not_percent():
    ps = [
        prod("A_80pct_20baht", 25, 5),    # กำไร 80% = 20 บาท
        prod("B_40pct_80baht", 200, 120),  # กำไร 40% = 80 บาท
    ]
    r = logic.recommend(ing(groups=[]), ps, None, "maxprofit")
    assert r["top"][0]["product"]["id"] == "B_40pct_80baht"


def test_window_filter_and_top10_limit():
    ps = [prod(f"p{i}", 100, 50 - i % 5, exp=20 + i * 20) for i in range(15)]
    assert len(logic.recommend(ing(groups=[]), ps, None)["top"]) == 10
    r = logic.recommend(ing(groups=[]), ps, None, window="3")
    assert all(t["product"]["exp_days"] <= 90 for t in r["top"])


needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="ไม่มี DATABASE_URL")


@needs_db
def test_db_flagged_drugs_are_tagged_and_ranked_last_for_any_member_mode_window():
    def hit(kind, key, x):
        return (kind == "ingredient" and key == x["id"]) or (kind == "group" and key in x["groups"])

    def unsafe(i, m):  # เขียนแยกจาก logic.watch_flags (รวมปฏิกิริยารุนแรงและข้อห้ามตามอายุ)
        for a in m["allergies"]:
            if a["kind"] == "ingredient" and a["key"] == i["id"]:
                return True
            if a["kind"] == "group" and (a["key"] in i["groups"] or a["key"] in i["cross"]):
                return True
        for r in rules["interactions"]:
            if r["severity"] == "major" and any(
                (hit(r["a_kind"], r["a_key"], i) and hit(r["b_kind"], r["b_key"], med))
                or (hit(r["b_kind"], r["b_key"], i) and hit(r["a_kind"], r["a_key"], med))
                for med in m["current_meds"]
            ):
                return True
        for r in rules["age_rules"]:
            if r["level"] == "block" and hit(r["scope_kind"], r["scope_key"], i):
                if (r["min_age"] is not None and m["age"] < r["min_age"]) or (
                    r["max_age"] is not None and m["age"] >= r["max_age"]
                ):
                    return True
        return False

    with connection.SessionLocal() as session:
        members = repo.list_members(session)
        rules = repo.get_rules(session)
        ingredients = repo.list_ingredients(session)
        prods = {i["id"]: repo.products_of_ingredient(session, i["id"]) for i in ingredients}
    assert sum(len(v) for v in prods.values()) > 0
    flagged = 0
    # tag เฝ้าระวังไม่ขึ้นกับโหมด/ช่วงหมดอายุ: ทุกสมาชิก x ทุกตัวยาตรวจด้วยโหมดเดียว,
    # ส่วนทุกโหมด x ทุกช่วงเวลา ตรวจกับสมาชิกชุดตัวอย่าง (ตัวยามีหลายร้อยตัว ถ้าตรวจครบทุกคู่จะช้าเกินไป)
    sample = {m["id"] for m in members[::10]}
    for m in members:
        combos = [(mode, w) for mode in logic.MODES for w in ("all", "3", "6", "9")] if m["id"] in sample else [("profit", "all")]
        for i in ingredients:
            for mode, w in combos:
                r = logic.recommend(i, prods[i["id"]], m, mode, w, rules=rules)
                assert len(r["top"]) <= 10
                keys = [(t["watch_rank"], -t["score"]) for t in r["top"]]
                assert keys == sorted(keys)
                if unsafe(i, m):
                    flagged += 1
                    assert not r["safety"]["blocked"] and r["safety"]["reasons"]
                    assert all(t["watch_rank"] >= 2 for t in r["top"])  # แพ้ข้ามกลุ่ม = 2, แพ้ตรง/รุนแรง/อายุ = 3
                for t in r["top"]:
                    assert t["product"]["stock"] > 0 and t["product"]["exp_days"] > 0
    assert flagged > 0


THAI = re.compile(r"[฀-๿]")


@needs_db
def test_orm_names_are_english_only():
    """รายการแนะนำ ชื่อแบรนด์ ชื่อตัวยาในประวัติ และป้ายแพ้ยา ต้องเป็นภาษาอังกฤษล้วน"""
    with connection.SessionLocal() as session:
        suggestions = repo.suggest_names(session)
        members = repo.list_members(session)
        products = [p for i in repo.list_ingredients(session) for p in repo.products_of_ingredient(session, i["id"])]
    assert suggestions and not [n for n in suggestions if THAI.search(n)]
    assert not [p["brand"] for p in products if THAI.search(p["brand"])]
    assert not [a["label"] for m in members for a in m["allergies"] if THAI.search(a["label"])]
    assert not [h["name_en"] for m in members for h in m["history"] if THAI.search(h["name_en"])]


@needs_db
def test_orm_search_by_generic_and_brand():
    with connection.SessionLocal() as session:
        r = repo.search(session, "chlorpheniramine")
        assert [x["ingredient"]["id"] for x in r] == ["chlorpheniramine"]
        brand = repo.products_of_ingredient(session, "chlorpheniramine")[0]["brand"]
        r2 = repo.search(session, brand)
        assert any(x["product"] and x["product"]["brand"] == brand for x in r2)
        assert repo.get_member(session, "NOPE") is None
