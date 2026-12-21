"""
Stats endpoint for Water-Intel UI.
Returns high-level statistics, category distribution, classification distribution,
city distribution, review queue reasons, and provider health.
"""
from typing import Dict, Any, List
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config.settings import settings
from database.session import SessionLocal
from database.models import (
    Company,
    CompanyContact,
    CompanyProduct,
    CompanyClassification,
    EvidenceRecord,
    SEOResult,
)

router = APIRouter(prefix="/api/stats", tags=["Statistics"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("")
def get_dashboard_stats(db: Session = Depends(get_db)) -> Dict[str, Any]:
    total_companies = db.scalar(select(func.count(Company.id))) or 0
    needs_review_count = db.scalar(select(func.count(Company.id)).where(Company.needs_review == True)) or 0
    total_contacts = db.scalar(select(func.count(CompanyContact.id))) or 0
    total_products = db.scalar(select(func.count(CompanyProduct.id))) or 0
    total_classifications = db.scalar(select(func.count(CompanyClassification.id))) or 0
    total_evidence = db.scalar(select(func.count(EvidenceRecord.id))) or 0
    total_seo = db.scalar(select(func.count(SEOResult.id))) or 0

    # Discovery provenance count
    total_provenance = db.scalar(
        select(func.count(EvidenceRecord.id)).where(EvidenceRecord.entity_type == "discovery_provenance")
    ) or 0

    # Category breakdown (detected products)
    category_counts = {}
    for code in ["packaged_water", "rfc", "bopp", "shrink_wrapping", "jar"]:
        cnt = db.scalar(
            select(func.count(CompanyProduct.id)).where(
                CompanyProduct.product_code == code,
                CompanyProduct.status == "detected",
            )
        ) or 0
        category_counts[code] = cnt

    # Classification breakdown (value == True)
    classification_counts = {}
    cls_query = (
        select(CompanyClassification.classification, func.count(CompanyClassification.id))
        .where(CompanyClassification.value == True)
        .group_by(CompanyClassification.classification)
    )
    for cls_name, count in db.execute(cls_query).all():
        classification_counts[cls_name] = count

    # Top cities
    city_counts = []
    cities_query = (
        select(Company.city, func.count(Company.id))
        .where(Company.city.isnot(None), Company.city != "")
        .group_by(Company.city)
        .order_by(func.count(Company.id).desc())
        .limit(8)
    )
    for city_name, count in db.execute(cities_query).all():
        city_counts.append({"city": city_name, "count": count})

    # Provider health checks
    google_places_configured = bool(settings.google_places_api_key)
    openserp_url = settings.openserp_base_url or "http://localhost:7000"

    return {
        "totals": {
            "companies": total_companies,
            "needs_review": needs_review_count,
            "verified": max(0, total_companies - needs_review_count),
            "contacts": total_contacts,
            "products": total_products,
            "classifications": total_classifications,
            "evidence": total_evidence,
            "discovery_provenance": total_provenance,
            "seo_results": total_seo,
        },
        "category_distribution": category_counts,
        "classification_distribution": classification_counts,
        "city_distribution": city_counts,
        "system_status": {
            "environment": settings.water_intel_env,
            "database_connected": True,
            "database_dialect": "postgresql" if "postgresql" in settings.database_url else "sqlite",
            "google_places_active": google_places_configured,
            "openserp_url": openserp_url,
        },
    }
