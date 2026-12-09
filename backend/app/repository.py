import time
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .models import (
    AddonRule, AgeRule, DispenseHistory, DrugClass, DrugInteraction, Ingredient, IngredientAlias, Member,
    MemberCurrentMed, Product, CwProduct,
)
from .pack_parser import parse_pack


def ingredient_dict(i: Ingredient) -> dict:
    return {
        "id": i.id, "name_th": i.name_th, "name_en": i.name_en, "category": i.category,
        "strength": i.strength, "form": i.form, "class_id": i.class_id, "usage": i.usage,
        "groups": sorted(g.group_key for g in i.groups if not g.is_cross),
        "cross": sorted(g.group_key for g in i.groups if g.is_cross),
        "cautions": sorted(c.condition for c in i.cautions),
    }


def product_dict(p: Product) -> dict:
    price = float(p.price)
    return {
        "id": p.id, "brand": p.brand, "ingredient_id": p.ingredient_id, "strength": p.strength,
        "form": p.form, "maker": p.maker, "cost": float(p.cost), "price": price,
        "stock": p.stock, "expiry_date": p.expiry_date, "exp_days": (p.expiry_date - date.today()).days,
        "returnable": p.returnable, "unit": p.unit, "expiry_simulated": p.expiry_simulated,
        "is_mock": bool(p.is_mock), "map_confidence": getattr(p, "map_confidence", None),
        **parse_pack(f"{p.brand} {p.name_full or ''}", p.unit, p.strength, price),
    }


def member_dict(m: Member, with_history: bool = True) -> dict:
    today = date.today()
    history = sorted(m.history, key=lambda h: h.dispensed_on, reverse=True) if with_history else []
    weight = float(m.weight_kg) if m.weight_kg is not None else None
    height = float(m.height_cm) if m.height_cm is not None else None
    return {
        "id": m.id, "name": m.name, "age": m.age, "sex": m.sex, "phone": m.phone,
        "weight_kg": weight, "height_cm": height,
        "bmi": round(weight / (height / 100) ** 2, 1) if weight and height else None,
        "allergies": sorted(
            ({"kind": a.kind, "key": a.key, "label": a.label} for a in m.allergies), key=lambda a: a["label"]
        ),
        "conditions": sorted(c.condition for c in m.conditions),
        "current_meds": sorted(
            (
                {"id": c.ingredient_id, "name_en": c.ingredient.name_en,
                 "groups": sorted(g.group_key for g in c.ingredient.groups if not g.is_cross)}
                for c in m.current_meds
            ),
            key=lambda c: c["name_en"],
        ),
        "history": [
            {
                "dispensed_on": h.dispensed_on, "days_ago": (today - h.dispensed_on).days,
                "brand": h.brand or h.product.brand, "strength": h.strength or h.product.strength, "quantity": h.quantity,
                "name_en": (h.ingredient or h.product.ingredient).name_en,
            }
            for h in history
        ],
    }


_ING_LOAD = (selectinload(Ingredient.groups), selectinload(Ingredient.cautions))
_rules_cache: dict = {"at": 0.0, "data": None}


def get_rules(session: Session, ttl: float = 60.0) -> dict:
    if _rules_cache["data"] is None or time.time() - _rules_cache["at"] > ttl:
        _rules_cache["data"] = {
            "interactions": [
                {"a_kind": r.a_kind, "a_key": r.a_key, "b_kind": r.b_kind, "b_key": r.b_key,
                 "severity": r.severity, "note": r.note}
                for r in session.scalars(select(DrugInteraction))
            ],
            "age_rules": [
                {"scope_kind": r.scope_kind, "scope_key": r.scope_key,
                 "min_age": float(r.min_age) if r.min_age is not None else None,
                 "max_age": float(r.max_age) if r.max_age is not None else None,
                 "level": r.level, "note": r.note}
                for r in session.scalars(select(AgeRule))
            ],
        }
        _rules_cache["at"] = time.time()
    return _rules_cache["data"]


def clear_rules_cache() -> None:
    _rules_cache["data"] = None


def get_ingredient(session: Session, ingredient_id: str) -> dict | None:
    i = session.scalars(select(Ingredient).options(*_ING_LOAD).where(Ingredient.id == ingredient_id)).first()
    return ingredient_dict(i) if i else None


def list_ingredients(session: Session) -> list[dict]:
    rows = session.scalars(select(Ingredient).options(*_ING_LOAD).order_by(Ingredient.id)).all()
    return [ingredient_dict(i) for i in rows]


def products_of_ingredient(session: Session, ingredient_id: str) -> list[dict]:
    rows = session.scalars(select(Product).where(Product.ingredient_id == ingredient_id)).all()
    return [product_dict(p) for p in rows]


def products_by_ingredients(session: Session, ingredient_ids: list[str], source: str = "main") -> dict[str, list[dict]]:
    """source="cw" อ่านจากตาราง cw_products (เฉพาะแถวที่ผ่านเกณฑ์ skip_reason ว่าง) แทน products"""
    out: dict[str, list[dict]] = {i: [] for i in ingredient_ids}
    if source == "cw":
        q = select(CwProduct).where(CwProduct.ingredient_id.in_(ingredient_ids), CwProduct.skip_reason.is_(None))
    else:
        q = select(Product).where(Product.ingredient_id.in_(ingredient_ids))
    for p in session.scalars(q):
        out[p.ingredient_id].append(product_dict(p))
    return out


def get_product(session: Session, product_id: str, source: str = "main") -> dict | None:
    p = session.get(CwProduct if source == "cw" else Product, product_id)
    return product_dict(p) if p and p.ingredient_id else None


# ---------- ประเภท/กลุ่มยา, ชื่อพ้อง, กฎยาพ่วง ----------
def list_classes(session: Session) -> dict[str, dict]:
    rows = session.scalars(select(DrugClass).order_by(DrugClass.sort, DrugClass.id))
    return {
        c.id: {"id": c.id, "name_en": c.name_en, "name_th": c.name_th, "level": c.level,
               "parent_id": c.parent_id, "sort": c.sort}
        for c in rows
    }


def class_ids_under(classes: dict[str, dict], class_id: str) -> set[str]:

    out, changed = {class_id}, True
    while changed:
        changed = False
        for c in classes.values():
            if c["parent_id"] in out and c["id"] not in out:
                out.add(c["id"])
                changed = True
    return out


def class_path(classes: dict[str, dict], class_id: str | None) -> dict | None:
    c = classes.get(class_id or "")
    if not c:
        return None
    parent = classes.get(c["parent_id"] or "")
    return {"type": c, "group": parent}


def list_addon_rules(session: Session) -> list[dict]:
    rows = session.scalars(select(AddonRule).order_by(AddonRule.main_class_id, AddonRule.priority))
    return [
        {"id": r.id, "main_class_id": r.main_class_id, "addon_class_id": r.addon_class_id,
         "is_default": r.is_default, "priority": r.priority, "reason": r.reason}
        for r in rows
    ]


def ingredients_by_class(session: Session, class_ids: list[str]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {c: [] for c in class_ids}
    rows = session.scalars(
        select(Ingredient).options(*_ING_LOAD).where(Ingredient.class_id.in_(class_ids)).order_by(Ingredient.name_en)
    )
    for i in rows:
        out[i.class_id].append(ingredient_dict(i))
    return out


def get_products_by_ids(session: Session, ids: list[str], source: str = "main") -> list[dict]:
    if not ids:
        return []
    M = CwProduct if source == "cw" else Product
    return [product_dict(p) for p in session.scalars(select(M).where(M.id.in_(ids), M.ingredient_id.is_not(None)))]


def _norm(s: str | None) -> str:
    return "".join((s or "").split()).lower()


def _brand_model(source: str):
    return CwProduct if source == "cw" else Product


def _sellable_clause(source: str):
    return CwProduct.skip_reason.is_(None) if source == "cw" else True


def search(session: Session, q: str, source: str = "main") -> list[dict]:
    ql = _norm(q)
    rows = session.execute(
        select(Ingredient.id, Ingredient.name_en, Ingredient.name_th, Ingredient.class_id).order_by(Ingredient.name_en)
    ).all()
    aliases: dict[str, list[str]] = {}
    for iid, a in session.execute(select(IngredientAlias.ingredient_id, IngredientAlias.alias)):
        aliases.setdefault(iid, []).append(a)
    classes = list_classes(session)
    ing_by_id = {i["id"]: i for i in list_ingredients(session)}

    def names(r):
        return [_norm(r.name_en), _norm(r.name_th)] + [_norm(a) for a in aliases.get(r.id, [])]

    def class_hits(exact: bool):
        for c in classes.values():
            cn = [_norm(c["name_en"]), _norm(c["name_th"])]
            if (ql in cn) if exact else any(ql in n for n in cn if n):
                yield c

    def members_of(c):
        ids = class_ids_under(classes, c["id"])
        return [r.id for r in rows if r.class_id in ids]

    found: dict[str, dict] = {}

    def add(iid, how, cls=None, product=None):
        cur = found.get(iid)
        if cur is None:
            found[iid] = {"matched_by": how, "class_name": cls, "product": product}
        elif product is not None and cur["product"] is None:
            cur["product"] = product

    exact = [r for r in rows if ql in names(r)]
    if exact:
        for r in exact:
            add(r.id, "alias" if ql in [_norm(a) for a in aliases.get(r.id, [])] and ql != _norm(r.name_en) else "generic")
    else:
        exact_cls = list(class_hits(True))
        if exact_cls:
            for c in exact_cls:
                for iid in members_of(c):
                    add(iid, "class", c["name_en"])
        else:
            for r in rows:
                if any(ql in n for n in names(r) if n):
                    add(r.id, "generic")
            for c in class_hits(False):
                for iid in members_of(c):
                    add(iid, "class", c["name_en"])
            M = _brand_model(source)
            brand_match = select(M).where(func.replace(M.brand, " ", "").ilike(f"%{ql}%"), _sellable_clause(source)).order_by(M.brand)
            for p in session.scalars(brand_match):
                if p.ingredient_id is None:
                    continue
                prod = product_dict(p)
                add(p.ingredient_id, "brand", None, prod)  # แบรนด์แรกที่เจอเป็นแบรนด์ที่ค้นหา
                if _norm(p.brand) == ql:
                    found[p.ingredient_id]["product"] = prod  # ชื่อแบรนด์ตรงทั้งคำ ใช้ตัวนี้แทน
    return [
        {"ingredient": ing_by_id[iid], "product": v["product"], "matched_by": v["matched_by"], "class_name": v["class_name"]}
        for iid, v in found.items()
    ]


def suggest_items(session: Session, source: str = "main") -> list[dict]:
    """source="cw": เสนอเฉพาะชื่อสามัญ/ชื่อพ้อง/แบรนด์ที่มีสินค้า CW ที่ใช้แนะนำได้จริง"""
    out, seen = [], set()
    cw_ing = set(session.scalars(select(CwProduct.ingredient_id).where(CwProduct.skip_reason.is_(None)))) if source == "cw" else None

    def add(name, kind):
        key = name.lower()
        if key not in seen:
            seen.add(key)
            out.append({"name": name, "kind": kind})

    for c in list_classes(session).values():
        add(c["name_en"], c["level"])
    for iid, n in session.execute(select(Ingredient.id, Ingredient.name_en).order_by(Ingredient.name_en)):
        if cw_ing is None or iid in cw_ing:
            add(n, "generic")
    for iid, a in session.execute(select(IngredientAlias.ingredient_id, IngredientAlias.alias).order_by(IngredientAlias.alias)):
        if cw_ing is None or iid in cw_ing:
            add(a, "alias")
    brands = select(CwProduct.brand).where(CwProduct.skip_reason.is_(None)) if source == "cw" else select(Product.brand)
    for b in session.scalars(brands.order_by(CwProduct.brand if source == "cw" else Product.brand)):
        add(b, "brand")
    return out


def suggest_names(session: Session) -> list[str]:
    return [x["name"] for x in suggest_items(session)]


def _member_query(with_history: bool):
    opts = [
        selectinload(Member.allergies),
        selectinload(Member.conditions),
        selectinload(Member.current_meds).selectinload(MemberCurrentMed.ingredient).selectinload(Ingredient.groups),
    ]
    if with_history:
        opts.extend([
            selectinload(Member.history).selectinload(DispenseHistory.ingredient),
            selectinload(Member.history).selectinload(DispenseHistory.product).selectinload(Product.ingredient),
        ])
    return select(Member).options(*opts)


def list_members(session: Session, with_history: bool = True) -> list[dict]:
    rows = session.scalars(_member_query(with_history).order_by(Member.id))
    return [member_dict(m, with_history) for m in rows]


RECENT_MED_DAYS = 30  # ยาที่จ่ายภายในกี่วันล่าสุดนับเป็น "ยาที่ใช้อยู่" ตอนตรวจปฏิกิริยาระหว่างยา


def get_member_for_safety(session: Session, member_id: str, recent_days: int = RECENT_MED_DAYS) -> dict | None:
    """ผู้ป่วยสำหรับด่านความปลอดภัย: ยาที่ใช้ประจำ + ยาที่จ่ายภายใน recent_days วัน (ไม่ซ้ำกับยาประจำ)
    ยาที่เพิ่งจ่ายมี recent_days (จำนวนวันที่ผ่านมา) กำกับ เพื่อให้ข้อความเหตุผลบอกที่มาได้"""
    m = get_member(session, member_id, with_history=False)
    if not m:
        return None
    # ยาที่แพ้แบบระบุตัวยา: แนบกลุ่ม/ประเภทของตัวยานั้น เพื่อติด tag เฝ้าระวังยากลุ่ม/ประเภทเดียวกัน
    allergen_ids = [a["key"] for a in m["allergies"] if a["kind"] == "ingredient"]
    if allergen_ids:
        info = {
            i.id: ingredient_dict(i)
            for i in session.scalars(select(Ingredient).options(*_ING_LOAD).where(Ingredient.id.in_(allergen_ids)))
        }
        for a in m["allergies"]:
            if a["kind"] == "ingredient" and a["key"] in info:
                a["groups"] = info[a["key"]]["groups"]
                a["class_id"] = info[a["key"]]["class_id"]
    today = date.today()
    rows = session.execute(
        select(DispenseHistory.dispensed_on, func.coalesce(DispenseHistory.ingredient_id, Product.ingredient_id))
        .outerjoin(Product, Product.id == DispenseHistory.product_id)
        .where(DispenseHistory.member_id == member_id, DispenseHistory.dispensed_on >= today - timedelta(days=recent_days))
        .order_by(DispenseHistory.dispensed_on.desc())
    ).all()
    latest: dict[str, date] = {}
    for d, iid in rows:
        latest.setdefault(iid, d)  # เรียงใหม่ก่อน: ครั้งล่าสุดของแต่ละตัวยา
    have = {c["id"] for c in m["current_meds"]}
    ids = [i for i in latest if i not in have]
    if ids:
        for ing in session.scalars(select(Ingredient).options(*_ING_LOAD).where(Ingredient.id.in_(ids))):
            m["current_meds"].append({
                "id": ing.id, "name_en": ing.name_en, "groups": sorted(g.group_key for g in ing.groups if not g.is_cross),
                "recent_days": (today - latest[ing.id]).days,
            })
    return m


def get_member(session: Session, member_id: str, with_history: bool = True) -> dict | None:
    m = session.scalars(_member_query(with_history).where(Member.id == member_id)).first()
    return member_dict(m, with_history) if m else None
