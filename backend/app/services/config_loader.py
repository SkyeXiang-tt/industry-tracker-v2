"""配置加载与同步：将 industries.json / dimensions.json 同步到数据库。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import Industry


def load_industries_config() -> list[dict[str, Any]]:
    path = settings.CONFIG_DIR / "industries.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_dimensions_config() -> dict[str, Any]:
    path = settings.CONFIG_DIR / "dimensions.json"
    return json.loads(path.read_text(encoding="utf-8"))


def sync_industries_to_db(session: Session) -> int:
    """将配置中的产业 upsert 到数据库。返回写入条数。"""
    rows = load_industries_config()
    count = 0
    for row in rows:
        existing = session.query(Industry).filter_by(code=row["code"]).one_or_none()
        if existing is None:
            existing = Industry(code=row["code"], name=row["name"])
            session.add(existing)
        existing.name = row["name"]
        existing.aliases = row.get("aliases", [])
        existing.chain_segments = row.get("chain_segments", [])
        existing.priority_regions = row.get("priority_regions", [])
        existing.pilot_keywords = row.get("pilot_keywords", [])
        existing.bond_keywords = row.get("bond_keywords", [])
        existing.pe_keywords = row.get("pe_keywords", [])
        existing.funding_keywords = row.get("funding_keywords", [])
        existing.policy_keywords = row.get("policy_keywords", [])
        existing.priority = row.get("priority", "medium")
        existing.enabled = True
        count += 1
    session.flush()
    return count


def get_industry_suggestions(db_session: Session, status: str = "pending") -> list[dict[str, Any]]:
    """获取产业建议列表。

    Args:
        db_session: 数据库会话。
        status: 过滤状态，默认 pending。

    Returns:
        产业建议字典列表。
    """
    from app.models.models import IndustrySuggestion

    suggestions = (
        db_session.query(IndustrySuggestion)
        .filter(IndustrySuggestion.status == status)
        .order_by(IndustrySuggestion.suggested_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "industry_name": s.industry_name,
            "source_policy": s.source_policy,
            "policy_url": s.policy_url,
            "keywords": s.keywords_extracted,
            "confidence": s.confidence,
            "suggested_at": str(s.suggested_at),
        }
        for s in suggestions
    ]
