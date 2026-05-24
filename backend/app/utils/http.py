"""HTTP 抓取工具：统一 UA、超时、字符集兜底、PDF 提示。"""
from __future__ import annotations

import re
from typing import Optional

import httpx

from app.core.config import settings


def _decode(raw: bytes, content_type: str) -> str:
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", content_type, re.I)
    if m:
        charset = m.group(1)
    for enc in [charset, "utf-8", "gb18030", "gbk"]:
        try:
            return raw.decode(enc, errors="replace")
        except LookupError:
            continue
    return raw.decode("utf-8", errors="replace")


def fetch_text(
    url: str,
    *,
    timeout: Optional[float] = None,
    max_bytes: int = 2_000_000,
    headers: Optional[dict] = None,
) -> tuple[str, str]:
    """同步抓取文本。返回 (text, content_type)。"""
    base_headers = {
        "User-Agent": settings.HTTP_USER_AGENT,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
    }
    if headers:
        base_headers.update(headers)
    with httpx.Client(
        timeout=timeout or settings.HTTP_TIMEOUT,
        follow_redirects=True,
        headers=base_headers,
    ) as client:
        resp = client.get(url)
    content_type = resp.headers.get("Content-Type", "")
    raw = resp.content[:max_bytes]
    if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
        return "", content_type
    return _decode(raw, content_type), content_type


async def afetch_text(
    url: str,
    *,
    timeout: Optional[float] = None,
    max_bytes: int = 2_000_000,
    headers: Optional[dict] = None,
) -> tuple[str, str]:
    base_headers = {
        "User-Agent": settings.HTTP_USER_AGENT,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
    }
    if headers:
        base_headers.update(headers)
    async with httpx.AsyncClient(
        timeout=timeout or settings.HTTP_TIMEOUT,
        follow_redirects=True,
        headers=base_headers,
    ) as client:
        resp = await client.get(url)
    content_type = resp.headers.get("Content-Type", "")
    raw = resp.content[:max_bytes]
    if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
        return "", content_type
    return _decode(raw, content_type), content_type


def fetch_bytes(
    url: str,
    *,
    timeout: Optional[float] = None,
    max_bytes: int = 20_000_000,
    headers: Optional[dict] = None,
) -> tuple[bytes, str]:
    """抓取二进制（用于下载 PDF / 附件）。"""
    base_headers = {"User-Agent": settings.HTTP_USER_AGENT}
    if headers:
        base_headers.update(headers)
    with httpx.Client(
        timeout=timeout or settings.HTTP_TIMEOUT,
        follow_redirects=True,
        headers=base_headers,
    ) as client:
        resp = client.get(url)
    content_type = resp.headers.get("Content-Type", "")
    return resp.content[:max_bytes], content_type
