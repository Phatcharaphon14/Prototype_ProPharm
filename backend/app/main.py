from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import json
import threading

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import cw_sync, recommendation as logic, service
from . import repository as repo
from .connection import SessionLocal, get_session
from .cw_client import CwClient, cw_configured, flag
from .models import CwProduct, CwSyncRun, DispenseHistory, DispenseLog, Product

@asynccontextmanager
async def lifespan(_app):
    if flag("CW_SYNC_ON_START") and cw_configured() and not cw_sync._run_lock.locked():
        threading.Thread(target=_cw_job, args=(None,), daemon=True).start()
    yield


app = FastAPI(title="ProPharm prototype", lifespan=lifespan)
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/api/members")
def members(session: Session = Depends(get_session)):
    return repo.list_members(session, with_history=False)


@app.get("/api/members/{member_id}")
def member_detail(member_id: str, session: Session = Depends(get_session)):
    m = repo.get_member(session, member_id)
    if not m:
        raise HTTPException(404, "ไม่พบสมาชิก")
    return m


@app.get("/api/suggest")
def suggest(source: str = Query("cw", pattern="^(main|cw)$"), session: Session = Depends(get_session)):
    return repo.suggest_items(session, source)  # [{name, kind}] kind = generic|alias|type|group|brand


@app.get("/api/recommend/search")
def recommend_search(
    q: str = Query("", max_length=100), member_id: str | None = None,
    mode: str = "profit", basket: str = "", source: str = Query("cw", pattern="^(main|cw)$"),
    session: Session = Depends(get_session),
):
    if mode not in logic.MODES:
        raise HTTPException(422, "โหมดไม่ถูกต้อง")
    if not q.strip():
        raise HTTPException(422, "ต้องพิมพ์ชื่อยาอย่างน้อยหนึ่งอย่าง")
    try:
        return service.recommend_by_search(
            session, q, member_id or None, mode, [b for b in basket.split(",") if b][:30], source
        )
    except ValueError:
        raise HTTPException(404, "ไม่พบสมาชิก")


@app.get("/api/pairs")
def pair_suggestions(
    basket: str = "", member_id: str | None = None, mode: str = "profit", session: Session = Depends(get_session),
):
    """ยาคู่ตามอาการของยาที่อยู่ในตะกร้า (ตารางจับคู่ยาของเภสัช)"""
    if mode not in logic.MODES:
        raise HTTPException(422, "โหมดไม่ถูกต้อง")
    try:
        return service.pair_suggestions(session, member_id or None, mode, [b for b in basket.split(",") if b][:30])
    except ValueError:
        raise HTTPException(404, "ไม่พบสมาชิก")


def _cw_job(limit: int | None):
    client = CwClient()
    try:
        with SessionLocal() as s:
            cw_sync.run_sync(client, s, limit=limit)
    except Exception:  # สถานะ error ถูกบันทึกลง cw_sync_runs แล้ว
        pass
    finally:
        client.close()


@app.post("/api/cw/sync", status_code=202)
def cw_start_sync(limit: int | None = Query(None, ge=1, le=100000)):
    """เริ่ม sync จาก CW เป็นงานเบื้องหลัง (ดูความคืบหน้าที่ /api/cw/status)"""
    if not cw_configured():
        raise HTTPException(400, "ยังไม่ได้ตั้งค่า CW_LICENSE_CODE / CW_SECURE_CODE / CW_USERNAME / CW_PASSWORD ใน backend/.env")
    if cw_sync._run_lock.locked():
        raise HTTPException(409, "กำลัง sync อยู่")
    threading.Thread(target=_cw_job, args=(limit,), daemon=True).start()
    return {"started": True}


@app.get("/api/cw/status")
def cw_status(session: Session = Depends(get_session)):
    last = session.scalars(select(CwSyncRun).order_by(CwSyncRun.id.desc())).first()
    usable = session.scalar(select(func.count()).select_from(CwProduct).where(CwProduct.skip_reason.is_(None)))
    return {
        "configured": cw_configured(),
        "running": cw_sync._run_lock.locked(),
        "usable_products": usable,
        "last": None if not last else {
            "status": last.status, "started_at": last.started_at, "finished_at": last.finished_at,
            "error": last.error, "stats": json.loads(last.stats) if last.stats else None,
        },
    }


@app.get("/api/modes")
def modes():
    return {k: v["name"] for k, v in logic.MODES.items()}


@app.get("/api/search")
def search(q: str = Query(min_length=1), session: Session = Depends(get_session)):
    return repo.search(session, q)


@app.get("/api/recommend")
def recommend(
    ingredient_id: str,
    member_id: str | None = None,
    mode: str = "profit",
    window: str = Query("all", pattern="^(all|3|6|9)$"),
    form: str = Query("all", pattern="^(all|solid|liquid|other)$"),
    exclude_product_id: str | None = None,
    basket: str | None = Query(None, description="รหัสสินค้าที่เลือกไว้ในตะกร้า คั่นด้วยคอมมา (ไม่ถูกเสนอซ้ำ)"),
    session: Session = Depends(get_session),
):
    if mode not in logic.MODES:
        raise HTTPException(400, "mode ไม่ถูกต้อง")
    try:
        result = service.recommend(
            session, ingredient_id, member_id, mode, window, form, exclude_product_id,
            [b for b in (basket or "").split(",") if b],
        )
    except ValueError:
        raise HTTPException(404, "ไม่พบสมาชิก")
    if result is None:
        raise HTTPException(404, "ไม่พบตัวยา")
    return result


class DispenseIn(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)
    member_id: str | None = None
    dispensed_by: str | None = Field(default=None, max_length=80)
    searched_ingredient_id: str | None = None
    mode: str = "profit"
    unit: str = "all"
    exp: str = "all"
    rank: int | None = None
    score: float | None = None
    note: str | None = Field(default=None, max_length=500)


@app.post("/api/dispense")
def dispense(body: DispenseIn, session: Session = Depends(get_session)):
    product = repo.get_product(session, body.product_id, "cw")
    if not product:
        raise HTTPException(404, "ไม่พบสินค้า")
    if product["stock"] <= 0 or product["exp_days"] <= 0:
        raise HTTPException(409, "สินค้านี้หมดสต็อกหรือหมดอายุแล้ว")
    if product["stock"] < body.quantity:
        raise HTTPException(409, {
            "message": f"สต็อกไม่พอ มีสินค้าเหลือ {product['stock']} {product.get('unit') or 'หน่วย'}",
            "available_stock": product["stock"],
        })
    ing = repo.get_ingredient(session, product["ingredient_id"])
    member = None
    if body.member_id:
        member = repo.get_member_for_safety(session, body.member_id)
        if not member:
            raise HTTPException(404, "ไม่พบสมาชิก")
    rules = repo.get_rules(session)
    # tag เฝ้าระวัง (แพ้/ปฏิกิริยารุนแรง/อายุ) ไม่บล็อกการจ่าย เภสัชกรพิจารณาเอง แต่บันทึกลง log ทุกครั้ง
    flags = logic.watch_flags(ing, member, rules)
    warns = "; ".join(w["text"] for w in flags + logic.warnings(ing, member, rules)) or None

    session.rollback()
    remaining_stock = session.scalar(
        update(CwProduct)
        .where(
            CwProduct.id == body.product_id,
            CwProduct.stock >= body.quantity,
            CwProduct.expiry_date > date.today(),
        )
        .values(stock=CwProduct.stock - body.quantity)
        .returning(CwProduct.stock)
    )
    if remaining_stock is None:
        session.rollback()
        current = session.get(CwProduct, body.product_id)
        available = current.stock if current else 0
        raise HTTPException(409, {
            "message": f"ไม่สามารถตัดสต็อกได้ สินค้าอาจหมดอายุหรือเหลือเพียง {available} {product.get('unit') or 'หน่วย'}",
            "available_stock": available,
        })

    entry = DispenseLog(
        dispensed_by=(body.dispensed_by or "").strip() or None, member_id=body.member_id,
        searched_ingredient_id=body.searched_ingredient_id, ingredient_id=ing["id"], product_id=product["id"],
        brand=product["brand"], mode=body.mode, expiry_window=body.exp, form_filter=body.unit,
        rank=body.rank, score=body.score, warnings=warns, note=body.note,
    )
    session.add(entry)
    if body.member_id:  # เขียนลงประวัติการจ่ายยาของผู้ป่วยในธุรกรรมเดียวกับการตัดสต็อก
        session.add(DispenseHistory(
            member_id=body.member_id, product_id=product["id"], dispensed_on=date.today(), quantity=body.quantity,
            ingredient_id=ing["id"], brand=product["brand"], strength=product["strength"],
        ))
    session.commit()
    return {
        "id": entry.id, "ts": entry.ts, "brand": entry.brand,
        "quantity": body.quantity, "unit": product.get("unit"), "remaining_stock": remaining_stock,
    }


@app.get("/api/dispense")
def dispense_list(limit: int = Query(100, ge=1, le=500), session: Session = Depends(get_session)):
    rows = session.scalars(select(DispenseLog).order_by(DispenseLog.ts.desc()).limit(limit))
    return [
        {
            "id": r.id, "ts": r.ts, "dispensed_by": r.dispensed_by, "member_id": r.member_id,
            "ingredient_id": r.ingredient_id, "product_id": r.product_id, "brand": r.brand, "mode": r.mode,
            "rank": r.rank, "warnings": r.warnings, "note": r.note,
        }
        for r in rows
    ]


class BasketItem(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)


class BasketCheckIn(BaseModel):
    member_id: str | None = None
    items: list[BasketItem] = Field(min_length=1, max_length=30)


@app.post("/api/basket/check")
def basket_check(body: BasketCheckIn, session: Session = Depends(get_session)):
    try:
        return service.check_basket(session, body.member_id, [i.model_dump() for i in body.items], "cw")
    except ValueError:
        raise HTTPException(404, "ไม่พบสมาชิก")


class BatchItem(BasketItem):
    role: str = Field(default="main", pattern="^(main|addon|manual)$")
    rank: int | None = None
    score: float | None = None
    searched_ingredient_id: str | None = None
    mode: str = "profit"
    unit: str = "all"
    exp: str = "all"


class BatchDispenseIn(BaseModel):
    member_id: str | None = None
    dispensed_by: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)
    items: list[BatchItem] = Field(min_length=1, max_length=30)


def _live_refresh(session: Session, items) -> str:
    """ก่อนตัดสต็อก: ถาม CW สดว่าแต่ละ lot ยังมีของเท่าไร/หมดอายุเมื่อไร แล้วอัปเดตตารางเรา
    คืน "ok" | "off" | "unavailable" (CW ตอบไม่ได้ -> ใช้ข้อมูลที่ sync ไว้ต่อ) ; ของไม่พอจริงให้ 409"""
    if not (cw_configured() and flag("CW_LIVE_CHECK", True)):
        return "off"
    ids = [i.product_id for i in items]
    rows = session.execute(select(CwProduct.id, CwProduct.cw_id, CwProduct.brand).where(CwProduct.id.in_(ids))).all()
    client = CwClient()
    try:
        live = cw_sync.fetch_live_lots(client, [r.cw_id for r in rows])
    except Exception:
        return "unavailable"
    finally:
        client.close()
    qty = {i.product_id: i.quantity for i in items}
    short = []
    for r in rows:
        stock, exp = live.get(r.cw_id, (0, None))
        session.execute(update(CwProduct).where(CwProduct.id == r.id).values(stock=stock, **({"expiry_date": exp} if exp else {})))
        if stock < qty[r.id] or not exp or exp <= date.today():
            short.append({"product_id": r.id, "brand": r.brand, "live_stock": stock, "requested": qty[r.id]})
    session.commit()
    if short:
        names = ", ".join(f"{x['brand']} (ใน CW เหลือ {x['live_stock']})" for x in short)
        raise HTTPException(409, {"message": f"ตรวจกับ CW สดแล้วของไม่พอหรือหมดอายุ จึงไม่ตัดสต็อกและไม่บันทึก: {names}", "live": short})
    return "ok"


@app.post("/api/dispense/batch")
def dispense_batch(body: BatchDispenseIn, session: Session = Depends(get_session)):
    ids = [i.product_id for i in body.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "มีสินค้าซ้ำในตะกร้า ให้รวมเป็นรายการเดียวและเพิ่มจำนวน")
    try:
        check = service.check_basket(session, body.member_id, [{"product_id": i.product_id, "quantity": i.quantity} for i in body.items], "cw")
    except ValueError:
        raise HTTPException(404, "ไม่พบสมาชิก")
    if not check["ok"]:
        raise HTTPException(409, {"message": "ตะกร้านี้ไม่ผ่านการตรวจความปลอดภัย จึงไม่จ่ายยาและไม่ตัดสต็อก", "check": check})

    live_check = _live_refresh(session, body.items)
    session.rollback()
    # ล็อกแถวสินค้าเรียงตามรหัสเสมอ: ถ้าสองคำขอที่มีสินค้าชุดเดียวกันส่งลำดับต่างกัน จะไม่ล็อกไขว้กัน (deadlock)
    left_by_id: dict[str, int] = {}
    for it in sorted(body.items, key=lambda x: x.product_id):
        left = session.scalar(
            update(CwProduct)
            .where(CwProduct.id == it.product_id, CwProduct.stock >= it.quantity, CwProduct.expiry_date > date.today())
            .values(stock=CwProduct.stock - it.quantity)
            .returning(CwProduct.stock)
        )
        if left is None:  # มีคนตัดสต็อกตัดหน้าระหว่างตรวจ -> ย้อนทั้งหมด
            session.rollback()
            raise HTTPException(409, {"message": "สต็อกเปลี่ยนไประหว่างยืนยัน ไม่ได้ตัดสต็อกและไม่ได้บันทึก กรุณาตรวจตะกร้าอีกครั้ง"})
        left_by_id[it.product_id] = left
    remaining = [left_by_id[it.product_id] for it in body.items]  # กลับเป็นลำดับเดิมของคำขอ

    shared = "; ".join(w["text"] for w in check["warnings"])
    logs = []
    for it, info, left in zip(body.items, check["items"], remaining):
        warns = "; ".join(w["text"] for w in info["warnings"])
        entry = DispenseLog(
            dispensed_by=(body.dispensed_by or "").strip() or None, member_id=body.member_id,
            searched_ingredient_id=it.searched_ingredient_id, ingredient_id=info["ingredient_id"],
            product_id=it.product_id, brand=info["brand"], mode=it.mode, expiry_window=it.exp, form_filter=it.unit,
            rank=it.rank, score=it.score, warnings="; ".join(x for x in (warns, shared) if x) or None,
            note=(f"[ยาพ่วง] " if it.role == "addon" else "") + (body.note or "") or None,
        )
        logs.append(entry)
    session.add_all(logs)
    if body.member_id:
        session.add_all(
            DispenseHistory(
                member_id=body.member_id, product_id=it.product_id, dispensed_on=date.today(), quantity=it.quantity,
                ingredient_id=info["ingredient_id"], brand=info["brand"], strength=info.get("strength"),
            )
            for it, info in zip(body.items, check["items"])
        )
    session.commit()
    return {
        "count": len(logs), "live_check": live_check,
        "items": [
            {"id": e.id, "brand": e.brand, "quantity": it.quantity, "role": it.role, "remaining_stock": left}
            for e, it, left in zip(logs, body.items, remaining)
        ],
    }


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
