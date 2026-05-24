"""趋势聚合服务：按月生成 trend_snapshots。"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.collectors.scoring import DIMENSION_WEIGHTS
from app.models.models import Industry, SignalRecord, TrendSnapshot
from app.utils.logging import logger


def _period_key(dt: datetime, period_type: str) -> str:
    if period_type == "week":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    return dt.strftime("%Y-%m")


def aggregate_snapshots(session: Session, *, period_type: str = "month") -> int:
    """重算最近 12 个月（或周）的快照。"""
    cutoff = datetime.utcnow() - timedelta(days=400 if period_type == "month" else 120)
    rows: Iterable[SignalRecord] = session.execute(
        select(SignalRecord).where(SignalRecord.collected_at >= cutoff)
    ).scalars()

    bucket: dict[tuple[str, str, str], list[SignalRecord]] = defaultdict(list)
    for r in rows:
        if not r.industry_code:
            continue
        when = r.published_at or r.collected_at
        period = _period_key(when, period_type)
        bucket[(r.industry_code, r.dimension, period)].append(r)

    industries = {ind.code: ind for ind in session.query(Industry).all()}
    written = 0
    for (industry_code, dimension, period), records in bucket.items():
        ind = industries.get(industry_code)
        if ind is None:
            continue
        record_count = len(records)
        high = sum(1 for r in records if r.relevance_label == "高")
        total_amount = 0.0
        for r in records:
            data = r.extracted_data or {}
            for key in ("amount_wan", "amount", "total_amount"):
                v = data.get(key)
                if isinstance(v, (int, float)):
                    total_amount += float(v)
                    break
        existing = (
            session.query(TrendSnapshot)
            .filter_by(industry_id=ind.id, dimension=dimension, period=period)
            .one_or_none()
        )
        if existing is None:
            existing = TrendSnapshot(
                industry_id=ind.id,
                industry_code=industry_code,
                dimension=dimension,
                period=period,
                period_type=period_type,
            )
            session.add(existing)
        existing.record_count = record_count
        existing.high_relevance_count = high
        existing.total_amount = total_amount
        existing.metrics = {"avg_score": sum(r.relevance_score for r in records) / record_count}
        written += 1
    logger.info(f"trend_snapshot: 写入 {written} 条 ({period_type})")
    return written


def compute_industry_stage(
    *,
    dimension_stats: dict[str, dict],
    total_amount_wan: float = 0.0,
) -> dict:
    """基于多维指标判定产业发展阶段。

    阶段定义：
    - 萌芽期：政策初提及，融资事件<5起，无试点，总资金<10000万(1亿)
    - 导入期：国家资金>10000万(1亿) 或 试点信号>=3 或 融资事件>=10
    - 成长期：国家资金>100000万(10亿) + 试点>=5 + PE融资持续 + 专项债涌入
    - 成熟期：四维度均有持续信号 + 总资金>500000万(50亿)

    Args:
        dimension_stats: 各维度统计 {dimension: {"count": int, "high_count": int,
            "total_amount_wan": float}}。
        total_amount_wan: 全产业资金总额（万元）。若为 0 则由各维度金额累加得出。

    Returns:
        包含 stage / weighted_score / total_amount_wan / active_dimensions / details
        的字典，供前端及上层服务展示判定依据。
    """
    # 获取各维度数据（缺省值兜底）
    nf = dimension_stats.get("national_funding", {"count": 0, "high_count": 0, "total_amount_wan": 0})
    pilot = dimension_stats.get("pilot", {"count": 0, "high_count": 0, "total_amount_wan": 0})
    lf = dimension_stats.get("local_funding", {"count": 0, "high_count": 0, "total_amount_wan": 0})
    pe = dimension_stats.get("pe_financing", {"count": 0, "high_count": 0, "total_amount_wan": 0})
    policy = dimension_stats.get("policy_tracking", {"count": 0, "high_count": 0, "total_amount_wan": 0})

    # 计算加权总分
    weighted_score = (
        nf.get("count", 0) * DIMENSION_WEIGHTS["national_funding"]
        + pilot.get("count", 0) * DIMENSION_WEIGHTS["pilot"]
        + lf.get("count", 0) * DIMENSION_WEIGHTS["local_funding"]
        + pe.get("count", 0) * DIMENSION_WEIGHTS["pe_financing"]
        + policy.get("count", 0) * DIMENSION_WEIGHTS["policy_tracking"]
    )

    # 关键指标
    nf_amount = nf.get("total_amount_wan", 0) or 0
    lf_amount = lf.get("total_amount_wan", 0) or 0
    pe_amount = pe.get("total_amount_wan", 0) or 0
    pilot_count = pilot.get("count", 0)
    pe_count = pe.get("count", 0)
    total = total_amount_wan or (nf_amount + lf_amount + pe_amount)

    # 多维度计数（有多少个维度有信号）
    active_dimensions = sum(1 for d in (nf, pilot, lf, pe, policy) if d.get("count", 0) > 0)

    # 阶段判定（自高到低短路命中）
    if total >= 500000 and active_dimensions >= 4:
        stage = "成熟期"
    elif nf_amount >= 100000 and pilot_count >= 5 and pe_count >= 10 and lf_amount > 0:
        stage = "成长期"
    elif nf_amount >= 10000 or pilot_count >= 3 or pe_count >= 10:
        stage = "导入期"
    elif active_dimensions > 0:
        stage = "萌芽期"
    else:
        stage = "未观测"

    return {
        "stage": stage,
        "weighted_score": round(weighted_score, 2),
        "total_amount_wan": total,
        "active_dimensions": active_dimensions,
        "details": {
            "national_funding_amount": nf_amount,
            "local_funding_amount": lf_amount,
            "pilot_count": pilot_count,
            "pe_count": pe_count,
        },
    }
