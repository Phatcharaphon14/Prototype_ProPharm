"""ทดสอบ: ลำดับชั้นกลุ่มยา, ค้น/suggest ตามประเภท, ยาพ่วงระดับประเภท (ต้องผ่านด่านความปลอดภัย), ตะกร้า 1:many, จ่ายแบบ all-or-nothing
ชุดแรกไม่ใช้ DB; ชุดหลังใช้ข้อมูลจริงใน PostgreSQL (ข้ามถ้ายังไม่มี DATABASE_URL)"""
import os

import pytest
from sqlalchemy import delete, func, select, update

from app import connection, recommendation as logic
from app import repository as repo
from app.models import CwProduct, DispenseHistory, DispenseLog, Product

# ตารางของลูกค้า (คัดลอกจากภาพ "ยาที่ต้องการให้พ่วง") — เขียนซ้ำในเทสต์ ไม่อ่านจากไฟล์ seed
CLIENT_TABLE = {
    "NSAIDs": ["Indomethacin", "Sulindac", "Diclofenac", "Ketorolac", "Ketoprofen", "Ibuprofen", "Naproxen", "Loxoprofen",
               "Flurbiprofen", "Mefenamic acid", "Floctafenine", "Piroxicam", "Meloxicam", "Tenoxicam", "Lornoxicam"],
    "Selective COX-2 inhibitors": ["Celecoxib", "Etoricoxib"],
    "PPIs": ["Omeprazole", "Esomeprazole", "Lansoprazole", "Rabeprazole", "Pantoprazole", "Dexlansoprazole"],
    "Muscle Relaxant": ["Tolperisone", "Eperisone", "Orphenadrine"],
    "First-generation Antihistamines": ["Chlorpheniramine", "Hydroxyzine"],
    "Second-generation Antihistamines": ["Loratadine", "Desloratadine", "Cetirizine", "Levocetirizine", "Fexofenadine", "Bilastine"],
    "Mucolytics": ["Acetylcysteine", "Carbocysteine", "Bromhexine", "Ambroxol"],
}


# ---------- ข้อมูลจำลองขนาดเล็กสำหรับหน่วยย่อย ----------
def ing(id, class_id=None, groups=(), cross=(), cautions=(), name=None):
    return {"id": id, "name_en": name or id.title(), "class_id": class_id, "groups": list(groups), "cross": list(cross),
            "cautions": list(cautions), "category": "x"}


def prod(id, ingredient_id, price=100, cost=50, stock=10, exp=300):
    return {"id": id, "brand": id, "ingredient_id": ingredient_id, "price": price, "cost": cost, "stock": stock,
            "exp_days": exp, "returnable": True, "unit": "แผง", "strength": "-"}


def person(allergies=(), conditions=(), meds=(), age=40):
    return {"age": age, "allergies": list(allergies), "conditions": list(conditions), "weight_kg": 70.0,
            "current_meds": [{"id": i, "name_en": i.title(), "groups": list(g)} for i, g in meds]}


CLASSES = {c: {"id": c, "name_en": c.upper(), "level": "type", "parent_id": None} for c in ("nsaids", "ppi", "muscle")}
RULES = [
    {"main_class_id": "nsaids", "addon_class_id": "ppi", "is_default": True, "priority": 1, "reason": "gi"},
    {"main_class_id": "nsaids", "addon_class_id": "muscle", "is_default": False, "priority": 2, "reason": "msk"},
]
IBU = ing("ibuprofen", "nsaids", groups=["nsaid"])
PPIS = [ing("omeprazole", "ppi"), ing("pantoprazole", "ppi"), ing("lansoprazole", "ppi")]
MUS = [ing("eperisone", "muscle")]
BY_CLASS = {"ppi": PPIS, "muscle": MUS}
BY_ING = {i["id"]: [prod(f"{i['id']}-A", i["id"], price=100 + n * 10) for n in range(2)] for i in PPIS + MUS}
SAFETY = {"interactions": [
    {"a_kind": "ingredient", "a_key": "warfarin", "b_kind": "group", "b_key": "nsaid", "severity": "major", "note": "bleeding"},
    {"a_kind": "ingredient", "a_key": "omeprazole", "b_kind": "ingredient", "b_key": "clopidogrel", "severity": "moderate", "note": "weaker"},
], "age_rules": []}


def addons_for(member=None, basket_ings=(), basket_prods=(), rules=SAFETY, main=IBU):
    return logic.build_addons(main, member, "profit", rules, RULES, CLASSES, BY_CLASS, BY_ING, basket_ings, basket_prods)


def test_addons_are_type_level_default_first_and_multiple():
    out = addons_for()
    assert [e["type"]["id"] for e in out] == ["ppi", "muscle"]  # default มาก่อน แล้วตามลำดับ
    assert out[0]["is_default"] and not out[1]["is_default"]
    assert len(out[0]["options"]) == 3 and len(out[1]["options"]) == 1  # แนะนำได้มากกว่า 1 ตัว (สูงสุด 3 ต่อประเภท)


def test_addons_exclude_unsafe_for_patient():
    allergic = person(allergies=[{"kind": "ingredient", "key": "lansoprazole", "label": "Lansoprazole"}])
    entry = addons_for(allergic)[0]
    assert "lansoprazole" not in {o["ingredient"]["id"] for o in entry["options"]}
    assert entry["excluded"]["unsafe"] == 1


def test_addons_exclude_drugs_already_in_basket_and_their_products():
    entry = addons_for(basket_ings=[PPIS[0]], basket_prods={"pantoprazole-A"})[0]
    ids = {o["ingredient"]["id"] for o in entry["options"]}
    assert "omeprazole" not in ids and entry["excluded"]["in_basket"] == 1
    assert all(o["top"]["product"]["id"] != "pantoprazole-A" for o in entry["options"])


def test_addons_skip_type_patient_already_takes():
    entry = addons_for(person(meds=[("omeprazole", [])]))[0]
    assert entry["options"] == [] and "ใช้ยาประเภทนี้อยู่แล้ว" in entry["note"]


def test_addons_major_conflict_with_main_or_basket_is_removed_moderate_is_warned():
    warfarin = ing("warfarin", "anticoag")
    # ยาในตะกร้าคือ warfarin: ตัวพ่วงที่ชนรุนแรงกับ warfarin ต้องถูกตัด (ที่นี่ main เป็น NSAID ที่ชนกับ warfarin อยู่แล้วผ่านกฎ)
    nsaid_addon = {"main_class_id": "ppi", "addon_class_id": "nsaids", "is_default": False, "priority": 1, "reason": "x"}
    out = logic.build_addons(PPIS[0], None, "profit", SAFETY, [nsaid_addon], {**CLASSES}, {"nsaids": [IBU]},
                             {"ibuprofen": [prod("ibu-A", "ibuprofen")]}, [warfarin], [])
    assert out[0]["options"] == [] and out[0]["excluded"]["conflict"] == 1
    clop = ing("clopidogrel", "x")
    out = addons_for(main=IBU, basket_ings=[clop])
    om = next(o for o in out[0]["options"] if o["ingredient"]["id"] == "omeprazole")
    assert any("ปานกลาง" in w["text"] for w in om["warnings"])  # moderate: เตือนแต่ไม่ตัด


def test_addons_none_without_class():
    assert addons_for(main=ing("x", None)) == []


def test_check_basket_reports_major_pair_without_blocking_and_warns_duplicate_class():
    warfarin, ibu, ibu2 = ing("warfarin", "anticoag"), IBU, ing("naproxen", "nsaids", groups=["nsaid"])
    items = [{"product": prod("w", "warfarin"), "ingredient": warfarin, "quantity": 1},
             {"product": prod("i", "ibuprofen"), "ingredient": ibu, "quantity": 1}]
    r = logic.check_basket(items, None, SAFETY)
    assert r["ok"] and r["conflicts"] and r["conflicts"][0]["severity"] == "major"  # แจ้งคู่ยารุนแรง ไม่บล็อกการจ่าย
    both = [{"product": prod("i", "ibuprofen"), "ingredient": ibu, "quantity": 1},
            {"product": prod("n", "naproxen"), "ingredient": ibu2, "quantity": 1}]
    r2 = logic.check_basket(both, None, SAFETY)
    assert r2["ok"] and any(w["level"] == "duplicate" for w in r2["warnings"])  # ยาซ้ำประเภท = เตือน ไม่ห้าม


def test_check_basket_stock_and_patient_safety():
    pen = {"kind": "group", "key": "penicillin", "label": "Penicillin group"}
    amox = ing("amoxicillin", "abx", groups=["penicillin"])
    r = logic.check_basket([{"product": prod("a", "amoxicillin"), "ingredient": amox, "quantity": 1}],
                           {"age": 30, "allergies": [pen], "conditions": [], "current_meds": []}, SAFETY)
    assert r["ok"] and r["items"][0]["reasons"] and r["items"][0]["watch_rank"] == 3  # แพ้ = tag ไม่บล็อกการจ่าย
    assert r["items"][0]["warnings"]  # tag ถูกส่งเข้า warnings เพื่อบันทึกลง log
    r = logic.check_basket([{"product": prod("p", "x", stock=2), "ingredient": ing("x"), "quantity": 3}], None, SAFETY)
    assert not r["ok"] and r["items"][0]["problems"]


# ---------- ข้อมูลจริง ----------
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="ไม่มี DATABASE_URL")


@pytest.fixture(scope="module")
def data():
    with connection.SessionLocal() as s:
        classes = repo.list_classes(s)
        types = [c for c in classes if classes[c]["level"] == "type"]
        by_class = repo.ingredients_by_class(s, list(classes))
        all_ings = {i["id"]: i for i in repo.list_ingredients(s)}
        by_ing = repo.products_by_ingredients(s, [i["id"] for v in by_class.values() for i in v])
        return {
            "classes": classes, "types": types, "by_class": by_class, "all": all_ings, "by_ing": by_ing,
            "rules": repo.get_rules(s), "addon_rules": repo.list_addon_rules(s),
            "members": repo.list_members(s, with_history=False),
        }


@needs_db
def test_class_hierarchy_matches_client_table_exactly(data):
    by_name = {}
    for cid, c in data["classes"].items():
        by_name[c["name_en"]] = cid
    for type_name, drugs in CLIENT_TABLE.items():
        cid = by_name[type_name]
        assert data["classes"][cid]["level"] == "type"
        assert sorted(i["name_en"].lower() for i in data["by_class"][cid]) == sorted(
            d.lower() if d != "Carbocysteine" else "carbocisteine" for d in drugs
        ), type_name
    # 3 ชั้น (กลุ่ม+ประเภท+ยา) และ 2 ชั้น (ประเภท+ยา)
    cl = data["classes"]
    assert cl[by_name["NSAIDs"]]["parent_id"] == cl[by_name["Selective COX-2 inhibitors"]]["parent_id"] is not None
    assert cl[by_name["First-generation Antihistamines"]]["parent_id"] == cl[by_name["Second-generation Antihistamines"]]["parent_id"]
    # ทุกประเภทต้องมีกลุ่มการรักษาเป็นแม่ และกลุ่มต้องไม่มีแม่
    for c in cl.values():
        assert (c["parent_id"] is not None) == (c["level"] == "type"), c["id"]
        if c["parent_id"]:
            assert cl[c["parent_id"]]["level"] == "group"


@needs_db
def test_addon_rules_only_between_types_never_whole_group(data):
    assert data["addon_rules"]
    for r in data["addon_rules"]:
        assert data["classes"][r["main_class_id"]]["level"] == "type"
        assert data["classes"][r["addon_class_id"]]["level"] == "type"
        assert r["main_class_id"] != r["addon_class_id"]
    assert sum(1 for r in data["addon_rules"] if r["is_default"]) >= 1


@needs_db
def test_search_by_class_alias_and_suggestions():
    with connection.SessionLocal() as s:
        ppi = repo.search(s, "PPIs")
        assert len(ppi) == 6 and {x["matched_by"] for x in ppi} == {"class"}
        group = repo.search(s, "Antihistamines")
        # ค้นด้วยกลุ่ม ได้ทุกประเภทย่อย: รุ่น 1 (2) + รุ่น 2 (6) + รุ่น 1 อื่น ๆ (8) + รุ่น 2 อื่น ๆ (1)
        assert len(group) == 17
        alias = repo.search(s, "Carbocysteine")
        assert [x["ingredient"]["id"] for x in alias] == ["carbocisteine"] and alias[0]["matched_by"] == "alias"
        sug = {x["name"]: x["kind"] for x in repo.suggest_items(s)}
        assert sug["PPIs"] == "type" and sug["Antihistamines"] == "group" and sug["Carbocysteine"] == "alias"
        assert sug["Omeprazole"] == "generic"


@needs_db
def test_no_addon_is_ever_unsafe_for_any_member(data):
    """ยาพ่วงทุกตัวต้องผ่านด่านความปลอดภัยเดียวกับยาหลัก และไม่ชนรุนแรงกับยาหลัก — ตรวจสมาชิกทั้ง 300 คน"""
    mains = ["ibuprofen", "naproxen", "celecoxib", "tolperisone", "chlorpheniramine", "hydroxyzine", "cetirizine", "ambroxol"]
    checked = 0
    for m in data["members"]:
        for mid in mains:
            main = data["all"][mid]
            if logic.watch_flags(main, m, data["rules"]):
                continue
            for mode in logic.MODES:
                entries = logic.build_addons(main, m, mode, data["rules"], data["addon_rules"], data["classes"],
                                             data["by_class"], data["by_ing"])
                for e in entries:
                    assert e["type"]["level"] == "type"
                    for o in e["options"]:
                        checked += 1
                        assert not logic.watch_flags(o["ingredient"], m, data["rules"]), (m["id"], mid, o["ingredient"]["id"])
                        assert not any(x["severity"] == "major" for x in logic.pair_interactions(main, o["ingredient"], data["rules"]))
                        assert o["top"]["product"]["stock"] > 0 and o["top"]["product"]["exp_days"] > 0
    assert checked > 1000


@needs_db
def test_default_addon_for_nsaid_is_ppi_for_a_plain_patient(data):
    plain = next(m for m in data["members"] if not m["allergies"] and not m["conditions"] and not m["current_meds"] and 20 <= m["age"] <= 60)
    out = logic.build_addons(data["all"]["ibuprofen"], plain, "profit", data["rules"], data["addon_rules"], data["classes"],
                             data["by_class"], data["by_ing"])
    assert out[0]["type"]["name_en"] == "PPIs" and out[0]["is_default"] and len(out[0]["options"]) >= 2


# ---------- API ----------
@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _stock(pid):
    with connection.SessionLocal() as s:
        return s.get(Product, pid).stock


def _first_sellable(ingredient_id, min_stock=3):
    with connection.SessionLocal() as s:
        return next(p for p in repo.products_of_ingredient(s, ingredient_id) if p["stock"] >= min_stock and p["exp_days"] > 0)


def _cw_stock(pid):
    with connection.SessionLocal() as s:
        return s.get(CwProduct, pid).stock


def _cw_first(ingredient_id, min_stock=3):
    """สินค้า CW ที่ใช้แนะนำได้ของตัวยานี้ (ตะกร้า/จ่ายยาใช้ข้อมูล CW อย่างเดียว)"""
    with connection.SessionLocal() as s:
        rows = repo.products_by_ingredients(s, [ingredient_id], "cw")[ingredient_id]
        return next(p for p in rows if p["stock"] >= min_stock and p["exp_days"] > 0)


@needs_db
def test_recommend_api_keeps_addons_disabled_and_respects_basket(client):
    d = client.get("/api/recommend", params={"ingredient_id": "ibuprofen"}).json()
    assert d["class"]["type"]["name_en"] == "NSAIDs" and d["class"]["group"]["name_en"].startswith("Analgesic")
    assert d["addons"] == []
    picked = d["top"][0]["product"]["id"]
    same = client.get("/api/recommend", params={"ingredient_id": "ibuprofen", "basket": picked}).json()
    assert picked not in [t["product"]["id"] for t in same["top"]]  # ตัวยาเดียวกันก็ไม่เสนอสินค้าที่อยู่ในตะกร้าซ้ำ


@needs_db
def test_flagged_main_drug_is_tagged_and_has_no_addons(client, data):
    allergic = next(m for m in data["members"] if any(a["key"] == "nsaid" for a in m["allergies"]) and m["age"] >= 18)
    d = client.get("/api/recommend", params={"ingredient_id": "ibuprofen", "member_id": allergic["id"]}).json()
    assert not d["safety"]["blocked"] and d["addons"] == [] and d["top"]
    assert all(t["watch_rank"] == 3 for t in d["top"])


@needs_db
def test_basket_check_reports_major_pair_but_does_not_block_or_write(client):
    w, i = _cw_first("clarithromycin", 1), _cw_first("simvastatin", 1)  # คู่ปฏิกิริยารุนแรงที่มีสินค้าใน CW
    before = (_cw_stock(w["id"]), _cw_stock(i["id"]))
    r = client.post("/api/basket/check", json={"items": [{"product_id": w["id"]}, {"product_id": i["id"]}]})
    assert r.status_code == 200 and r.json()["ok"] and r.json()["conflicts"]  # แจ้งคู่ยารุนแรง แต่ไม่บล็อก
    assert (_cw_stock(w["id"]), _cw_stock(i["id"])) == before  # การตรวจตะกร้าไม่ตัดสต็อก


@needs_db
def test_batch_dispense_all_or_nothing_and_success(client, data):
    safe = next(m for m in data["members"] if not m["allergies"] and not m["conditions"] and not m["current_meds"] and 20 <= m["age"] <= 60)
    a, b = _cw_first("ibuprofen", 2), _cw_first("omeprazole", 2)
    sa, sb = _cw_stock(a["id"]), _cw_stock(b["id"])
    with connection.SessionLocal() as s:
        hist0 = s.query(DispenseHistory).filter(DispenseHistory.member_id == safe["id"]).count()
        hist_max = s.scalar(select(func.coalesce(func.max(DispenseHistory.id), 0)))
    # ตัวที่ 2 ขอเกินสต็อก -> ทั้งตะกร้าล้ม ตัวที่ 1 ต้องไม่ถูกตัด
    bad = client.post("/api/dispense/batch", json={"member_id": safe["id"], "items": [
        {"product_id": a["id"], "quantity": 1}, {"product_id": b["id"], "quantity": sb + 5}]})
    assert bad.status_code == 409 and (_cw_stock(a["id"]), _cw_stock(b["id"])) == (sa, sb)
    with connection.SessionLocal() as s:  # ล้มทั้งตะกร้า -> ประวัติผู้ป่วยต้องไม่เพิ่ม
        assert s.query(DispenseHistory).filter(DispenseHistory.member_id == safe["id"]).count() == hist0
    dup = client.post("/api/dispense/batch", json={"items": [{"product_id": a["id"]}, {"product_id": a["id"]}]})
    assert dup.status_code == 422
    items = [{"product_id": a["id"], "quantity": 1, "role": "main", "rank": 1},
             {"product_id": b["id"], "quantity": 1, "role": "addon"}]
    items.sort(key=lambda x: x["product_id"], reverse=True)  # ส่งสวนลำดับรหัส: ต้องได้ remaining_stock ถูกตัวเหมือนเดิม
    ok = client.post("/api/dispense/batch", json={"member_id": safe["id"], "dispensed_by": "pytest-batch", "note": "pytest", "items": items})
    try:
        assert ok.status_code == 200, ok.text
        assert ok.json()["count"] == 2 and (_cw_stock(a["id"]), _cw_stock(b["id"])) == (sa - 1, sb - 1)
        assert {i["brand"]: i["remaining_stock"] for i in ok.json()["items"]} == {a["brand"]: sa - 1, b["brand"]: sb - 1}
        assert [i["brand"] for i in ok.json()["items"]] == [client_item_brand for client_item_brand in
                ([a["brand"], b["brand"]] if a["id"] > b["id"] else [b["brand"], a["brand"]])]
        with connection.SessionLocal() as s:
            logs = s.query(DispenseLog).filter(DispenseLog.dispensed_by == "pytest-batch").all()
            assert len(logs) == 2 and any((l.note or "").startswith("[ยาพ่วง]") for l in logs)
            assert s.query(DispenseHistory).filter(DispenseHistory.member_id == safe["id"]).count() == hist0 + 2
        hist = client.get(f"/api/members/{safe['id']}").json()["history"]
        assert {a["brand"], b["brand"]} <= {h["brand"] for h in hist if h["days_ago"] == 0}
    finally:  # คืนสต็อกและลบแถวที่เทสต์สร้าง ไม่ให้ปนกับข้อมูลจริง
        with connection.SessionLocal() as s:
            for p in (a, b):
                s.execute(update(CwProduct).where(CwProduct.id == p["id"]).values(stock=CwProduct.stock + 1))
            s.execute(delete(DispenseLog).where(DispenseLog.dispensed_by == "pytest-batch"))
            s.execute(delete(DispenseHistory).where(
                DispenseHistory.member_id == safe["id"], DispenseHistory.product_id.in_([a["id"], b["id"]]),
                DispenseHistory.id > hist_max))
            s.commit()
