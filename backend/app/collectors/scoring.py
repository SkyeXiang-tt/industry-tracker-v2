"""产业关键词匹配 / 评分公共逻辑。"""
from __future__ import annotations

from typing import Iterable

from app.models.models import Industry
from app.utils.signal import hits_for_terms

# --------------- 维度权重常量 ---------------
DIMENSION_WEIGHTS: dict[str, float] = {
    "national_funding": 0.30,
    "pilot": 0.25,
    "local_funding": 0.20,
    "pe_financing": 0.20,
    "policy_tracking": 0.05,
}


def match_industry(text: str, industries: Iterable[Industry], *, kw_field: str) -> tuple[Industry | None, list[str]]:
    """根据关键词字段匹配产业（命中关键词最多者胜出）。

    kw_field: 'pilot_keywords' / 'bond_keywords' / 'pe_keywords' /
              'funding_keywords' / 'policy_keywords'
    """
    best: tuple[Industry | None, list[str]] = (None, [])
    for ind in industries:
        keywords = list(getattr(ind, kw_field) or []) + list(ind.aliases or []) + [ind.name]
        hits = hits_for_terms(text, keywords)
        if len(hits) > len(best[1]):
            best = (ind, hits)
    return best


def relevance_score(*, signal_count: int, kw_hit_count: int, has_date: bool, source_level: str | None) -> int:
    """基础相关性评分（0-100）。

    基于信号数量、关键词命中数、是否有明确日期以及来源级别计算。
    """
    score = 0
    score += min(40, signal_count * 15)
    score += min(30, kw_hit_count * 6)
    if has_date:
        score += 15
    if source_level in {"中央", "部委"}:
        score += 25
    elif source_level == "省级":
        score += 18
    elif source_level == "市级":
        score += 12
    elif source_level == "数据库":
        score += 15
    elif source_level == "媒体":
        score += 8
    return min(score, 100)


def age_decay(days_old: int) -> float:
    """时效衰减因子：半年（180天）线性衰减到 50%，之后保持 50%。"""
    return max(0.5, 1.0 - days_old / 180.0)


def weighted_relevance_score(
    *,
    signal_count: int,
    kw_hit_count: int,
    has_date: bool,
    source_level: str | None,
    dimension: str,
    days_old: int = 0,
) -> int:
    """在基础评分上叠加维度权重和时效衰减。

    Args:
        signal_count: 信号数量。
        kw_hit_count: 关键词命中数。
        has_date: 内容是否包含明确日期。
        source_level: 来源级别（中央/部委/省级/市级/数据库/媒体）。
        dimension: 维度名称，用于查询对应权重。
        days_old: 内容距今天数，用于时效衰减。

    Returns:
        加权后的评分（0-100）。
    """
    base = relevance_score(
        signal_count=signal_count,
        kw_hit_count=kw_hit_count,
        has_date=has_date,
        source_level=source_level,
    )
    dim_weight = DIMENSION_WEIGHTS.get(dimension, 0.15)
    decay = age_decay(days_old)
    # 维度权重用于聚合场景，此处保持base分 * decay
    return min(100, int(base * decay))


def relevance_label(score: int) -> str:
    """根据评分返回相关性标签：高 / 中 / 低。"""
    if score >= 60:
        return "高"
    if score >= 35:
        return "中"
    return "低"
