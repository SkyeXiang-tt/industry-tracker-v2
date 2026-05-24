"""私募股权融资维度采集器（36氪 / 钛媒体 / 投中）。"""
from __future__ import annotations

import re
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
    "{company_name, company_region(被投公司注册地或总部所在省市,如'北京'/'深圳'), "
    "round(种子/天使/A/B/C/D/E/Pre-IPO/IPO/M&A), "
    "amount(原文金额，含单位), amount_wan(单位:万元，统一换算), currency(CNY/USD), "
    "lead_investors:[..], other_investors:[..], industry_segments:[..]}}"
)

_AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(亿|万|千万|百万|million|billion|m|b)", re.I)

# PE融资常见城市/省份列表，用于正则先布提取区域
_PROVINCES_CITIES = [
    "北京", "上海", "深圳", "广州", "杭州", "南京", "成都", "武汉",
    "西安", "苏州", "长沙", "合肥", "重庆", "天津", "无锡", "宁波",
    "济南", "厦门", "珠海", "东莞", "佛山", "郑州", "福州",
    "大连", "青岛", "武汉", "长春", "哈尔滨", "沈阳",
    "浙江", "广东", "江苏", "山东", "四川", "湖北", "湖南",
    "福建", "安徽", "河南", "陕西", "贵州", "云南", "江西",
]


def _extract_region_from_text(text: str) -> str:
    """从文本中提取城市/省份名称，用于区域信息先布。"""
    for city in _PROVINCES_CITIES:
        if city in text:
            return city
    return ""


def _parse_amount_cn(text: str) -> float:
    """PE 角度的金额解析，委托统一入口 parse_amount_to_wan。"""
    return parse_amount_to_wan(text or "") or 0.0


class PEFinancingCollector(BaseCollector):
    dimension = "pe_financing"
    default_source_level = "媒体"

    def fetch(self) -> list[RawItem]:
        cfg = load_dimensions_config()[self.dimension]
        keywords = self._all_pe_keywords()
        items: list[RawItem] = []
        for src in cfg.get("sources", []):
            if src.get("type") != "html_list":
                continue
            level = src.get("level", "媒体")
            sub_items = fetch_listing(
                url=src["url"],
                source_name=src["name"],
                require_keywords=keywords + ["融资", "完成", "轮"],
                max_items=60,
            )
            for it in sub_items:
                it.extra["source_level"] = level
            items.extend(sub_items)
        return items

    def process(self, items: list[RawItem]) -> list[ProcessedSignal]:
        cfg = load_dimensions_config()[self.dimension]
        signal_terms = cfg["signals"]
        results: list[ProcessedSignal] = []

        llm_input = [
            {"id": str(i), "title": it.title, "snippet": it.snippet, "source": it.source_name}
            for i, it in enumerate(items)
        ]
        llm_results = self._llm_extract(llm_input)

        for i, item in enumerate(items):
            text = item.title + " " + item.snippet
            sig_cats, hits = classify_signals(text, signal_terms)
            ind, kw_hits = match_industry(text, self.industries, kw_field="pe_keywords")
            llm_info = llm_results[i] if i < len(llm_results) else {}
            if llm_info and not llm_info.get("is_relevant", True):
                continue
            # 必须命中产业关键词，否则忽略
            if ind is None or not kw_hits:
                continue

            extracted = llm_info.get("fields", {}) if isinstance(llm_info, dict) else {}
            # 先布：用统一正则解析金额
            if not extracted.get("amount_wan"):
                extracted["amount_wan"] = _parse_amount_cn(item.title + " " + (item.snippet or ""))

            # 区域提取：优先用 LLM 结果，否则正则先布
            region = extracted.get("company_region", "")
            if not region:
                region = _extract_region_from_text(item.title + " " + (item.snippet or ""))

            level = item.extra.get("source_level") or self.default_source_level
            score = relevance_score(
                signal_count=len(sig_cats),
                kw_hit_count=len(kw_hits),
                has_date=item.published_at is not None,
                source_level=level,
            )
            results.append(
                ProcessedSignal(
                    industry_code=ind.code,
                    sub_type=sig_cats[0] if sig_cats else "round_announcement",
                    title=item.title,
                    summary=truncate(item.snippet or item.title, 300),
                    source_name=item.source_name,
                    source_level=level,
                    region=region or None,
                    url=item.url,
                    published_at=item.published_at,
                    relevance_score=score,
                    relevance_label=relevance_label(score),
                    signals=sig_cats,
                    keyword_hits={"pe": kw_hits, **{k: v for k, v in hits.items()}},
                    extracted_data=extracted,
                )
            )
        return results

    def _all_pe_keywords(self) -> list[str]:
        kws: set[str] = set()
        for ind in self.industries:
            kws.update(ind.pe_keywords or [])
            kws.update(ind.aliases or [])
            kws.add(ind.name)
        return [k for k in kws if k]

    def _llm_extract(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not items or not llm_service.available:
            return [{"id": it["id"], "fields": {}, "is_relevant": True} for it in items]
        out: list[dict[str, Any]] = []
        for chunk_start in range(0, len(items), 8):
            chunk = items[chunk_start : chunk_start + 8]
            out.extend(
                llm_service.extract_batch(
                    dimension="私募股权融资",
                    items=chunk,
                    schema_hint=_LLM_SCHEMA,
                    industry_hint="；".join(ind.name for ind in self.industries),
                )
            )
        return out
