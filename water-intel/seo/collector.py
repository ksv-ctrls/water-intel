from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from config.settings import settings
from database.models import SEOResult
from database.session import SessionLocal, engine
from seo.schemas import SEOSearchQuery, SEORankingItem, SEOExecutionSummary
from seo.providers.base import SEOProvider
from seo.query_generator import generate_seo_queries
from seo.normalize import (
    normalize_seo_domain,
    normalize_ranking_url,
    normalize_serp_title,
    normalize_position,
    normalize_search_result_type
)
from seo.company_matcher import match_seo_domain_to_company
from seo.locations import get_location_info

logger = logging.getLogger(__name__)


def _is_duplicate(
    db: Session,
    query_text: str,
    ranking_url: str,
    checked_at: datetime,
    search_engine: str,
) -> bool:
    """
    Deduplication check: same (query, ranking_url, same-day observation).
    Historical observations on different dates are ALLOWED.
    """
    date_start = checked_at.replace(hour=0, minute=0, second=0, microsecond=0)
    date_end = checked_at.replace(hour=23, minute=59, second=59, microsecond=999999)
    stmt = (
        select(SEOResult.id)
        .where(
            SEOResult.query == query_text,
            SEOResult.ranking_url == ranking_url,
            SEOResult.search_engine == search_engine,
            SEOResult.checked_at >= date_start,
            SEOResult.checked_at <= date_end
        )
        .limit(1)
    )
    return db.scalars(stmt).first() is not None


def run_seo_collection(
    provider: Optional[SEOProvider] = None,
    category: Optional[str] = None,
    city: Optional[str] = None,
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    max_results_per_query: int = 10,
    dry_run: bool = False,
    db_session: Optional[Session] = None,
    search_engine: str = "unconfigured",
) -> SEOExecutionSummary:
    """
    Execute Phase 4 SEO collection pipeline:
    1. Generate queries
    2. Execute via provider
    3. Normalize results
    4. Match domains to existing companies
    5. Deduplicate
    6. Persist observations
    
    CRITICAL: Never infers manufacturer/OEM/dealer classification from SEO.
    company_id assignment is purely domain-based lookup, not classification.
    Real collection always requires PostgreSQL. An injected SQLite session is
    accepted only under the explicit testing environment.
    """
    env = (settings.water_intel_env or "production").lower()

    if not dry_run:
        if provider is None:
            raise ValueError("A configured SEO provider is required for collection.")
        if not (env == "testing" and db_session is not None):
            from database.health import verify_postgresql_db

            target_engine = db_session.get_bind() if db_session is not None else engine
            verify_postgresql_db(target_engine)

    summary = SEOExecutionSummary()
    queries = generate_seo_queries(
        category=category,
        city=city,
        keyword=keyword,
        location=location,
        search_engine=provider.provider_name if provider else search_engine
    )
    summary.queries_generated = len(queries)
    
    if dry_run:
        logger.info("[DRY-RUN] Would execute %d SEO queries. No data written.", len(queries))
        for q in queries:
            logger.info("[DRY-RUN] Query: %s", q.query_text)
        return summary

    db = db_session or SessionLocal()
    should_close = db_session is None

    try:
        for query in queries:
            query_stored = 0
            query_skipped = 0
            query_matched = 0
            query_unknown_domains = 0
            try:
                results = provider.search(
                    query.query_text,
                    max_results=max_results_per_query,
                    country="in",
                    language="en",
                    device="desktop",
                    location_name=query.location,
                )
                summary.queries_executed += 1
                summary.results_received += len(results)
                
                checked_at = datetime.now(timezone.utc)
                query_seen = set()
                
                for item in results:
                    norm_url = normalize_ranking_url(item.ranking_url)
                    norm_domain = normalize_seo_domain(item.ranking_url)
                    norm_title = normalize_serp_title(item.serp_title)
                    norm_position = normalize_position(item.position)
                    norm_type = normalize_search_result_type(item.search_result_type)
                    
                    if norm_position is None or not norm_url:
                        query_skipped += 1
                        continue

                    dedupe_key = (query.query_text, norm_url, provider.provider_name)
                    if dedupe_key in query_seen:
                        query_skipped += 1
                        continue
                    
                    if _is_duplicate(
                        db, query.query_text, norm_url, checked_at, provider.provider_name
                    ):
                        query_skipped += 1
                        continue
                    query_seen.add(dedupe_key)
                    
                    # Match to existing Phase 3 company (domain only, no classification)
                    company_id = match_seo_domain_to_company(norm_domain, db)
                    if company_id:
                        query_matched += 1
                    else:
                        query_unknown_domains += 1
                    
                    location_info = get_location_info(query.location or "")
                    result_city = (
                        query.location
                        if not location_info or location_info.location_type == "city"
                        else None
                    )
                    seo_row = SEOResult(
                        keyword=query.keyword,
                        query=query.query_text,
                        city=result_city,
                        search_engine=provider.provider_name,
                        position=norm_position,
                        ranking_url=norm_url,
                        serp_title=norm_title,
                        domain=norm_domain,
                        company_id=company_id,
                        snippet=item.snippet,
                        search_result_type=norm_type,
                        language=item.language,
                        country=item.country,
                        device=item.device,
                        location_context=query.location,
                        checked_at=checked_at,
                        source=provider.provider_name
                    )
                    db.add(seo_row)
                    query_stored += 1
                
                db.commit()
                summary.results_stored += query_stored
                summary.results_skipped += query_skipped
                summary.companies_matched += query_matched
                summary.unknown_domains += query_unknown_domains
                logger.info(
                    "Query '%s': %d results received, stored=%d skipped=%d matched=%d",
                    query.query_text, len(results),
                    query_stored, query_skipped, query_matched
                )
                
            except Exception as exc:
                db.rollback()
                summary.results_skipped += query_stored + query_skipped
                err_msg = f"Query '{query.query_text}' failed ({type(exc).__name__})."
                safe_message = getattr(exc, "safe_message", None)
                if safe_message:
                    err_msg = f"{err_msg} {safe_message}"
                logger.error(
                    "Query '%s' failed with %s",
                    query.query_text,
                    safe_message or type(exc).__name__,
                )
                summary.errors.append(err_msg)
                
    finally:
        if should_close:
            db.close()

    logger.info(
        "SEO collection complete: generated=%d executed=%d received=%d stored=%d "
        "skipped=%d matched=%d unknown_domains=%d errors=%d",
        summary.queries_generated,
        summary.queries_executed,
        summary.results_received,
        summary.results_stored,
        summary.results_skipped,
        summary.companies_matched,
        summary.unknown_domains,
        len(summary.errors),
    )
    
    return summary
