"""Application logging.

All logs go to stdout (captured by Vercel / any container runtime) in one readable line format:

    2026-12-09 15:40:02 INFO  app.request    rid=3f9a1c2b GET /api/recommend/search 200 1423ms
    2026-12-09 15:40:05 INFO  app.dispense   rid=77d0e5aa batch ok member=M002 items=2 live_check=ok

Configure with env vars: ``LOG_LEVEL`` (default INFO; use DEBUG for per-step detail) and
``LOG_JSON=1`` for one JSON object per line. Never log secrets or patient names/allergies — only ids and counts.
"""
import json
import logging
import os
import sys
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")

_PLAIN = "%(asctime)s %(levelname)-5s %(name)-14s rid=%(rid)s %(message)s"


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.rid = request_id.get()
        return True


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname,
            "logger": record.name, "rid": getattr(record, "rid", "-"), "msg": record.getMessage(),
        }
        if record.exc_info:
            out["exc"] = self.formatException(record.exc_info)
        return json.dumps(out, ensure_ascii=False)


def setup_logging() -> None:
    """Idempotent: safe to call on every import / cold start."""
    root = logging.getLogger("app")
    if getattr(root, "_configured", False):
        return
    level = os.environ.get("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_RequestIdFilter())
    handler.setFormatter(
        _JsonFormatter() if os.environ.get("LOG_JSON", "").strip().lower() in ("1", "true", "yes")
        else logging.Formatter(_PLAIN, datefmt="%Y-%m-%d %H:%M:%S")
    )
    root.handlers[:] = [handler]
    root.setLevel(level if level in logging.getLevelNamesMapping() else "INFO")
    root.propagate = False
    # uvicorn's own access log would duplicate the request log below
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    root._configured = True  # type: ignore[attr-defined]
    root.info("logging ready level=%s vercel=%s", logging.getLevelName(root.level), bool(os.environ.get("VERCEL")))
