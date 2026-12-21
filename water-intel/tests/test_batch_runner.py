"""
Tests for full Tamil Nadu batch discovery runner.
Validates category/city taxonomy, query expansion variants, and batch runner orchestration.
"""
import pytest
from discovery.batch_runner import (
    CATEGORIES,
    CITIES,
    BATCH_QUERIES,
    CombinationSummary,
    BatchRunStats,
    _process_single_combination,
)
from discovery.models import DiscoveryCandidate


def test_batch_categories_and_cities():
    assert len(CATEGORIES) == 5
    assert "packaged_water" in CATEGORIES
    assert "rfc" in CATEGORIES
    assert "bopp" in CATEGORIES
    assert "shrink_wrapping" in CATEGORIES
    assert "jar" in CATEGORIES

    assert len(CITIES) == 9
    expected_cities = [
        "Chennai", "Coimbatore", "Madurai", "Salem",
        "Tiruppur", "Erode", "Hosur", "Trichy", "Vellore"
    ]
    for c in expected_cities:
        assert c in CITIES


def test_batch_query_expansion():
    for cat in CATEGORIES:
        assert cat in BATCH_QUERIES
        queries = BATCH_QUERIES[cat]
        assert len(queries) >= 6
        assert all(isinstance(q, str) and len(q) > 5 for q in queries)


class MockPlacesProvider:
    def __init__(self, candidates):
        self._candidates = candidates

    def search(self, query, location=None, max_results=10, category=""):
        return list(self._candidates)


def test_process_single_combination(db):
    candidate = DiscoveryCandidate(
        source="google_places",
        url="https://mockplant.example.com",
        domain="mockplant.example.com",
        company_name="Mock Plant Technologies",
        website="https://mockplant.example.com",
        phone="+91 98765 43210",
        address="SIDCO Industrial Estate, Coimbatore",
        city="Coimbatore",
        place_id="ChIJmockPlace123",
        maps_uri="https://maps.google.com/?cid=mock",
        business_status="OPERATIONAL",
        types=["manufacturer", "point_of_interest"],
        query="RFC machine manufacturer",
        category="rfc",
    )

    mock_provider = MockPlacesProvider([candidate])
    summary = CombinationSummary(category="rfc", city="Coimbatore")
    stats = BatchRunStats()
    seen_domains = set()
    crawled_domains = set()

    _process_single_combination(
        db=db,
        category="rfc",
        city="Coimbatore",
        query_variants=["RFC machine manufacturer"],
        places_provider=mock_provider,
        openserp_provider=None,
        max_results=5,
        no_crawl=True,
        request_delay=0.0,
        summary=summary,
        stats=stats,
        seen_domains_across_batch=seen_domains,
        crawled_domains_across_batch=crawled_domains,
    )

    assert summary.candidates == 1
    assert summary.new_companies == 1
    assert summary.directories == 0
    assert stats.new_companies_created == 1
    assert "mockplant.example.com" in seen_domains

    # Running a second time with the same place candidate should match existing and not duplicate company
    summary2 = CombinationSummary(category="rfc", city="Coimbatore")
    _process_single_combination(
        db=db,
        category="rfc",
        city="Coimbatore",
        query_variants=["RFC machine manufacturer"],
        places_provider=mock_provider,
        openserp_provider=None,
        max_results=5,
        no_crawl=True,
        request_delay=0.0,
        summary=summary2,
        stats=stats,
        seen_domains_across_batch=seen_domains,
        crawled_domains_across_batch=crawled_domains,
    )

    assert summary2.matched == 1
    assert summary2.new_companies == 0
