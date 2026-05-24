"""采集器注册表。"""
from __future__ import annotations

from app.collectors.base import BaseCollector
from app.collectors.local_funding import LocalFundingCollector
from app.collectors.national_funding import NationalFundingCollector
from app.collectors.pe_financing import PEFinancingCollector
from app.collectors.pilot import PilotCollector
from app.collectors.policy_tracking import PolicyTrackingCollector

COLLECTORS: dict[str, type[BaseCollector]] = {
    NationalFundingCollector.dimension: NationalFundingCollector,
    PilotCollector.dimension: PilotCollector,
    LocalFundingCollector.dimension: LocalFundingCollector,
    PEFinancingCollector.dimension: PEFinancingCollector,
    PolicyTrackingCollector.dimension: PolicyTrackingCollector,
}


def get_collector(dimension: str) -> BaseCollector:
    cls = COLLECTORS.get(dimension)
    if cls is None:
        raise ValueError(f"未知维度：{dimension}")
    return cls()


__all__ = ["COLLECTORS", "get_collector"]
