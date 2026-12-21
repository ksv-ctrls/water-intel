from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Company, SEOResult
from seo.normalize import normalize_seo_domain

logger = logging.getLogger(__name__)


def match_seo_domain_to_company(
    domain: str,
    db: Session
) -> Optional[int]:
    """
    Match a normalised domain to an existing Phase 3 Company record.
    Returns company_id if a match is found, otherwise None.

    CRITICAL RULE:
    This ONLY establishes a domain association.
    It does NOT create a Company record.
    It does NOT set classification (manufacturer, OEM, dealer, etc.).
    Unknown domains stay NULL until explicitly processed by Phase 3.
    """
    if not domain:
        return None
    norm = normalize_seo_domain(domain)
    if not norm:
        return None
    stmt = select(Company.id).where(Company.domain == norm).limit(1)
    result = db.scalars(stmt).first()
    return result
