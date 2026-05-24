"""采集器抽象基类与公共能力。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.database import session_scope
from app.models.models import CollectionRun, Industry, SignalRecord
from app.utils.logging import logger
from app.utils.text import domain_of, now_stamp, stable_id


@dataclass
class RawItem:
    """采集器从数据源获取的原始候选条目。"""

    title: str
    url: str
    source_name: str
    published_at: Optional[datetime] = None
    snippet: str = ""
    body_text: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def domain(self) -> str:
        return domain_of(self.url)


@dataclass
class ProcessedSignal:
    """经过分类、提取后的最终信号记录。"""

    industry_code: Optional[str]
    sub_type: Optional[str]
    title: str
    summary: str
    source_name: str
    source_level: Optional[str]
    region: Optional[str]
    url: str
    published_at: Optional[datetime]
    relevance_score: int
    relevance_label: str
    signals: list[str]
    keyword_hits: dict[str, list[str]]
    extracted_data: dict[str, Any]


class BaseCollector(ABC):
    """所有维度采集器的基类。子类只需实现 fetch / process。"""

    dimension: str = "base"
    default_source_level: str = "媒体"

    def __init__(self) -> None:
        self.industries: list[Industry] = []

    # ---------- 主流程 ----------
    def run(
        self,
        *,
        trigger: str = "schedule",
        industry_codes: Optional[list[str]] = None,
    ) -> str:
        run_id = f"RUN-{self.dimension}-{now_stamp()}"
        started = datetime.utcnow()
        logger.info(f"[{self.dimension}] 启动采集 run_id={run_id}")
        with session_scope() as session:
            self._load_industries(session, industry_codes)
            run = CollectionRun(
                run_id=run_id,
                dimension=self.dimension,
                trigger=trigger,
                status="running",
                started_at=started,
            )
            session.add(run)
            session.flush()

            try:
                raw_items = list(self.fetch())
                logger.info(f"[{self.dimension}] fetch 完成，候选 {len(raw_items)} 条")
                processed = list(self.process(raw_items))
                logger.info(f"[{self.dimension}] process 完成，命中 {len(processed)} 条")
                new_count = self._persist(session, run.id, processed)
                run.record_count = len(processed)
                run.new_count = new_count
                run.status = "success"
                run.stats = {"raw_count": len(raw_items), "processed_count": len(processed)}
            except Exception as exc:
                logger.exception(f"[{self.dimension}] 采集失败")
                run.status = "failed"
                run.error = str(exc)[:2000]
            finally:
                run.finished_at = datetime.utcnow()
                run.duration_ms = int((run.finished_at - started).total_seconds() * 1000)
        return run_id

    # ---------- 子类实现 ----------
    @abstractmethod
    def fetch(self) -> list[RawItem]:
        """从数据源拉取原始候选。"""

    @abstractmethod
    def process(self, items: list[RawItem]) -> list[ProcessedSignal]:
        """分类、过滤、字段抽取。"""

    # ---------- 公共助手 ----------
    def _load_industries(self, session: Session, industry_codes: Optional[list[str]]) -> None:
        q = session.query(Industry).filter_by(enabled=True)
        if industry_codes:
            q = q.filter(Industry.code.in_(industry_codes))
        self.industries = list(q.all())

    def _persist(self, session: Session, run_pk: int, signals: list[ProcessedSignal]) -> int:
        new_count = 0
        industries_by_code = {ind.code: ind for ind in self.industries}
        for sig in signals:
            record_id = stable_id(sig.url, self.dimension, sig.industry_code or "")
            existing = session.query(SignalRecord).filter_by(record_id=record_id).one_or_none()
            if existing:
                # 已存在则跳过（去重）
                continue
            ind = industries_by_code.get(sig.industry_code) if sig.industry_code else None
            session.add(
                SignalRecord(
                    record_id=record_id,
                    run_pk=run_pk,
                    industry_id=ind.id if ind else None,
                    industry_code=sig.industry_code,
                    dimension=self.dimension,
                    sub_type=sig.sub_type,
                    title=sig.title[:500],
                    summary=sig.summary,
                    source_name=sig.source_name,
                    source_domain=domain_of(sig.url),
                    source_level=sig.source_level or self.default_source_level,
                    region=sig.region,
                    url=sig.url[:1024],
                    published_at=sig.published_at,
                    relevance_score=sig.relevance_score,
                    relevance_label=sig.relevance_label,
                    signals=sig.signals,
                    keyword_hits=sig.keyword_hits,
                    extracted_data=sig.extracted_data,
                )
            )
            new_count += 1
        return new_count
