"""产业管理 API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.models import Industry
from app.models.schemas import IndustryOut

router = APIRouter(prefix="/industries", tags=["industries"])


@router.get("/suggestions")
def list_suggestions(status: str = "pending", db: Session = Depends(get_db)):
    """获取政策发现的新产业建议。"""
    from app.services.config_loader import get_industry_suggestions

    return {"suggestions": get_industry_suggestions(db, status=status)}


class IndustryUpdate(BaseModel):
    aliases: list[str] | None = None
    chain_segments: list[str] | None = None
    priority_regions: list[str] | None = None
    pilot_keywords: list[str] | None = None
    bond_keywords: list[str] | None = None
    pe_keywords: list[str] | None = None
    funding_keywords: list[str] | None = None
    policy_keywords: list[str] | None = None
    priority: str | None = None
    enabled: bool | None = None


@router.get("", response_model=list[IndustryOut])
def list_industries(db: Session = Depends(get_db), enabled_only: bool = False):
    q = db.query(Industry)
    if enabled_only:
        q = q.filter(Industry.enabled.is_(True))
    return q.order_by(Industry.priority.desc(), Industry.id).all()


@router.get("/{code}", response_model=IndustryOut)
def get_industry(code: str, db: Session = Depends(get_db)):
    ind = db.query(Industry).filter(Industry.code == code).one_or_none()
    if ind is None:
        raise HTTPException(404, "industry not found")
    return ind


@router.patch("/{code}", response_model=IndustryOut)
def update_industry(code: str, payload: IndustryUpdate, db: Session = Depends(get_db)):
    ind = db.query(Industry).filter(Industry.code == code).one_or_none()
    if ind is None:
        raise HTTPException(404, "industry not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(ind, field, value)
    db.commit()
    db.refresh(ind)
    return ind
