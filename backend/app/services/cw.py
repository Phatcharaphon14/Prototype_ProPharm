"""CW synchronisation use-cases: run a sync in the background and report its status."""
import hmac
import json
import logging
import os
import threading
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import cw_sync
from ..connection import SessionLocal
from ..cw_client import CwClient, cw_configured, flag
from ..exceptions import BadRequest, Conflict, Unauthorized
from ..models import CwProduct, CwSyncRun

log = logging.getLogger("app.cw")


def _sync_now(limit: int | None, trigger: str) -> None:
    """Run a full sync and log start / result / failure. Raises on failure (status is saved in cw_sync_runs)."""
    log.info("sync start trigger=%s limit=%s", trigger, limit)
    started = time.perf_counter()
    client = CwClient()
    try:
        with SessionLocal() as s:
            run = cw_sync.run_sync(client, s, limit=limit)
        log.info("sync done trigger=%s %.1fs stats=%s", trigger, time.perf_counter() - started, run.stats)
    except Exception as e:
        log.error("sync failed trigger=%s after %.1fs: %s", trigger, time.perf_counter() - started, e, exc_info=True)
        raise
    finally:
        client.close()


def _job(limit: int | None) -> None:
    try:
        _sync_now(limit, "background")
    except Exception:  # สถานะ error ถูกบันทึกลง cw_sync_runs แล้ว และ log ไว้ใน _sync_now
        pass


def _start_background(limit: int | None) -> None:
    threading.Thread(target=_job, args=(limit,), daemon=True).start()


def autostart() -> None:
    """Called on server start: sync in the background when CW_SYNC_ON_START is on."""
    if os.environ.get("VERCEL"):  # serverless: background threads are frozen after the response; use /api/cw/cron
        return
    if flag("CW_SYNC_ON_START") and cw_configured() and not cw_sync._run_lock.locked():
        _start_background(None)


def start_sync(limit: int | None) -> dict:
    if not cw_configured():
        raise BadRequest("ยังไม่ได้ตั้งค่า CW_LICENSE_CODE / CW_SECURE_CODE / CW_USERNAME / CW_PASSWORD ใน backend/.env")
    if cw_sync._run_lock.locked():
        raise Conflict("กำลัง sync อยู่")
    log.info("sync requested via API limit=%s", limit)
    _start_background(limit)
    return {"started": True}


def run_scheduled(authorization: str | None) -> dict:
    """Synchronous sync for a scheduler (Vercel Cron). Requires ``Authorization: Bearer $CRON_SECRET``."""
    secret = os.environ.get("CRON_SECRET")
    if not secret or not hmac.compare_digest(authorization or "", f"Bearer {secret}"):
        log.warning("cron rejected: %s", "CRON_SECRET not set" if not secret else "bad token")
        raise Unauthorized("unauthorized")
    if not cw_configured():
        raise BadRequest("ยังไม่ได้ตั้งค่า CW ใน Environment Variables")
    if cw_sync._run_lock.locked():
        raise Conflict("กำลัง sync อยู่")
    _sync_now(None, "cron")
    return {"synced": True}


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
