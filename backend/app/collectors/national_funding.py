"""国家资金投入维度采集器（财政部 / 发改委 / 工信部）。"""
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
    "{policy_name, issuer, amount(单位:亿元/万元), industries: [..], regions: [..], notes}}"
)


class NationalFundingCollector(BaseCollector):
    dimension = "national_funding"
    default_source_level = "中央"

    def fetch(self) -> list[RawItem]:
        cfg = load_dimensions_config()[self.dimension]
        keywords = self._collect_keywords()
        items: list[RawItem] = []
        for src in cfg.get("sources", []):
            if src.get("type") != "html_list":
                continue
            items.extend(
                fetch_listing(
                    url=src["url"],
                    source_name=src["name"],
                    require_keywords=keywords,
                    max_items=40,
                )
            )
        return items

    def process(self, items: list[RawItem]) -> list[ProcessedSignal]:
        cfg = load_dimensions_config()[self.dimension]
        signal_terms = cfg["signals"]
        results: list[ProcessedSignal] = []

        # 批量调用 LLM 抽取（按 5 条一批）
        llm_input = [
            {"id": str(i), "title": it.title, "snippet": it.snippet, "source": it.source_name}
            for i, it in enumerate(items)
        ]
        llm_results = self._llm_extract(llm_input)

        for i, item in enumerate(items):
            text = item.title + " " + item.snippet
            sig_cats, hits = classify_signals(text, signal_terms)
            ind, kw_hits = match_industry(text, self.industries, kw_field="funding_keywords")
            llm_info = llm_results[i] if i < len(llm_results) else {}
            if llm_info and not llm_info.get("is_relevant", True):
                continue

            score = relevance_score(
                signal_count=len(sig_cats),
                kw_hit_count=len(kw_hits),
                has_date=item.published_at is not None,
                source_level=self.default_source_level,
            )
            # 即使没有命中产业，仍可保留（作为政策面信号），但分数减半
            if ind is None and score < 30:
                continue

            extracted = llm_info.get("fields", {}) if isinstance(llm_info, dict) else {}
            # 金额 fallback：LLM 未提取到 amount_wan 时，用正则解析先布
            if not extracted.get("amount_wan"):
                fallback_amount = parse_amount_to_wan(item.title + " " + (item.snippet or ""))
                if fallback_amount:
                    extracted["amount_wan"] = fallback_amount
            results.append(
                ProcessedSignal(
                    industry_code=ind.code if ind else None,
                    sub_type=sig_cats[0] if sig_cats else None,
                    title=item.title,
                    summary=truncate(extracted.get("notes") or item.snippet or item.title, 300),
                    source_name=item.source_name,
                    source_level=self.default_source_level,
                    region="全国",
                    url=item.url,
                    published_at=item.published_at,
                    relevance_score=score,
                    relevance_label=relevance_label(score),
                    signals=sig_cats,
                    keyword_hits={"industry": kw_hits, **{k: v for k, v in hits.items()}},
                    extracted_data=extracted,
                )
            )
        return results

    def _collect_keywords(self) -> list[str]:
        kws: set[str] = set()
        for ind in self.industries:
            kws.update(ind.funding_keywords or [])
            kws.update(ind.aliases or [])
            kws.add(ind.name)
        cfg = load_dimensions_config()[self.dimension]
        for terms in cfg["signals"].values():
            kws.update(terms)
        return [k for k in kws if k]

    def _llm_extract(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not items:
            return []
        if not llm_service.available:
            return [{"id": it["id"], "fields": {}, "is_relevant": True} for it in items]
        out: list[dict[str, Any]] = []
        for chunk_start in range(0, len(items), 8):
            chunk = items[chunk_start : chunk_start + 8]
            out.extend(
                llm_service.extract_batch(
                    dimension="国家资金投入",
                    items=chunk,
                    schema_hint=_LLM_SCHEMA,
                    industry_hint="；".join(ind.name for ind in self.industries),
                )
            )
        return out
