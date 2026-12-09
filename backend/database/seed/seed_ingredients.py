"""เพิ่มตัวยาจากแคตตาล็อก database/mapping/catalog_more.py เข้าฐานข้อมูล (เฉพาะตัวยาที่ยังไม่มี — ไม่แก้ทับของเดิม)
รัน (จาก backend/):  python -X utf8 -m database.seed_ingredients
จากนั้นรัน database.seed.mock_data เพื่อสร้างแบรนด์จำลองให้ตัวยาใหม่ (ถ้ายังไม่ได้สร้าง ตัวยาใหม่จะไม่มีสินค้าในคลัง)
ข้อมูลกลุ่มแพ้ยา/โรคที่ต้องระวังเป็นร่างโดย AI ต้องให้เภสัชกรตรวจก่อนใช้งานจริง"""
from collections import Counter

from sqlalchemy import func, select

from app import recommendation as logic
from app.connection import SessionLocal, create_schema
from app.models import Ingredient, IngredientCaution, IngredientGroup
from database.mapping.catalog_more import CATALOG


def main():
    create_schema()
    added, skipped = [], []
    with SessionLocal() as s, s.begin():
        existing = set(s.scalars(select(Ingredient.id)))
        ids = [c["id"] for c in CATALOG]
        assert len(ids) == len(set(ids)), "แคตตาล็อกมี id ซ้ำ"
        for c in CATALOG:
            if c["id"] in existing:
                skipped.append(c["id"])
                continue
            s.add(Ingredient(
                id=c["id"], name_th=c["th"], name_en=c["en"], category=c["cat"], strength="-", form="-",
                groups=[IngredientGroup(group_key=g, is_cross=False) for g in c["groups"]]
                + [IngredientGroup(group_key=g, is_cross=True) for g in c["cross"]],
                cautions=[IngredientCaution(condition=x) for x in c["cautions"]],
            ))
            added.append(c["id"])
        s.flush()
        total = s.scalar(select(func.count()).select_from(Ingredient))
    classes = Counter(logic.therapeutic_class(c["cat"]) for c in CATALOG if c["id"] in added)
    print(f"เพิ่มตัวยาใหม่ {len(added)} ตัว | มีอยู่แล้ว (ข้าม) {len(skipped)} | ตัวยาทั้งหมดในระบบ {total}")
    print("กลุ่มการรักษา (ตัวยาใหม่):", dict(classes.most_common(12)))


if __name__ == "__main__":
    main()
