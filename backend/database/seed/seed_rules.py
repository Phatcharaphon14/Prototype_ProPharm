"""โหลดตารางกฎ (ปฏิกิริยาระหว่างยา + ข้อจำกัดตามอายุ) เข้าฐานข้อมูล และเพิ่มตัวยา warfarin (ใช้เป็นยาที่ผู้ป่วยกินอยู่)
รัน (จาก backend/):  python -X utf8 -m database.seed_rules   (รันซ้ำได้: แทนที่ตารางกฎทั้งหมด)
ข้อมูลเป็นร่างโดย AI ต้องให้เภสัชกรตรวจก่อนใช้งานจริง"""
from sqlalchemy import delete, func, select

from app.connection import SessionLocal, create_schema
from app.models import AgeRule, DrugInteraction
from database.import_csv import upsert_extra_ingredients
from database.mapping.rules_data import AGE_RULES, INTERACTIONS


def main():
    create_schema()
    with SessionLocal() as s, s.begin():
        upsert_extra_ingredients(s, {"warfarin"})
        s.flush()
        s.execute(delete(DrugInteraction))
        s.execute(delete(AgeRule))
        s.add_all(
            DrugInteraction(a_kind=a[0], a_key=a[1], b_kind=b[0], b_key=b[1], severity=sev, note=note)
            for a, b, sev, note in INTERACTIONS
        )
        s.add_all(
            AgeRule(scope_kind=sc[0], scope_key=sc[1], min_age=lo, max_age=hi, level=lv, note=note)
            for sc, lo, hi, lv, note in AGE_RULES
        )
        s.flush()
        n_i = s.scalar(select(func.count()).select_from(DrugInteraction))
        n_a = s.scalar(select(func.count()).select_from(AgeRule))
    print(f"โหลดกฎแล้ว: ปฏิกิริยาระหว่างยา {n_i} คู่ | ข้อจำกัดตามอายุ {n_a} ข้อ")


if __name__ == "__main__":
    main()
