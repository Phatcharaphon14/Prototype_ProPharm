import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .rules import BRANDS, GENERIC, NON_DRUG, TOPICAL, TOPICAL_EXEMPT

HERE = Path(__file__).resolve().parent
RANK = {"สูง": 3, "กลาง": 2, "ต่ำ": 1}


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def base_price(text):
    m = re.search(r":\s*([\d.]+)", (text or "").split("\n")[0])
    return float(m.group(1)) if m else 0.0


def clean(s):
    s = re.sub(r"^[\s*]+", "", s)
    s = re.sub(r"^(สบ\.|W\*\*|P\*\*|S\*|\*\*)+\s*", "", s)
    return re.sub(r"\s+", " ", s).strip()


def ingredient_names():
    base = json.loads((HERE.parent / "data.json").read_text(encoding="utf-8"))["ingredients"]
    extra = json.loads((HERE / "ingredients_extra.json").read_text(encoding="utf-8"))["ingredients"]
    names = {i["id"]: i["th"] for i in base}
    names.update({i["id"]: i["th"] for i in extra})
    return names


def classify(name, names):
    up = name.upper()
    topical = re.search(TOPICAL, up)
    hits = {}

    def add(ing, conf, why):
        if topical and ing not in TOPICAL_EXEMPT:
            return
        if ing not in hits or RANK[conf] > RANK[hits[ing][0]]:
            hits[ing] = (conf, why)

    for ing, pat in GENERIC.items():
        if ing in names and (re.search(pat, up) or re.search(pat, name)):
            add(ing, "สูง", "พบชื่อสามัญในชื่อสินค้า")
    for pat, ing, conf, why in BRANDS:
        if ing in names and re.search(pat, up):
            add(ing, conf, why)
    return [(i, c, w) for i, (c, w) in hits.items()]


def main(path):
    names = ingredient_names()
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
    out, stats = [], Counter()
    per_ing = defaultdict(list)
    for r in rows:
        cost, price, stock = num(r["ราคาทุนรับหลังสุด"]), base_price(r["ราคาปลีก 1"]), num(r["จำนวนคงเหลือ"])
        if cost <= 0 or price <= 0 or stock <= 0:
            continue
        name = clean(r["ชื่อสินค้า(เต็ม)"])
        stats["สินค้าที่มีสต็อกและราคา"] += 1
        hits = classify(name, names)
        base = [r["รหัสสินค้า"], name, int(stock), r["หน่วยฐาน"], cost, price]
        if len(hits) == 1:
            ing, conf, why = hits[0]
            out.append(base + [names[ing], ing, conf, why, "", ""])
            per_ing[ing].append(conf)
            stats[f"จับคู่ได้ (ความมั่นใจ{conf})"] += 1
        elif len(hits) > 1:
            cand = " / ".join(f"{names[i]}({c})" for i, c, _ in hits)
            out.append(base + ["", "", "ต่ำ", f"ตรงหลายตัวยา (อาจเป็นยาผสม): {cand}", "", ""])
            stats["ตรงหลายตัวยา ต้องตรวจเอง"] += 1
        else:
            if re.search(NON_DRUG, name, re.I):
                stats["ไม่ใช่ยา (ตัดออกจากรายการตรวจ)"] += 1
                continue
            if re.search(r"\d\s*(MG|MCG|G|ML|IU|UNIT|%)|SYRUP|SUSP|TAB|CAP|DROP", name, re.I):
                out.append(base + ["", "", "ไม่ทราบ", "ไม่พบชื่อสามัญ/ชื่อการค้าที่รู้จัก — ให้เภสัชกรระบุตัวยา", "", ""])
                stats["ดูเป็นยาแต่ไม่ทราบตัวยา"] += 1
            else:
                stats["อื่น ๆ ที่ไม่ใช่ยา (ตัดออก)"] += 1

    out.sort(key=lambda x: (x[7] == "", x[6], -RANK.get(x[8], 0), x[1]))
    head = ["รหัสสินค้า", "ชื่อสินค้า", "คงเหลือ", "หน่วย", "ราคาทุน", "ราคาปลีก 1",
            "ตัวยาที่เสนอ", "ตัวยา_id", "ความมั่นใจ", "เหตุผล", "ผลตรวจ (Y/N)", "ตัวยาที่ถูกต้อง (ถ้าแก้)"]
    target = HERE / "ingredient_map_draft.csv"
    with open(target, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(out)

    print("สรุป:")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print("ตัวยาที่จับคู่ได้ (จำนวนแบรนด์ที่มีสต็อก) — เฉพาะตัวยาที่มี >= 2 แบรนด์ ซึ่งแนะนำทดแทนกันได้:")
    for ing, confs in sorted(per_ing.items(), key=lambda kv: -len(kv[1])):
        if len(confs) >= 2:
            c = Counter(confs)
            print(f"  {names[ing]} ({ing}): {len(confs)}  [สูง {c['สูง']} / กลาง {c['กลาง']} / ต่ำ {c['ต่ำ']}]")
    print("ตัวยาที่มี 1 แบรนด์ (ยังไม่มีตัวเลือกทดแทน):", sum(1 for v in per_ing.values() if len(v) == 1))
    print("เขียนไฟล์:", target)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('วิธีใช้: python -X utf8 -m database.mapping.build_map "path/to/ProPharm_product.csv"')
    main(sys.argv[1])
