"""
Needs Review Queue API endpoints:
- Fetch companies requiring human review using existing intelligence.review_queue
- Reason filters (conflicting_evidence, low_confidence, insufficient_evidence, possible_duplicate)
- One-click resolution
"""
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from database.session import SessionLocal
from database.models import Company
from intelligence.review_queue import get_review_queue

router = APIRouter(prefix="/api/review-queue", tags=["Review Queue"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("")
def list_review_queue(
    reason: Optional[str] = Query(None, description="Filter by reason substring"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    # Use existing backend service
    items = get_review_queue(db, reason_filter=reason, limit=limit, offset=offset)

    total_in_queue = db.scalar(select(func.count(Company.id)).where(Company.needs_review == True)) or 0

    # Categorize reasons for quick filtering pills in UI
    all_companies = db.scalars(select(Company).where(Company.needs_review == True)).all()
    reason_categories = {
        "low_confidence_classification": 0,
        "low_confidence_product": 0,
        "conflicting_evidence": 0,
        "insufficient_evidence": 0,
        "possible_duplicate": 0,
        "other": 0,
    }
    for c in all_companies:
        for r in (c.review_reasons or []):
            if "low_confidence_classification" in r:
                reason_categories["low_confidence_classification"] += 1
            elif "low_confidence_product" in r:
                reason_categories["low_confidence_product"] += 1
            elif "conflicting_evidence" in r:
                reason_categories["conflicting_evidence"] += 1
            elif "insufficient_evidence" in r:
                reason_categories["insufficient_evidence"] += 1
            elif "possible_duplicate" in r:
                reason_categories["possible_duplicate"] += 1
            else:
                reason_categories["other"] += 1

    return {
        "items": items,
        "total": total_in_queue,
        "limit": limit,
        "offset": offset,
        "reason_summary": reason_categories,
    }
