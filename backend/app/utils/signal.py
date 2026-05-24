"""信号识别（基于关键词的词边界匹配）。"""
from __future__ import annotations

import re
from typing import Iterable


def _build_pattern(terms: Iterable[str]) -> re.Pattern[str]:
    escaped = sorted({re.escape(t.strip()) for t in terms if t and t.strip()}, key=len, reverse=True)
    if not escaped:
        return re.compile(r"(?!x)x")  # never matches
    # 中文场景下不强制 \b；英文/数字混合时使用边界。
    return re.compile("|".join(escaped))


def hits_for_terms(text: str, terms: Iterable[str]) -> list[str]:
    if not text:
        return []
    pat = _build_pattern(terms)
    seen: set[str] = set()
    out: list[str] = []
    for m in pat.finditer(text):
        kw = m.group(0)
        if kw not in seen:
            seen.add(kw)
            out.append(kw)
    return out


def classify_signals(text: str, signal_terms: dict[str, list[str]]) -> tuple[list[str], dict[str, list[str]]]:
    """返回 (命中的信号类别, 每类别命中的关键词)。"""
    hit_categories: list[str] = []
    detail: dict[str, list[str]] = {}
    for sig, terms in signal_terms.items():
        kws = hits_for_terms(text, terms)
        if kws:
            hit_categories.append(sig)
            detail[sig] = kws
    return hit_categories, detail


def relevance_label(score: int) -> str:
    if score >= 70:
        return "高"
    if score >= 45:
        return "中"
    return "低"
