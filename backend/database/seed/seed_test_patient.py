"""สร้างผู้ป่วยทดสอบ T001 ที่ทำให้ด่านความปลอดภัย (R3 ข้อ 1-5) ตัดยาครบทุกเหตุผลใน input เดียว
รัน (จาก backend/):  python -X utf8 -m database.seed.seed_test_patient   (รันซ้ำได้: สร้างใหม่ทุกครั้ง)
ผู้ป่วยนี้เป็นข้อมูลสำหรับทดสอบเท่านั้น (ข้อมูลทางคลินิกไม่สมจริง) ไม่ถูกลบโดย database.seed.mock_data
เพราะ id ไม่อยู่ในช่วง M017 ขึ้นไปที่สคริปต์นั้นแทนที่"""
from sqlalchemy import delete

from app.connection import SessionLocal, create_schema
from app.models import Member, MemberAllergy, MemberCondition, MemberCurrentMed

TEST_ID = "T001"


def main():
    create_schema()
    with SessionLocal() as s, s.begin():
        s.execute(delete(MemberAllergy).where(MemberAllergy.member_id == TEST_ID))
        s.execute(delete(MemberCondition).where(MemberCondition.member_id == TEST_ID))
        s.execute(delete(MemberCurrentMed).where(MemberCurrentMed.member_id == TEST_ID))
        old = s.get(Member, TEST_ID)
        if old:
            s.delete(old)
            s.flush()
        s.add(Member(
            id=TEST_ID, name="ผู้ป่วยทดสอบ R3 (ทุกเหตุผลตัดยา)", age=3, sex="F", weight_kg=14.0, height_cm=95.0,
            phone="099-000-0001",
            allergies=[
                MemberAllergy(kind="ingredient", key="paracetamol", label="Paracetamol"),  # ข้อ 1 แพ้ตัวยาโดยตรง
                MemberAllergy(kind="group", key="nsaid", label="NSAIDs"),  # ข้อ 2 แพ้กลุ่มยา
            ],
            conditions=[MemberCondition(condition="โรคตับ")],  # ข้อ 3 โรคประจำตัว
            current_meds=[MemberCurrentMed(ingredient_id="clarithromycin")],  # ข้อ 4 ยาตีกัน (กับ Domperidone)
        ))  # ข้อ 5 อายุ 3 ปี
    print(f"สร้างผู้ป่วยทดสอบ {TEST_ID} แล้ว")


if __name__ == "__main__":
    main()
