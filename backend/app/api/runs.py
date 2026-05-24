"""采集运行管理 API。"""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.collectors.registry import COLLECTORS, get_collector
from app.models.models import CollectionRun
from app.models.schemas import CollectionRunOut, TriggerRunRequest, TriggerRunResponse
from app.utils.logging import logger

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", response_model=list[CollectionRunOut])
def list_runs(db: Session = Depends(get_db), dimension: str | None = None, limit: int = 30):
    q = db.query(CollectionRun)
    if dimension:
        q = q.filter(CollectionRun.dimension == dimension)
    return q.order_by(desc(CollectionRun.started_at)).limit(limit).all()


@router.get("/dimensions")
def list_dimensions():
    return {"dimensions": list(COLLECTORS.keys())}


def _run_collector_bg(dimension: str, industry_codes: list[str] | None):
    try:
        collector = get_collector(dimension)
        collector.run(trigger="manual", industry_codes=industry_codes)
    except Exception as e:  # noqa: BLE001
        logger.exception(f"manual run failed: {dimension} -> {e}")


@router.post("/trigger", response_model=TriggerRunResponse)
def trigger_run(payload: TriggerRunRequest, background: BackgroundTasks):
    if payload.dimension not in COLLECTORS:
        raise HTTPException(400, f"unknown dimension: {payload.dimension}")
    background.add_task(_run_collector_bg, payload.dimension, payload.industry_codes)
    return TriggerRunResponse(run_id="pending", dimension=payload.dimension, status="queued")
