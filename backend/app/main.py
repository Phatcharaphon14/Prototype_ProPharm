"""Application entry point: wires routers, error handling, request logging and the built frontend.
No business logic here."""
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .exceptions import DomainError
from .logging_config import request_id, setup_logging
from .routers import cw, dispense, members, recommend
from .services import cw as cw_service

setup_logging()
log = logging.getLogger("app.request")

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.getLogger("app.startup").info("server starting")
    cw_service.autostart()
    yield
    logging.getLogger("app.startup").info("server stopping")


app = FastAPI(title="ProPharm prototype", lifespan=lifespan)


@app.middleware("http")
async def request_log(request: Request, call_next):
    """One log line per API request: id, method, path, status, duration. Adds X-Request-ID to the response."""
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:8]
    token = request_id.set(rid)
    started = time.perf_counter()
    is_api = request.url.path.startswith("/api")
    try:
        response = await call_next(request)
    except Exception:
        ms = (time.perf_counter() - started) * 1000
        log.exception("%s %s 500 %.0fms unhandled error", request.method, request.url.path, ms)
        response = JSONResponse({"detail": "Internal server error", "request_id": rid}, status_code=500)
    else:
        ms = (time.perf_counter() - started) * 1000
        if is_api:
            level = logging.ERROR if response.status_code >= 500 else logging.WARNING if response.status_code >= 400 else logging.INFO
            log.log(level, "%s %s %d %.0fms", request.method, request.url.path, response.status_code, ms)
    response.headers["X-Request-ID"] = rid
    request_id.reset(token)
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    logging.getLogger("app.error").warning("%s %s -> %d %s", request.method, request.url.path, exc.status_code, exc)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


for _router in (members.router, recommend.router, dispense.router, cw.router):
    app.include_router(_router)

if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
