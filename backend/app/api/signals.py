"""信号记录查询 API。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.models import SignalRecord
from app.models.schemas import SignalRecordOut

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("", response_model=list[SignalRecordOut])
def list_signals(
    db: Session = Depends(get_db),
    industry_code: Optional[str] = None,
    dimension: Optional[str] = None,
    relevance_label: Optional[str] = None,
    region: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(50, le=500),
    offset: int = 0,
):
    q = db.query(SignalRecord).filter(SignalRecord.is_archived.is_(False))
    if industry_code:
        q = q.filter(SignalRecord.industry_code == industry_code)
    if dimension:
        q = q.filter(SignalRecord.dimension == dimension)
    if relevance_label:
        q = q.filter(SignalRecord.relevance_label == relevance_label)
    if region:
        q = q.filter(SignalRecord.region == region)
    if start_date:
        q = q.filter(SignalRecord.collected_at >= start_date)
    if end_date:
        q = q.filter(SignalRecord.collected_at <= end_date)
    q = q.order_by(desc(SignalRecord.published_at), desc(SignalRecord.collected_at))
    return q.offset(offset).limit(limit).all()


@router.get("/{record_id}", response_model=SignalRecordOut)
def get_signal(record_id: str, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    rec = db.query(SignalRecord).filter(SignalRecord.record_id == record_id).one_or_none()
    if rec is None:
        raise HTTPException(404, "signal not found")
    return rec
