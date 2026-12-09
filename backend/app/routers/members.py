from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import repository as repo
from ..connection import get_session
from ..exceptions import MemberNotFound

router = APIRouter(prefix="/api/members", tags=["members"])


@router.get("")
def members(session: Session = Depends(get_session)):
    return repo.list_members(session, with_history=False)


@router.get("/{member_id}")
def member_detail(member_id: str, session: Session = Depends(get_session)):
    m = repo.get_member(session, member_id)
    if not m:
        raise MemberNotFound()
    return m
