"""
Discovery Pipeline — the core architecture that connects:

    DISCOVER → NORMALIZE → DEDUPLICATE → IDENTIFY COMPANY →
    CREATE/UPDATE Company → CRAWL → EXTRACT → CLASSIFY → REVIEW QUEUE

This is the key architectural change: unknown discovered companies CAN now
be created as Company records, not just stored as orphan SEO observations.

CRITICAL RULES:
    - Directory pages must NOT become Company records.
    - SEO ranking must NOT determine classification.
    - Google Places category must NOT determine industrial classification.
    - All classification goes through Phase 3 evidence-based logic.
    - Deduplication uses domain, normalized name, and entity resolution.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from config.settings import settings
from database.models import (
    Company, CompanyAlias, SEOResult, CrawlPage, EvidenceRecord,
)
from database.session import SessionLocal
from discovery.models import DiscoveryCandidate
from discovery.directory_filter import is_directory_domain
from discovery.normalize import extract_domain
from intelligence.normalization import (
    normalize_domain, normalize_company_name,
)
from seo.normalize import normalize_seo_domain, normalize_ranking_url
from seo.schemas import SEORankingItem

logger = logging.getLogger(__name__)


@dataclass
class DiscoverySummary:
    """Summary of a discovery pipeline run."""
    provider_used: str = ""
    queries_executed: int = 0
    candidates_discovered: int = 0
    candidates_rejected: int = 0
    directories_ignored: int = 0
    companies_matched: int = 0
    companies_created: int = 0
    companies_updated: int = 0
    websites_crawled: int = 0
    contacts_extracted: int = 0
    products_extracted: int = 0
    classifications_created: int = 0
    review_queue_items: int = 0
    seo_results_stored: int = 0
    failures: List[str] = field(default_factory=list)


def run_discovery_pipeline(
    openserp_provider=None,
    places_provider=None,
    category: Optional[str] = None,
    city: Optional[str] = None,
    max_queries: int = 1,
    max_results: int = 10,
    no_crawl: bool = False,
    db_session: Optional[Session] = None,
) -> DiscoverySummary:
    """
    Execute the full discovery pipeline.

    1. Generate queries from taxonomy
    2. Run OpenSERP and/or Google Places discovery
    3. Filter directories
    4. Normalize candidates
    5. Deduplicate
    6. Resolve or create Company records
    7. Optionally crawl company websites
    8. Run Phase 3 intelligence (if crawling)
    """
    from discovery.taxonomy import CATEGORIES, CATEGORY_ALIASES
    from seo.keywords import get_keywords_for_category
    from seo.locations import get_location_info

    summary = DiscoverySummary()

    db = db_session or SessionLocal()
    should_close = db_session is None

    try:
        # Validate category
        cat_key = category.lower() if category else ""
        cat_key = CATEGORY_ALIASES.get(cat_key, cat_key)
        if cat_key and cat_key not in CATEGORIES:
            summary.failures.append(f"Unknown category '{category}'.")
            return summary

        # Generate keywords for queries
        if cat_key:
            keywords = get_keywords_for_category(cat_key)
        else:
            keywords = get_keywords_for_category()

        # Limit queries
        keywords = keywords[:max_queries]

        all_candidates: list[DiscoveryCandidate] = []

        # --- OpenSERP Discovery ---
        if openserp_provider is not None:
            summary.provider_used = (
                summary.provider_used + "openserp " if summary.provider_used else "openserp "
            )
            for kw in keywords:
                query_text = f"{kw} {city}" if city else kw
                try:
                    seo_results: list[SEORankingItem] = openserp_provider.search(
                        query=query_text,
                        max_results=max_results,
                        country="in",
                        language="en",
                        device="desktop",
                        location_name=city,
                    )
                    summary.queries_executed += 1

                    # Store SEO observations
                    checked_at = datetime.now(timezone.utc)
                    for item in seo_results:
                        norm_url = normalize_ranking_url(item.ranking_url)
                        norm_domain = normalize_seo_domain(item.ranking_url)

                        # Store SEO result as evidence/observation
                        seo_row = SEOResult(
                            keyword=kw,
                            query=query_text,
                            city=city,
                            search_engine=openserp_provider.provider_name,
                            position=item.position,
                            ranking_url=norm_url,
                            serp_title=item.serp_title,
                            domain=norm_domain,
                            snippet=item.snippet,
                            search_result_type=item.search_result_type,
                            language=item.language,
                            country=item.country,
                            device=item.device,
                            location_context=city,
                            checked_at=checked_at,
                            source=openserp_provider.provider_name,
                        )
                        db.add(seo_row)
                        summary.seo_results_stored += 1

                        # Convert to discovery candidate
                        candidate = _seo_result_to_candidate(
                            item, query_text, category or "", city or "",
                        )
                        all_candidates.append(candidate)
                        summary.candidates_discovered += 1

                    db.commit()

                except Exception as exc:
                    db.rollback()
                    safe_msg = getattr(exc, "safe_message", str(type(exc).__name__))
                    summary.failures.append(
                        f"OpenSERP query '{query_text}' failed: {safe_msg}"
                    )
                    logger.error(
                        "OpenSERP query %r failed: %s", query_text, safe_msg
                    )

        # --- Google Places Discovery ---
        if places_provider is not None:
            summary.provider_used = (
                summary.provider_used + "google_places" if summary.provider_used else "google_places"
            )
            for kw in keywords:
                try:
                    places_candidates = places_provider.search(
                        query=kw,
                        location=city,
                        max_results=max_results,
                        category=category or "",
                    )
                    summary.queries_executed += 1

                    for candidate in places_candidates:
                        all_candidates.append(candidate)
                        summary.candidates_discovered += 1

                except Exception as exc:
                    safe_msg = getattr(exc, "safe_message", str(type(exc).__name__))
                    summary.failures.append(
                        f"Google Places query '{kw}' failed: {safe_msg}"
                    )
                    logger.error(
                        "Google Places query %r failed: %s", kw, safe_msg
                    )

        # --- Filter Directories ---
        filtered_candidates: list[DiscoveryCandidate] = []
        for candidate in all_candidates:
            domain = candidate.domain or ""
            if not domain and candidate.url:
                domain = normalize_seo_domain(candidate.url)
                candidate.domain = domain

            if is_directory_domain(domain) or is_directory_domain(candidate.url):
                candidate.is_directory = True
                candidate.rejected = True
                candidate.reject_reason = "directory_domain"
                summary.directories_ignored += 1
                logger.debug("Filtered directory: %s (%s)", domain, candidate.title)
                continue

            if not domain and not candidate.website:
                candidate.rejected = True
                candidate.reject_reason = "no_domain_or_website"
                summary.candidates_rejected += 1
                continue

            filtered_candidates.append(candidate)

        # --- Deduplicate by domain ---
        seen_domains: set[str] = set()
        unique_candidates: list[DiscoveryCandidate] = []
        for candidate in filtered_candidates:
            domain = candidate.domain
            if domain and domain in seen_domains:
                summary.candidates_rejected += 1
                continue
            if domain:
                seen_domains.add(domain)
            unique_candidates.append(candidate)

        # --- Resolve / Create Companies ---
        for candidate in unique_candidates:
            try:
                result = _resolve_or_create_company(candidate, db)
                if result == "created":
                    summary.companies_created += 1
                elif result == "updated":
                    summary.companies_updated += 1
                elif result == "matched":
                    summary.companies_matched += 1
            except Exception as exc:
                db.rollback()
                summary.failures.append(
                    f"Company resolution failed for {candidate.domain}: {exc}"
                )
                logger.error(
                    "Company resolution failed for %s: %s",
                    candidate.domain, exc,
                )

        db.commit()

        # --- Crawl & Phase 3 Intelligence ---
        if not no_crawl:
            for candidate in unique_candidates:
                if not candidate.website and not candidate.url:
                    continue
                website = candidate.website or candidate.url
                domain = candidate.domain
                if not domain:
                    continue

                try:
                    from crawler.crawler import SiteCrawler
                    from database.models import CrawlPage as CrawlPageModel

                    # Check if already crawled recently
                    existing_crawl = db.scalars(
                        select(CrawlPageModel).where(
                            CrawlPageModel.company_domain == domain
                        ).limit(1)
                    ).first()

                    if existing_crawl:
                        logger.info("Domain %s already crawled, skipping.", domain)
                        continue

                    logger.info("Crawling %s ...", website)
                    crawler = SiteCrawler(website, max_pages=10, delay=0.5)
                    pages = crawler.crawl()
                    summary.websites_crawled += 1

                    for page in pages:
                        crawl_row = CrawlPageModel(
                            company_domain=domain,
                            url=page.url,
                            status_code=page.status_code,
                            content_type=page.content_type,
                            title=page.title,
                            text=page.text[:50000] if page.text else None,
                            emails=sorted(page.emails) if page.emails else None,
                            phones=sorted(page.phones) if page.phones else None,
                            pdf_links=sorted(page.pdf_links) if page.pdf_links else None,
                            error=page.error,
                        )
                        db.add(crawl_row)

                    db.commit()

                    # Extract contacts from crawled pages
                    for page in pages:
                        if page.emails:
                            summary.contacts_extracted += len(page.emails)
                        if page.phones:
                            summary.contacts_extracted += len(page.phones)

                    # Run Phase 3 intelligence
                    try:
                        from intelligence.pipeline import process_company_intelligence

                        profile = process_company_intelligence(
                            website=website,
                            company_name_hint=candidate.company_name or None,
                            city_hint=candidate.city or None,
                            state_hint=candidate.state or None,
                            db_session=db,
                        )

                        if profile.product_capabilities:
                            summary.products_extracted += sum(
                                1 for p in profile.product_capabilities.values()
                                if p.status == "detected"
                            )
                        if profile.classifications:
                            summary.classifications_created += len(profile.classifications)
                        if profile.needs_review:
                            summary.review_queue_items += 1

                    except Exception as exc:
                        logger.error(
                            "Phase 3 intelligence failed for %s: %s",
                            website, exc,
                        )
                        summary.failures.append(
                            f"Phase 3 failed for {domain}: {exc}"
                        )

                except Exception as exc:
                    summary.failures.append(
                        f"Crawl failed for {domain}: {exc}"
                    )
                    logger.error("Crawl failed for %s: %s", domain, exc)

        summary.provider_used = summary.provider_used.strip()
        return summary

    finally:
        if should_close:
            db.close()


def _seo_result_to_candidate(
    item: SEORankingItem,
    query: str,
    category: str,
    city: str,
) -> DiscoveryCandidate:
    """Convert an SEORankingItem into a DiscoveryCandidate."""
    domain = item.domain or ""
    if not domain and item.ranking_url:
        domain = normalize_seo_domain(item.ranking_url)

    # Try to extract company name from SERP title
    company_name = ""
    if item.serp_title:
        # Clean common suffixes: "Company - Products", "Company | About"
        name_part = item.serp_title.split("-")[0].split("|")[0].split("::")[0].strip()
        if name_part and len(name_part) > 2:
            company_name = name_part

    # Determine website (use ranking URL root)
    website = ""
    if item.ranking_url:
        try:
            parsed = urlparse(item.ranking_url)
            website = f"{parsed.scheme}://{parsed.hostname}"
        except Exception:
            pass

    return DiscoveryCandidate(
        source="openserp",
        url=item.ranking_url,
        domain=domain,
        company_name=company_name,
        website=website,
        query=query,
        rank=item.position,
        title=item.serp_title or "",
        snippet=item.snippet or "",
        category=category,
        city=city,
        evidence_url=item.ranking_url,
    )


def _resolve_or_create_company(
    candidate: DiscoveryCandidate,
    db: Session,
) -> str:
    """
    Resolve a discovery candidate against existing companies.

    Returns:
        "created" - new company was created
        "updated" - existing company was enriched
        "matched" - existing company matched, no changes needed
    """
    domain = candidate.domain
    website = candidate.website or candidate.url
    company_name = candidate.company_name

    # --- 1. Try domain match ---
    if domain:
        existing = db.scalars(
            select(Company).where(Company.domain == domain).limit(1)
        ).first()
        if existing:
            updated = _enrich_company(existing, candidate, db)
            return "updated" if updated else "matched"

    # --- 2. Try normalized name match ---
    if company_name:
        _, norm_name = normalize_company_name(company_name)
        if norm_name:
            existing = db.scalars(
                select(Company).where(
                    Company.normalized_name == norm_name
                ).limit(1)
            ).first()
            if existing:
                updated = _enrich_company(existing, candidate, db)
                return "updated" if updated else "matched"

    # --- 3. Create new company ---
    if not company_name:
        # Derive name from domain
        if domain:
            company_name = domain.split(".")[0].replace("-", " ").title()
        else:
            return "matched"  # Can't create without any identifier

    orig_name, norm_name = normalize_company_name(company_name)
    if not norm_name:
        return "matched"

    now = datetime.now(timezone.utc)
    new_company = Company(
        canonical_name=orig_name,
        normalized_name=norm_name,
        website=website or None,
        domain=domain or None,
        city=candidate.city or None,
        state=candidate.state or None,
        address=candidate.address or None,
        needs_review=True,
        review_reasons=["auto_discovered"],
        overall_confidence=0.50,
        first_discovered=now,
        last_verified=now,
    )
    db.add(new_company)
    db.flush()

    logger.info(
        "Created company id=%d: %s (domain=%s, source=%s)",
        new_company.id, orig_name, domain, candidate.source,
    )

    # Persist Google Places provenance as durable evidence
    if candidate.source == "google_places":
        _persist_discovery_provenance(new_company, candidate, db)

    return "created"


def _enrich_company(
    company: Company,
    candidate: DiscoveryCandidate,
    db: Session,
) -> bool:
    """
    Enrich an existing company with new discovery data.
    Returns True if any field was updated.
    """
    updated = False
    now = datetime.now(timezone.utc)

    if candidate.city and not company.city:
        company.city = candidate.city
        updated = True

    if candidate.state and not company.state:
        company.state = candidate.state
        updated = True

    if candidate.address and not company.address:
        company.address = candidate.address
        updated = True

    if candidate.website and not company.website:
        company.website = candidate.website
        updated = True

    if candidate.domain and not company.domain:
        company.domain = candidate.domain
        updated = True

    if updated:
        company.last_verified = now

    # Always persist Google Places provenance if the source is google_places,
    # even if no scalar fields changed — provenance is append-only evidence.
    if candidate.source == "google_places":
        _persist_discovery_provenance(company, candidate, db)

    return updated


def _persist_discovery_provenance(
    company: Company,
    candidate: DiscoveryCandidate,
    db: Session,
) -> bool:
    """
    Write one EvidenceRecord capturing Google Places discovery provenance,
    **idempotently**: at most one record per (company_id, provider, place_id).

    Idempotency rule
    ----------------
    Before inserting, existing discovery_provenance rows for this company are
    checked.  If any row already has the same ``provider`` and ``place_id``
    in its JSON excerpt, the insert is skipped.  This prevents duplicate rows
    when the same Google Places place is re-discovered in a subsequent run.

    Uniqueness key: (company_id, provider, place_id)
    - Same company + different place_id  → a second record IS allowed.
    - Same company + same place_id       → skip; log at DEBUG level.

    This record preserves:
    - provider / source
    - Google Places place_id and maps_uri
    - business_status and place types
    - discovery query, category, and city
    - formatted address and phone at time of discovery

    This is the durable audit trail for why a company was created/updated,
    even when the company's website is uncrawlable (robots_blocked, dns_error,
    cloudflare_challenge, etc.).

    The source_url is set to the Maps URI when available, otherwise to the
    company website — so evidence is always linkable.

    entity_type = "discovery_provenance" distinguishes this from classification
    or product evidence and must NOT influence Phase 3 classification logic.
    """
    # ── Idempotency check ────────────────────────────────────────────────────
    # place_id is stored inside the JSON excerpt; SQLite has no native JSON
    # path index, so we fetch the narrow set of existing provenance rows for
    # this company and check in Python.  A company will typically have 1–3
    # such rows, so this is not a performance concern.
    incoming_provider = candidate.source
    incoming_place_id = candidate.place_id or ""

    existing_provenance = db.scalars(
        select(EvidenceRecord).where(
            EvidenceRecord.company_id == company.id,
            EvidenceRecord.entity_type == "discovery_provenance",
        )
    ).all()

    for existing in existing_provenance:
        try:
            existing_data = json.loads(existing.excerpt)
        except Exception:
            continue
        if (
            existing_data.get("provider") == incoming_provider
            and existing_data.get("place_id", "") == incoming_place_id
        ):
            logger.debug(
                "Skipping duplicate discovery_provenance for company id=%d "
                "(place_id=%s already recorded as evidence id=%d)",
                company.id,
                incoming_place_id or "N/A",
                existing.id,
            )
            return False  # idempotent — record already exists

    # ── Build and insert the new provenance record ───────────────────────────
    source_url = candidate.maps_uri or candidate.website or candidate.url or "unknown"

    provenance_data = {
        "provider": candidate.source,
        "place_id": candidate.place_id or None,
        "maps_uri": candidate.maps_uri or None,
        "business_name": candidate.company_name or None,
        "formatted_address": candidate.address or None,
        "website": candidate.website or None,
        "phone": candidate.phone or None,
        "business_status": candidate.business_status or None,
        "place_types": candidate.types or [],
        "discovery_query": candidate.query or None,
        "discovery_category": candidate.category or None,
        "discovery_city": candidate.city or None,
    }
    # Strip None values to keep the JSON compact
    provenance_data = {k: v for k, v in provenance_data.items() if v is not None}

    excerpt = json.dumps(provenance_data, ensure_ascii=False)

    record = EvidenceRecord(
        company_id=company.id,
        entity_type="discovery_provenance",
        source_url=source_url,
        excerpt=excerpt,
        confidence=1.0,  # provenance is always high-confidence — it is direct observation
    )
    db.add(record)
    logger.debug(
        "Persisted discovery_provenance evidence for company id=%d (place_id=%s)",
        company.id,
        candidate.place_id or "N/A",
    )
    return True
