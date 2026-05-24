"""FastAPI 主入口。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import dashboard, industries, runs, signals
from app.core.config import settings
from app.core.database import init_db, session_scope
from app.services.config_loader import sync_industries_to_db
from app.services.scheduler import start_scheduler, stop_scheduler
from app.utils.logging import logger, setup_logger


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    setup_logger()
    logger.info(f"[startup] env={settings.APP_ENV}")
    init_db()
    with session_scope() as s:
        sync_industries_to_db(s)
    if settings.APP_ENV != "test":
        start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
        logger.info("[shutdown] done")


app = FastAPI(
    title="Industry Tracker v2",
    description="基于国家政策的产业机会跟踪平台",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(industries.router, prefix="/api")
app.include_router(signals.router, prefix="/api")
app.include_router(runs.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "env": settings.APP_ENV}
