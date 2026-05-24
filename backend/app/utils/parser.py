"""HTML 与 PDF 正文解析。"""
from __future__ import annotations

from typing import Optional

from lxml import etree, html as lxml_html

from app.utils.text import clean_space


def parse_html(text: str) -> tuple[str, str]:
    """返回 (title, body_text)。失败时返回 ('', clean(text)[:n])。"""
    try:
        doc = lxml_html.fromstring(text)
        etree.strip_elements(doc, "script", "style", "noscript", with_tail=False)
        # 去除常见噪声节点
        for xp in [
            "//header",
            "//footer",
            "//nav",
            "//*[contains(@class,'breadcrumb')]",
            "//*[contains(@class,'share')]",
            "//*[contains(@class,'print')]",
        ]:
            for node in doc.xpath(xp):
                node.getparent().remove(node) if node.getparent() is not None else None
        titles = doc.xpath("//title/text()")
        title = clean_space(titles[0]) if titles else ""
        # 优先抽取正文容器
        body_nodes = doc.xpath(
            "//*[contains(@class,'TRS_Editor') or contains(@class,'article') "
            "or contains(@id,'content') or contains(@class,'content')]"
        )
        if body_nodes:
            body = clean_space(" ".join(body_nodes[0].xpath(".//text()")))
        else:
            body = clean_space(" ".join(doc.xpath("//body//text()")))
        return title, body
    except Exception:
        return "", clean_space(text)[:20000]


def parse_pdf_bytes(data: bytes, *, max_pages: int = 50) -> str:
    """提取 PDF 文本。失败返回空串。"""
    try:
        import fitz  # pymupdf, 延迟导入避免硬依赖
    except ImportError:
        return ""
    try:
        with fitz.open(stream=data, filetype="pdf") as pdf:
            pieces = []
            for i, page in enumerate(pdf):
                if i >= max_pages:
                    break
                pieces.append(page.get_text("text"))
            return clean_space("\n".join(pieces))
    except Exception:
        return ""


def find_pdf_links(html_text: str, base_url: Optional[str] = None) -> list[str]:
    """从 HTML 中提取 .pdf 附件链接。"""
    try:
        doc = lxml_html.fromstring(html_text)
    except Exception:
        return []
    if base_url:
        doc.make_links_absolute(base_url, resolve_base_href=True)
    links: list[str] = []
    for a in doc.xpath("//a[@href]"):
        href = a.get("href") or ""
        if href.lower().endswith(".pdf"):
            links.append(href)
    return links
