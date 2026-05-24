"""通用政府/媒体门户列表抓取工具。

许多政府门户的列表页结构都是 <a href> + 日期文本。本模块提供一个尽量鲁棒的提取器：
- 抓取指定 URL 的 HTML
- 解析所有 <a> 节点
- 取附近文本作为发布日期（若有）
- 通过 base_url 解析相对链接
"""
from __future__ import annotations

import urllib.parse
from datetime import datetime
from typing import Optional

from lxml import html as lxml_html

from app.collectors.base import RawItem
from app.utils.http import fetch_text
from app.utils.logging import logger
from app.utils.text import clean_space, extract_date


def _to_datetime(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None


def fetch_listing(
    *,
    url: str,
    source_name: str,
    link_xpath: str = "//a[@href]",
    title_min_len: int = 8,
    require_keywords: Optional[list[str]] = None,
    max_items: int = 50,
) -> list[RawItem]:
    """通用列表抓取器。

    require_keywords：若提供，只保留 title 命中其中任一关键词的链接（粗筛）。
    """
    try:
        html_text, _ = fetch_text(url)
    except Exception as exc:
        logger.warning(f"抓取列表失败 {url}: {exc}")
        return []
    if not html_text:
        return []
    try:
        doc = lxml_html.fromstring(html_text)
    except Exception:
        return []
    doc.make_links_absolute(url, resolve_base_href=True)

    items: list[RawItem] = []
    seen: set[str] = set()
    for a in doc.xpath(link_xpath):
        href = (a.get("href") or "").strip()
        title = clean_space(a.text_content())
        if not href.startswith("http") or href in seen:
            continue
        if len(title) < title_min_len:
            continue
        if require_keywords and not any(k in title for k in require_keywords):
            continue
        seen.add(href)
        # 在父节点附近寻找日期
        date_str = ""
        parent = a.getparent()
        for _ in range(3):
            if parent is None:
                break
            text_around = clean_space(parent.text_content())
            date_str = extract_date(text_around)
            if date_str:
                break
            parent = parent.getparent()
        items.append(
            RawItem(
                title=title,
                url=urllib.parse.urldefrag(href)[0],
                source_name=source_name,
                published_at=_to_datetime(date_str),
                snippet="",
            )
        )
        if len(items) >= max_items:
            break
    return items
