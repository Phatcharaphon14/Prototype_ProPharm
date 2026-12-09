"""สร้างข้อมูลสินค้าจำลอง "รูปแบบเดียวกับไฟล์จริง" ทุกคอลัมน์และวิธีพิมพ์ แล้วนำเข้าผ่าน pipeline เดียวกับไฟล์จริง
รัน (จาก backend/):  python -X utf8 -m database.mock.mock_products [--seed N] [--sales N] [--no-import] [--out DIR]

ไฟล์ที่ได้ (ใน backend/database/mock/)
  ProPharm_product_mock.csv        คอลัมน์/รูปแบบเหมือน ProPharm_product.csv เป๊ะ:
                                   ลำดับ, รหัสสินค้า, ชื่อสินค้า(เต็ม), จำนวนคงเหลือ, หน่วยฐาน, บริษัทจำหน่าย, ราคาทุนรับหลังสุด,
                                   ราคาปลีก 1, ราคาปลีก 4, บริษัทผลิต, จำนวนต่ำ, จำนวนสูง
                                   (ตัวคั่นแถว CRLF, UTF-8 ไม่มี BOM, ใส่เครื่องหมายคำพูดเฉพาะเซลล์ที่มีบรรทัดใหม่/คอมมา,
                                    ราคาหลายบรรทัดรูป `หน่วย[จำนวน]: 10.0000`, ผู้จำหน่าย/ผู้ผลิตรูป `SPR-24-329: ชื่อ`)
  ingredient_map_mock.csv          ตารางจับคู่ตัวยา (รูปแบบเดียวกับ ingredient_map_draft.csv) ใช้กับ import_csv --mock
  ProPharm_AI_Data_mock - Sheet12.csv   รายการขายรายบรรทัดรูปแบบ Sheet12: Product name, Unit, Quantity, Cost, Sales, Profit, GPM
สินค้าจำลองใช้รหัส P-20001 ขึ้นไป (ไฟล์จริงสูงสุด P-11429) ไม่ซ้ำกับของจริง และมีแถวที่ไม่ใช่ยาปนเหมือนไฟล์จริง
ไฟล์ไม่มีวันหมดอายุ/เงื่อนไขคืนยา เช่นเดียวกับไฟล์จริง จึงถูกสุ่มจำลองตอนนำเข้า (expiry_simulated)
ข้อมูลทั้งหมดเป็นข้อมูลสมมติ ชื่อแบรนด์/บริษัทเป็นชื่อสมมติ ไม่ใช่ข้อมูลทางการแพทย์หรือการค้าจริง"""
import argparse
import csv
import json
import random
from pathlib import Path

from database.mapping.catalog_more import CATALOG
from database.mock.mock_meta import META, POPULAR

HERE = Path(__file__).resolve().parent  # database/mock
DB_DIR = HERE.parent  # database/
OUT = HERE
PRODUCT_FILE = "ProPharm_product_mock.csv"
MAP_FILE = "ingredient_map_mock.csv"
SALES_FILE = "ProPharm_AI_Data_mock - Sheet12.csv"
FIRST_CODE = 20001

HEADER = ["ลำดับ", "รหัสสินค้า", "ชื่อสินค้า(เต็ม)", "จำนวนคงเหลือ", "หน่วยฐาน", "บริษัทจำหน่าย", "ราคาทุนรับหลังสุด",
          "ราคาปลีก 1", "ราคาปลีก 4", "บริษัทผลิต", "จำนวนต่ำ", "จำนวนสูง"]
MAP_HEADER = ["รหัสสินค้า", "ชื่อสินค้า", "คงเหลือ", "หน่วย", "ราคาทุน", "ราคาปลีก 1", "ตัวยาที่เสนอ", "ตัวยา_id",
              "ความมั่นใจ", "เหตุผล", "ผลตรวจ (Y/N)", "ตัวยาที่ถูกต้อง (ถ้าแก้)"]
SALES_HEADER = ["Product name", "Unit", "Quantity", "Cost", "Sales", "Profit", "GPM"]

# ---------- ตัวช่วยสุ่มตามสัดส่วนที่วัดจากไฟล์จริง ----------
def pick(rnd, pairs):
    """pairs = [(ค่า, น้ำหนัก), ...]"""
    return rnd.choices([p[0] for p in pairs], weights=[p[1] for p in pairs])[0]


MARGIN_EDGES = [0.10, 0.18, 0.23, 0.26, 0.29, 0.34, 0.41, 0.47, 0.56, 0.69, 0.80]  # เดไซล์กำไรขั้นต้นของยาในไฟล์จริง


def sample_margin(rnd):
    i = rnd.randint(0, len(MARGIN_EDGES) - 2)
    return rnd.uniform(MARGIN_EDGES[i], MARGIN_EDGES[i + 1])


def round_price(rnd, x):
    """ราคาปลีกในไฟล์จริงเป็นจำนวนเต็มบาททุกบรรทัด ราคา >= 20 มักปัดเป็นหลัก 5"""
    if x < 20:
        return max(1, round(x))
    return int(round(x / 5) * 5) if rnd.random() < 0.7 else int(round(x))


def fmt_cost(x):
    """ราคาทุน: ทศนิยมไม่เกิน 4 ตำแหน่ง ตัดศูนย์ท้ายและจุดทิ้ง (เช่น 74, 2.6, 1.0486)"""
    return (f"{x:.4f}".rstrip("0").rstrip(".")) or "0"


def fmt_price(x):
    return f"{x:.4f}"


# ---------- บริษัทผู้จำหน่าย/ผู้ผลิต (สมมติ) รูปแบบ `SPR-24-329: ชื่อ` ----------
_EN_A = ["SIAM", "THAI", "ORIENTAL", "BANGKOK", "ASIA", "NOVA", "PRIMA", "UNITY", "SANO", "LUMI", "MEGA", "ALPHA",
         "GREEN", "BLUE", "SUN", "STAR", "ROYAL", "MEDI", "BIO", "PURA", "VITA", "EVO", "TERRA", "OPTI"]
_EN_B = ["PHARMA", "PHARMACEUTICAL", "MEDICAL", "HEALTHCARE", "LABORATORIES", "REMEDIES", "LIFESCIENCE", "DRUG"]
_EN_C = ["CO.,LTD.", "CO.,LTD.", "CO.,LTD.", "CO.LTD.", "PUBLIC COMPANY LIMITED", "INDUSTRY CO.,LTD.", "LIMITED PARTNERSHIP"]
_TH_A = ["ศรีไทย", "สยาม", "ธนา", "เมดิไทย", "ไทยเจริญ", "บางกอก", "เอเชีย", "ศรีสุข", "ทองดี", "รุ่งเรือง", "พัฒนา",
         "ไพบูลย์", "มงคล", "วิทยา", "สุขภาพดี", "ภูมิพัฒน์"]
_TH_B = ["เภสัช", "ฟาร์มา", "เภสัชภัณฑ์", "การแพทย์", "เมดิคอล", "ห้องปฏิบัติการ"]


def make_companies(rnd, n=120):
    codes = rnd.sample(range(1, 452), n)
    out = []
    for code in codes:
        yy = 24 if rnd.random() < 0.94 else 25
        style = pick(rnd, [("en", 52), ("th", 22), ("hang", 5), ("bj", 11), ("dist", 6), ("short", 4)])
        if style == "en":
            name = f"{rnd.choice(_EN_A)} {rnd.choice(_EN_B)} {rnd.choice(_EN_C)}"
        elif style == "th":
            name = f"บริษัท {rnd.choice(_TH_A)}{rnd.choice(_TH_B)} จำกัด"
        elif style == "hang":
            name = f"หจก.{rnd.choice(_TH_A)}{rnd.choice(_TH_B)}"
        elif style == "bj":
            name = f"{rnd.choice(_TH_A)}{rnd.choice(_TH_B)} (บจก.)"
        elif style == "dist":
            name = f"D-{rnd.choice(_EN_A)}{rnd.randint(1, 9)}"
        else:
            name = f"{rnd.choice(_EN_A)}-0{rnd.randint(1, 3)}"
        out.append(f"SPR-{yy}-{code}: {name}")
    return out


def pick_company(rnd, companies):
    weights = [1 / (i + 1) ** 0.8 for i in range(len(companies))]  # บางบริษัทพบบ่อยกว่า
    return rnd.choices(companies, weights=weights)[0]


def supplier_maker(rnd, companies):
    sup = "" if rnd.random() < 0.31 else pick_company(rnd, companies)
    if rnd.random() < 0.36:
        mk = ""
    elif sup and rnd.random() < 0.8:
        mk = sup
    else:
        mk = pick_company(rnd, companies)
    return sup, mk


# ---------- ชื่อแบรนด์สมมติ + คำนำหน้าแบบที่พบในไฟล์จริง ----------
_PRE = ["Neo", "Medi", "Vita", "Bio", "Pura", "Nova", "Cura", "Zeta", "Evo", "Omni", "Lyra", "Aero", "Alpha", "Beta",
        "Siam", "Thai", "Orient", "Pharma", "Remed", "Sano", "Viva", "Opti", "Prima", "Terra", "Unity", "Lumi", "Ario",
        "Kali", "Dyna", "Flex"]
_MID = ["", "", "a", "o", "ra", "li", "ne", "to", "mi", "va"]
_SUF = ["cet", "xin", "dol", "mox", "pan", "zol", "fen", "lix", "tab", "ril", "vel", "gen", "mol", "ron", "dex", "cap",
        "tra", "nex", "cure", "rid", "sone", "pril", "stat", "mide", "zine", "bac"]
# สัดส่วนคำนำหน้าชื่อในแถวที่เป็นยาของไฟล์จริง (79.7% ไม่มีคำนำหน้า)
PREFIXES = [("", 797), ("*", 58), ("สบ.", 51), ("S*", 34), ("*สบ.", 29), ("*P**", 5), ("W**", 5), ("สบ*", 3), ("**", 2),
            ("P**", 2), ("**W**", 2), ("*W**", 2)]
COLORS = ["สีขาว", "สีฟ้า", "สีเขียว", "สีแดง", "สีชมพู", "สีส้ม", "สีเหลือง", "สีน้ำเงิน", "สีเขียว-ฟ้า", "สีฟ้า-ขาว",
          "สีขาว-ชมพู", "เม็ดกลม-ชมพู", "เม็ดรี-สีขาว", "ขาวกลม", "ฟ้าขาว"]
FLAVORS = ["รสส้ม", "รสสตรอเบอรี่", "รสองุ่น", "รสมะนาว", "รสทับทิม", "รสผลไม้รวม", "รสสับปะรด", "รสมิ้นท์", "รสนม"]


def brand_name(rnd, taken):
    while True:
        base = (rnd.choice(_PRE) + rnd.choice(_MID) + rnd.choice(_SUF)).upper()
        if base not in taken:
            taken.add(base)
            break
    return base + pick(rnd, [("", 70), (" FORTE", 8), (" PLUS", 7), ("-FC", 6), ("-M", 4), (" EXTRA", 3), (" DM", 2)])


def strength_text(rnd, strength):
    """ความแรงในชื่อสินค้า เช่น 500MG. (ยาน้ำตัด /5ML ออกเหมือนไฟล์จริง) — 3% มีช่องว่างก่อนหน่วย 3% ไม่มีจุด"""
    s = strength.split("/")[0] if strength != "-" else ""
    if not s:
        return ""
    if rnd.random() < 0.03:
        for u in ("MCG", "MG"):
            if s.endswith(u):
                s = f"{s[:-len(u)]} {u}"
                break
    return s + ("" if rnd.random() < 0.03 else ".")


# ---------- โครงสร้างราคาหลายชั้น `หน่วย[จำนวน]: ราคา` ----------
def tier_cell(tiers, bracket1):
    lines = []
    for i, (unit, qty, price) in enumerate(tiers):
        label = unit if (i == 0 and not bracket1) else f"{unit}[{qty}]"
        lines.append(f"{label}: {fmt_price(price)}")
    return "\n".join(lines)


def build_tiers(rnd, base_unit, price, kind, pack):
    """ชั้นราคาเพิ่มเติมจากหน่วยฐาน (แผง->กล่อง, เม็ด->แผง->กล่อง, ขวด->โหล/ลัง, ซอง->กล่อง ฯลฯ) ตามสัดส่วนในไฟล์จริง
    ราคาชั้นใหญ่ = ราคาหน่วยฐาน x จำนวน x ส่วนลด (มัธยฐาน 0.95) หรือ 0.0000 (ยังไม่ตั้งราคา ~35%)"""
    tiers = [(base_unit, 1, price)]

    def bulk(unit, qty, force_zero=None):
        zero = rnd.random() < 0.35 if force_zero is None else force_zero
        ratio = rnd.choice([0.83, 0.9, 0.92, 0.95, 1.0, 1.0, 1.1])
        tiers.append((unit, qty, 0 if zero else int(round(price * qty * ratio))))

    if base_unit == "แผง":
        if rnd.random() < 0.9:
            bulk("กล่อง", pick(rnd, [(10, 37), (50, 21), (3, 10), (100, 6), (25, 4), (20, 4), (2, 3), (5, 3)]))
    elif base_unit == "เม็ด":
        tiers.append(("แผง", 10, price * 10 if rnd.random() < 0.7 else int(price * 10 * 0.9)))
        r = rnd.random()
        if r < 0.5:
            bulk("กล่อง", pick(rnd, [(250, 3), (500, 3), (50, 2), (100, 2)]), force_zero=rnd.random() < 0.7)
        elif r < 0.8:
            bulk(rnd.choice(["กป.", "กระปุก", "ขวด"]), pick(rnd, [(1000, 5), (500, 3), (100, 3)]), force_zero=rnd.random() < 0.5)
    elif base_unit == "ขวด":
        r = rnd.random()
        if r < 0.15:
            bulk("โหล", 12, force_zero=rnd.random() < 0.3)
        elif r < 0.22:
            bulk("ลัง", pick(rnd, [(12, 4), (24, 3), (50, 2), (72, 2)]), force_zero=rnd.random() < 0.5)
    elif base_unit == "กล่อง":
        if rnd.random() < 0.25:
            bulk("แพ็ค", pick(rnd, [(6, 3), (10, 3), (12, 2), (24, 2)]), force_zero=rnd.random() < 0.5)
    elif base_unit == "ซอง":
        if rnd.random() < 0.92:
            bulk("กล่อง", pick(rnd, [(6, 49), (30, 7), (12, 7), (24, 5), (10, 4), (50, 4), (36, 4), (20, 3)]))
    return tiers


def retail4_cell(rnd, tiers, bracket1):
    """ราคาปลีก 4: เท่ากับปลีก 1 (~48%) / ทุกชั้นเป็น 0.0000 (~23%) / ราคาชั้นแรกต่างไป (~29%)"""
    r = rnd.random()
    if r < 0.48:
        return tier_cell(tiers, bracket1)
    if r < 0.71:
        return tier_cell([(u, q, 0) for u, q, _ in tiers], bracket1)
    first = tiers[0][2]
    bumped = first + rnd.choice([5, 5, 10, 10, 15]) if first >= 20 else first + rnd.choice([1, 2, 5])
    alt = [(tiers[0][0], 1, bumped)] + [(u, q, rnd.choice([0, p, bumped])) for u, q, p in tiers[1:]]
    cell = tier_cell(alt, bracket1)
    if len(alt) > 1 and rnd.random() < 0.02:  # ในไฟล์จริงพบบางแถวราคาชั้นท้ายว่างหลังเครื่องหมาย :
        cell = cell.rsplit(": ", 1)[0] + ":"
    return cell


# สัดส่วนที่ชั้นราคาแรกเขียนเป็น `หน่วย[1]` (ที่เหลือเขียน `หน่วย` เฉย ๆ) แยกตามหน่วยฐาน วัดจากแถวที่เป็นยาในไฟล์จริง
BRACKET1 = {"แผง": 0.70, "ขวด": 0.63, "เม็ด": 0.50, "กล่อง": 0.75, "ซอง": 0.38, "หลอด": 0.53}

LOWHIGH = [((20, 100), 6), ((15, 50), 5), ((10, 100), 4), ((10, 50), 4), ((20, 50), 3), ((3, 10), 4), ((5, 25), 3),
           ((1, 2), 4), ((2, 6), 4), ((3, 6), 3), ((5, 10), 3)]


def make_stock(rnd, base_unit):
    if rnd.random() < 0.15:
        return 0
    n = max(1, int(rnd.lognormvariate(1.39, 1.3)))
    return n * (rnd.choice([10, 20, 30, 50]) if base_unit == "เม็ด" else 1)


# ---------- แถวสินค้าที่เป็นยา ----------
TAB_PACKS = [(10, 70), (30, 5), (100, 5), (5, 4), (6, 3), (7, 3), (14, 2), (20, 2), (50, 3), (500, 2), (1000, 2)]
ML_PACKS = [(60, 40), (30, 15), (15, 13), (100, 8), (120, 8), (10, 4), (50, 4), (240, 4), (5, 4)]
STRIP_COST = {1: 6, 2: 22, 3: 60}      # ต้นทุนต่อแผง 10 เม็ดตามระดับราคา
BOTTLE_COST = {1: 35, 2: 80, 3: 170}   # ต้นทุนต่อขวดยาน้ำ 60 มล.
INH_COST = {1: 90, 2: 180, 3: 350}
DISCOUNT = {5: 1.0, 6: 1.0, 7: 1.0, 10: 1.0, 14: 0.97, 20: 0.97, 30: 0.95, 50: 0.9, 100: 0.8, 500: 0.65, 1000: 0.6}


def drug_row(rnd, ing, strength, kind, tier, taken, companies):
    """สร้างแถวสินค้า 1 รายการของตัวยา ing; คืน dict ของค่าตามคอลัมน์ + ค่าตัวเลขสำหรับสร้างไฟล์ขาย"""
    brand = brand_name(rnd, taken)
    st = strength_text(rnd, strength)
    tail = ""
    if kind == "liquid":
        ml = pick(rnd, ML_PACKS)
        shape = pick(rnd, [("syrup", 20), ("flavor", 35), ("susp", 10), ("drops", 8), ("plain", 20), ("dry", 7)])
        if shape == "syrup":
            name = f"{brand} SYRUP {ml}ML."
        elif shape == "flavor":
            name = f"{brand} {st}({rnd.choice(FLAVORS)}) {ml}ML." if st else f"{brand} ({rnd.choice(FLAVORS)}) {ml}ML."
        elif shape == "susp":
            name = f"{brand} SUSP. {ml}ML."
        elif shape == "drops":
            name = f"{brand} DROPS ({rnd.choice(FLAVORS)}) {ml}ML."
        elif shape == "dry":
            name = f"{brand} DRY SYRUP {st} {rnd.choice(FLAVORS[:3])[2:]} {ml}ML. เปลือย".replace("  ", " ")
        else:
            name = f"{brand} {st} {ml}ML." if st else f"{brand} {ml}ML."
        base_unit = pick(rnd, [("ขวด", 95), ("กล่อง", 5)])
        cost = round(BOTTLE_COST[tier] * rnd.uniform(0.6, 1.6) * (ml / 60) ** 0.6, 2)
        cost_base = cost
    elif kind == "inh":
        d = rnd.choice([200, 120, 100])
        name = f"{brand} {st} INH.{d}D." if rnd.random() < 0.5 else f"{brand} INH. {d}D."
        base_unit = pick(rnd, [("กล่อง", 60), ("หลอด", 40)])
        cost_base = round(INH_COST[tier] * rnd.uniform(0.6, 1.6), 2)
    elif kind == "sachet":
        n = rnd.choice([3, 6, 9, 10, 12, 30])
        name = f"{brand} {st} {n}ซอง".replace("  ", " ")
        base_unit = "ซอง"
        cost_base = round(STRIP_COST[tier] / 10 * 1.4 * rnd.uniform(0.6, 1.6), 2)
    else:  # tab / capsule
        pack = pick(rnd, TAB_PACKS)
        per_tab = STRIP_COST[tier] / 10 * rnd.uniform(0.6, 1.6)
        shape = pick(rnd, [("tight", 55), ("space", 15), ("color", 15), ("form", 5), ("nostr", 5), ("tail", 5)])
        ending = "'S." if rnd.random() < 0.5 else "'S"
        parts = {
            "tight": f"{brand} {st}{pack}{ending}",
            "space": f"{brand} {st} {pack}{ending}",
            "color": f"{brand} {st}({rnd.choice(COLORS)}) {pack}{ending}",
            "form": f"{brand} (แคปซูล) {st}{pack}{ending}",
            "nostr": f"{brand} {pack}{ending}",
            "tail": f"{brand} {st}{pack}{ending} {rnd.choice(['(TM)', '(GPO)', 'กระปุกขาว-เหลือง', '(MEGA)', '(TO)'])}",
        }
        name = parts[shape]
        if pack <= 30:
            base_unit = pick(rnd, [("แผง", 75), ("เม็ด", 12), ("กล่อง", 13)]) if pack <= 10 else pick(rnd, [("กล่อง", 60), ("ขวด", 40)])
        else:
            base_unit = pick(rnd, [("ขวด", 70), ("เม็ด", 30)])
        disc = DISCOUNT.get(pack, 0.9)
        if base_unit == "เม็ด":
            cost_base = round(per_tab * disc, 4)
        else:
            cost_base = round(per_tab * pack * disc, rnd.choice([1, 2, 2]))
    name = pick(rnd, PREFIXES) + name
    cost_base = max(cost_base, 0.05)
    price = max(round_price(rnd, cost_base / (1 - sample_margin(rnd))), int(cost_base) + 1)
    tiers = build_tiers(rnd, base_unit, price, kind, 0)
    bracket1 = rnd.random() < BRACKET1.get(base_unit, 0.6)
    sup, mk = supplier_maker(rnd, companies)
    lo, hi = pick(rnd, [((0, 0), 60)] + [(p, w * 40 / sum(x[1] for x in LOWHIGH)) for p, w in LOWHIGH])
    return {
        "name": name, "unit": base_unit, "cost": cost_base, "tiers": tiers, "bracket1": bracket1,
        "r1": tier_cell(tiers, bracket1), "r4": retail4_cell(rnd, tiers, bracket1),
        "stock": make_stock(rnd, base_unit), "sup": sup, "mk": mk, "low": lo, "high": hi,
        "ingredient": ing,
    }


# ---------- แถวที่ไม่ใช่ยา (เหมือนไฟล์จริงที่มีเครื่องสำอาง อุปกรณ์ อาหารเสริม ฯลฯ ปนอยู่) ----------
_BR = ["CLEAR", "HAPPY", "KLEAN", "NEXT", "SOFT", "PURE", "BABY", "ALSOFF", "LONGMED", "VISTRA", "DR.PONG", "MEDIKA", "CALMA"]


def filler_row(rnd, companies):
    t = rnd.randrange(24)
    b = rnd.choice(_BR)
    n = rnd.choice([10, 20, 25, 30, 40, 50, 100])
    ml = rnd.choice([15, 30, 50, 60, 100, 120, 250, 450])
    g = rnd.choice([5, 10, 15, 20, 25, 30, 50, 100])
    col = rnd.choice(["สีขาว", "สีฟ้า", "สีเขียว", "สีชมพู", "สีดำ"])
    T = [
        (f"ALCOHOL GEL {b} {ml}ML.", "ขวด", 25, 45), (f"ALCOHOL {b} 70% {ml}ML.", "ขวด", 20, 35),
        (f"{b} หน้ากากอนามัย ({col}) {n}ชิ้น", "กล่อง", 40, 70), (f"SYRINGE {b} {rnd.choice([1, 3, 5, 10, 20])}ML.", "อัน", 1.5, 5),
        (f"NEEDLE {b} {rnd.choice([21, 23, 25, 27])}G.x1\"", "อัน", 1.2, 4), (f"{b} ทิชชู่เปียก {n}แผ่น", "ห่อ", 20, 35),
        (f"{b} VITAMIN C GUMMY ({rnd.choice(['กลิ่นส้ม', 'กลิ่นโคล่า', 'กลิ่นสตรอเบอร์รี่'])}) {g}G.", "ซอง", 17, 25),
        (f"{b} CREAM {g}G.", "หลอด", 30, 70), (f"{b} SHAMPOO {ml}ML.", "ขวด", 60, 95), (f"ยาหม่องตรา{b} {g}กรัม", "ตลับ", 12, 20),
        (f"ถุงมือยาง ({rnd.choice(['S', 'M', 'L'])}) {n}ชิ้น {b}", "กล่อง", 80, 130), (f"{b} พลาสเตอร์ปิดแผล {n}ชิ้น", "กล่อง", 25, 45),
        (f"ปรอทวัดไข้ ดิจิตอล {b}", "อัน", 32, 60), (f"{b} ผ้าอ้อมผู้ใหญ่ ({rnd.choice(['M', 'L', 'XL'])}) {n}ชิ้น", "แพ็ค", 150, 220),
        (f"{b} ยาสีฟัน {g}G.", "หลอด", 20, 35), (f"{b} LOTION {ml}ML.", "ขวด", 90, 150), (f"{b} ลูกอมสมุนไพร {n}เม็ด", "ซอง", 15, 25),
        (f"{b} ชุดตรวจ ATK ({rnd.choice(['จมูก', 'น้ำลาย'])})", "ชุด", 35, 60), (f"สำลีก้อน {b} {g}กรัม", "ห่อ", 7, 12),
        (f"{b} น้ำเกลือ NSS {ml}ML.", "ขวด", 22, 38), (f"{b} สบู่ {g}G.", "ก้อน", 15, 25), (f"MEGA {b} FISH OIL 1000MG.{n}'S", "ขวด", 100, 170),
        (f"{b} แป้งเย็น {g}กรัม", "กป.", 25, 40), (f"{b} ผ้าก๊อซ {rnd.choice(['2x2', '3x3', '4x4'])}นิ้ว", "ซอง", 4, 10),
    ]
    name, unit, lo_cost, price0 = T[t]
    cost = round(lo_cost * rnd.uniform(0.85, 1.25), 2) if rnd.random() > 0.1 else 0
    price = max(int(price0 * rnd.uniform(0.9, 1.3)), int(cost) + 1)
    name = pick(rnd, [("", 90), ("*", 5), ("สบ.", 3), ("W**", 2)]) + name
    tiers = build_tiers(rnd, unit, price, "other", 0)
    bracket1 = rnd.random() < BRACKET1.get(unit, 0.6)
    sup, mk = supplier_maker(rnd, companies)
    return {
        "name": name, "unit": unit, "cost": cost, "tiers": tiers, "bracket1": bracket1,
        "r1": tier_cell(tiers, bracket1), "r4": retail4_cell(rnd, tiers, bracket1),
        "stock": make_stock(rnd, unit), "sup": sup, "mk": mk, "low": 0, "high": 0, "ingredient": None,
    }


# ---------- ตัวยาทั้งหมดที่ใช้สร้างสินค้า (อ่านจากไฟล์ ไม่ต้องใช้ DB) ----------
def all_ingredients():
    base = json.loads((DB_DIR / "data.json").read_text(encoding="utf-8"))["ingredients"]
    extra = json.loads((DB_DIR / "mapping" / "ingredients_extra.json").read_text(encoding="utf-8"))["ingredients"]
    out = {i["id"]: i["th"] for i in base}
    out.update({i["id"]: i["th"] for i in extra})
    out.update({c["id"]: c["th"] for c in CATALOG})
    return out


def generate_products(seed=20261111, filler_ratio=0.25):
    """คืน (rows, ing_names): rows เรียงตามชื่อ มีลำดับ/รหัสสินค้าแล้ว"""
    rnd = random.Random(seed)
    companies = make_companies(rnd)
    names = all_ingredients()
    taken, raw = set(), []
    for iid in names:
        strengths, tier, *rest = META.get(iid, (["-"], 1))
        kind = rest[0] if rest else "tab"
        total = POPULAR.get(iid, rnd.randint(5, 9))
        for _ in range(total):
            strength = rnd.choice(strengths)
            k = kind if kind in ("inh", "sachet", "liquid") else ("liquid" if "ML" in strength else "tab")
            raw.append(drug_row(rnd, iid, strength, k, tier, taken, companies))
    n_drug = len(raw)
    raw += [filler_row(rnd, companies) for _ in range(int(n_drug * filler_ratio))]
    raw.sort(key=lambda r: r["name"])
    codes = rnd.sample(range(FIRST_CODE, FIRST_CODE + len(raw) * 2), len(raw))  # รหัสกระจายแบบไม่เรียงตามชื่อ เหมือนไฟล์จริง
    for i, (r, c) in enumerate(zip(raw, codes), start=1):
        r["seq"], r["code"] = i, f"P-{c}"
    return raw, names


def product_csv_rows(rows):
    return [[
        str(r["seq"]), r["code"], r["name"], str(r["stock"]), r["unit"], r["sup"], fmt_cost(r["cost"]),
        r["r1"], r["r4"], r["mk"], str(r["low"]), str(r["high"]),
    ] for r in rows]


def mapping_csv_rows(rows, names):
    out = []
    for r in rows:
        if r["ingredient"]:
            out.append([
                r["code"], r["name"], r["stock"], r["unit"], fmt_cost(r["cost"]), fmt_price(r["tiers"][0][2]),
                names[r["ingredient"]], r["ingredient"], "สูง", "ข้อมูลจำลอง (ระบุตัวยาตอนสร้าง)", "Y", "",
            ])
    return out


# ---------- ไฟล์ขายรูปแบบ Sheet12 ----------
SERVICE_NAME = "*ค่าบริการ common illness 150 บาท"
SERVICE_PRICES = [15, 24, 25, 28, 30, 35, 38, 40, 45, 50, 55, 60, 65, 70, 75, 78, 80, 85, 95, 98, 100, 105, 106, 110, 120, 135]
QTY = {
    "เม็ด": [(1, 3), (2, 4), (3, 3), (4, 4), (5, 4), (7, 2), (10, 4), (15, 4), (20, 4)],
    "แผง": [(1, 80), (2, 15), (3, 5)], "ขวด": [(1, 85), (2, 10), (3, 5)], "กล่อง": [(1, 88), (2, 10), (3, 2)],
    "ซอง": [(1, 75), (2, 10), (3, 5), (4, 3), (6, 3), (7, 4)], "หลอด": [(1, 70), (2, 15), (4, 8), (5, 7)],
}


def money(v, negative=False):
    s = f"{abs(v):,.2f}"
    return f"({s})" if negative else s


def sales_rows(rows, seed=20261111, lines=1500, service_ratio=0.12, return_ratio=0.012):
    """รายการขายรายบรรทัด: Quantity/Cost/Sales/Profit เป็นทศนิยม 2 ตำแหน่ง, GPM = Profit/Sales เป็น %,
    รายการคืน/ยกเลิกแสดงในวงเล็บ (GPM ยังเป็นบวก) ต้นทุนคิดจากต้นทุนไม่ปัดเศษ จึงมีผลต่าง 0.01 บางบรรทัดเหมือนไฟล์จริง"""
    rnd = random.Random(seed + 1)
    stocked = [r for r in rows if r["stock"] > 0 and r["cost"] > 0 and r["tiers"][0][2] > 0]
    weights = [1 / (i + 1) ** 0.7 for i in range(len(stocked))]
    order = list(range(len(stocked)))
    rnd.shuffle(order)  # ความนิยมไม่ผูกกับตัวอักษรของชื่อ
    out = []
    for _ in range(lines):
        if rnd.random() < service_ratio:
            sales = float(rnd.choice(SERVICE_PRICES))
            out.append([SERVICE_NAME, "ครั้ง", "1.00", "0.00", money(sales), money(sales), "100.00%"])
            continue
        r = stocked[order[rnd.choices(range(len(stocked)), weights=weights)[0]]]
        unit = r["unit"]
        qty = pick(rnd, QTY.get(unit, [(1, 1)]))
        price = r["tiers"][0][2]
        v = rnd.random()
        if v > 0.85:  # ขายระดับราคาอื่น/ส่วนลด
            price = max(int(r["cost"]) + 1, price + rnd.choice([-5, -5, 5, 10]))  # ลดราคาได้ แต่ไม่ขายต่ำกว่าทุน
        cost = r["cost"] * qty
        sales = price * qty
        profit = sales - cost
        neg = rnd.random() < return_ratio
        out.append([
            r["name"], unit, money(qty, neg), money(cost, neg), money(sales, neg), money(profit, neg),
            f"{profit / sales * 100:.2f}%",
        ])
    return out


def write_all(out_dir=OUT, seed=20261111, sales_lines=1500, filler_ratio=0.25):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, names = generate_products(seed, filler_ratio)
    # ไฟล์สินค้า: ตัวคั่นแถว CRLF, UTF-8 ไม่มี BOM, ใส่เครื่องหมายคำพูดเฉพาะเซลล์ที่จำเป็น (เหมือนไฟล์จริง)
    with open(out_dir / PRODUCT_FILE, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(HEADER)
        w.writerows(product_csv_rows(rows))
    with open(out_dir / MAP_FILE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(MAP_HEADER)
        w.writerows(mapping_csv_rows(rows, names))
    with open(out_dir / SALES_FILE, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(SALES_HEADER)
        w.writerows(sales_rows(rows, seed, sales_lines))
    return rows


def run_import(out_dir=OUT):
    from database.import_csv import main as import_main  # โหลดเฉพาะตอนนำเข้า (ไม่ต้องใช้ DB ตอนสร้างไฟล์)
    import_main(Path(out_dir) / PRODUCT_FILE, Path(out_dir) / MAP_FILE, "สูง", mock=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="สร้างไฟล์สินค้าจำลองรูปแบบเดียวกับไฟล์จริง แล้วนำเข้าฐานข้อมูล")
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--sales", type=int, default=1500, help="จำนวนบรรทัดในไฟล์ขายรูปแบบ Sheet12")
    ap.add_argument("--filler", type=float, default=0.25, help="สัดส่วนแถวที่ไม่ใช่ยา (เทียบกับแถวที่เป็นยา)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--no-import", action="store_true", help="สร้างไฟล์อย่างเดียว ไม่นำเข้าฐานข้อมูล")
    a = ap.parse_args()
    rows = write_all(a.out, a.seed, a.sales, a.filler)
    drugs = sum(1 for r in rows if r["ingredient"])
    print(f"เขียนไฟล์ใน {a.out}: สินค้า {len(rows)} แถว (ยา {drugs} + ไม่ใช่ยา {len(rows) - drugs}), ไฟล์ขาย {a.sales} บรรทัด")
    if not a.no_import:
        run_import(a.out)
