from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..connection import get_session
from ..services import cw as cw_service

router = APIRouter(prefix="/api/cw", tags=["cw"])


@router.post("/sync", status_code=202)
def start_sync(limit: int | None = Query(None, ge=1, le=100000)):
    """เริ่ม sync จาก CW เป็นงานเบื้องหลัง (ดูความคืบหน้าที่ /api/cw/status)"""
    return cw_service.start_sync(limit)


@router.get("/status")
def status(session: Session = Depends(get_session)):
    return cw_service.status(session)
