"""
Companies API endpoints:
- List companies with search, category/classification/city/review filters, pagination & sorting
- Retrieve full company profile (including contacts, products, classifications, evidence, provenance)
- Update review status / verify company
"""
import json
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, or_, desc, asc
from sqlalchemy.orm import Session

from database.session import SessionLocal
from database.models import (
    Company,
    CompanyAlias,
    CompanyContact,
    CompanyProduct,
    CompanyClassification,
    CompanyRelationship,
    EvidenceRecord,
    EntityMatch,
    SEOResult,
)

router = APIRouter(prefix="/api/companies", tags=["Companies"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ReviewUpdateRequest(BaseModel):
    needs_review: bool
    resolution_note: Optional[str] = None
    override_confidence: Optional[float] = None


@router.get("")
def list_companies(
    search: Optional[str] = Query(None, description="Search by name, domain, or city"),
    category: Optional[str] = Query(None, description="Filter by detected product category"),
    classification: Optional[str] = Query(None, description="Filter by true classification"),
    city: Optional[str] = Query(None, description="Filter by city"),
    needs_review: Optional[bool] = Query(None, description="Filter by needs_review status"),
    sort_by: str = Query("id", description="Sort field: id, canonical_name, last_verified, overall_confidence"),
    sort_order: str = Query("desc", description="Sort direction: asc, desc"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(Company)

    # Search filter
    if search:
        s = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Company.canonical_name).like(s),
                func.lower(Company.domain).like(s),
                func.lower(Company.city).like(s),
            )
        )

    # City filter
    if city:
        stmt = stmt.where(func.lower(Company.city) == city.strip().lower())

    # Needs review filter
    if needs_review is not None:
        stmt = stmt.where(Company.needs_review == needs_review)

    # Category filter (joins CompanyProduct)
    if category:
        stmt = stmt.where(
            Company.id.in_(
                select(CompanyProduct.company_id).where(
                    CompanyProduct.product_code == category,
                    CompanyProduct.status == "detected",
                )
            )
        )

    # Classification filter (joins CompanyClassification)
    if classification:
        stmt = stmt.where(
            Company.id.in_(
                select(CompanyClassification.company_id).where(
                    CompanyClassification.classification == classification,
                    CompanyClassification.value == True,
                )
            )
        )

    # Count total matching rows
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    # Sorting
    sort_col = getattr(Company, sort_by, Company.id)
    if sort_order.lower() == "asc":
        stmt = stmt.order_by(asc(sort_col))
    else:
        stmt = stmt.order_by(desc(sort_col))

    # Pagination
    offset = (page - 1) * page_size
    companies: List[Company] = db.scalars(stmt.offset(offset).limit(page_size)).all()

    # Pre-fetch detected products, contacts count, and classifications for the page
    results = []
    for c in companies:
        detected_categories = [
            p.product_code for p in c.products if p.status == "detected"
        ]
        active_classifications = [
            cls.classification for cls in c.classifications if cls.value is True
        ]
        has_provenance = any(
            ev.entity_type == "discovery_provenance" for ev in c.evidence_records
        )
        results.append({
            "id": c.id,
            "canonical_name": c.canonical_name,
            "domain": c.domain,
            "website": c.website,
            "city": c.city,
            "state": c.state,
            "address": c.address,
            "gstin": c.gstin,
            "needs_review": c.needs_review,
            "review_reasons": c.review_reasons or [],
            "overall_confidence": c.overall_confidence,
            "first_discovered": c.first_discovered.isoformat() if c.first_discovered else None,
            "last_verified": c.last_verified.isoformat() if c.last_verified else None,
            "contacts_count": len(c.contacts),
            "detected_categories": detected_categories,
            "active_classifications": active_classifications,
            "has_provenance": has_provenance,
        })

    pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }


@router.get("/{company_id}")
def get_company_details(company_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    # Contacts
    contacts = [
        {
            "id": ct.id,
            "contact_type": ct.contact_type,
            "contact_value": ct.contact_value,
            "sub_type": ct.sub_type,
            "confidence": ct.confidence,
            "source_url": ct.source_url,
            "verified_at": ct.verified_at.isoformat() if ct.verified_at else None,
        }
        for ct in sorted(company.contacts, key=lambda x: x.id)
    ]

    # Products
    products = [
        {
            "id": p.id,
            "product_code": p.product_code,
            "product_name": p.product_name,
            "status": p.status,
            "confidence": p.confidence,
            "evidence_urls": p.evidence_urls or [],
            "evidence_excerpts": p.evidence_excerpts or [],
        }
        for p in sorted(company.products, key=lambda x: x.id)
    ]

    # Classifications
    classifications = [
        {
            "id": cl.id,
            "classification": cl.classification,
            "value": cl.value,
            "confidence": cl.confidence,
            "evidence": cl.evidence or [],
        }
        for cl in sorted(company.classifications, key=lambda x: x.id)
    ]

    # Evidence records & Provenance
    evidence_list = []
    discovery_provenance = []
    for ev in sorted(company.evidence_records, key=lambda x: x.id):
        if ev.entity_type == "discovery_provenance":
            try:
                parsed_excerpt = json.loads(ev.excerpt) if ev.excerpt else {}
            except Exception:
                parsed_excerpt = {"raw": ev.excerpt}
            discovery_provenance.append({
                "id": ev.id,
                "source_url": ev.source_url,
                "confidence": ev.confidence,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
                "details": parsed_excerpt,
            })
        else:
            evidence_list.append({
                "id": ev.id,
                "entity_type": ev.entity_type,
                "source_url": ev.source_url,
                "excerpt": ev.excerpt,
                "confidence": ev.confidence,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            })

    # Aliases
    aliases = [
        {"id": a.id, "alias": a.alias, "source": a.source}
        for a in company.aliases
    ]

    # Possible Duplicates
    match_stmt = select(EntityMatch).where(
        or_(EntityMatch.company_id_1 == company.id, EntityMatch.company_id_2 == company.id)
    )
    duplicate_matches = []
    for m in db.scalars(match_stmt).all():
        other_id = m.company_id_2 if m.company_id_1 == company.id else m.company_id_1
        other_comp = db.get(Company, other_id)
        duplicate_matches.append({
            "match_id": m.id,
            "other_company_id": other_id,
            "other_company_name": other_comp.canonical_name if other_comp else f"Company #{other_id}",
            "match_score": m.match_score,
            "match_state": m.match_state,
            "match_reasons": m.match_reasons or [],
        })

    # SEO Results
    seo_results = [
        {
            "id": s.id,
            "keyword": s.keyword,
            "position": s.position,
            "ranking_url": s.ranking_url,
            "search_engine": s.search_engine,
            "snippet": s.snippet,
        }
        for s in company.seo_results
    ]

    return {
        "id": company.id,
        "canonical_name": company.canonical_name,
        "normalized_name": company.normalized_name,
        "domain": company.domain,
        "website": company.website,
        "city": company.city,
        "district": company.district,
        "state": company.state,
        "address": company.address,
        "gstin": company.gstin,
        "needs_review": company.needs_review,
        "review_reasons": company.review_reasons or [],
        "overall_confidence": company.overall_confidence,
        "first_discovered": company.first_discovered.isoformat() if company.first_discovered else None,
        "last_verified": company.last_verified.isoformat() if company.last_verified else None,
        "contacts": contacts,
        "products": products,
        "classifications": classifications,
        "evidence": evidence_list,
        "discovery_provenance": discovery_provenance,
        "aliases": aliases,
        "duplicate_matches": duplicate_matches,
        "seo_results": seo_results,
    }


@router.patch("/{company_id}/review")
def update_review_status(
    company_id: int,
    req: ReviewUpdateRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    company.needs_review = req.needs_review
    reasons = list(company.review_reasons or [])
    if req.resolution_note:
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        reasons.append(f"analyst_note [{now_str}]: {req.resolution_note}")
    if not req.needs_review:
        # If marked as resolved/verified, filter out unresolved reasons or tag verified
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        reasons.append(f"resolved [{now_str}]")

    company.review_reasons = reasons
    if req.override_confidence is not None:
        company.overall_confidence = max(0.0, min(1.0, req.override_confidence))
    company.last_verified = datetime.now(timezone.utc)

    db.commit()
    db.refresh(company)

    return {
        "status": "success",
        "company_id": company.id,
        "needs_review": company.needs_review,
        "review_reasons": company.review_reasons,
        "overall_confidence": company.overall_confidence,
        "last_verified": company.last_verified.isoformat(),
    }
