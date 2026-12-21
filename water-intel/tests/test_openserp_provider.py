"""Tests for the OpenSERP provider."""
from __future__ import annotations

import json

import httpx
import pytest

from seo.providers.openserp import OpenSERPError, OpenSERPProvider


def _transport(handler):
    return httpx.MockTransport(handler)


SAMPLE_OPENSERP_RESPONSE = [
    {
        "url": "https://www.example-water.com/rfc-machine",
        "title": "Example Water Co - RFC Machine Manufacturer",
        "description": "Leading manufacturer of automatic RFC machines in Chennai.",
        "position": 1,
    },
    {
        "url": "https://another-machinery.in/products",
        "title": "Another Machinery - Water Plant Equipment",
        "description": "Supplier of water bottling equipment.",
        "position": 2,
    },
]


def test_successful_search_returns_ranked_items():
    def handler(request):
        assert request.method == "GET"
        assert "/google/search" in request.url.path
        params = dict(request.url.params)
        assert params["text"] == "RFC machine manufacturer Chennai"
        assert params["lang"] == "en"
        assert params["limit"] == "5"
        return httpx.Response(200, json=SAMPLE_OPENSERP_RESPONSE)

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    results = provider.search(
        "RFC machine manufacturer Chennai",
        max_results=5,
        location_name="Chennai",
    )

    assert len(results) == 2
    assert results[0].position == 1
    assert results[0].ranking_url == "https://www.example-water.com/rfc-machine"
    assert results[0].serp_title == "Example Water Co - RFC Machine Manufacturer"
    assert results[0].snippet == "Leading manufacturer of automatic RFC machines in Chennai."
    assert results[0].domain == "example-water.com"
    assert results[0].search_result_type == "organic"
    assert results[0].language == "en"
    assert results[0].country == "in"
    assert results[0].location_context == "Chennai"
    assert provider.provider_name == "openserp_google"


def test_parsing_normalizes_www_domain():
    response_data = [
        {"url": "https://www.test-domain.com/page", "title": "Test", "position": 1}
    ]

    def handler(request):
        return httpx.Response(200, json=response_data)

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    results = provider.search("query")
    assert results[0].domain == "test-domain.com"


def test_empty_response_returns_empty_list():
    def handler(request):
        return httpx.Response(200, json=[])

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    results = provider.search("query")
    assert results == []


def test_http_error_raises_openserp_error():
    def handler(request):
        return httpx.Response(500, text="Internal Server Error")

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    with pytest.raises(OpenSERPError, match="HTTP 500"):
        provider.search("query")


def test_timeout_raises_openserp_error():
    def handler(request):
        raise httpx.ReadTimeout("Connection timed out")

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    with pytest.raises(OpenSERPError, match="timed out"):
        provider.search("query")


def test_connection_error_raises_openserp_error():
    def handler(request):
        raise httpx.ConnectError("Connection refused")

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    with pytest.raises(OpenSERPError, match="network or transport"):
        provider.search("query")


def test_malformed_json_raises_openserp_error():
    def handler(request):
        return httpx.Response(200, content=b"not json{{{")

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    with pytest.raises(OpenSERPError, match="invalid JSON"):
        provider.search("query")


def test_unexpected_structure_raises_openserp_error():
    def handler(request):
        return httpx.Response(200, json="just a string")

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    with pytest.raises(OpenSERPError, match="unexpected response"):
        provider.search("query")


def test_dict_wrapped_response_is_handled():
    """Some OpenSERP versions may wrap results in a dict."""
    def handler(request):
        return httpx.Response(200, json={
            "results": [
                {"url": "https://example.com", "title": "Test", "position": 1}
            ]
        })

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    results = provider.search("query")
    assert len(results) == 1
    assert results[0].ranking_url == "https://example.com"


def test_skips_items_without_url():
    def handler(request):
        return httpx.Response(200, json=[
            {"title": "No URL", "position": 1},
            {"url": "https://valid.com", "title": "Has URL", "position": 2},
        ])

    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(handler),
    )
    results = provider.search("query")
    assert len(results) == 1
    assert results[0].ranking_url == "https://valid.com"


def test_invalid_max_results_raises_value_error():
    provider = OpenSERPProvider(
        base_url="http://localhost:7000",
        transport=_transport(lambda r: httpx.Response(200, json=[])),
    )
    with pytest.raises(ValueError, match="greater than zero"):
        provider.search("query", max_results=0)


def test_factory_loads_openserp_provider(monkeypatch):
    from config.settings import settings
    from seo.providers.factory import create_seo_provider

    monkeypatch.setattr(settings, "openserp_base_url", "http://test:7000")

    provider = create_seo_provider("seo.providers.openserp:OpenSERPProvider")
    assert isinstance(provider, OpenSERPProvider)
    assert provider.provider_name == "openserp_google"
