import argparse
import csv
import json
import random
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import case, delete, func, insert, select

from app import recommendation as logic
from app import repository as repo
from app.connection import SessionLocal, create_schema
from app.pack_parser import parse_pack
from database.history import rebuild_history
from app.models import (
    DispenseHistory, Ingredient, IngredientCaution, IngredientGroup, Product,
)

HERE = Path(__file__).resolve().parent
MAP_DIR = HERE / "mapping"
RANK = {"สูง": 3, "กลาง": 2, "ต่ำ": 1}
STRENGTH_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?\s*(?:MG|MCG|G|ML|IU|UNIT|%))", re.I)


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def base_price(text):
    m = re.search(r":\s*([\d.]+)", (text or "").split("\n")[0])
    return float(m.group(1)) if m else 0.0

_PREFIX = re.compile(
    r"^(?:\*+|[PSWpsw]\*+|สบ[.*]?|ลสบ\.|[Pp]/[Ww]?\*{0,2}|[Ww]/\*?|ปรับราคา\*\*|ขอ(?:ควนลัง|ทุ่งรี)/+|ไม่ต้องคีย์CI\*|\s)+"
)


def clean_name(s):
    return re.sub(r"\s+", " ", _PREFIX.sub("", s)).strip()


def brand_en(name):
    s = re.sub(r"[฀-๿]+", " ", name)
    s = re.sub(r"\(\s*[-/,.\s]*\)", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -/,")
    return s if re.search(r"[A-Za-z]", s) else name


def maker_of(r):
    for key in ("บริษัทผลิต", "บริษัทจำหน่าย"):
        v = re.sub(r"^[A-Z0-9-]+:\s*", "", (r.get(key) or "").strip())
        if v:
            return v
    return "ไม่ระบุ"


def sim_expiry(code):
    rnd = random.Random(code)
    r = rnd.random()
    if r < 0.02:
        d = -rnd.randint(1, 60)
    elif r < 0.20:
        d = rnd.randint(8, 90)
    elif r < 0.30:
        d = rnd.randint(91, 180)
    elif r < 0.38:
        d = rnd.randint(181, 270)
    else:
        d = rnd.randint(271, 900)
    return d, rnd.random() > 0.4


def load_mapping(path, min_conf, known_ids, stats):
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            status = (r.get("ผลตรวจ (Y/N)") or "").strip().upper()
            fixed = (r.get("ตัวยาที่ถูกต้อง (ถ้าแก้)") or "").strip()
            ing = fixed or r["ตัวยา_id"]
            if status == "N":
                stats["ข้าม: เภสัชกรระบุว่าไม่ถูกต้อง (N)"] += 1
                continue
            if not ing:
                continue
            if ing not in known_ids:
                stats[f"ข้าม: ไม่รู้จักรหัสตัวยา '{ing}'"] += 1
                continue
            approved = status == "Y"
            if not approved and RANK.get(r["ความมั่นใจ"], 0) < RANK[min_conf]:
                stats["ข้าม: ความมั่นใจต่ำกว่าเกณฑ์และยังไม่มีผลตรวจ"] += 1
                continue
            out[r["รหัสสินค้า"]] = ing
    return out


def upsert_extra_ingredients(session, used_ids):
    extra = json.loads((MAP_DIR / "ingredients_extra.json").read_text(encoding="utf-8"))["ingredients"]
    added = []
    for i in extra:
        if i["id"] not in used_ids:
            continue
        ing = session.get(Ingredient, i["id"]) or Ingredient(id=i["id"], strength="-", form="-")
        ing.groups.clear()
        ing.cautions.clear()
        session.flush()
        ing.name_th, ing.name_en, ing.category = i["th"], i["en"], i["cat"]
        ing.groups = [IngredientGroup(group_key=g, is_cross=False) for g in i["groups"]] + [
            IngredientGroup(group_key=g, is_cross=True) for g in i["cross"]
        ]
        ing.cautions = [IngredientCaution(condition=c) for c in i["cautions"]]
        session.add(ing)
        added.append(i["id"])
    return added


def normalize_strength(name, unit, strength, price):
    is_plain = strength != "-" and re.fullmatch(r"[\d.]+(?:MG|MCG)", strength)
    if is_plain and parse_pack(name, unit, strength, price)["form_group"] == "liquid":
        return f"{strength}/5ML"
    return strength


def main(csv_path, map_path, min_conf, mock=False):
    today = date.today()
    extra_ids = {i["id"] for i in json.loads((MAP_DIR / "ingredients_extra.json").read_text(encoding="utf-8"))["ingredients"]}
    from database.mapping.catalog_more import CATALOG
    extra_ids |= {c["id"] for c in CATALOG}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    by_code = {r["รหัสสินค้า"]: r for r in rows}

    create_schema()
    stats = Counter()
    with SessionLocal() as s, s.begin():
        base_ids = set(s.scalars(select(Ingredient.id)))
        mapping = load_mapping(map_path, min_conf, base_ids | extra_ids, stats)

        products = []
        for code, ing in mapping.items():
            r = by_code.get(code)
            if not r:
                stats["ข้าม: ไม่พบรหัสสินค้าในไฟล์ CSV"] += 1
                continue
            name = clean_name(r["ชื่อสินค้า(เต็ม)"])
            cost, price = num(r["ราคาทุนรับหลังสุด"]), base_price(r["ราคาปลีก 1"])
            if cost <= 0 or price <= 0:
                stats["ข้าม: ไม่มีราคาทุนหรือราคาปลีก 1"] += 1
                continue
            if price < cost:
                stats["ข้าม: ราคาขายต่ำกว่าทุน"] += 1
                continue
            sm = STRENGTH_RE.search(name)
            days, returnable = sim_expiry(code)
            unit = r["หน่วยฐาน"] or "-"
            strength = sm.group(1).upper().replace(" ", "") if sm else "-"
            products.append(Product(
                id=code, brand=brand_en(name), ingredient_id=ing,
                strength=normalize_strength(name, unit, strength, price), form=unit, maker=maker_of(r),
                cost=round(cost, 2), price=round(price, 2), stock=max(0, int(num(r["จำนวนคงเหลือ"]))),
                expiry_date=today + timedelta(days=days), returnable=returnable,
                unit=unit, expiry_simulated=True, name_full=name, is_mock=mock,
            ))
            stats["นำเข้า"] += 1

        added = upsert_extra_ingredients(s, {p.ingredient_id for p in products})
        s.flush()
        s.execute(delete(DispenseHistory))
        s.execute(delete(Product).where(Product.is_mock == mock))
        s.flush()
        clash = set(s.scalars(select(Product.id).where(Product.id.in_([p.id for p in products]))))
        if clash:
            raise SystemExit(f"รหัสสินค้าซ้ำกับสินค้าอีกชุด (จริง/จำลอง) {len(clash)} รหัส เช่น {sorted(clash)[:3]}")
        s.add_all(products)
        s.flush()
        rebuild_history(s)
        ok = case((Product.stock > 0, 1), else_=0)
        per = s.execute(
            select(Ingredient.name_en, func.count().label("n"), func.sum(ok).label("ok"))
            .join(Ingredient, Ingredient.id == Product.ingredient_id)
            .where(Product.is_mock == mock)
            .group_by(Ingredient.name_en)
            .order_by(func.count().desc(), Ingredient.name_en)
        ).all()

    print(f"ชุดข้อมูล: {'จำลอง' if mock else 'จริง'} | เกณฑ์ความมั่นใจขั้นต่ำ: {min_conf} | ตารางจับคู่: {map_path.name}")
    print("สรุปการนำเข้า:")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print(f"ตัวยาเพิ่มเข้าระบบ: {len(added)} ตัว")
    if not mock:
        print("แบรนด์ต่อตัวยา (ทั้งหมด / มีสต็อก):")
        for name_en, n, in_stock in per:
            print(f"  {name_en}: {n} / {in_stock}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="นำเข้าสินค้าจริงตามตารางจับคู่ตัวยา")
    ap.add_argument("csv", help="ไฟล์ ProPharm_product.csv")
    ap.add_argument("--map", default=str(MAP_DIR / "ingredient_map_draft.csv"), help="ตารางจับคู่ตัวยา (CSV)")
    ap.add_argument("--min", default="สูง", choices=list(RANK), help="ความมั่นใจขั้นต่ำเมื่อยังไม่มีผลตรวจ")
    ap.add_argument("--mock", action="store_true", help="นำเข้าไฟล์สินค้าจำลอง (is_mock) โดยไม่แตะสินค้าจริง")
    a = ap.parse_args()
    main(a.csv, Path(a.map), a.min, mock=a.mock)
