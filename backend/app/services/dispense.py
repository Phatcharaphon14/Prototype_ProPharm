"""Dispensing use-cases: single dispense, all-or-nothing batch dispense, live CW stock check, audit log."""
import logging
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import cw_sync
from .. import recommendation as logic
from .. import repository as repo
from ..cw_client import CwClient, cw_configured, flag
from ..exceptions import Conflict, InvalidRequest, MemberNotFound, NotFound
from ..models import CwProduct, DispenseHistory, DispenseLog
from ..schemas import BatchDispenseIn, DispenseIn
from . import recommend as recommend_service

log = logging.getLogger("app.dispense")


def _decrement_stock(session: Session, product_id: str, quantity: int) -> int | None:
    """Atomically cut stock; returns remaining stock, or None if stock is short or the product expired."""
    return session.scalar(
        update(CwProduct)
        .where(CwProduct.id == product_id, CwProduct.stock >= quantity, CwProduct.expiry_date > date.today())
        .values(stock=CwProduct.stock - quantity)
        .returning(CwProduct.stock)
    )


def dispense_one(session: Session, body: DispenseIn) -> dict:
    product = repo.get_product(session, body.product_id, "cw")
    if not product:
        raise NotFound("ไม่พบสินค้า")
    if product["stock"] <= 0 or product["exp_days"] <= 0:
        raise Conflict("สินค้านี้หมดสต็อกหรือหมดอายุแล้ว")
    if product["stock"] < body.quantity:
        raise Conflict({
            "message": f"สต็อกไม่พอ มีสินค้าเหลือ {product['stock']} {product.get('unit') or 'หน่วย'}",
            "available_stock": product["stock"],
        })
    ing = repo.get_ingredient(session, product["ingredient_id"])
    member = None
    if body.member_id:
        member = repo.get_member_for_safety(session, body.member_id)
        if not member:
            raise MemberNotFound()
    rules = repo.get_rules(session)
    # tag เฝ้าระวัง (แพ้/ปฏิกิริยารุนแรง/อายุ) ไม่บล็อกการจ่าย เภสัชกรพิจารณาเอง แต่บันทึกลง log ทุกครั้ง
    flags = logic.watch_flags(ing, member, rules)
    warns = "; ".join(w["text"] for w in flags + logic.warnings(ing, member, rules)) or None

    session.rollback()
    remaining_stock = _decrement_stock(session, body.product_id, body.quantity)
    if remaining_stock is None:
        session.rollback()
        current = session.get(CwProduct, body.product_id)
        available = current.stock if current else 0
        raise Conflict({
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
    log.info("single ok product=%s qty=%d member=%s remaining=%s warnings=%s",
             body.product_id, body.quantity, body.member_id or "-", remaining_stock, bool(warns))
    return {
        "id": entry.id, "ts": entry.ts, "brand": entry.brand,
        "quantity": body.quantity, "unit": product.get("unit"), "remaining_stock": remaining_stock,
    }


def list_log(session: Session, limit: int) -> list[dict]:
    rows = session.scalars(select(DispenseLog).order_by(DispenseLog.ts.desc()).limit(limit))
    return [
        {
            "id": r.id, "ts": r.ts, "dispensed_by": r.dispensed_by, "member_id": r.member_id,
            "ingredient_id": r.ingredient_id, "product_id": r.product_id, "brand": r.brand, "mode": r.mode,
            "rank": r.rank, "warnings": r.warnings, "note": r.note,
        }
        for r in rows
    ]


def live_refresh(session: Session, items) -> str:
    """ก่อนตัดสต็อก: ถาม CW สดว่าแต่ละ lot ยังมีของเท่าไร/หมดอายุเมื่อไร แล้วอัปเดตตารางเรา
    คืน "ok" | "off" | "unavailable" (CW ตอบไม่ได้ -> ใช้ข้อมูลที่ sync ไว้ต่อ) ; ของไม่พอจริงให้ Conflict"""
    if not (cw_configured() and flag("CW_LIVE_CHECK", True)):
        log.debug("live check off")
        return "off"
    ids = [i.product_id for i in items]
    rows = session.execute(select(CwProduct.id, CwProduct.cw_id, CwProduct.brand).where(CwProduct.id.in_(ids))).all()
    client = CwClient()
    try:
        live = cw_sync.fetch_live_lots(client, [r.cw_id for r in rows])
    except Exception as e:
        log.warning("live check unavailable, using synced data: %s", e)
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
    log.info("live check %d product(s): %s", len(rows), "short" if short else "ok")
    if short:
        names = ", ".join(f"{x['brand']} (ใน CW เหลือ {x['live_stock']})" for x in short)
        raise Conflict({"message": f"ตรวจกับ CW สดแล้วของไม่พอหรือหมดอายุ จึงไม่ตัดสต็อกและไม่บันทึก: {names}", "live": short})
    return "ok"


def dispense_batch(session: Session, body: BatchDispenseIn) -> dict:
    ids = [i.product_id for i in body.items]
    if len(set(ids)) != len(ids):
        raise InvalidRequest("มีสินค้าซ้ำในตะกร้า ให้รวมเป็นรายการเดียวและเพิ่มจำนวน")
    check = recommend_service.check_basket(
        session, body.member_id, [{"product_id": i.product_id, "quantity": i.quantity} for i in body.items], "cw"
    )
    if not check["ok"]:
        log.warning("batch rejected by safety check member=%s items=%d", body.member_id or "-", len(body.items))
        raise Conflict({"message": "ตะกร้านี้ไม่ผ่านการตรวจความปลอดภัย จึงไม่จ่ายยาและไม่ตัดสต็อก", "check": check})

    live_check = live_refresh(session, body.items)
    session.rollback()
    # ล็อกแถวสินค้าเรียงตามรหัสเสมอ: ถ้าสองคำขอที่มีสินค้าชุดเดียวกันส่งลำดับต่างกัน จะไม่ล็อกไขว้กัน (deadlock)
    left_by_id: dict[str, int] = {}
    for it in sorted(body.items, key=lambda x: x.product_id):
        left = _decrement_stock(session, it.product_id, it.quantity)
        if left is None:  # มีคนตัดสต็อกตัดหน้าระหว่างตรวจ -> ย้อนทั้งหมด
            session.rollback()
            log.warning("batch stock changed during confirm product=%s qty=%d", it.product_id, it.quantity)
            raise Conflict({"message": "สต็อกเปลี่ยนไประหว่างยืนยัน ไม่ได้ตัดสต็อกและไม่ได้บันทึก กรุณาตรวจตะกร้าอีกครั้ง"})
        left_by_id[it.product_id] = left
    remaining = [left_by_id[it.product_id] for it in body.items]  # กลับเป็นลำดับเดิมของคำขอ

    shared = "; ".join(w["text"] for w in check["warnings"])
    logs = []
    for it, info in zip(body.items, check["items"]):
        warns = "; ".join(w["text"] for w in info["warnings"])
        logs.append(DispenseLog(
            dispensed_by=(body.dispensed_by or "").strip() or None, member_id=body.member_id,
            searched_ingredient_id=it.searched_ingredient_id, ingredient_id=info["ingredient_id"],
            product_id=it.product_id, brand=info["brand"], mode=it.mode, expiry_window=it.exp, form_filter=it.unit,
            rank=it.rank, score=it.score, warnings="; ".join(x for x in (warns, shared) if x) or None,
            note=(f"[ยาพ่วง] " if it.role == "addon" else "") + (body.note or "") or None,
        ))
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
    log.info("batch ok member=%s items=%d live_check=%s warnings=%d",
             body.member_id or "-", len(logs), live_check, sum(1 for e in logs if e.warnings))
    return {
        "count": len(logs), "live_check": live_check,
        "items": [
            {"id": e.id, "brand": e.brand, "quantity": it.quantity, "role": it.role, "remaining_stock": left}
            for e, it, left in zip(logs, body.items, remaining)
        ],
    }
