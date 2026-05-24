"""地方资金/专项债维度采集器。

核心逻辑：
- 抓取财政厅、中债网等列表页
- 命中 bond_keywords（产业相关基础设施而非产业名本身）
- 提取金额、地区
"""
from __future__ import annotations

from typing import Any

from app.collectors.base import BaseCollector, ProcessedSignal, RawItem
from app.collectors.listing import fetch_listing
from app.collectors.scoring import match_industry, relevance_label, relevance_score
from app.services.config_loader import load_dimensions_config
from app.services.llm import llm_service
from app.utils.signal import classify_signals
from app.utils.text import parse_amount_to_wan, truncate

_LLM_SCHEMA = (
    "results: 数组；每项 {id, is_relevant(bool), reason, fields: "
    "{bond_name, issuer, region, amount_wan(单位:万元), use_of_proceeds, project_name, industry_segments:[..]}}"
)


class LocalFundingCollector(BaseCollector):
    dimension = "local_funding"
    default_source_level = "省级"

    def fetch(self) -> list[RawItem]:
        cfg = load_dimensions_config()[self.dimension]
        keywords = self._all_bond_keywords()
        items: list[RawItem] = []
        for src in cfg.get("sources", []):
            if src.get("type") != "html_list":
                continue
            level = src.get("level", "省级")
            sub_items = fetch_listing(
                url=src["url"],
                source_name=src["name"],
                require_keywords=keywords,
                max_items=50,
            )
            for it in sub_items:
                it.extra["source_level"] = level
            items.extend(sub_items)
        return items

    def process(self, items: list[RawItem]) -> list[ProcessedSignal]:
        cfg = load_dimensions_config()[self.dimension]
        signal_terms = cfg["signals"]
        results: list[ProcessedSignal] = []

        # 批量 LLM 抽取
        llm_input = [
            {"id": str(i), "title": it.title, "snippet": it.snippet, "source": it.source_name}
            for i, it in enumerate(items)
        ]
        llm_results = self._llm_extract(llm_input)

        for i, item in enumerate(items):
            text = item.title + " " + item.snippet
            sig_cats, hits = classify_signals(text, signal_terms)
            ind, kw_hits = match_industry(text, self.industries, kw_field="bond_keywords")
            llm_info = llm_results[i] if i < len(llm_results) else {}
            if llm_info and not llm_info.get("is_relevant", True):
                continue
            if ind is None and not sig_cats:
                continue

            level = item.extra.get("source_level") or self.default_source_level
            score = relevance_score(
                signal_count=len(sig_cats),
                kw_hit_count=len(kw_hits),
                has_date=item.published_at is not None,
                source_level=level,
            )
            extracted = llm_info.get("fields", {}) if isinstance(llm_info, dict) else {}
            # 金额 fallback：LLM 未提取到 amount_wan 时，用正则解析先布
            if not extracted.get("amount_wan"):
                fallback_amount = parse_amount_to_wan(item.title + " " + (item.snippet or ""))
                if fallback_amount:
                    extracted["amount_wan"] = fallback_amount
            results.append(
                ProcessedSignal(
                    industry_code=ind.code if ind else None,
                    sub_type=sig_cats[0] if sig_cats else "special_bond_issue",
                    title=item.title,
                    summary=truncate(extracted.get("project_name") or item.snippet or item.title, 300),
                    source_name=item.source_name,
                    source_level=level,
                    region=extracted.get("region") or self._infer_region(item),
                    url=item.url,
                    published_at=item.published_at,
                    relevance_score=score,
                    relevance_label=relevance_label(score),
                    signals=sig_cats,
                    keyword_hits={"bond": kw_hits, **{k: v for k, v in hits.items()}},
                    extracted_data=extracted,
                )
            )
        return results

    def _all_bond_keywords(self) -> list[str]:
        kws: set[str] = set()
        for ind in self.industries:
            kws.update(ind.bond_keywords or [])
        for terms in load_dimensions_config()[self.dimension]["signals"].values():
            kws.update(terms)
        return [k for k in kws if k]

    def _infer_region(self, item: RawItem) -> str:
        for token in ["广东", "江苏", "浙江", "上海", "北京", "山东", "四川", "重庆", "湖北",
                      "湖南", "福建", "安徽", "陕西", "河南", "天津", "辽宁"]:
            if token in (item.source_name + item.title):
                return token
        return ""

    def _llm_extract(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not items or not llm_service.available:
            return [{"id": it["id"], "fields": {}, "is_relevant": True} for it in items]
        out: list[dict[str, Any]] = []
        for chunk_start in range(0, len(items), 8):
            chunk = items[chunk_start : chunk_start + 8]
            out.extend(
                llm_service.extract_batch(
                    dimension="地方资金/专项债",
                    items=chunk,
                    schema_hint=_LLM_SCHEMA,
                    industry_hint="；".join(ind.name for ind in self.industries),
                )
            )
        return out
