from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import recommendation as logic
from .. import repository as repo
from ..connection import get_session
from ..services import recommend as service
from .deps import require_mode, split_ids

router = APIRouter(prefix="/api", tags=["recommend"])


@router.get("/suggest")
def suggest(source: str = Query("cw", pattern="^(main|cw)$"), session: Session = Depends(get_session)):
    return repo.suggest_items(session, source)  # [{name, kind}] kind = generic|alias|type|group|brand


@router.get("/modes")
def modes():
    return {k: v["name"] for k, v in logic.MODES.items()}


@router.get("/search")
def search(q: str = Query(min_length=1), session: Session = Depends(get_session)):
    return repo.search(session, q)


@router.get("/recommend/search")
def recommend_search(
    q: str = Query("", max_length=100), member_id: str | None = None,
    mode: str = "profit", basket: str = "", source: str = Query("cw", pattern="^(main|cw)$"),
    w_expiry: int | None = Query(None, ge=0, le=100, description="สัดส่วน % วันหมดอายุของโหมดผสมคะแนน (Option 1); ที่เหลือไปที่กำไรหรือราคา"),
    session: Session = Depends(get_session),
):
    require_mode(mode)
    if not q.strip():
        raise HTTPException(422, "ต้องพิมพ์ชื่อยาอย่างน้อยหนึ่งอย่าง")
    return service.recommend_by_search(session, q, member_id or None, mode, split_ids(basket, 30), source, w_expiry)


@router.get("/pairs")
def pair_suggestions(
    basket: str = "", member_id: str | None = None, mode: str = "profit",
    w_expiry: int | None = Query(None, ge=0, le=100, description="สัดส่วน % วันหมดอายุของโหมดผสมคะแนน (Option 1); ที่เหลือไปที่กำไรหรือราคา"),
    session: Session = Depends(get_session),
):
    """ยาคู่ของยาที่อยู่ในตะกร้า (ตารางจับคู่ยาของเภสัช)"""
    require_mode(mode)
    return service.pair_suggestions(session, member_id or None, mode, split_ids(basket, 30), expiry_pct=w_expiry)


@router.get("/recommend")
def recommend(
    ingredient_id: str,
    member_id: str | None = None,
    mode: str = "profit",
    window: str = Query("all", pattern="^(all|3|6|9)$"),
    form: str = Query("all", pattern="^(all|solid|liquid|other)$"),
    exclude_product_id: str | None = None,
    basket: str | None = Query(None, description="รหัสสินค้าที่เลือกไว้ในตะกร้า คั่นด้วยคอมมา (ไม่ถูกเสนอซ้ำ)"),
    w_expiry: int | None = Query(None, ge=0, le=100, description="สัดส่วน % วันหมดอายุของโหมดผสมคะแนน (Option 1); ที่เหลือไปที่กำไรหรือราคา"),
    session: Session = Depends(get_session),
):
    require_mode(mode, 400, "mode ไม่ถูกต้อง")
    return service.recommend(session, ingredient_id, member_id, mode, window, form, exclude_product_id, split_ids(basket), w_expiry)
