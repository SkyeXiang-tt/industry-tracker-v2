"""ORM 模型：行业 / 采集运行 / 信号记录 / 趋势快照。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Industry(Base):
    __tablename__ = "industries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    chain_segments: Mapped[list[str]] = mapped_column(JSON, default=list)
    priority_regions: Mapped[list[str]] = mapped_column(JSON, default=list)
    pilot_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    bond_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    pe_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    funding_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    policy_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    priority: Mapped[str] = mapped_column(String(16), default="medium")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    signals: Mapped[list["SignalRecord"]] = relationship(back_populates="industry")
    snapshots: Mapped[list["TrendSnapshot"]] = relationship(back_populates="industry")


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    dimension: Mapped[str] = mapped_column(String(32), index=True)  # national_funding/pilot/local_funding/pe_financing/policy_tracking
    trigger: Mapped[str] = mapped_column(String(16), default="schedule")  # schedule/manual/triggered
    status: Mapped[str] = mapped_column(String(16), default="running")  # running/success/failed/partial
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, default=None)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    new_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, default=None)
    stats: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    signals: Mapped[list["SignalRecord"]] = relationship(back_populates="run")


class SignalRecord(Base):
    __tablename__ = "signal_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    run_pk: Mapped[Optional[int]] = mapped_column(ForeignKey("collection_runs.id"), index=True)
    industry_id: Mapped[Optional[int]] = mapped_column(ForeignKey("industries.id"), index=True)
    industry_code: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    dimension: Mapped[str] = mapped_column(String(32), index=True)
    sub_type: Mapped[Optional[str]] = mapped_column(String(64), index=True)  # 如 special_bond/central_pilot/series_a
    title: Mapped[str] = mapped_column(String(512))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    source_name: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    source_domain: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    source_level: Mapped[Optional[str]] = mapped_column(String(32))  # 中央/部委/省级/市级/媒体/数据库
    region: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    url: Mapped[str] = mapped_column(String(1024))
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    relevance_score: Mapped[int] = mapped_column(Integer, default=0)
    relevance_label: Mapped[str] = mapped_column(String(8), default="低")
    signals: Mapped[list[str]] = mapped_column(JSON, default=list)
    keyword_hits: Mapped[dict[str, list[str]]] = mapped_column(JSON, default=dict)
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    review_status: Mapped[str] = mapped_column(String(16), default="待复核")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)

    run: Mapped[Optional[CollectionRun]] = relationship(back_populates="signals")
    industry: Mapped[Optional[Industry]] = relationship(back_populates="signals")

    __table_args__ = (
        Index("ix_signal_industry_dim_pub", "industry_id", "dimension", "published_at"),
        Index("ix_signal_dim_collected", "dimension", "collected_at"),
    )


class TrendSnapshot(Base):
    """月度/周度聚合快照，用于看板趋势线与“是否持续增多”分析。"""

    __tablename__ = "trend_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    industry_id: Mapped[int] = mapped_column(ForeignKey("industries.id"), index=True)
    industry_code: Mapped[str] = mapped_column(String(64), index=True)
    dimension: Mapped[str] = mapped_column(String(32), index=True)
    period: Mapped[str] = mapped_column(String(16), index=True)  # YYYY-MM 或 YYYY-Wxx
    period_type: Mapped[str] = mapped_column(String(8), default="month")  # month/week
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    high_relevance_count: Mapped[int] = mapped_column(Integer, default=0)
    total_amount: Mapped[float] = mapped_column(Float, default=0.0)  # 单位：万元（资金/融资/专项债）
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    industry: Mapped[Industry] = relationship(back_populates="snapshots")

    __table_args__ = (
        UniqueConstraint("industry_id", "dimension", "period", name="uq_trend_industry_dim_period"),
    )


class IndustrySuggestion(Base):
    """政策分析发现的新兴产业建议。"""

    __tablename__ = "industry_suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    industry_name: Mapped[str] = mapped_column(String(128), nullable=False)  # 产业名称
    source_policy: Mapped[str] = mapped_column(String(512), nullable=False)  # 来源政策文件
    policy_url: Mapped[str] = mapped_column(String(1024), default="")  # 政策链接
    keywords_extracted: Mapped[list[str]] = mapped_column(JSON, default=list)  # LLM提取的关键词
    confidence: Mapped[float] = mapped_column(Float, default=0.0)  # 置信度 0-1
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending/accepted/rejected
    suggested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)


__all__ = ["Industry", "CollectionRun", "SignalRecord", "TrendSnapshot", "IndustrySuggestion"]
