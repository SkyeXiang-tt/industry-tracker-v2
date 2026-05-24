"""Pydantic schemas（API 出入参）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class IndustryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    aliases: list[str] = []
    chain_segments: list[str] = []
    priority_regions: list[str] = []
    priority: str = "medium"
    enabled: bool = True


class CollectionRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: str
    dimension: str
    trigger: str
    status: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    record_count: int = 0
    new_count: int = 0
    error: Optional[str] = None
    stats: dict[str, Any] = {}


class SignalRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: str
    industry_code: Optional[str] = None
    dimension: str
    sub_type: Optional[str] = None
    title: str
    summary: Optional[str] = None
    source_name: Optional[str] = None
    source_level: Optional[str] = None
    region: Optional[str] = None
    url: str
    published_at: Optional[datetime] = None
    collected_at: datetime
    relevance_score: int
    relevance_label: str
    signals: list[str] = []
    extracted_data: dict[str, Any] = {}
    review_status: str = "待复核"


class TrendSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    industry_code: str
    dimension: str
    period: str
    period_type: str
    record_count: int
    high_relevance_count: int
    total_amount: float
    metrics: dict[str, Any] = {}
    summary: Optional[str] = None


class DashboardOverview(BaseModel):
    """看板首页：每个产业 × 每个维度的“信号灯”。"""

    industry_code: str
    industry_name: str
    dimension: str
    last_signal_at: Optional[datetime] = None
    last_30d_count: int = 0
    prev_30d_count: int = 0
    trend: str = "flat"  # up / down / flat
    high_relevance_count: int = 0
    light: str = "gray"  # green / yellow / gray
    latest_signals: list[SignalRecordOut] = []


class IndustryRadar(BaseModel):
    industry_code: str
    industry_name: str
    dimensions: dict[str, float]  # 维度 -> 强度（0-100）
    overall_score: float
    stage_label: str  # 萌芽期/导入期/成长期/成熟期
    updated_at: datetime
    stage_details: dict[str, Any] = {}  # 阶段判定依据：weighted_score / active_dimensions / details ...


class TriggerRunRequest(BaseModel):
    dimension: str
    industry_codes: Optional[list[str]] = None


class TriggerRunResponse(BaseModel):
    run_id: str
    dimension: str
    status: str
