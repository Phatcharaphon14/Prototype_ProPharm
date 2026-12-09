"""ดึงสินค้าจาก CW แล้วแปลงเข้าตาราง cw_* (แยกจาก products)

ลำดับ: product pager → product data (ได้ Id) → product-unit pager (ต่อ Id) → product-unit data (Id + จำนวนหน้า)
        + product-lot (วันหมดอายุ) ทั้งตารางแบบแบ่งหน้า
ดึงหน่วย/lot เฉพาะสินค้าที่จับคู่ตัวยาได้ + ใช้งานอยู่ + มีของ เพื่อลดจำนวนครั้งที่ยิง CW
"""
import json
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .cw_client import CwClient, as_list
from .models import CwProduct, CwProductLot, CwProductUnit, CwSyncRun, Ingredient

MAP_PATH = Path(__file__).resolve().parents[1] / "database" / "mapping" / "ingredient_map_draft.csv"
PAGE_SIZE = 1000
_run_lock = threading.Lock()


def num(v, default=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def parse_cw_date(s) -> date | None:
    """CW ใช้ dd/MM/yyyy HH:mm:ss"""
    if not s:
        return None
    try:
        return datetime.strptime(str(s).strip()[:10], "%d/%m/%Y").date()
    except ValueError:
        return None


def retail1_price(unit: dict) -> float:
    pr = unit.get("Prices_Rt")  # dict เมื่อมีราคา, "" เมื่อไม่มี
    for c in as_list(pr.get("ClassPrice")) if isinstance(pr, dict) else []:
        if str(c.get("Class")) == "1":
            return num(c.get("Price"))
    return 0.0


def pick_base_unit(units: list[dict]) -> dict | None:
    """หน่วยฐาน = BaseUnit_Qty 1 ที่มีราคาปลีก 1 (เลือกตัวที่เป็นค่าเริ่มต้นก่อน)"""
    cand = [u for u in units if num(u.get("BaseUnit_Qty")) == 1 and retail1_price(u) > 0]
    cand.sort(key=lambda u: (str(u.get("IsDefault_Rt")) != "True", int(u["Id"]) if str(u.get("Id")).isdigit() else 0))
    return cand[0] if cand else None


def build_product(p: dict, ingredient_id: str | None, units: list[dict], lots: list[dict], today: date) -> tuple[dict, str | None]:
    """แปลงสินค้า CW 1 รายการ → ค่าคอลัมน์ของ cw_products + เหตุผลที่ไม่เข้าผลแนะนำ (None = ใช้ได้)"""
    from database.import_csv import STRENGTH_RE, brand_en, clean_name, normalize_strength

    name = clean_name(p.get("Product_Name") or "")
    unit_name = p.get("BaseProductUnit_Name") or "-"
    cost = num(p.get("Cost_Avg"))
    stock = max(0, int(num(p.get("Qty_Bal"))))
    base = pick_base_unit(units)
    price = retail1_price(base) if base else 0.0
    live = [(parse_cw_date(l.get("Exp_Date")), num(l.get("Qty_Bal"))) for l in lots]
    exps = [d for d, q in live if d and q > 0]
    expiry = min(exps) if exps else None
    sm = STRENGTH_RE.search(name)
    strength = sm.group(1).upper().replace(" ", "") if sm else "-"
    row = {
        "id": p["Product_Code"], "cw_id": str(p["Id"]), "brand": brand_en(name) if name else p["Product_Code"],
        "name_full": name, "generic_name": (p.get("Product_NameGeneric") or None), "ingredient_id": ingredient_id,
        "strength": normalize_strength(name, unit_name, strength, price) if price else strength,
        "form": unit_name, "maker": "ไม่ระบุ", "unit": unit_name,
        "cost": round(cost, 4), "price": round(price, 2) if price else None, "stock": stock,
        "expiry_date": expiry, "returnable": False, "is_active": str(p.get("IsActive")) != "False",
    }
    reason = None
    if not ingredient_id:
        reason = "ยังจับคู่ตัวยาไม่ได้"
    elif not row["is_active"]:
        reason = "สินค้าถูกปิดใช้งาน"
    elif stock <= 0:
        reason = "ไม่มีของในคลัง"
    elif cost <= 0:
        reason = "ไม่มีต้นทุน"
    elif price <= 0:
        reason = "ไม่มีราคาปลีก 1 ของหน่วยฐาน"
    elif price < cost:
        reason = "ราคาขายต่ำกว่าทุน"
    elif not expiry:
        reason = "ไม่มี lot ที่มีของพร้อมวันหมดอายุ"
    return row, reason


def fetch_all(client: CwClient, where: str = "Id > 0", limit: int | None = None, workers: int = 4,
              wanted=lambda p: True) -> dict:
    """ยิง CW ตาม 4 ขั้น + lot; wanted(p) ตัดสินว่าสินค้าใดต้องไปดึงหน่วย"""
    products: list[dict] = []
    for page in client.product_pages(PAGE_SIZE, where):
        products += client.product_data(PAGE_SIZE, page, where)
        if limit and len(products) >= limit:
            products = products[:limit]
            break
    chosen = [p for p in products if wanted(p)]
    ids = {str(p["Id"]) for p in chosen}

    lots: dict[str, list[dict]] = {i: [] for i in ids}
    for page in client.lot_pages(PAGE_SIZE, "Id > 0"):
        for l in client.lot_data(PAGE_SIZE, page, "Id > 0"):
            if str(l.get("Product_Id")) in lots:
                lots[str(l["Product_Id"])].append(l)

    def units_of(pid: str) -> list[dict]:
        out = []
        for page in client.unit_pages(pid, PAGE_SIZE):
            out += client.unit_data(pid, page, PAGE_SIZE)
        return out

    with ThreadPoolExecutor(max_workers=workers) as ex:
        units = dict(zip(sorted(ids), ex.map(units_of, sorted(ids))))
    return {"products": products, "units": units, "lots": lots}


def fetch_live_lots(client: CwClient, cw_ids: list[str], workers: int = 6) -> dict[str, tuple[int, date | None]]:
    """ยิง CW สด (เฉพาะ lot ของสินค้าที่ระบุ): คืน {cw_id: (จำนวนคงเหลือรวมทุก lot ที่มีของ, วันหมดอายุที่ใกล้สุด)}"""
    def one(cid: str):
        where = f"Product_Id = {int(cid)}"
        lots: list[dict] = []
        for page in client.lot_pages(PAGE_SIZE, where):
            lots += client.lot_data(PAGE_SIZE, page, where)
        live = [(parse_cw_date(l.get("Exp_Date")), num(l.get("Qty_Bal"))) for l in lots if str(l.get("Product_Id")) == str(cid)]
        live = [(d, q) for d, q in live if d and q > 0]
        return int(sum(q for _, q in live)), (min(d for d, _ in live) if live else None)

    ids = sorted(set(cw_ids))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return dict(zip(ids, ex.map(one, ids)))


def _mapping(session: Session, stats: Counter) -> tuple[dict[str, str], dict[str, str]]:
    """จับคู่ตัวยาจากตารางร่าง ใช้ความมั่นใจ "กลาง" ขึ้นไป; คืน (รหัส→ตัวยา, รหัส→ระดับความมั่นใจ)
    แถวที่เภสัชกรตอบ Y นับเป็น "สูง" เสมอ (load_mapping จัดการแถว N และแถวที่แก้ตัวยาให้แล้ว)"""
    from database.import_csv import load_mapping
    known = set(session.scalars(select(Ingredient.id)))
    mid = load_mapping(MAP_PATH, "กลาง", known, stats)
    high = load_mapping(MAP_PATH, "สูง", known, Counter())
    return mid, {code: ("สูง" if code in high else "กลาง") for code in mid}


def run_sync(client: CwClient, session: Session, where: str = "Id > 0", limit: int | None = None, workers: int = 4) -> CwSyncRun:
    """ดึง + แปลง + บันทึกแทนที่ข้อมูล cw_* ทั้งชุดใน transaction เดียว (ล้มเหลว = ข้อมูลเดิมไม่เปลี่ยน)"""
    if not _run_lock.acquire(blocking=False):
        raise RuntimeError("กำลัง sync อยู่")
    run = CwSyncRun(status="running")
    session.add(run)
    session.commit()
    try:
        stats: Counter = Counter()
        from database.import_csv import upsert_extra_ingredients
        from database.mapping.cw_name_map import NAME_MAP_IDS, ingredient_for
        upsert_extra_ingredients(session, NAME_MAP_IDS)  # ตัวยาที่ใช้จับคู่ด้วยชื่อสามัญต้องมีในระบบก่อน
        session.flush()
        mapping, confidence = _mapping(session, stats)
        sellable = lambda p: str(p.get("IsActive")) != "False" and num(p.get("Qty_Bal")) > 0  # noqa: E731
        by_name = lambda p: ingredient_for(p.get("Product_NameGeneric"), p.get("Product_Name")) if sellable(p) else None  # noqa: E731
        wanted = lambda p: (  # noqa: E731
            (p.get("Product_Code") in mapping or by_name(p)) and sellable(p))
        data = fetch_all(client, where, limit, workers, wanted)
        today = date.today()
        rows, units_rows, lot_rows, reasons = [], [], [], Counter()
        usable_mid = 0
        for p in data["products"]:
            cid = str(p["Id"])
            units, lots = data["units"].get(cid, []), data["lots"].get(cid, [])
            code = p.get("Product_Code")
            ing_id = mapping.get(code) or by_name(p)  # ตาราง CSV มาก่อน ถ้าไม่มีลองจับด้วยชื่อสามัญ
            row, reason = build_product(p, ing_id, units, lots, today)
            row["map_confidence"] = confidence.get(code) or ("กลาง" if ing_id else None)
            stats["จับคู่ด้วยชื่อสามัญ"] += 0 if code in mapping or not ing_id else 1
            if cid in data["units"]:
                row["skip_reason"] = reason
            else:  # ไม่ได้ดึงหน่วย/lot เพราะไม่เข้าเงื่อนไขข้างต้น
                row["skip_reason"] = reason or "ไม่ได้ดึงหน่วย/lot"
            reasons[row["skip_reason"] or "ใช้ได้"] += 1
            usable_mid += 1 if not row["skip_reason"] and row["map_confidence"] == "กลาง" else 0
            rows.append(CwProduct(**row))
            for u in units:
                units_rows.append(CwProductUnit(
                    id=str(u["Id"]), product_code=row["id"], unit_name=u.get("Unit_Name") or "-",
                    base_qty=num(u.get("BaseUnit_Qty"), 1), price_rt1=retail1_price(u) or None,
                    is_default_rt=str(u.get("IsDefault_Rt")) == "True", barcode=u.get("Barcode_1") or None))
            for l in lots:
                if num(l.get("Qty_Bal")) <= 0:
                    continue  # เก็บเฉพาะ lot ที่ยังมีของ
                lot_rows.append(CwProductLot(
                    id=str(l["Id"]), product_code=row["id"], lot_no=l.get("Lot_Rec"), unit_name=l.get("Product_Unit"),
                    qty_bal=num(l.get("Qty_Bal")), exp_date=parse_cw_date(l.get("Exp_Date"))))
        session.execute(delete(CwProductLot))
        session.execute(delete(CwProductUnit))
        session.execute(delete(CwProduct))
        session.add_all(rows)
        session.flush()
        session.add_all(units_rows + lot_rows)
        run = session.get(CwSyncRun, run.id)
        run.status, run.finished_at = "ok", datetime.now(timezone.utc)
        run.stats = json.dumps({
            "products": len(rows), "units": len(units_rows), "lots": len(lot_rows),
            "usable": reasons["ใช้ได้"], "usable_mid_confidence": usable_mid, "reasons": {k: v for k, v in reasons.items() if k != "ใช้ได้"},
            "logins": client.login_count,
        }, ensure_ascii=False)
        session.commit()
    except Exception as e:
        session.rollback()
        run = session.get(CwSyncRun, run.id)
        run.status, run.finished_at, run.error = "error", datetime.now(timezone.utc), str(e)[:500]
        session.commit()
        raise
    finally:
        _run_lock.release()
    return run
