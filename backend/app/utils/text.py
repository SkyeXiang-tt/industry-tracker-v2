"""文本与 URL 相关基础工具。"""
from __future__ import annotations

import hashlib
import html
import re
import urllib.parse
from datetime import datetime
from typing import Iterable, Optional


_WS_RE = re.compile(r"\s+")


def clean_space(text: str | None) -> str:
    return _WS_RE.sub(" ", html.unescape(text or "")).strip()


def domain_of(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def stable_id(*parts: str) -> str:
    return hashlib.sha1("||".join(parts).encode("utf-8", errors="ignore")).hexdigest()[:16]


_DATE_PATTERNS = [
    re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?"),
    re.compile(r"(20\d{2})(\d{2})(\d{2})"),
]


def extract_date(*texts: str) -> str:
    """提取首个出现的 YYYY-MM-DD。无则返回空串。"""
    joined = " ".join(t for t in texts if t)
    for pat in _DATE_PATTERNS:
        m = pat.search(joined)
        if m:
            y, mo, d = m.groups()
            try:
                return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
            except ValueError:
                continue
    return ""


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def split_sentences(text: str) -> list[str]:
    return [clean_space(s) for s in re.split(r"(?<=[。！？；])|\n", text or "") if clean_space(s)]


def truncate(text: str, limit: int) -> str:
    if not text:
        return ""
    return text if len(text) <= limit else text[:limit] + "…"


def join_keywords(words: Iterable[str]) -> str:
    return ";".join(w for w in words if w)


# ---------- 金额解析 ----------

_USD_TO_CNY = 7.0  # 美元对人民币粗略汇率

# 中文金额匹配：数字 + 单位
_CN_AMOUNT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(千万|百万|亿|万)", re.UNICODE
)

# 英文金额匹配：可选$号 + 数字 + 单位
_EN_AMOUNT_RE = re.compile(
    r"\$\s*(\d+(?:\.\d+)?)\s*(billion|B|million|M)\b", re.I
)

# 带货币前缀的匹配（USD/美元/RMB + 数字 + 单位）
_CURRENCY_PREFIX_RE = re.compile(
    r"(USD|美元|RMB|CNY|人民币)\s*(\d+(?:\.\d+)?)\s*(千万|百万|亿|万|billion|B|million|M)?",
    re.I | re.UNICODE,
)

# CNY 单位直接转万元的因子
_CN_FACTORS: dict[str, float] = {
    "亿": 10000.0,
    "千万": 1000.0,
    "百万": 100.0,
    "万": 1.0,
}

# USD 英文单位直接转万元 CNY 的因子（已包含汇率粗转）
# 估值简化：1B USD ≈ 7亿CNY = 70000万，1M USD ≈ 700万
_USD_EN_FACTORS: dict[str, float] = {
    "billion": 70000.0,
    "b": 70000.0,
    "million": 700.0,
    "m": 700.0,
}


def parse_amount_to_wan(text: str) -> Optional[float]:
    """从文本中提取金额并统一转换为万元。

    支持格式：
    - 中文：'3.5亿元', '500万元', '1000万', '2千万', '3百万', '15亿'
    - 英文：'$1B', '$500M', '1.2 billion', '300 million'
    - 混合：'RMB 5亿', 'USD 300M'

    Returns:
        float（万元）或 None（无法解析）
    """
    if not text:
        return None

    # 1. 带货币前缀的格式（USD 300M / 美元 5亿 / RMB 3亿）
    m = _CURRENCY_PREFIX_RE.search(text)
    if m:
        prefix = m.group(1).upper()
        num = float(m.group(2))
        unit = m.group(3) or ""
        is_usd = prefix in ("USD", "美元")

        unit_lower = unit.lower()
        if unit in _CN_FACTORS:
            wan = num * _CN_FACTORS[unit]
            if is_usd:
                wan *= _USD_TO_CNY
        elif unit_lower in _USD_EN_FACTORS:
            # 英文单位默认为 USD
            wan = num * _USD_EN_FACTORS[unit_lower]
        else:
            # 无单位时，USD 转 CNY 后再转万
            wan = num * (_USD_TO_CNY if is_usd else 1.0) / 10000.0
        return wan if wan > 0 else None

    # 2. $符号 + 数字 + 单位（视为 USD）
    m = _EN_AMOUNT_RE.search(text)
    if m:
        num = float(m.group(1))
        unit_lower = m.group(2).lower()
        wan = num * _USD_EN_FACTORS.get(unit_lower, 700.0)
        return wan if wan > 0 else None

    # 3. 中文格式匹配（默认 CNY）
    m = _CN_AMOUNT_RE.search(text)
    if m:
        num = float(m.group(1))
        unit = m.group(2)
        wan = num * _CN_FACTORS.get(unit, 1.0)
        return wan if wan > 0 else None

    return None
