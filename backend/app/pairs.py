"""ชุดยาคู่ตามอาการ (จากตารางของทีมเภสัช): เมื่อเภสัชกรเลือกยาตัวใดตัวหนึ่งเข้าตะกร้า ระบบเสนอยาอีกตัวในชุดเดียวกัน
ตัวยาที่ไม่พบในคลัง CW (เช่น ชื่อการค้าที่ยังไม่มีในข้อมูล) จะแสดงว่าไม่พบ ไม่เดาให้"""

# (อาการ, [ชื่อยาในชุด]) — ชื่อที่ตรงกับ ingredient ใช้ค้นแบบเดียวกับช่องค้นหา
PAIR_SETS = [
    ("ปวดกล้ามเนื้อ", ["Etoricoxib", "Paracetamol", "Orphenadrine"]),
    ("ปวดกล้ามเนื้อ", ["Naproxen", "Tolperisone"]),
    ("ปวดกล้ามเนื้อ", ["Diclofenac", "Tolperisone"]),
    ("GI", ["Omeprazole", "Domperidone"]),
    ("GI", ["Omeprazole", "Itopride"]),
    ("Diarrhea", ["Diosmectite", "ORS", "Hyoscine butylbromide"]),
    ("ไข้ + เจ็บคอ", ["Ibuprofen", "Lysozyme chloride"]),
    ("ไอมีเสมหะ", ["Bromhexine + Dextromethorphan", "Montelukast"]),
    ("ไอมีเสมหะ", ["Carbocisteine", "Montelukast"]),
    ("ไอมีเสมหะ", ["Acetylcysteine", "Montelukast"]),
]


def _key(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def sets_with(ingredient_names: set[str]) -> list[tuple[str, list[str], list[str]]]:
    """ชุดที่มียาในตะกร้าอย่างน้อย 1 ตัว -> (อาการ, ยาที่อยู่ในตะกร้า, ยาที่ยังไม่มี)"""
    have = {_key(n) for n in ingredient_names}
    out = []
    for symptom, names in PAIR_SETS:
        in_cart = [n for n in names if _key(n) in have]
        missing = [n for n in names if _key(n) not in have]
        if in_cart and missing:
            out.append((symptom, in_cart, missing))
    return out
