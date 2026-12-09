"""Application entry point: wires routers, error handling and the built frontend. No business logic here."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .exceptions import DomainError
from .routers import cw, dispense, members, recommend
from .services import cw as cw_service

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cw_service.autostart()
    yield


app = FastAPI(title="ProPharm prototype", lifespan=lifespan)


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


for _router in (members.router, recommend.router, dispense.router, cw.router):
    app.include_router(_router)

if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
