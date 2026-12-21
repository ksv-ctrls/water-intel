import pytest
from seo.normalize import (
    normalize_seo_domain,
    normalize_ranking_url,
    normalize_serp_title,
    normalize_position,
    normalize_search_result_type,
)


def test_normalize_domain_strips_www_and_scheme():
    assert normalize_seo_domain("https://www.example.com/products?utm_source=google") == "example.com"


def test_normalize_domain_preserves_subdomain():
    assert normalize_seo_domain("http://sub.example.co.in/") == "sub.example.co.in"


def test_normalize_domain_bare():
    assert normalize_seo_domain("example.com") == "example.com"


def test_normalize_domain_empty():
    assert normalize_seo_domain("") == ""


def test_normalize_ranking_url_strips_tracking():
    url = "https://www.example.com/products?utm_source=google&utm_medium=cpc"
    result = normalize_ranking_url(url)
    assert "utm_source" not in result
    assert "example.com" in result


def test_normalize_ranking_url_preserves_path():
    url = "https://example.com/about-us"
    result = normalize_ranking_url(url)
    assert "about-us" in result


def test_normalize_ranking_url_canonicalizes_www_and_bare_domains():
    assert normalize_ranking_url("www.example.com/") == "https://example.com/"
    assert normalize_ranking_url("//www.example.com/page") == "https://example.com/page"


def test_normalize_serp_title_strips_whitespace():
    assert normalize_serp_title("  Apex  Water   Tech  ") == "Apex Water Tech"


def test_normalize_serp_title_none():
    assert normalize_serp_title(None) is None


def test_normalize_position_valid():
    assert normalize_position(1) == 1
    assert normalize_position("5") == 5


def test_normalize_position_invalid():
    assert normalize_position(0) is None
    assert normalize_position(-1) is None
    assert normalize_position("abc") is None


def test_normalize_search_result_type_valid():
    assert normalize_search_result_type("organic") == "organic"
    assert normalize_search_result_type("LOCAL") == "local"
    assert normalize_search_result_type("advertisement") == "advertisement"
    assert normalize_search_result_type("directory") == "directory"


def test_normalize_search_result_type_unknown():
    assert normalize_search_result_type("something_weird") == "unknown"
    assert normalize_search_result_type(None) == "unknown"
    assert normalize_search_result_type("") == "unknown"
