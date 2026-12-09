"""โหลดลำดับชั้นกลุ่มยา ชื่อพ้อง และกฎยาพ่วง (database/mapping/drug_classes.py) เข้าฐานข้อมูล
รัน (จาก backend/):  python -X utf8 -m database.seed_classes   (รันซ้ำได้: แทนที่ข้อมูลชุดนี้ทั้งหมด)
ต้องรัน database.seed_ingredients ก่อน (ตัวยาที่อ้างถึงต้องมีอยู่แล้ว)"""
from sqlalchemy import delete, select, update

from app.connection import SessionLocal, create_schema
from app.models import AddonRule, DrugClass, Ingredient, IngredientAlias
from database.mapping.drug_classes import ADDON_RULES, ALIASES, CLASSES, MEMBERS


def main():
    create_schema()
    with SessionLocal() as s, s.begin():
        have = set(s.scalars(select(Ingredient.id)))
        need = {i for ids in MEMBERS.values() for i in ids} | set(ALIASES)
        missing = sorted(need - have)
        if missing:
            raise SystemExit(f"ยังไม่มีตัวยาเหล่านี้ในระบบ (รัน database.seed_ingredients ก่อน): {missing}")
        dup = sorted(i for i, n in __import__("collections").Counter(i for v in MEMBERS.values() for i in v).items() if n > 1)
        if dup:
            raise SystemExit(f"ตัวยาอยู่ได้ประเภทเดียว แต่พบซ้ำ: {dup}")
        unassigned = sorted(have - {i for ids in MEMBERS.values() for i in ids})
        if unassigned:
            raise SystemExit(f"ยังมีตัวยาที่ไม่ได้จัดประเภท ({len(unassigned)}): {unassigned}")
        types = {c[0] for c in CLASSES if c[3] == "type"}
        orphan = [t for t in MEMBERS if t not in types]
        if orphan:
            raise SystemExit(f"MEMBERS อ้างประเภทที่ไม่มีใน CLASSES: {orphan}")
        bad = [r for r in ADDON_RULES if r[0] not in types or r[1] not in types]
        if bad:
            raise SystemExit(f"กฎยาพ่วงต้องอยู่ระหว่าง 'ประเภท' เท่านั้น (ไม่พ่วงทั้งกลุ่ม): {bad}")

        s.execute(delete(AddonRule))
        s.execute(update(Ingredient).values(class_id=None))
        s.execute(delete(IngredientAlias))
        s.execute(delete(DrugClass).where(DrugClass.parent_id.is_not(None)))
        s.execute(delete(DrugClass))
        s.flush()
        for cid, en, th, level, parent, sort in CLASSES:  # แม่ก่อนลูก
            s.add(DrugClass(id=cid, name_en=en, name_th=th, level=level, parent_id=parent, sort=sort))
            s.flush()
        for cid, ids in MEMBERS.items():
            s.execute(update(Ingredient).where(Ingredient.id.in_(ids)).values(class_id=cid))
        s.add_all(IngredientAlias(ingredient_id=i, alias=a) for i, names in ALIASES.items() for a in names)
        s.add_all(
            AddonRule(main_class_id=m, addon_class_id=a, is_default=d, priority=p, reason=r)
            for m, a, d, p, r in ADDON_RULES
        )
    n_ing = sum(len(v) for v in MEMBERS.values())
    print(f"โหลดแล้ว: ประเภท/กลุ่ม {len(CLASSES)} (กลุ่ม {sum(1 for c in CLASSES if c[3]=='group')}) | ตัวยาที่ผูกประเภท {n_ing} | ชื่อพ้อง {sum(len(v) for v in ALIASES.values())} "
          f"| กฎยาพ่วง {len(ADDON_RULES)} (default {sum(1 for r in ADDON_RULES if r[2])})")


if __name__ == "__main__":
    main()
