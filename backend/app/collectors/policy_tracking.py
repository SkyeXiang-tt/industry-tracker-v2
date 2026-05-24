"""政策追踪维度采集器（月度，每月1日11:00 cron: 0 11 1 * *）。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.collectors.base import BaseCollector, ProcessedSignal, RawItem
from app.collectors.listing import fetch_listing
from app.collectors.scoring import match_industry, relevance_label, relevance_score
from app.core.database import session_scope
from app.models.models import IndustrySuggestion
from app.services.config_loader import load_dimensions_config
from app.services.llm import llm_service
from app.utils.logging import logger
from app.utils.signal import classify_signals
from app.utils.text import truncate


class PolicyTrackingCollector(BaseCollector):
    dimension = "policy_tracking"
    default_source_level = "中央"

    def fetch(self) -> list[RawItem]:
        cfg = load_dimensions_config()[self.dimension]
        keywords = self._all_policy_keywords()
        items: list[RawItem] = []
        for src in cfg.get("sources", []):
            if src.get("type") != "html_list":
                continue
            level = src.get("level", "中央")
            sub_items = fetch_listing(
                url=src["url"],
                source_name=src["name"],
                require_keywords=keywords,
                max_items=40,
            )
            for it in sub_items:
                it.extra["source_level"] = level
            items.extend(sub_items)
        return items

    def process(self, items: list[RawItem]) -> list[ProcessedSignal]:
        cfg = load_dimensions_config()[self.dimension]
        signal_terms = cfg["signals"]
        results: list[ProcessedSignal] = []
        for item in items:
            text = item.title + " " + item.snippet
            sig_cats, hits = classify_signals(text, signal_terms)
            ind, kw_hits = match_industry(text, self.industries, kw_field="policy_keywords")
            if not sig_cats and not kw_hits:
                continue

            level = item.extra.get("source_level") or self.default_source_level
            score = relevance_score(
                signal_count=len(sig_cats),
                kw_hit_count=len(kw_hits),
                has_date=item.published_at is not None,
                source_level=level,
            )
            results.append(
                ProcessedSignal(
                    industry_code=ind.code if ind else None,
                    sub_type=sig_cats[0] if sig_cats else "industrial_policy",
                    title=item.title,
                    summary=truncate(item.snippet or item.title, 300),
                    source_name=item.source_name,
                    source_level=level,
                    region="全国",
                    url=item.url,
                    published_at=item.published_at,
                    relevance_score=score,
                    relevance_label=relevance_label(score),
                    signals=sig_cats,
                    keyword_hits={"policy": kw_hits, **{k: v for k, v in hits.items()}},
                    extracted_data={},
                )
            )
        return results

    # ---------- override run to add suggestion step ----------
    def run(
        self,
        *,
        trigger: str = "schedule",
        industry_codes: Optional[list[str]] = None,
    ) -> str:
        """执行采集，完成后额外调用 LLM 提取新兴产业建议。"""
        run_id = super().run(trigger=trigger, industry_codes=industry_codes)
        # 在主流程完成后，对高分信号做产业发现
        try:
            with session_scope() as session:
                self._load_industries(session, None)
                self._run_industry_suggestions(session)
        except Exception as exc:
            logger.warning(f"[{self.dimension}] 产业建议提取失败: {exc}")
        return run_id

    def _run_industry_suggestions(self, session: Session) -> None:
        """从最近采集的高分政策信号中发现新兴产业。"""
        from app.models.models import SignalRecord

        # 取最近一批高分政策信号
        recent_signals = (
            session.query(SignalRecord)
            .filter(
                SignalRecord.dimension == self.dimension,
                SignalRecord.relevance_score >= 60,
            )
            .order_by(SignalRecord.collected_at.desc())
            .limit(20)
            .all()
        )
        if not recent_signals:
            return
        items = [
            {"title": s.title, "snippet": s.summary or "", "url": s.url}
            for s in recent_signals
        ]
        count = self.suggest_new_industries(items, session)
        if count:
            logger.info(f"[{self.dimension}] 发现 {count} 条新产业建议")

    # ---------- LLM 新兴产业提取 ----------
    def _extract_new_industries(self, items: list[dict]) -> list[dict]:
        """从政策文本中提取可能的新兴产业。

        Args:
            items: 包含 title/snippet/url 的政策条目列表。

        Returns:
            提取结果列表，每个元素包含 industry_name, keywords, confidence。
        """
        if not llm_service.available:
            return []

        system_prompt = (
            '你是产业政策分析专家。分析以下政策文本，提取其中提到的要重点发展的新兴产业。\n'
            '仅提取明确提到“重点发展”“培育壮大”“战略性新兴产业”“未来产业”等表述所指向的产业。\n\n'
            '{"industries": [{"industry_name": "...", '
            '"keywords": [...], "confidence": 0.0-1.0}]}\n'
            '如果没有发现新兴产业，返回 {"industries": []}'
        )
        # 拼接政策文本
        text_parts = []
        for it in items:
            text_parts.append(f"标题：{it['title']}\n摘要：{it.get('snippet', '')}")
        user_content = "\n---\n".join(text_parts)

        result = llm_service.chat_json(
            system_prompt=system_prompt,
            user_content=user_content,
            temperature=0.1,
        )
        industries = result.get("industries", [])
        if not isinstance(industries, list):
            return []
        return [
            ind for ind in industries
            if isinstance(ind, dict) and ind.get("industry_name")
        ]

    def suggest_new_industries(self, items: list[dict], db_session: Session) -> int:
        """将发现的新产业写入 industry_suggestions 表。

        Args:
            items: 包含 title/snippet/url 的政策条目列表。
            db_session: 数据库会话。

        Returns:
            新增建议数量。
        """
        # 1. 调用 LLM 获取候选产业
        candidates = self._extract_new_industries(items)
        if not candidates:
            return 0

        # 2. 与已配置产业列表对比，过滤已存在的
        existing_names: set[str] = set()
        for ind in self.industries:
            existing_names.add(ind.name)
            existing_names.update(ind.aliases or [])

        # 也过滤已有的 pending/accepted 建议
        existing_suggestions = (
            db_session.query(IndustrySuggestion.industry_name)
            .filter(IndustrySuggestion.status.in_(["pending", "accepted"]))
            .all()
        )
        existing_names.update(s.industry_name for s in existing_suggestions)

        # 3. 写入 IndustrySuggestion 表
        new_count = 0
        for cand in candidates:
            name = cand["industry_name"].strip()
            if name in existing_names:
                continue
            # 取第一个 item 的 url 作为来源
            source_url = items[0].get("url", "") if items else ""
            db_session.add(
                IndustrySuggestion(
                    industry_name=name,
                    source_policy=items[0].get("title", "政策文件") if items else "政策文件",
                    policy_url=source_url,
                    keywords_extracted=cand.get("keywords", []),
                    confidence=float(cand.get("confidence", 0.5)),
                    status="pending",
                )
            )
            existing_names.add(name)  # 防止同批次重复
            new_count += 1

        return new_count

    # ---------- 辅助方法 ----------
    def _all_policy_keywords(self) -> list[str]:
        """汇总所有产业的政策关键词。"""
        kws: set[str] = set()
        for ind in self.industries:
            kws.update(ind.policy_keywords or [])
        for terms in load_dimensions_config()[self.dimension]["signals"].values():
            kws.update(terms)
        return [k for k in kws if k]
