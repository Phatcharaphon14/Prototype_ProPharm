"""CW synchronisation use-cases: run a sync in the background and report its status."""
import json
import threading

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import cw_sync
from ..connection import SessionLocal
from ..cw_client import CwClient, cw_configured, flag
from ..exceptions import BadRequest, Conflict
from ..models import CwProduct, CwSyncRun


def _job(limit: int | None) -> None:
    client = CwClient()
    try:
        with SessionLocal() as s:
            cw_sync.run_sync(client, s, limit=limit)
    except Exception:  # สถานะ error ถูกบันทึกลง cw_sync_runs แล้ว
        pass
    finally:
        client.close()


def _start_background(limit: int | None) -> None:
    threading.Thread(target=_job, args=(limit,), daemon=True).start()


def autostart() -> None:
    """Called on server start: sync in the background when CW_SYNC_ON_START is on."""
    if flag("CW_SYNC_ON_START") and cw_configured() and not cw_sync._run_lock.locked():
        _start_background(None)


def start_sync(limit: int | None) -> dict:
    if not cw_configured():
        raise BadRequest("ยังไม่ได้ตั้งค่า CW_LICENSE_CODE / CW_SECURE_CODE / CW_USERNAME / CW_PASSWORD ใน backend/.env")
    if cw_sync._run_lock.locked():
        raise Conflict("กำลัง sync อยู่")
    _start_background(limit)
    return {"started": True}


def status(session: Session) -> dict:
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
