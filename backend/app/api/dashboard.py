"""仪表盘聚合 API。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.collectors.registry import COLLECTORS
from app.models.models import Industry, SignalRecord, TrendSnapshot
from app.models.schemas import DashboardOverview, IndustryRadar, SignalRecordOut, TrendSnapshotOut
from app.services.aggregation import compute_industry_stage

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _trend(curr: int, prev: int) -> str:
    if curr > prev * 1.1:
        return "up"
    if curr < prev * 0.9:
        return "down"
    return "flat"


def _light(total_count: int, high_relevance_count: int) -> str:
    """
    基于信号质量判定信号灯颜色。

    - green: 至少2条高相关度信号（表示维度有实质性进展）
    - yellow: 至少1条高相关度信号 或 总信号数>=8（有活跃度但质量待确认）
    - gray: 其他（无显著活动）
    """
    if high_relevance_count >= 2:
        return "green"
    elif high_relevance_count >= 1 or total_count >= 8:
        return "yellow"
    return "gray"


@router.get("/overview", response_model=list[DashboardOverview])
def overview(db: Session = Depends(get_db)):
    """每个产业 × 每个维度的最新信号灯。"""
    now = datetime.utcnow()
    win_30 = now - timedelta(days=30)
    win_60 = now - timedelta(days=60)

    industries = db.query(Industry).filter(Industry.enabled.is_(True)).all()
    dimensions = list(COLLECTORS.keys())
    out: list[DashboardOverview] = []

    for ind in industries:
        for dim in dimensions:
            base = db.query(SignalRecord).filter(
                SignalRecord.industry_id == ind.id,
                SignalRecord.dimension == dim,
                SignalRecord.is_archived.is_(False),
            )
            last_30 = base.filter(SignalRecord.collected_at >= win_30).count()
            prev_30 = base.filter(
                SignalRecord.collected_at < win_30,
                SignalRecord.collected_at >= win_60,
            ).count()
            high_cnt = base.filter(
                SignalRecord.collected_at >= win_30,
                SignalRecord.relevance_label == "高",
            ).count()
            last = base.order_by(desc(SignalRecord.collected_at)).first()
            latest = (
                base.filter(SignalRecord.collected_at >= win_30)
                .order_by(desc(SignalRecord.published_at), desc(SignalRecord.collected_at))
                .limit(5)
                .all()
            )
            out.append(
                DashboardOverview(
                    industry_code=ind.code,
                    industry_name=ind.name,
                    dimension=dim,
                    last_signal_at=last.collected_at if last else None,
                    last_30d_count=last_30,
                    prev_30d_count=prev_30,
                    trend=_trend(last_30, prev_30),
                    high_relevance_count=high_cnt,
                    light=_light(last_30, high_cnt),
                    latest_signals=[SignalRecordOut.model_validate(r) for r in latest],
                )
            )
    return out


@router.get("/trend", response_model=list[TrendSnapshotOut])
def trend(
    db: Session = Depends(get_db),
    industry_code: Optional[str] = None,
    dimension: Optional[str] = None,
    period_type: str = "month",
    limit: int = 12,
):
    q = db.query(TrendSnapshot).filter(TrendSnapshot.period_type == period_type)
    if industry_code:
        q = q.filter(TrendSnapshot.industry_code == industry_code)
    if dimension:
        q = q.filter(TrendSnapshot.dimension == dimension)
    rows = q.order_by(desc(TrendSnapshot.period)).limit(limit * 6).all()
    return rows


@router.get("/radar", response_model=list[IndustryRadar])
def radar(db: Session = Depends(get_db)):
    """产业雷达：5 维度强度 + 阶段标签（调用 compute_industry_stage 多级判定）。"""
    now = datetime.utcnow()
    win_90 = now - timedelta(days=90)

    industries = db.query(Industry).filter(Industry.enabled.is_(True)).all()
    dimensions = list(COLLECTORS.keys())
    out: list[IndustryRadar] = []

    # 计算各维度的全行业 90 天最大值，用于归一化
    per_dim_max: dict[str, int] = {}
    for dim in dimensions:
        rows = (
            db.query(SignalRecord.industry_id, func.count(SignalRecord.id))
            .filter(
                SignalRecord.dimension == dim,
                SignalRecord.collected_at >= win_90,
                SignalRecord.is_archived.is_(False),
            )
            .group_by(SignalRecord.industry_id)
            .all()
        )
        per_dim_max[dim] = max((c for _, c in rows), default=0) or 1

    for ind in industries:
        dim_scores: dict[str, float] = {}
        dimension_stats: dict[str, dict] = {}
        for dim in dimensions:
            base = db.query(SignalRecord).filter(
                SignalRecord.industry_id == ind.id,
                SignalRecord.dimension == dim,
                SignalRecord.collected_at >= win_90,
                SignalRecord.is_archived.is_(False),
            )
            cnt = base.with_entities(func.count(SignalRecord.id)).scalar() or 0
            high_cnt = (
                base.filter(SignalRecord.relevance_label == "高")
                .with_entities(func.count(SignalRecord.id))
                .scalar()
                or 0
            )
            # 聚合 extracted_data 中的金额字段（万元）
            total_amount_wan = 0.0
            for rec in base.all():
                data = rec.extracted_data or {}
                for key in ("amount_wan", "amount", "total_amount"):
                    v = data.get(key)
                    if isinstance(v, (int, float)):
                        total_amount_wan += float(v)
                        break
            dim_scores[dim] = round(min(100.0, cnt * 100.0 / per_dim_max[dim]), 1)
            dimension_stats[dim] = {
                "count": int(cnt),
                "high_count": int(high_cnt),
                "total_amount_wan": total_amount_wan,
            }

        overall = round(sum(dim_scores.values()) / len(dim_scores), 1) if dim_scores else 0.0

        # 依赖多维指标判定产业阶段
        stage_info = compute_industry_stage(dimension_stats=dimension_stats)
        stage = stage_info["stage"]

        out.append(
            IndustryRadar(
                industry_code=ind.code,
                industry_name=ind.name,
                dimensions=dim_scores,
                overall_score=overall,
                stage_label=stage,
                updated_at=now,
                stage_details={
                    "weighted_score": stage_info["weighted_score"],
                    "total_amount_wan": stage_info["total_amount_wan"],
                    "active_dimensions": stage_info["active_dimensions"],
                    **stage_info["details"],
                },
            )
        )
    return out


@router.get("/amount-summary")
def amount_summary(db: Session = Depends(get_db)) -> dict:
    """各产业各维度的资金总额汇总。

    从 SignalRecord.extracted_data 提取 amount_wan / amount / total_amount（优先级依次），
    按 industry_code × dimension 聚合求和。返回格式：
        {"industries": [{"code": str, "name": str,
            "dimensions": {dim: amount_wan, ...}, "total": amount_wan}]}
    金额单位统一为万元。
    """
    industries = db.query(Industry).filter(Industry.enabled.is_(True)).all()
    dimensions = list(COLLECTORS.keys())

    industry_payload: list[dict] = []
    for ind in industries:
        dim_amounts: dict[str, float] = {dim: 0.0 for dim in dimensions}
        records = (
            db.query(SignalRecord)
            .filter(
                SignalRecord.industry_id == ind.id,
                SignalRecord.is_archived.is_(False),
            )
            .all()
        )
        for rec in records:
            data = rec.extracted_data or {}
            amount: float = 0.0
            for key in ("amount_wan", "amount", "total_amount"):
                v = data.get(key)
                if isinstance(v, (int, float)):
                    amount = float(v)
                    break
            if amount and rec.dimension in dim_amounts:
                dim_amounts[rec.dimension] += amount

        total = round(sum(dim_amounts.values()), 2)
        industry_payload.append(
            {
                "code": ind.code,
                "name": ind.name,
                "dimensions": {k: round(v, 2) for k, v in dim_amounts.items()},
                "total": total,
            }
        )

    return {"industries": industry_payload}
