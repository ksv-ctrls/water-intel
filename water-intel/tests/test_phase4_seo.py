import pytest
from seo.query_generator import generate_seo_queries


def test_category_filter_limits_keywords():
    queries = generate_seo_queries(category="rfc", city="Chennai")
    for q in queries:
        assert q.category == "rfc"


def test_city_filter_limits_locations():
    queries = generate_seo_queries(category="rfc", city="Chennai")
    for q in queries:
        assert q.location == "Chennai"


def test_no_duplicate_query_strings():
    queries = generate_seo_queries(category="bopp", city="Chennai")
    texts = [q.query_text for q in queries]
    assert len(texts) == len(set(t.lower() for t in texts))


def test_specific_keyword_filter():
    queries = generate_seo_queries(
        category="rfc",
        keyword="RFC machine manufacturer",
        city="Chennai"
    )
    assert len(queries) == 1
    assert "RFC machine manufacturer" in queries[0].query_text
    assert "Chennai" in queries[0].query_text


def test_custom_keyword_without_category_is_not_mislabeled():
    queries = generate_seo_queries(keyword="custom water plant search", city="Chennai")
    assert len(queries) == 1
    assert queries[0].category == "custom"
    assert queries[0].keyword == "custom water plant search"


def test_unknown_category_is_rejected_even_with_custom_keyword():
    with pytest.raises(ValueError, match="Unknown category code"):
        generate_seo_queries(category="not_a_category", keyword="custom term")


def test_all_categories_no_city_generates_multiple():
    queries = generate_seo_queries()
    assert len(queries) > 20


def test_query_text_contains_keyword_and_location():
    queries = generate_seo_queries(category="jar", city="Coimbatore")
    for q in queries:
        assert "Coimbatore" in q.query_text
        assert len(q.keyword) > 0


def test_search_engine_recorded():
    queries = generate_seo_queries(category="bopp", city="Chennai", search_engine="bing")
    for q in queries:
        assert q.search_engine == "bing"


def test_provider_factory_loads_configured_provider():
    from seo.providers.factory import create_seo_provider
    from seo.providers.mock import MockSEOProvider

    assert isinstance(
        create_seo_provider("seo.providers.mock:MockSEOProvider"), MockSEOProvider
    )


def test_provider_factory_requires_configuration(monkeypatch):
    from config.settings import settings
    from seo.providers.factory import create_seo_provider

    monkeypatch.setattr(settings, "seo_provider_class", None)
    with pytest.raises(RuntimeError, match="Configure SEO_PROVIDER_CLASS"):
        create_seo_provider()
