import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timezone

from database.models import Base, Company, SEOResult, CompanyClassification
from seo.providers.mock import MockSEOProvider
from seo.collector import run_seo_collection


@pytest.fixture
def in_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    yield db
    db.close()


def _seed_company(db, domain: str):
    c = Company(
        canonical_name="Test Water Co",
        normalized_name="test water co",
        domain=domain,
        website=f"https://{domain}",
        first_discovered=datetime.now(timezone.utc),
        last_verified=datetime.now(timezone.utc)
    )
    db.add(c)
    db.flush()
    return c


MOCK_RESULTS = [
    {
        "position": 1,
        "ranking_url": "https://www.testwater.com/products",
        "serp_title": "Test Water Co – RFC Machine Manufacturer",
        "domain": "testwater.com",
        "snippet": "Leading manufacturer of RFC machines.",
        "search_result_type": "organic"
    },
    {
        "position": 2,
        "ranking_url": "https://unknownco.com/about",
        "serp_title": "Unknown Co – Water Systems",
        "domain": "unknownco.com",
        "snippet": "Supplier of water treatment systems.",
        "search_result_type": "organic"
    }
]


def test_collector_persists_seo_results(in_memory_db):
    provider = MockSEOProvider(mock_results=MOCK_RESULTS)
    summary = run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=10,
        dry_run=False,
        db_session=in_memory_db
    )
    assert summary.results_stored > 0
    rows = in_memory_db.scalars(select(SEOResult)).all()
    assert len(rows) > 0


def test_collector_stores_required_fields(in_memory_db):
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[0]])
    summary = run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=5,
        dry_run=False,
        db_session=in_memory_db
    )
    row = in_memory_db.scalars(select(SEOResult)).first()
    assert row is not None
    assert row.keyword is not None
    assert row.query is not None
    assert row.position > 0
    assert row.ranking_url is not None
    assert row.domain is not None
    assert row.city is not None
    assert row.search_engine == "mock"
    assert row.checked_at is not None
    assert row.location_context == "Chennai"
    assert row.search_result_type == "organic"


def test_collector_matches_known_company(in_memory_db):
    """When known company domain appears → company_id is populated"""
    company = _seed_company(in_memory_db, "testwater.com")
    
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[0]])
    summary = run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=5,
        dry_run=False,
        db_session=in_memory_db
    )
    row = in_memory_db.scalars(
        select(SEOResult).where(SEOResult.domain == "testwater.com")
    ).first()
    assert row is not None
    assert row.company_id == company.id
    assert summary.companies_matched >= 1


def test_collector_unknown_domain_has_null_company_id(in_memory_db):
    """Unknown domain → company_id is NULL"""
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[1]])
    run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=5,
        dry_run=False,
        db_session=in_memory_db
    )
    row = in_memory_db.scalars(
        select(SEOResult).where(SEOResult.domain == "unknownco.com")
    ).first()
    assert row is not None
    assert row.company_id is None


def test_dry_run_writes_nothing(in_memory_db):
    provider = MockSEOProvider(mock_results=MOCK_RESULTS)
    summary = run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=10,
        dry_run=True,
        db_session=in_memory_db
    )
    rows = in_memory_db.scalars(select(SEOResult)).all()
    assert len(rows) == 0
    assert summary.results_stored == 0


def test_deduplication_prevents_same_day_duplicates(in_memory_db):
    """Two runs on same day with same results → no duplicate rows"""
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[0]])
    run_seo_collection(
        provider=provider, category="rfc", city="Chennai",
        max_results_per_query=5, dry_run=False, db_session=in_memory_db
    )
    summary2 = run_seo_collection(
        provider=provider, category="rfc", city="Chennai",
        max_results_per_query=5, dry_run=False, db_session=in_memory_db
    )
    assert summary2.results_skipped >= summary2.results_stored


def test_deduplicates_repeated_result_within_provider_response(in_memory_db):
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[0], MOCK_RESULTS[0]])
    summary = run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        db_session=in_memory_db,
    )
    rows = in_memory_db.scalars(select(SEOResult)).all()
    assert len(rows) == summary.queries_generated == 9
    assert summary.results_stored == 9
    assert summary.results_skipped == 9


def test_seo_does_not_create_classifications(in_memory_db):
    """CRITICAL: SEO results must NOT automatically create Phase 3 classifications"""
    provider = MockSEOProvider(mock_results=MOCK_RESULTS)
    run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=10,
        dry_run=False,
        db_session=in_memory_db
    )
    # No CompanyClassification rows should have been created
    classifications = in_memory_db.scalars(select(CompanyClassification)).all()
    assert len(classifications) == 0


def test_seo_does_not_auto_create_companies(in_memory_db):
    """CRITICAL: SEO must NOT auto-create Company records for unknown domains"""
    provider = MockSEOProvider(mock_results=[MOCK_RESULTS[1]])
    run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        max_results_per_query=5,
        dry_run=False,
        db_session=in_memory_db
    )
    companies = in_memory_db.scalars(select(Company)).all()
    assert len(companies) == 0


def test_unknown_provider_result_type_is_not_assumed_organic(in_memory_db):
    provider = MockSEOProvider(mock_results=[{
        "position": 1,
        "ranking_url": "https://unknown-type.example/page",
    }])
    run_seo_collection(
        provider=provider,
        category="rfc",
        city="Chennai",
        db_session=in_memory_db,
    )
    row = in_memory_db.scalars(select(SEOResult)).first()
    assert row is not None
    assert row.search_result_type == "unknown"


def test_real_collection_rejects_sqlite_without_test_session():
    with pytest.raises(RuntimeError, match="PostgreSQL is required"):
        run_seo_collection(
            provider=MockSEOProvider(mock_results=MOCK_RESULTS),
            category="rfc",
            city="Chennai",
        )
