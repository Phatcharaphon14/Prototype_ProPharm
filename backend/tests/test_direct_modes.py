"""โหมดเรียงตรง: กำไรสูงสุด / ราคาต่ำสุด / เหลืออายุน้อยสุด (ไม่ใช้คะแนนถ่วงน้ำหนัก ไม่ใช้ DB)"""
import pytest

from app import recommendation as logic


def ing(id="paracetamol", groups=()):
    return {"id": id, "name_en": id, "groups": list(groups), "cross": [], "cautions": [], "class_id": None}


def prod(id, price, cost, exp, stock=10, returnable=True):
    return {"id": id, "brand": id, "price": price, "cost": cost, "stock": stock, "exp_days": exp,
            "returnable": returnable, "form_group": "solid", "unit": "เม็ด"}


PRODUCTS = [
    prod("A", price=100, cost=60, exp=400),   # กำไร 40, แพง, อายุยาว
    prod("B", price=20, cost=18, exp=1),      # กำไร 2, ถูก, เหลือ 1 วัน
    prod("C", price=50, cost=10, exp=200),    # กำไร 40 (เสมอกับ A), กลาง
    prod("D", price=30, cost=5, exp=30),      # กำไร 25
]


def order(mode, member=None, products=PRODUCTS):
    r = logic.recommend_multi([(ing(), products)], member, mode, {})
    return [i["product"]["id"] for i in r["items"]], r


def test_direct_profit_sorts_by_baht_profit_ignoring_expiry():
    ids, r = order("direct_profit")
    assert ids == ["C", "A", "D", "B"]  # 40 เสมอกัน -> ราคาต่ำกว่า (C) ก่อน; B หมดอายุพรุ่งนี้ก็ไม่ถูกดัน
    assert [i["direct_value"] for i in r["items"]] == [40, 40, 25, 2]


def test_direct_lowcost_sorts_by_price_ascending():
    ids, r = order("direct_lowcost")
    assert ids == ["B", "D", "C", "A"]
    assert [i["direct_value"] for i in r["items"]] == [20, 30, 50, 100]


def test_direct_clearance_puts_fewest_days_left_on_top_regardless_of_profit():
    ids, r = order("direct_clearance")
    assert ids == ["B", "D", "C", "A"]  # B เหลือ 1 วัน กำไรน้อยสุดก็ยังอยู่บนสุด
    assert [i["direct_value"] for i in r["items"]] == [1, 30, 200, 400]


def test_expired_and_out_of_stock_never_listed():
    ps = PRODUCTS + [prod("X", 10, 1, exp=0), prod("Y", 10, 1, exp=5, stock=0)]
    for m in ("direct_profit", "direct_lowcost", "direct_clearance"):
        assert not {"X", "Y"} & set(order(m, products=ps)[0])


@pytest.mark.parametrize("mode", ["direct_profit", "direct_lowcost", "direct_clearance"])
def test_flagged_drug_stays_last_even_if_best_on_the_sort_key(mode):
    member = {"allergies": [{"kind": "ingredient", "key": "paracetamol", "label": "Paracetamol"}], "conditions": [],
              "current_meds": [], "age": 30}
    other = {"id": "ibuprofen", "name_en": "ibuprofen", "groups": [], "cross": [], "cautions": [], "class_id": None}
    best = [prod("Z", price=1, cost=0.5, exp=1)]  # ดีที่สุดทุกกุญแจ แต่เป็นตัวยาที่ผู้ป่วยแพ้
    safe = [prod("S", price=999, cost=1, exp=999)]
    r = logic.recommend_multi([(ing(), best), (other, safe)], member, mode, {})
    assert [i["product"]["id"] for i in r["items"]] == ["S", "Z"]
    assert r["items"][1]["watch_rank"] == 3


def test_weighted_modes_unchanged_and_direct_flag_exposed():
    r = logic.recommend_multi([(ing(), PRODUCTS)], None, "profit", {})
    assert "direct_value" not in r["items"][0] and "sort" not in r["mode"]
    assert logic.recommend_multi([(ing(), PRODUCTS)], None, "direct_profit", {})["mode"]["sort"] == "profit"


@pytest.mark.parametrize("mode,expected", [("direct_profit", ["C", "A", "D", "B"]), ("direct_clearance", ["B", "D", "C", "A"])])
def test_single_ingredient_recommend_supports_direct_modes(mode, expected):
    r = logic.recommend(ing(), PRODUCTS, None, mode, rules={})
    assert [t["product"]["id"] for t in r["top"]] == expected and "direct_value" in r["top"][0]


@pytest.mark.parametrize("mode", list(logic.MODES))
def test_every_mode_labels_cheapest_with_form_suffix_when_two_forms(mode):
    """ตัวยาที่มีทั้งยาเม็ดและยาน้ำ: ป้ายราคาประหยัดต้องมีชนิดยากำกับ (ใช้ FORM_LABEL) ในทุกโหมด"""
    solid = {**prod("S1", 10, 5, 100), "form_group": "solid"}
    solid2 = {**prod("S2", 20, 5, 100), "form_group": "solid"}
    liquid = {**prod("L1", 30, 5, 100), "form_group": "liquid"}
    r = logic.recommend_multi([(ing(), [solid, solid2, liquid])], None, mode, {})
    cheap = [l["text"] for i in r["items"] for l in i["labels"] if l["kind"] == "cheap"]
    assert any("ยาเม็ด" in t for t in cheap)
