from fastapi import HTTPException

from .. import recommendation as logic


def require_mode(mode: str, status: int = 422, message: str = "โหมดไม่ถูกต้อง") -> str:
    if mode not in logic.MODES:
        raise HTTPException(status, message)
    return mode


def split_ids(csv: str | None, limit: int | None = None) -> list[str]:
    ids = [b for b in (csv or "").split(",") if b]
    return ids[:limit] if limit else ids
