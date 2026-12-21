from discovery.query_generator import generate_queries
from discovery.normalize import normalize_url, extract_domain
from discovery.taxonomy import CATEGORIES


def test_bopp_query_generation():
    rows = generate_queries("bopp", city="Chennai")
    assert rows
    assert any("BOPP" in row["query"] or "bopp" in row["query"].lower() for row in rows)


def test_shrink_wrapping_query_generation():
    rows = generate_queries("shrink_wrapping", city="Chennai")
    assert rows
    queries = [row["query"].lower() for row in rows]
    assert any("automatic shrink wrapping machine manufacturer" in q for q in queries)
    assert any("shrink wrapping machine manufacturer" in q for q in queries)
    assert any("automatic shrink wrapper machine manufacturer" in q for q in queries)


def test_shrink_wrapper_query_generation_alias():
    rows_wrapping = generate_queries("shrink_wrapping", city="Chennai")
    rows_wrapper = generate_queries("shrink_wrapper", city="Chennai")
    assert len(rows_wrapping) == len(rows_wrapper)
    assert [r["term"] for r in rows_wrapping] == [r["term"] for r in rows_wrapper]


def test_all_five_taxonomy_categories_supported():
    expected_categories = {"packaged_water", "rfc", "bopp", "shrink_wrapping", "jar"}
    assert expected_categories == set(CATEGORIES.keys())
    for cat in expected_categories:
        rows = generate_queries(cat, city="Chennai")
        assert len(rows) > 0


def test_url_normalization():
    url = "HTTPS://Example.COM/products/?utm_source=google&utm_medium=cpc"
    assert normalize_url(url) == "https://example.com/products"


def test_domain():
    assert extract_domain("https://www.example.com/about") == "example.com"
