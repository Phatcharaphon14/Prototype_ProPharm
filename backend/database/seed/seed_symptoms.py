"""โหลดอาการ -> ตัวยา, วิธีใช้ของตัวยา และเบอร์โทรจำลองของสมาชิก (ที่ยังไม่มี) เข้าฐานข้อมูล
รัน (จาก backend/):  python -X utf8 -m database.seed.seed_symptoms   (รันซ้ำได้)
ต้องรัน database.seed_ingredients ก่อน"""
import random

from sqlalchemy import delete, select, update

from app.connection import SessionLocal, create_schema
from app.models import Ingredient, Member, Symptom, SymptomIngredient
from database.mapping.symptoms import SYMPTOM_INGREDIENTS, SYMPTOMS, USAGE


def _phone(member_id: str) -> str:
    rnd = random.Random(member_id)  # คงที่ต่อสมาชิก รันซ้ำได้เบอร์เดิม
    return f"0{rnd.choice([6, 8, 9])}{rnd.randint(1, 9)}-{rnd.randint(100, 999)}-{rnd.randint(1000, 9999)}"


def main():
    create_schema()
    with SessionLocal() as s, s.begin():
        have = set(s.scalars(select(Ingredient.id)))
        need = {i for ids in SYMPTOM_INGREDIENTS.values() for i in ids} | set(USAGE)
        missing = sorted(need - have)
        if missing:
            raise SystemExit(f"ยังไม่มีตัวยาเหล่านี้ในระบบ: {missing}")
        unknown = sorted(set(SYMPTOM_INGREDIENTS) - {x[0] for x in SYMPTOMS})
        if unknown:
            raise SystemExit(f"อาการที่ไม่ได้ประกาศ: {unknown}")

        s.execute(delete(SymptomIngredient))
        s.execute(delete(Symptom))
        s.flush()
        s.add_all(Symptom(id=i, name_th=n, sort=k, quick=q) for k, (i, n, q) in enumerate(SYMPTOMS))
        s.flush()
        s.add_all(
            SymptomIngredient(symptom_id=sid, ingredient_id=iid)
            for sid, ids in SYMPTOM_INGREDIENTS.items() for iid in dict.fromkeys(ids)
        )
        for iid, text in USAGE.items():
            s.execute(update(Ingredient).where(Ingredient.id == iid).values(usage=text))
        for m in s.scalars(select(Member).where(Member.phone.is_(None))):
            m.phone = _phone(m.id)
    print(f"โหลดแล้ว: อาการ {len(SYMPTOMS)} | ความสัมพันธ์อาการ-ตัวยา {sum(len(set(v)) for v in SYMPTOM_INGREDIENTS.values())} "
          f"| วิธีใช้ {len(USAGE)} ตัวยา")


if __name__ == "__main__":
    main()
