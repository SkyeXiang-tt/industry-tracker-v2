"""国家/地方试点维度采集器。基于产业的 pilot_keywords 做精准匹配。"""
from __future__ import annotations

from app.collectors.base import BaseCollector, ProcessedSignal, RawItem
from app.collectors.listing import fetch_listing
from app.collectors.scoring import match_industry, relevance_label, relevance_score
from app.services.config_loader import load_dimensions_config
from app.utils.signal import classify_signals, hits_for_terms
from app.utils.text import truncate


class PilotCollector(BaseCollector):
    dimension = "pilot"
    default_source_level = "部委"

    def fetch(self) -> list[RawItem]:
        cfg = load_dimensions_config()[self.dimension]
        keywords = self._all_pilot_keywords()
        items: list[RawItem] = []
        for src in cfg.get("sources", []):
            if src.get("type") != "html_list":
                continue
            level = src.get("level", "部委")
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

        for item in items:
            text = item.title + " " + item.snippet
            sig_cats, hits = classify_signals(text, signal_terms)
            # 试点维度尤其要求命中“试点关键词”才纳入
            ind, kw_hits = match_industry(text, self.industries, kw_field="pilot_keywords")
            if ind is None or not kw_hits:
                continue

            level = item.extra.get("source_level") or self.default_source_level
            score = relevance_score(
                signal_count=max(len(sig_cats), 1),
                kw_hit_count=len(kw_hits),
                has_date=item.published_at is not None,
                source_level=level,
            )
            sub_type = sig_cats[0] if sig_cats else "local_pilot"
            results.append(
                ProcessedSignal(
                    industry_code=ind.code,
                    sub_type=sub_type,
                    title=item.title,
                    summary=truncate(item.snippet or item.title, 300),
                    source_name=item.source_name,
                    source_level=level,
                    region=self._infer_region(item),
                    url=item.url,
                    published_at=item.published_at,
                    relevance_score=score,
                    relevance_label=relevance_label(score),
                    signals=sig_cats,
                    keyword_hits={"pilot": kw_hits, **{k: v for k, v in hits.items()}},
                    extracted_data={"raw_keywords": kw_hits},
                )
            )
        return results

    def _all_pilot_keywords(self) -> list[str]:
        kws: set[str] = set()
        for ind in self.industries:
            kws.update(ind.pilot_keywords or [])
        # 加入通用试点信号词以扩大候选集
        for terms in load_dimensions_config()[self.dimension]["signals"].values():
            kws.update(terms)
        return [k for k in kws if k]

    def _infer_region(self, item: RawItem) -> str:
        # 简单从 source_name 中识别省份
        provinces = ["北京", "上海", "天津", "重庆", "广东", "江苏", "浙江", "山东", "安徽", "福建",
                     "湖北", "湖南", "四川", "陕西", "河南", "河北", "辽宁", "吉林", "黑龙江",
                     "山西", "云南", "贵州", "广西", "海南", "甘肃", "宁夏", "青海", "新疆", "西藏",
                     "内蒙古", "深圳", "苏州", "杭州", "成都", "武汉", "合肥"]
        for p in provinces:
            if p in (item.source_name + item.title):
                return p
        return "全国"
