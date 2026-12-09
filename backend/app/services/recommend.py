import logging

from sqlalchemy.orm import Session

from .. import pairs
from .. import recommendation as logic
from .. import repository as repo
from ..exceptions import MemberNotFound, NotFound

log = logging.getLogger("app.recommend")


def _basket(session: Session, basket_ids: list[str] | None, source: str = "main"):
    products = repo.get_products_by_ids(session, basket_ids or [], source)
    ing_ids = sorted({p["ingredient_id"] for p in products})
    ings = [repo.get_ingredient(session, i) for i in ing_ids]
    return products, [i for i in ings if i]


def recommend(
    session: Session, ingredient_id: str, member_id: str | None, mode: str, window: str, form: str,
    exclude_product_id: str | None, basket_ids: list[str] | None = None, expiry_pct: int | None = None,
) -> dict:
    ing = repo.get_ingredient(session, ingredient_id)
    if not ing:
        raise NotFound("ไม่พบตัวยา")
    member = None
    if member_id:
        member = repo.get_member_for_safety(session, member_id)
        if not member:
            raise MemberNotFound()
    rules = repo.get_rules(session)
    basket_products, basket_ings = _basket(session, basket_ids)
    in_basket = {p["id"] for p in basket_products}
    # ยาที่เลือกไว้ในตะกร้าแล้วไม่ถูกเสนอซ้ำ
    products = [p for p in repo.products_of_ingredient(session, ingredient_id) if p["id"] not in in_basket]
    result = logic.recommend(ing, products, member, mode, window, exclude_product_id, form, rules, expiry_pct)
    classes = repo.list_classes(session)
    result["class"] = repo.class_path(classes, ing.get("class_id"))
    # ปิดฟังก์ชันยาพ่วงชั่วคราว: API คง field ไว้เป็น [] เพื่อไม่ให้ client รุ่นเดิมพัง
    result["addons"] = []
    return result


def recommend_by_search(
    session: Session, q: str, member_id: str | None, mode: str, basket_ids: list[str] | None = None,
    source: str = "main", expiry_pct: int | None = None,
) -> dict:
    """ค้นหาจากชื่อยา (ชื่อสามัญ/ชื่อการค้า/ชื่อพ้อง/กลุ่ม/ประเภท) เท่านั้น ไม่มีการค้นหาด้วยอาการ"""
    member = None
    if member_id:
        member = repo.get_member_for_safety(session, member_id)
        if not member:
            raise MemberNotFound()
    hits = repo.search(session, q.strip(), source)
    searched = {r["ingredient"]["id"] for r in hits}  # ตัวยาที่ตรงกับคำค้นโดยตรง
    all_ings = repo.list_ingredients(session)
    ids = set(searched)
    # ยาทดแทน: ค้นด้วยชื่อตัวยา/แบรนด์ -> รวมตัวยาอื่นในประเภทเดียวกัน (คอลัมน์เดียวกันในตารางเภสัช) เป็นตัวเลือกทดแทน
    # (ค้นด้วยชื่อประเภทอยู่แล้วจะได้ทุกตัวในประเภทนั้น จึงไม่ต้องขยายซ้ำ)
    classes_hit = {r["ingredient"].get("class_id") for r in hits if r["matched_by"] != "class"} - {None}
    ids |= {i["id"] for i in all_ings if i.get("class_id") in classes_hit}
    ings = {i["id"]: i for i in all_ings if i["id"] in ids}
    by_ing = repo.products_by_ingredients(session, sorted(ings), source)
    # 1:many — ตัวยาที่เลือกอยู่ในรายการจ่ายแล้วไม่ถูกเสนอซ้ำ (ซ่อนทั้งตัวยา ทุกแบรนด์)
    _, basket_ings = _basket(session, basket_ids, source)
    hidden = {i["id"]: i["name_en"] for i in basket_ings}
    entries = [(ings[i], by_ing[i]) for i in sorted(ings, key=lambda x: ings[x]["name_en"]) if i not in hidden]
    res = logic.recommend_multi(entries, member, mode, repo.get_rules(session), expiry_pct=expiry_pct)
    for it in res["items"]:
        it["substitute"] = it["ingredient"]["id"] not in searched
        if it["substitute"]:
            it["labels"].append({"kind": "substitute", "text": "ยาทดแทน"})
    res["searched_ingredients"] = sorted(searched)
    res["hidden_ingredients"] = sorted(n for i, n in hidden.items() if i in ings)
    res["source"] = source
    log.info("search q=%r mode=%s w_expiry=%s member=%s -> %d items (%d searched, %d hidden in basket)",
             q.strip()[:60], mode, expiry_pct, member_id or "-", len(res["items"]), len(searched), len(res["hidden_ingredients"]))
    return res


def addons(session: Session, ing: dict, member: dict | None, mode: str, rules: dict, classes: dict,
           basket_ings: list[dict], basket_product_ids: set[str]):
    cid = ing.get("class_id")
    if not cid:
        return []
    all_rules = repo.list_addon_rules(session)
    mine = [r for r in all_rules if r["main_class_id"] == cid]
    if not mine:
        return []
    target = sorted({r["addon_class_id"] for r in mine})
    by_class = repo.ingredients_by_class(session, target)
    ing_ids = [i["id"] for v in by_class.values() for i in v]
    by_ing = repo.products_by_ingredients(session, ing_ids)
    return logic.build_addons(ing, member, mode, rules, mine, classes, by_class, by_ing, basket_ings, basket_product_ids)


def load_basket_items(session: Session, items: list[dict], source: str = "main"):
    products = {p["id"]: p for p in repo.get_products_by_ids(session, [i["product_id"] for i in items], source)}
    ings = {}
    out, missing = [], []
    for it in items:
        p = products.get(it["product_id"])
        if not p:
            missing.append(it["product_id"])
            continue
        if p["ingredient_id"] not in ings:
            ings[p["ingredient_id"]] = repo.get_ingredient(session, p["ingredient_id"])
        out.append({"product": p, "ingredient": ings[p["ingredient_id"]], "quantity": it["quantity"]})
    return out, missing


def check_basket(session: Session, member_id: str | None, items: list[dict], source: str = "main") -> dict:
    member = repo.get_member_for_safety(session, member_id) if member_id else None
    if member_id and not member:
        raise MemberNotFound()
    loaded, missing = load_basket_items(session, items, source)
    res = logic.check_basket(loaded, member, repo.get_rules(session))
    if missing:
        res["ok"] = False
        res["missing"] = missing
        log.warning("basket has unknown products: %s", ",".join(missing))
    log.info("basket check member=%s items=%d ok=%s warnings=%d",
             member_id or "-", len(items), res["ok"], len(res.get("warnings", [])))
    return res


def _flag_basket_interactions(item: dict, basket_ings: list[dict], rules: dict) -> None:
    """ยาคู่ที่มีปฏิกิริยากับยาที่อยู่ในบิล: ไม่ซ่อน แต่แนบคำเตือน (รุนแรง = ติดป้ายเฝ้าระวังระดับสูงสุด)"""
    ing = item["ingredient"]
    for other in basket_ings:
        for x in logic.pair_interactions(other, ing, rules):
            if x["severity"] == "major":
                item["watch"].append({"level": "interaction", "text": f"ปฏิกิริยารุนแรงกับ {other['name_en']} ที่อยู่ในบิล: {x['note']}"})
                item["watch_rank"] = 3
            elif x["severity"] == "moderate":
                item["warnings"].append({"level": "interaction", "text": f"ปฏิกิริยา (ปานกลาง) กับ {other['name_en']} ที่อยู่ในบิล: {x['note']}"})


def pair_suggestions(session: Session, member_id: str | None, mode: str, basket_ids: list[str], source: str = "cw",
                     expiry_pct: int | None = None) -> list[dict]:
    """ยาคู่ของยาที่อยู่ในตะกร้า: ผ่านการประเมินความปลอดภัยเดียวกับการแนะนำปกติ แล้วเลือกตัวอันดับ 1 ของแต่ละตัวยา"""
    member = None
    if member_id:
        member = repo.get_member_for_safety(session, member_id)
        if not member:
            raise MemberNotFound()
    _, basket_ings = _basket(session, basket_ids, source)
    if not basket_ings:
        return []
    rules = repo.get_rules(session)
    all_ings = {i["id"]: i for i in repo.list_ingredients(session)}
    out = []
    seen = set()  # ยาคู่ตัวเดียวกันที่อยู่ในหลายชุด (เช่น Montelukast) แสดงครั้งเดียว
    for symptom, in_cart, missing in pairs.sets_with({i["name_en"] for i in basket_ings}):
        partners = []
        for name in missing:
            if pairs._key(name) in seen:
                continue
            seen.add(pairs._key(name))
            ids = [r["ingredient"]["id"] for r in repo.search(session, name, source)]
            hit = next((i for i in ids if pairs._key(all_ings[i]["name_en"]) == pairs._key(name)), None) if ids else None
            if not hit:
                partners.append({"name": name, "found": False, "reason": "ไม่มีสินค้า"})
                continue
            by_ing = repo.products_by_ingredients(session, [hit], source)
            res = logic.recommend_multi([(all_ings[hit], by_ing[hit])], member, mode, rules, expiry_pct=expiry_pct)
            top = res["items"][0] if res["items"] else None
            if top:
                _flag_basket_interactions(top, basket_ings, rules)
            partners.append(
                {"name": name, "found": True, "item": top, "reason": None if top else "ไม่มีสินค้าพร้อมขาย (หมดสต็อก/หมดอายุ)"}
            )
        if partners:
            out.append({"symptom": symptom, "in_cart": in_cart, "partners": partners})
    log.info("pairs basket=%d -> %d set(s), %d partner(s)", len(basket_ids), len(out), sum(len(g["partners"]) for g in out))
    return out
