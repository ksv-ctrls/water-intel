"""Tests for the discovery pipeline — company creation, deduplication, directory filtering."""
from __future__ import annotations

import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from database.models import Base, Company, SEOResult, CompanyClassification
from discovery.models import DiscoveryCandidate
from discovery.pipeline import (
    run_discovery_pipeline,
    _resolve_or_create_company,
    _enrich_company,
    _seo_result_to_candidate,
    DiscoverySummary,
)
from discovery.directory_filter import is_directory_domain
from seo.providers.mock import MockSEOProvider
from seo.schemas import SEORankingItem


@pytest.fixture
def in_memory_db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    yield db
    db.close()


def _seed_company(db, name: str, domain: str, city: str = None):
    from intelligence.normalization import normalize_company_name
    _, norm = normalize_company_name(name)
    c = Company(
        canonical_name=name,
        normalized_name=norm,
        domain=domain,
        website=f"https://{domain}",
        city=city,
        first_discovered=datetime.now(timezone.utc),
        last_verified=datetime.now(timezone.utc),
    )
    db.add(c)
    db.flush()
    return c


# ===== Directory Filtering =====

def test_directory_filter_indiamart():
    assert is_directory_domain("indiamart.com") is True
    assert is_directory_domain("www.indiamart.com") is True
    assert is_directory_domain("dir.indiamart.com") is True
    assert is_directory_domain("https://www.indiamart.com/proddetail/rfc-machine-123.html") is True


def test_directory_filter_justdial():
    assert is_directory_domain("justdial.com") is True
    assert is_directory_domain("https://www.justdial.com/Chennai/Water-Plant") is True


def test_directory_filter_youtube():
    assert is_directory_domain("youtube.com") is True
    assert is_directory_domain("https://www.youtube.com/watch?v=abc") is True


def test_directory_filter_tradeindia():
    assert is_directory_domain("tradeindia.com") is True


def test_directory_filter_real_company():
    assert is_directory_domain("apexwater.in") is False
    assert is_directory_domain("https://www.apexwater.in") is False
    assert is_directory_domain("bestfillmachines.com") is False


def test_directory_filter_empty():
    assert is_directory_domain("") is False
    assert is_directory_domain("   ") is False


# ===== Company Creation =====

def test_new_company_creation(in_memory_db):
    candidate = DiscoveryCandidate(
        source="openserp",
        domain="newwater.com",
        company_name="New Water Technologies",
        website="https://newwater.com",
        city="Chennai",
    )
    result = _resolve_or_create_company(candidate, in_memory_db)
    in_memory_db.commit()

    assert result == "created"
    company = in_memory_db.scalars(
        select(Company).where(Company.domain == "newwater.com")
    ).first()
    assert company is not None
    assert company.canonical_name == "New Water Technologies"
    assert company.city == "Chennai"
    assert company.needs_review is True
    assert "auto_discovered" in company.review_reasons


def test_existing_company_domain_match(in_memory_db):
    _seed_company(in_memory_db, "Existing Co", "existing.com")
    in_memory_db.commit()

    candidate = DiscoveryCandidate(
        source="openserp",
        domain="existing.com",
        company_name="Existing Co Ltd",
        website="https://existing.com",
    )
    result = _resolve_or_create_company(candidate, in_memory_db)
    assert result in ("matched", "updated")

    # Should not create a duplicate
    companies = in_memory_db.scalars(
        select(Company).where(Company.domain == "existing.com")
    ).all()
    assert len(companies) == 1


def test_duplicate_domain_prevention(in_memory_db):
    candidate1 = DiscoveryCandidate(
        source="openserp",
        domain="unique.com",
        company_name="Unique Co",
        website="https://unique.com",
    )
    candidate2 = DiscoveryCandidate(
        source="google_places",
        domain="unique.com",
        company_name="Unique Company Pvt Ltd",
        website="https://www.unique.com",
    )

    result1 = _resolve_or_create_company(candidate1, in_memory_db)
    in_memory_db.commit()
    result2 = _resolve_or_create_company(candidate2, in_memory_db)
    in_memory_db.commit()

    assert result1 == "created"
    assert result2 in ("matched", "updated")

    companies = in_memory_db.scalars(
        select(Company).where(Company.domain == "unique.com")
    ).all()
    assert len(companies) == 1


def test_duplicate_normalized_name_prevention(in_memory_db):
    _seed_company(in_memory_db, "Apex Water Technologies Pvt Ltd", "apexwater.in")
    in_memory_db.commit()

    # Same normalized name, different domain
    candidate = DiscoveryCandidate(
        source="google_places",
        domain="",
        company_name="Apex Water Technologies Private Limited",
        website="",
    )
    result = _resolve_or_create_company(candidate, in_memory_db)
    assert result in ("matched", "updated")


def test_company_enrichment(in_memory_db):
    company = _seed_company(in_memory_db, "Test Co", "testco.com")
    in_memory_db.commit()

    candidate = DiscoveryCandidate(
        source="google_places",
        domain="testco.com",
        company_name="Test Co",
        city="Chennai",
        state="Tamil Nadu",
        address="No 45, Industrial Estate",
    )

    updated = _enrich_company(company, candidate, in_memory_db)
    assert updated is True
    assert company.city == "Chennai"
    assert company.state == "Tamil Nadu"
    assert company.address == "No 45, Industrial Estate"


def test_no_website_candidate_not_created(in_memory_db):
    """Candidates with no domain and no website should not become companies."""
    candidate = DiscoveryCandidate(
        source="openserp",
        domain="",
        company_name="",
        website="",
    )
    result = _resolve_or_create_company(candidate, in_memory_db)
    assert result == "matched"

    companies = in_memory_db.scalars(select(Company)).all()
    assert len(companies) == 0


# ===== SEO Result to Candidate Conversion =====

def test_seo_result_to_candidate():
    item = SEORankingItem(
        position=3,
        ranking_url="https://www.waterco.com/products",
        serp_title="WaterCo - Bottling Equipment",
        domain="waterco.com",
        snippet="Leading manufacturer",
        search_result_type="organic",
    )
    candidate = _seo_result_to_candidate(item, "rfc manufacturer Chennai", "rfc", "Chennai")

    assert candidate.source == "openserp"
    assert candidate.domain == "waterco.com"
    assert candidate.company_name == "WaterCo"
    assert candidate.rank == 3
    assert candidate.category == "rfc"
    assert candidate.city == "Chennai"


# ===== Pipeline Integration =====

def test_pipeline_with_mock_openserp(in_memory_db):
    """End-to-end test: OpenSERP discovery → company creation."""
    mock_results = [
        {
            "position": 1,
            "ranking_url": "https://www.realco.com/rfc",
            "serp_title": "RealCo - RFC Machines",
            "domain": "realco.com",
            "snippet": "RFC machine equipment",
            "search_result_type": "organic",
        },
        {
            "position": 2,
            "ranking_url": "https://www.indiamart.com/proddetail/rfc-123.html",
            "serp_title": "RFC Machine - IndiaMART",
            "domain": "indiamart.com",
            "snippet": "Directory listing",
            "search_result_type": "organic",
        },
    ]
    provider = MockSEOProvider(mock_results=mock_results)

    summary = run_discovery_pipeline(
        openserp_provider=provider,
        category="rfc",
        city="Chennai",
        max_queries=1,
        max_results=5,
        no_crawl=True,
        db_session=in_memory_db,
    )

    # IndiaMART should be filtered as directory
    assert summary.directories_ignored >= 1
    # Real company should be created
    assert summary.companies_created >= 1
    # SEO results should be stored
    assert summary.seo_results_stored >= 2

    # Verify company was created for realco.com
    company = in_memory_db.scalars(
        select(Company).where(Company.domain == "realco.com")
    ).first()
    assert company is not None

    # Verify no company was created for indiamart.com
    indiamart = in_memory_db.scalars(
        select(Company).where(Company.domain == "indiamart.com")
    ).first()
    assert indiamart is None


def test_pipeline_does_not_create_classifications_from_ranking(in_memory_db):
    """CRITICAL: Discovery/SEO ranking must NOT create classifications."""
    mock_results = [
        {
            "position": 1,
            "ranking_url": "https://www.waterplant.com",
            "serp_title": "Water Plant Manufacturer",
            "domain": "waterplant.com",
            "search_result_type": "organic",
        }
    ]
    provider = MockSEOProvider(mock_results=mock_results)

    summary = run_discovery_pipeline(
        openserp_provider=provider,
        category="rfc",
        city="Chennai",
        max_queries=1,
        max_results=5,
        no_crawl=True,
        db_session=in_memory_db,
    )

    # No classification should exist — classification requires Phase 3 evidence
    classifications = in_memory_db.scalars(select(CompanyClassification)).all()
    assert len(classifications) == 0


def test_pipeline_no_provider_returns_empty_summary():
    """Pipeline with no providers should return empty summary with no crash."""
    summary = run_discovery_pipeline(
        openserp_provider=None,
        places_provider=None,
        category="rfc",
        max_queries=1,
        max_results=5,
        no_crawl=True,
    )
    assert summary.candidates_discovered == 0
    assert summary.companies_created == 0


def test_pipeline_unknown_category():
    summary = run_discovery_pipeline(
        category="nonexistent_category",
        max_queries=1,
        max_results=5,
        no_crawl=True,
    )
    assert len(summary.failures) >= 1
    assert "Unknown category" in summary.failures[0]


def test_pipeline_shrink_wrapping_category_recognized():
    """Verify shrink_wrapping category is recognized without unknown category failure."""
    summary = run_discovery_pipeline(
        openserp_provider=None,
        places_provider=None,
        category="shrink_wrapping",
        max_queries=1,
        max_results=5,
        no_crawl=True,
    )
    assert not any("Unknown category" in f for f in summary.failures)
