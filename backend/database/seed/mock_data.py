import argparse
import random

from sqlalchemy import delete, select

from database.seed.seed_symptoms import _phone as phone_of
from app import repository as repo
from app.connection import SessionLocal
from app.models import (
    DispenseHistory, Member, MemberAllergy, MemberCondition, MemberCurrentMed,
)
from database.history import rebuild_history

MALE = ["Somchai", "Wichai", "Prasit", "Anan", "Kitti", "Thanakorn", "Worapol", "Sakchai", "Chaiwat", "Nattapong",
        "Surasak", "Peerapat", "Teerawat", "Arthit", "Kriangsak", "Boonmee", "Chatchai", "Decha", "Ekkachai", "Pichai"]
FEMALE = ["Suda", "Napa", "Malee", "Pranee", "Chanpen", "Rattana", "Pimjai", "Orathai", "Siriporn", "Kanya",
          "Wilai", "Nittaya", "Jiraporn", "Supaporn", "Thanyarat", "Araya", "Benjawan", "Chutima", "Duangjai", "Laddawan"]
SURNAMES = ["Jaidee", "Raksuk", "Mankong", "Saengthong", "Kengkla", "Sawasdee", "Inkaew", "Pongthai", "Wongngam",
            "Thongdee", "Ruangrong", "Boonma", "Suksan", "Chukiat", "Phungboon", "Srisuk", "Charoen", "Sirichai",
            "Phromma", "Nakorn", "Jantra", "Kaewmanee", "Rattanakul", "Somboon", "Thaweesak", "Prasert"]
GROUP_ALLERGIES = [
    ("penicillin", "Penicillin group", 14), ("nsaid", "NSAIDs", 10), ("sulfa", "Sulfonamide (sulfa) group", 7),
    ("macrolide", "Macrolide group", 4), ("cephalosporin", "Cephalosporin group", 4),
    ("quinolone", "Quinolone group", 3), ("tetracycline", "Tetracycline group", 2),
]
INGREDIENT_ALLERGY_IDS = ["paracetamol", "cetirizine", "omeprazole", "loratadine", "diclofenac", "metformin",
                          "chlorpheniramine", "amoxicillin"]


ORIGINAL_SEX = {  # สมาชิกชุดแรก M001-M016 (ชื่อไทย) กำหนดเพศตามชื่อ
    "M001": "M", "M002": "F", "M003": "M", "M004": "F", "M005": "M", "M006": "F", "M007": "M", "M008": "F",
    "M009": "M", "M010": "F", "M011": "M", "M012": "F", "M013": "M", "M014": "F", "M015": "M", "M016": "F",
}


def body_stats(rnd, age, sex):
    if age < 18:
        height = min(165 if sex == "M" else 158, 70 + age * 5.5 + rnd.gauss(0, 3))
        bmi = rnd.gauss(16.5, 1.6)
    else:
        height = rnd.gauss(171 if sex == "M" else 158, 6)
        bmi = max(16.5, min(38, rnd.gauss(23.8, 3.8)))
    return round(bmi * (height / 100) ** 2, 1), round(height, 1)


def pick_meds(rnd, age, conds, available):
    pool = []
    if "ความดันสูง" in conds:
        pool += ["amlodipine", "losartan", "enalapril", "hctz"]
    if "เบาหวาน" in conds:
        pool += ["metformin"]
    if "โรคหัวใจ" in conds:
        pool += ["aspirin", "clopidogrel", "warfarin", "atorvastatin"]
    if "โรคหอบหืด" in conds:
        pool += ["salbutamol", "theophylline"]
    if "โรคกระเพาะ" in conds:
        pool += ["omeprazole"]
    if age >= 50:
        pool += ["simvastatin", "atorvastatin"] * (1 if rnd.random() < 0.5 else 0)
    if not pool or rnd.random() < 0.25:
        return []
    picks = set(rnd.sample(pool, k=min(len(set(pool)), rnd.choice([1, 1, 2, 3]))))
    return [MemberCurrentMed(ingredient_id=i) for i in picks if i in available]


def make_members(rnd, start, count, ingredient_names):
    members = []
    for k in range(start, start + count):
        female = rnd.random() < 0.55
        first = rnd.choice(FEMALE if female else MALE)
        age = max(1, min(92, int(rnd.gauss(46, 20))))
        allergies = []
        if rnd.random() < 0.40:  # ~40% มีประวัติแพ้ยา (ถ่วงน้ำหนักตามความพบบ่อย)
            for key, label, _ in set(rnd.choices(GROUP_ALLERGIES, weights=[g[2] for g in GROUP_ALLERGIES],
                                                 k=1 if rnd.random() < 0.8 else 2)):
                allergies.append(MemberAllergy(kind="group", key=key, label=label))
            if rnd.random() < 0.25:  # แพ้เฉพาะตัวยา
                iid = rnd.choice(INGREDIENT_ALLERGY_IDS)
                if iid in ingredient_names:
                    allergies.append(MemberAllergy(kind="ingredient", key=iid, label=ingredient_names[iid]))
        elder = max(0.0, (age - 30) / 50)
        conds = []
        for name, p in [("ความดันสูง", 0.03 + 0.38 * elder), ("เบาหวาน", 0.02 + 0.22 * elder),
                        ("โรคไต", 0.01 + 0.10 * elder), ("โรคกระเพาะ", 0.05 + 0.05 * elder),
                        ("โรคหอบหืด", 0.05), ("โรคตับ", 0.01 + 0.04 * elder), ("โรคหัวใจ", 0.01 + 0.15 * elder),
                        ("ต้อหิน", 0.005 + 0.04 * elder)]:
            if rnd.random() < p:
                conds.append(MemberCondition(condition=name))
        if female and 18 <= age <= 42 and rnd.random() < 0.05:
            conds.append(MemberCondition(condition="ตั้งครรภ์"))
        sex = "F" if female else "M"
        weight, height = body_stats(rnd, age, sex)
        members.append(Member(
            id=f"M{k:03d}", name=f"{first} {rnd.choice(SURNAMES)}", age=age, sex=sex,
            weight_kg=weight, height_cm=height, phone=phone_of(f"M{k:03d}"),
            allergies=allergies, conditions=conds,
            current_meds=pick_meds(rnd, age, {c.condition for c in conds}, ingredient_names),
        ))
    return members


def main(members_total, seed, with_products=False):
    rnd = random.Random(seed)
    if with_products:  # สร้างไฟล์สินค้าจำลองรูปแบบไฟล์จริงใหม่ แล้วนำเข้า (ไม่แตะสินค้าจริง)
        from database.mock import mock_products
        mock_products.write_all()
        mock_products.run_import()

    with SessionLocal() as s, s.begin():
        names_en = {i["id"]: i["name_en"] for i in repo.list_ingredients(s)}

        # ล้างสมาชิกจำลองเดิม (M017 ขึ้นไป); M001-M016 คงเดิม
        s.execute(delete(DispenseHistory))  # สร้างใหม่ท้ายงาน (อ้างอิงสมาชิกที่กำลังถูกแทนที่)
        s.execute(delete(MemberCurrentMed))
        old = list(s.scalars(select(Member.id).where(Member.id > "M016")))
        if old:
            s.execute(delete(MemberAllergy).where(MemberAllergy.member_id.in_(old)))
            s.execute(delete(MemberCondition).where(MemberCondition.member_id.in_(old)))
            s.execute(delete(Member).where(Member.id.in_(old)))

        s.add_all(make_members(rnd, 17, max(0, members_total - 16), names_en))
        s.flush()
        for m in s.scalars(select(Member).where(Member.id <= "M016")):  # เติมข้อมูลร่างกาย/ยาที่ใช้อยู่ให้ชุดแรกด้วย
            m.sex = ORIGINAL_SEX.get(m.id, "F")
            m.weight_kg, m.height_cm = body_stats(rnd, m.age, m.sex)
            conds = {c.condition for c in m.conditions}
            m.current_meds = pick_meds(rnd, m.age, conds, names_en)
        s.flush()
        hist = rebuild_history(s)  # ประวัติจ่ายยาของสมาชิกทุกคน
        members = repo.list_members(s, with_history=False)

    with_all = sum(1 for m in members if m["allergies"])
    with_cond = sum(1 for m in members if m["conditions"])
    print(f"สมาชิก {len(members)} คน | มีประวัติแพ้ยา {with_all} | มีโรคประจำตัว {with_cond} | ประวัติจ่ายยา {hist} รายการ")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="เพิ่มสมาชิกจำลอง (และสินค้าจำลองด้วย --products)")
    ap.add_argument("--members", type=int, default=300, help="จำนวนสมาชิกทั้งหมด (รวม M001-M016)")
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--products", action="store_true", help="สร้างไฟล์สินค้าจำลองใหม่และนำเข้า (mock_products)")
    a = ap.parse_args()
    main(a.members, a.seed, a.products)
