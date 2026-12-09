"""สร้างตาราง (จากโมเดล ORM) และโหลดข้อมูลจำลองจาก data.json (สร้างโดย `node database/gen-data.js`)
รัน (จาก backend/):  python -X utf8 -m database.seed
คำเตือน: ลบตารางทั้งหมดแล้วสร้างใหม่ (รวมสินค้าที่นำเข้าจาก CSV — ให้รัน import_csv ใหม่หลังจากนั้น)"""
import json
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import func, select

from app.connection import SessionLocal, create_schema
from app.models import (
    DispenseHistory, Ingredient, IngredientCaution, IngredientGroup, Member, MemberAllergy,
    MemberCondition, Product,
)

HERE = Path(__file__).resolve().parent


def main():
    data = json.loads((HERE.parent / "data.json").read_text(encoding="utf-8"))
    today = date.today()
    create_schema(drop_first=True)

    with SessionLocal() as s, s.begin():
        for i in data["ingredients"]:
            s.add(Ingredient(
                id=i["id"], name_th=i["th"], name_en=i["en"], category=i["cat"],
                strength=i["strength"], form=i["form"],
                groups=[IngredientGroup(group_key=g, is_cross=False) for g in i["groups"]]
                + [IngredientGroup(group_key=g, is_cross=True) for g in i["cross"]],
                cautions=[IngredientCaution(condition=c) for c in i["cautions"]],
            ))
        s.flush()
        for p in data["products"]:
            s.add(Product(
                id=p["id"], brand=p["brand"], ingredient_id=p["ingredientId"], strength=p["strength"],
                form=p["form"], maker=p["maker"], cost=p["cost"], price=p["price"], stock=p["stock"],
                expiry_date=today + timedelta(days=p["expDays"]), returnable=p["returnable"],
                unit=p["form"], expiry_simulated=True, name_full=p["brand"],
            ))
        s.flush()
        for m in data["members"]:
            s.add(Member(
                id=m["id"], name=m["name"], age=m["age"],
                allergies=[MemberAllergy(kind=a["type"], key=a["key"], label=a["label"]) for a in m["allergies"]],
                conditions=[MemberCondition(condition=c) for c in m["conditions"]],
                history=[
                    DispenseHistory(product_id=h["productId"], dispensed_on=today - timedelta(days=h["daysAgo"]))
                    for h in m["history"]
                ],
            ))

    with SessionLocal() as s:
        counts = {
            model.__tablename__: s.scalar(select(func.count()).select_from(model))
            for model in (Ingredient, Product, Member, MemberAllergy, DispenseHistory)
        }
    print("seed สำเร็จ:", counts)


if __name__ == "__main__":
    main()
