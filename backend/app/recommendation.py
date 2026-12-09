import re
from collections import Counter

TIERS = [
    (90, 1.0, "หมดอายุภายใน 3 เดือน"),
    (180, 0.66, "หมดอายุภายใน 6 เดือน"),
    (270, 0.33, "หมดอายุภายใน 9 เดือน"),
]
NO_RETURN_BONUS = 0.25
NEUTRAL_PRICE_SCORE = 0.5  # สินค้าที่ไม่มีตัวเทียบราคา (แบรนด์เดียว/ราคาเท่ากันหมด) ไม่ได้เปรียบหรือเสียเปรียบ

MODES = {
    "profit": {"name": "กำไรสูง + ใกล้หมดอายุ", "w_margin": 0.8, "w_expiry": 0.2, "w_price": 0.0},
    "maxprofit": {"name": "กำไรเยอะที่สุด", "w_margin": 1.0, "w_expiry": 0.0, "w_price": 0.0},
    "lowcost": {"name": "ราคาประหยัด + ใกล้หมดอายุ", "w_margin": 0.0, "w_expiry": 0.2, "w_price": 0.8},
    "clearance": {"name": "เคลียร์ยาใกล้หมดอายุ", "w_margin": 0.2, "w_expiry": 0.8, "w_price": 0.0},
    # โหมด "เรียงตรง": ไม่ใช้คะแนนถ่วงน้ำหนัก เรียงตามค่าเดียวโดยตรง (เสมอกันดูกำไรเป็นบาท)
    "direct_profit": {"name": "กำไรสูงสุด (เรียงตรง)", "w_margin": 0.0, "w_expiry": 0.0, "w_price": 0.0, "sort": "profit"},
    "direct_lowcost": {"name": "ราคาต่ำสุด (เรียงตรง)", "w_margin": 0.0, "w_expiry": 0.0, "w_price": 0.0, "sort": "price"},
    "direct_clearance": {"name": "เหลืออายุน้อยสุดก่อน (เรียงตรง)", "w_margin": 0.0, "w_expiry": 0.0, "w_price": 0.0, "sort": "expiry"},
}

def resolve_mode(mode: str, expiry_pct: int | None = None) -> dict:
    """น้ำหนักของโหมด; ถ้าระบุ expiry_pct (0-100) จะปรับสัดส่วน 'วันหมดอายุ' ของโหมดผสมคะแนน (Option 1)
    ส่วนที่เหลือ (100 - expiry_pct) ไปที่ปัจจัยหลักของโหมดนั้น (กำไรหรือราคา) โหมดเรียงตรงไม่ใช้น้ำหนักจึงไม่เปลี่ยน"""
    m = dict(MODES[mode])
    if expiry_pct is None or m.get("sort"):
        return m
    e = max(0, min(100, int(expiry_pct))) / 100
    m["w_expiry"] = round(e, 4)
    m["w_price" if m["w_price"] > 0 else "w_margin"] = round(1 - e, 4)
    m["custom"] = True
    return m


# กุญแจเรียงของโหมดเรียงตรง: ระดับเฝ้าระวังมาก่อนเสมอ (ยาแพ้ยา/ปฏิกิริยารุนแรงอยู่ท้ายรายการเหมือนทุกโหมด)
def _days_left(s):
    return s["product"]["exp_days"]


# ค่าที่ใช้เรียงและแสดงบนการ์ดแทนคะแนน
DIRECT_VALUE = {
    "profit": lambda s: s["profit"],
    "price": lambda s: s["product"]["price"],
    "expiry": _days_left,
}
DIRECT_SORT = {
    "profit": lambda s: (s["watch_rank"], -s["profit"], s["product"]["price"], _days_left(s)),
    "price": lambda s: (s["watch_rank"], s["product"]["price"], -s["profit"], _days_left(s)),
    "expiry": lambda s: (s["watch_rank"], _days_left(s), -s["profit"], s["product"]["price"]),
}

FORM_LABEL = {"solid": "ยาเม็ด/แคปซูล/ผง", "liquid": "ยาน้ำ", "other": "อื่น ๆ"}

DOSING = {
    "paracetamol": {"lo": 10, "hi": 15, "interval": "ทุก 4-6 ชม.", "max_day": 75, "abs_max_day": 4000},
    "ibuprofen": {"lo": 5, "hi": 10, "interval": "ทุก 6-8 ชม.", "max_day": 40, "abs_max_day": 1200},
}


def _matches(kind, key, x) -> bool:
    return (kind == "ingredient" and key == x["id"]) or (kind == "group" and key in x.get("groups", []))


def _med_source(it) -> str:
    d = it.get("recent_days")
    if d is None:
        return "ยาที่ใช้อยู่"
    return "ยาที่จ่ายวันนี้" if d == 0 else f"ยาที่เพิ่งจ่ายเมื่อ {d} วันก่อน"


def interactions_for(ing, member, rules):
    out, seen = [], set()
    for med in (member or {}).get("current_meds", []):
        for r in (rules or {}).get("interactions", []):
            hit = (_matches(r["a_kind"], r["a_key"], ing) and _matches(r["b_kind"], r["b_key"], med)) or (
                _matches(r["b_kind"], r["b_key"], ing) and _matches(r["a_kind"], r["a_key"], med)
            )
            key = (med["id"], r["severity"], r["note"])
            if hit and key not in seen:
                seen.add(key)
                out.append({
                    "severity": r["severity"], "med": med["name_en"], "note": r["note"],
                    "recent_days": med.get("recent_days"),  # None = ยาที่ใช้ประจำ, ตัวเลข = เพิ่งจ่ายเมื่อกี่วันก่อน
                })
    return out


def age_findings(ing, member, rules):
    age = (member or {}).get("age")
    out = []
    if age is None:
        return out
    for r in (rules or {}).get("age_rules", []):
        if not _matches(r["scope_kind"], r["scope_key"], ing):
            continue
        lo, hi = r.get("min_age"), r.get("max_age")
        if (lo is not None and age < lo) or (hi is not None and age >= hi):
            out.append({"level": r["level"], "note": r["note"]})
    return out


WATCH_LEVELS_ALLERGY = {"allergy", "cross", "group", "type"}  # tag ที่มาจากการแพ้ยา (ใช้เสนอยาทางเลือก)


def watch_flags(ing, member, rules=None):
    """tag เฝ้าระวังของตัวยานี้สำหรับผู้ป่วย: ไม่ตัดยาออก ให้เภสัชกรพิจารณาเอง และยาที่มี tag ถูกจัดอันดับไว้ท้ายรายการ
    level: allergy = แพ้ตรง (ตัวยาหรือทั้งกลุ่มที่แพ้), cross = แพ้ข้ามกลุ่ม,
           group = กลุ่มเดียวกับยาที่แพ้ (เช่น nsaid), type = ประเภทเดียวกับยาที่แพ้ (class_id เดียวกัน),
           interaction = ปฏิกิริยาระหว่างยารุนแรง, age = ข้อจำกัดตามอายุระดับ block"""
    out = []
    if not member:
        return out
    for a in member["allergies"]:
        if a["kind"] == "ingredient" and a["key"] == ing["id"]:
            out.append({"level": "allergy", "text": f"ผู้ป่วยแพ้ยา {a['label']}"})
        elif a["kind"] == "group" and a["key"] in ing["groups"]:
            out.append({"level": "allergy", "text": f"ผู้ป่วยแพ้ {a['label']}"})
        elif a["kind"] == "group" and a["key"] in ing["cross"]:
            out.append({"level": "cross", "text": f"แพ้ข้ามกลุ่ม: ผู้ป่วยแพ้ {a['label']}"})
        elif a["kind"] == "ingredient":
            # ตัวยาอื่นที่อยู่กลุ่ม/ประเภทเดียวกับยาที่แพ้ (repository ใส่ groups/class_id ของยาที่แพ้มาให้)
            if set(a.get("groups") or []) & set(ing.get("groups") or []):
                out.append({"level": "group", "text": f"เฝ้าระวัง: อยู่กลุ่มเดียวกับ {a['label']} ที่ผู้ป่วยแพ้"})
            if a.get("class_id") and a["class_id"] == ing.get("class_id"):
                out.append({"level": "type", "text": f"เฝ้าระวัง: อยู่ประเภทเดียวกับ {a['label']} ที่ผู้ป่วยแพ้"})
    # โรคประจำตัว: ยังไม่ติด tag ตามโรค เพราะยังไม่มีข้อมูลอ้างอิงจริงว่ายาตัวไหนกระทบโรคไหน
    # (ข้อมูลร่างยังเก็บไว้ที่ ingredient_cautions เพื่อเปิดใช้ภายหลังเมื่อเภสัชกรยืนยัน)
    for it in interactions_for(ing, member, rules):
        if it["severity"] == "major":
            out.append({"level": "interaction", "text": f"ปฏิกิริยาระหว่างยารุนแรงกับ {it['med']} ({_med_source(it)}): {it['note']}"})
    for f in age_findings(ing, member, rules):
        if f["level"] == "block":
            out.append({"level": "age", "text": f"ข้อจำกัดตามอายุ: {f['note']}"})
    return out


def watch_rank(flags) -> int:
    """ระดับการเฝ้าระวังสำหรับจัดอันดับ (มากอยู่ล่าง): 0 ไม่มี tag, 1 กลุ่มหรือประเภทเดียวกันอย่างใดอย่างหนึ่ง,
    2 ทั้งกลุ่มและประเภท หรือแพ้ข้ามกลุ่ม, 3 แพ้ตรง/ปฏิกิริยารุนแรง/ข้อจำกัดอายุ"""
    levels = {f["level"] for f in flags}
    if levels & {"allergy", "interaction", "age"}:
        return 3
    if "cross" in levels or {"group", "type"} <= levels:
        return 2
    return 1 if levels else 0


def warnings(ing, member, rules=None):
    out = []
    if not member:
        return out
    for it in interactions_for(ing, member, rules):
        if it["severity"] == "moderate":
            src = f" ({_med_source(it)})" if it.get("recent_days") is not None else ""
            out.append({"level": "interaction", "text": f"ปฏิกิริยาระหว่างยา (ปานกลาง) กับ {it['med']}{src}: {it['note']}"})
    for f in age_findings(ing, member, rules):
        if f["level"] == "warn":
            out.append({"level": "age", "text": f["note"]})
    return out


def dose_hint(ing, product, member):
    d = DOSING.get(ing["id"])
    if not d or not member:
        return None
    w, age = member.get("weight_kg"), member.get("age")
    if not w or age is None or not (age < 12 or w < 40):
        return None
    lo, hi = d["lo"] * w, d["hi"] * w
    max_day = min(d["max_day"] * w, d["abs_max_day"])
    text = f"ขนาดอ้างอิง ({w:g} กก.): {lo:.0f}-{hi:.0f} มก./ครั้ง {d['interval']} สูงสุด {max_day:.0f} มก./วัน"
    st = (product.get("strength") or "").upper()
    liquid = re.fullmatch(r"([\d.]+)MG/([\d.]+)ML", st)
    solid = re.fullmatch(r"([\d.]+)MG", st)
    if liquid:
        conc = float(liquid.group(1)) / float(liquid.group(2))
        text += f" ≈ {lo / conc:.1f}-{hi / conc:.1f} มล./ครั้ง ({st})"
    elif solid:
        mg = float(solid.group(1))
        text += (
            f" — ความแรง {st} สูงเกินไปสำหรับน้ำหนักนี้" if lo < 0.5 * mg
            else f" ≈ {lo / mg:.1f}-{hi / mg:.1f} เม็ด/ครั้ง ({st})"
        )
    return text + " (ให้เภสัชกรยืนยัน)"



def tier_of(days):
    for limit, score, label in TIERS:
        if days <= limit:
            return score, label
    return None


def margin(p):
    """% กำไรต่อราคาขาย (ใช้แสดงผลเท่านั้น ไม่ใช้จัดอันดับ)"""
    return (p["price"] - p["cost"]) / p["price"]


def profit_amount(p):
    """กำไรเป็นจำนวนเงิน (บาท) = ราคาขาย - ต้นทุน ใช้คำนวณคะแนนและจัดอันดับ"""
    return p["price"] - p["cost"]


def _price_basis(p):
    return p["price"]


def score_pool(items, m, member, rules=None):
    """ให้คะแนนและจัดอันดับสินค้า items = [(ingredient, product)] (ตัวยาเดียวหรือหลายตัวก็ได้)
    ไม่ตัดยาออกเพราะแพ้/ปฏิกิริยา แต่ติด tag เฝ้าระวัง (watch) และเรียง watch_rank ก่อนคะแนน
    ยาที่มี tag จึงอยู่ท้ายรายการเสมอ ไม่ว่าคะแนนโหมดจะสูงแค่ไหน
    กำไร: คิดจากจำนวนเงิน (ราคาขาย - ต้นทุน เป็นบาท) เทียบกับกำไรสูงสุดของทั้งกลุ่มที่จัดอันดับร่วมกัน (เปรียบข้ามตัวยาได้)
    ราคาต่ำและป้ายราคาประหยัด: เทียบเฉพาะสินค้าของ 'ตัวยาเดียวกัน' ชนิดยาเดียวกัน (เม็ดกับน้ำแยกกลุ่ม) ไม่เทียบข้ามตัวยา
    เพราะราคา/ขนาดบรรจุของยาต่างตัวเทียบกันตรงๆ ไม่ได้ (ข้อกำหนดจากลูกค้า)
    คืนรายการเรียงคะแนน พร้อม parts = คะแนนจากแต่ละปัจจัย (กำไร/ใกล้หมดอายุ/ราคา) ไว้อธิบาย 'ทำไมได้คะแนนนี้'"""
    cand = [p for _, p in items]
    max_m = max([profit_amount(p) for p in cand] + [1e-4])
    groups = {}
    forms_of = {}  # ตัวยา -> ชนิดยาที่มี (ไว้ตัดสินว่าต้องระบุชนิดในป้ายหรือไม่)
    for ing, p in items:
        g = p.get("form_group", "other")
        groups.setdefault((ing["id"], g), []).append(p)
        forms_of.setdefault(ing["id"], set()).add(g)
    span, cheapest = {}, {}
    for key, grp in groups.items():
        vals = [_price_basis(p) for p in grp]
        span[key] = (min(vals), max(vals))
        cheapest[key] = min(grp, key=_price_basis)["id"]

    flags_by = {}
    for ing, _ in items:
        if ing["id"] not in flags_by:
            flags_by[ing["id"]] = watch_flags(ing, member, rules)

    scored = []
    for ing, p in items:
        g = p.get("form_group", "other")
        key = (ing["id"], g)
        tier = tier_of(p["exp_days"])
        exp = tier[0] if tier else 0.0
        if tier and not p["returnable"]:
            exp = min(1.0, exp + NO_RETURN_BONUS)
        lo, hi = span[key]
        price_score = NEUTRAL_PRICE_SCORE if hi == lo else (hi - _price_basis(p)) / (hi - lo)  # ไม่มีตัวเทียบ = คะแนนกลาง
        parts = {
            "margin": m["w_margin"] * (max(profit_amount(p), 0) / max_m),
            "expiry": m["w_expiry"] * exp,
            "price": m["w_price"] * price_score,
        }
        score = sum(parts.values())
        labels = []
        if tier:
            labels.append({"kind": "expiry", "text": f"ยาใกล้หมดอายุ ({tier[1]})"})
            if not p["returnable"]:
                labels.append({"kind": "noreturn", "text": "คืนผู้ผลิตไม่ได้"})
        if p["id"] == cheapest[key] and span[key][0] != span[key][1]:  # ต้องมีตัวเทียบที่ราคาต่างกันจึงให้ป้ายประหยัด
            suffix = f" ({FORM_LABEL[g]})" if len(forms_of[ing["id"]]) > 1 else ""
            labels.append({"kind": "cheap", "text": f"ตัวเลือกราคาประหยัด{suffix}"})
        flags = flags_by[ing["id"]]
        scored.append({
            "ingredient": ing, "product": p, "score": score, "margin": margin(p), "profit": profit_amount(p), "labels": labels,
            "parts": parts, "expiry_tier": tier[1] if tier else None, "dose_hint": dose_hint(ing, p, member),
            "watch": flags, "watch_rank": watch_rank(flags),
        })
    scored.sort(key=lambda s: (s["watch_rank"], -s["score"], -s["profit"]))
    return scored


def apply_direct_sort(scored, m):
    """โหมดเรียงตรง: เรียงใหม่ตามค่าเดียวและแนบ direct_value (โหมดคะแนนผสมไม่เปลี่ยนอะไร)"""
    if not m.get("sort"):
        return scored
    value = DIRECT_VALUE[m["sort"]]
    scored = sorted(scored, key=DIRECT_SORT[m["sort"]])
    for x in scored:
        x["direct_value"] = value(x)
    return scored


def _mark_best(scored):
    """ป้าย 'ยาที่แนะนำ' ติดเฉพาะยาที่ไม่มี tag เฝ้าระวัง (ถ้ามีแต่ยามี tag ก็ไม่ติดป้าย)"""
    if scored and scored[0]["watch_rank"] == 0:
        scored[0]["labels"].insert(0, {"kind": "best", "text": "ยาที่แนะนำ"})


def recommend_multi(entries, member, mode="profit", rules=None, limit=30, expiry_pct=None):
    m = resolve_mode(mode, expiry_pct)
    pool, unsellable = [], 0
    for ing, products in entries:
        sellable = [p for p in products if p["stock"] > 0 and p["exp_days"] > 0]
        unsellable += len(products) - len(sellable)
        pool.extend((ing, p) for p in sellable)
    scored = score_pool(pool, m, member, rules)
    scored = apply_direct_sort(scored, m)
    warn_by = {ing["id"]: warnings(ing, member, rules) for ing, _ in pool}
    for s in scored:
        s["warnings"] = warn_by[s["ingredient"]["id"]]
    _mark_best(scored)
    watched = sum(1 for s in scored if s["watch_rank"])
    return {
        "mode": {"key": mode, **m}, "items": scored[:limit], "safe_count": len(scored) - watched, "watch_count": watched,
        "excluded": [], "excluded_count": 0,  # คงฟิลด์ไว้เพื่อไม่ให้ client รุ่นเดิมพัง: ไม่มีการตัดยาออกแล้ว
        "unsellable_count": unsellable,
    }


def recommend(ing, products, member, mode="profit", window="all", exclude_product_id=None, form="all", rules=None,
              expiry_pct=None):
    m = resolve_mode(mode, expiry_pct)
    pool = [p for p in products if p["id"] != exclude_product_id]
    warns = warnings(ing, member, rules)
    flags = watch_flags(ing, member, rules)

    cand = [p for p in pool if p["stock"] > 0 and p["exp_days"] > 0]
    unsellable = len(pool) - len(cand)
    forms = dict(Counter(p.get("form_group", "other") for p in cand))

    if window != "all":
        cand = [p for p in cand if p["exp_days"] <= int(window) * 30]
    if form != "all":
        cand = [p for p in cand if p.get("form_group", "other") == form]

    scored = apply_direct_sort(score_pool([(ing, p) for p in cand], m, member, rules), m)
    top = scored[:10]
    _mark_best(top)
    return {
        "ingredient": ing, "mode": {"key": mode, **m}, "top": top, "candidate_count": len(scored), "forms": forms,
        "warnings": warns, "unsellable_count": unsellable,
        # blocked เป็น False เสมอ (ไม่ตัดยา) reasons = tag เฝ้าระวังของตัวยานี้ ให้เภสัชกรพิจารณา
        "safety": {"blocked": False, "reasons": flags, "excluded": [], "watch_rank": watch_rank(flags)},
    }


# ---------- ยาพ่วง / ตะกร้า ----------
def pair_interactions(a, b, rules):
    out = []
    for r in (rules or {}).get("interactions", []):
        if (_matches(r["a_kind"], r["a_key"], a) and _matches(r["b_kind"], r["b_key"], b)) or (
            _matches(r["b_kind"], r["b_key"], a) and _matches(r["a_kind"], r["a_key"], b)
        ):
            out.append({"severity": r["severity"], "note": r["note"]})
    return out


def build_addons(ing, member, mode, rules, addon_rules, classes, ingredients_by_class, products_by_ing,
                 basket_ingredients=(), basket_product_ids=()):
    cid = ing.get("class_id")
    if not cid:
        return []
    basket_ing = {b["id"] for b in basket_ingredients}
    basket_prod = set(basket_product_ids)
    current_ids = {m["id"] for m in (member or {}).get("current_meds", [])}
    mine = sorted((r for r in addon_rules if r["main_class_id"] == cid), key=lambda r: (not r["is_default"], r["priority"]))
    out = []
    for rule in mine:
        cands = ingredients_by_class.get(rule["addon_class_id"], [])
        entry = {
            "type": classes[rule["addon_class_id"]], "is_default": rule["is_default"], "reason": rule["reason"],
            "options": [], "excluded": {"unsafe": 0, "conflict": 0, "in_basket": 0}, "note": None,
        }
        already = [c["name_en"] for c in cands if c["id"] in current_ids]
        if already:
            entry["note"] = f"ผู้ป่วยใช้ยาประเภทนี้อยู่แล้ว ({', '.join(already)}) จึงไม่เสนอซ้ำ"
            out.append(entry)
            continue
        for c in cands:
            if c["id"] == ing["id"] or c["id"] in basket_ing:
                entry["excluded"]["in_basket"] += 1
                continue
            prods = [p for p in products_by_ing.get(c["id"], []) if p["id"] not in basket_prod]
            r = recommend(c, prods, member, mode, "all", None, "all", rules)
            if not r["top"]:
                continue
            if r["top"][0]["watch_rank"]:  # ยาพ่วงเป็นข้อเสนอเพิ่ม: ไม่เสนอตัวที่มี tag เฝ้าระวัง (ไม่ใช่การตัดยาหลัก)
                entry["excluded"]["unsafe"] += 1
                continue
            conflicts = pair_interactions(ing, c, rules)
            for other in basket_ingredients:
                conflicts += pair_interactions(other, c, rules)
            if any(x["severity"] == "major" for x in conflicts):
                entry["excluded"]["conflict"] += 1
                continue
            warns = list(r["warnings"]) + [
                {"level": "interaction", "text": f"ปฏิกิริยา (ปานกลาง) กับยาที่เลือกไว้: {x['note']}"}
                for x in conflicts if x["severity"] == "moderate"
            ]
            entry["options"].append({
                "ingredient": c, "top": r["top"][0], "candidate_count": r["candidate_count"], "warnings": warns,
            })
        entry["options"].sort(key=lambda o: -o["top"]["score"])
        entry["options"] = entry["options"][:3]
        out.append(entry)
    return out


def check_basket(items, member, rules):
    per_item, conflicts, warns = [], [], []
    for it in items:
        p, ing, qty = it["product"], it["ingredient"], it["quantity"]
        problems = []
        if p["stock"] <= 0 or p["exp_days"] <= 0:
            problems.append("สินค้าหมดสต็อกหรือหมดอายุแล้ว")
        elif qty < 1 or qty > p["stock"]:
            problems.append(f"จำนวนไม่ถูกต้อง (มีคงเหลือ {p['stock']} {p.get('unit') or 'หน่วย'})")
        flags = watch_flags(ing, member, rules)
        per_item.append({
            "product_id": p["id"], "brand": p["brand"], "ingredient": ing["name_en"],
            "ingredient_id": ing["id"], "strength": p.get("strength"),
            # reasons = tag เฝ้าระวัง (ไม่บล็อกการจ่าย); warnings รวม tag ไว้ด้วยเพื่อบันทึกลง log การจ่ายยา
            "problems": problems, "reasons": flags, "warnings": flags + warnings(ing, member, rules),
            "watch_rank": watch_rank(flags),
        })
    seen = {}
    for it in items:
        seen.setdefault(it["ingredient"]["id"], []).append(it)
    ings = [v[0]["ingredient"] for v in seen.values()]
    for iid, group in seen.items():
        if len(group) > 1:
            warns.append({"level": "duplicate", "text": f"เลือกตัวยา {group[0]['ingredient']['name_en']} ซ้ำ {len(group)} รายการ"})
    for i in range(len(ings)):
        for j in range(i + 1, len(ings)):
            a, b = ings[i], ings[j]
            for x in pair_interactions(a, b, rules):
                row = {"a": a["name_en"], "b": b["name_en"], "severity": x["severity"], "note": x["note"]}
                (conflicts if x["severity"] == "major" else warns).append(
                    row if x["severity"] == "major" else {"level": "interaction", "text": f"{a['name_en']} + {b['name_en']} (ปานกลาง): {x['note']}"}
                )
            if a.get("class_id") and a.get("class_id") == b.get("class_id"):
                warns.append({"level": "duplicate", "text": f"{a['name_en']} และ {b['name_en']} เป็นยาประเภทเดียวกัน (ยาซ้ำประเภท) ตรวจสอบความจำเป็น"})
    # ยาที่มี tag เฝ้าระวังและคู่ยาที่ปฏิกิริยารุนแรง "จ่ายได้" เภสัชกรพิจารณาเอง; บล็อกเฉพาะปัญหาสต็อก/จำนวน
    ok = all(not i["problems"] for i in per_item)
    return {"ok": ok, "items": per_item, "conflicts": conflicts, "warnings": warns}
