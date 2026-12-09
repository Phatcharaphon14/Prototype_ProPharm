from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..connection import get_session
from ..schemas import BasketCheckIn, BatchDispenseIn, DispenseIn
from ..services import dispense as dispense_service
from ..services import recommend as recommend_service

router = APIRouter(prefix="/api", tags=["dispense"])


@router.post("/basket/check")
def basket_check(body: BasketCheckIn, session: Session = Depends(get_session)):
    return recommend_service.check_basket(session, body.member_id, [i.model_dump() for i in body.items], "cw")


@router.post("/dispense")
def dispense(body: DispenseIn, session: Session = Depends(get_session)):
    return dispense_service.dispense_one(session, body)


@router.post("/dispense/batch")
def dispense_batch(body: BatchDispenseIn, session: Session = Depends(get_session)):
    return dispense_service.dispense_batch(session, body)


@router.get("/dispense")
def dispense_list(limit: int = Query(100, ge=1, le=500), session: Session = Depends(get_session)):
    return dispense_service.list_log(session, limit)
