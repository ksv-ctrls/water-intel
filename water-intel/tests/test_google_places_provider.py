"""Tests for the Google Places discovery provider."""
from __future__ import annotations

import json

import httpx
import pytest

from discovery.providers.google_places import GooglePlacesError, GooglePlacesProvider


def _transport(handler):
    return httpx.MockTransport(handler)


SAMPLE_PLACES_RESPONSE = {
    "places": [
        {
            "id": "ChIJ_test_place_id_1",
            "displayName": {"text": "Apex Water Technologies Pvt Ltd"},
            "formattedAddress": "No 45, Industrial Estate, Ambattur, Chennai 600058",
            "websiteUri": "https://www.apexwater.in",
            "internationalPhoneNumber": "+91 44 2625 1234",
            "googleMapsUri": "https://maps.google.com/?cid=12345",
            "businessStatus": "OPERATIONAL",
            "types": ["point_of_interest", "establishment"],
        },
        {
            "id": "ChIJ_test_place_id_2",
            "displayName": {"text": "BestFill Machines India"},
            "formattedAddress": "Plot 12, SIDCO Nagar, Chennai 600039",
            "websiteUri": "https://bestfillmachines.com",
            "nationalPhoneNumber": "044-2345-6789",
            "businessStatus": "OPERATIONAL",
            "types": ["point_of_interest"],
        },
    ]
}


def test_successful_search_returns_candidates():
    def handler(request):
        assert request.method == "POST"
        assert "places.googleapis.com" in request.url.host
        assert "X-Goog-FieldMask" in request.headers
        # Verify API key is in header, not in URL
        assert "X-Goog-Api-Key" in request.headers
        body = json.loads(request.content)
        assert "RFC machine manufacturer" in body["textQuery"]
        return httpx.Response(200, json=SAMPLE_PLACES_RESPONSE)

    provider = GooglePlacesProvider(
        api_key="test-key-123",
        transport=_transport(handler),
    )
    candidates = provider.search(
        "RFC machine manufacturer",
        location="Chennai",
        category="rfc",
    )

    assert len(candidates) == 2
    assert candidates[0].source == "google_places"
    assert candidates[0].company_name == "Apex Water Technologies Pvt Ltd"
    assert candidates[0].website == "https://www.apexwater.in"
    assert candidates[0].domain == "apexwater.in"
    assert candidates[0].phone == "+91 44 2625 1234"
    assert candidates[0].address == "No 45, Industrial Estate, Ambattur, Chennai 600058"
    assert candidates[0].place_id == "ChIJ_test_place_id_1"
    assert candidates[0].maps_uri == "https://maps.google.com/?cid=12345"
    assert candidates[0].business_status == "OPERATIONAL"
    assert candidates[0].category == "rfc"

    assert candidates[1].company_name == "BestFill Machines India"
    assert candidates[1].domain == "bestfillmachines.com"
    assert candidates[1].phone == "044-2345-6789"


def test_parsing_strips_www_from_domain():
    response = {
        "places": [{
            "id": "test",
            "displayName": {"text": "Test Co"},
            "websiteUri": "https://www.example.com/page",
        }]
    }

    def handler(request):
        return httpx.Response(200, json=response)

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    candidates = provider.search("query")
    assert candidates[0].domain == "example.com"


def test_empty_results_returns_empty_list():
    def handler(request):
        return httpx.Response(200, json={"places": []})

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    candidates = provider.search("obscure query")
    assert candidates == []


def test_no_places_key_returns_empty_list():
    def handler(request):
        return httpx.Response(200, json={})

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    candidates = provider.search("query")
    assert candidates == []


def test_api_error_raises_google_places_error():
    def handler(request):
        return httpx.Response(403, json={
            "error": {"message": "API key not valid. Please pass a valid API key."}
        })

    provider = GooglePlacesProvider(
        api_key="bad-key",
        transport=_transport(handler),
    )
    with pytest.raises(GooglePlacesError, match="HTTP 403"):
        provider.search("query")


def test_missing_key_raises_error():
    with pytest.raises(GooglePlacesError, match="GOOGLE_PLACES_API_KEY"):
        GooglePlacesProvider(api_key="")


def test_none_key_raises_error(monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "google_places_api_key", None)
    with pytest.raises(GooglePlacesError, match="GOOGLE_PLACES_API_KEY"):
        GooglePlacesProvider(api_key=None)


def test_request_limit_raises_error():
    def handler(request):
        return httpx.Response(200, json={"places": []})

    provider = GooglePlacesProvider(
        api_key="test-key",
        max_requests=1,
        transport=_transport(handler),
    )
    # First request should succeed
    provider.search("query1")
    # Second request should fail
    with pytest.raises(GooglePlacesError, match="request limit reached"):
        provider.search("query2")


def test_timeout_raises_error():
    def handler(request):
        raise httpx.ReadTimeout("Connection timed out")

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    with pytest.raises(GooglePlacesError, match="timed out"):
        provider.search("query")


def test_malformed_response_raises_error():
    def handler(request):
        return httpx.Response(200, content=b"not json")

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    with pytest.raises(GooglePlacesError, match="invalid JSON"):
        provider.search("query")


def test_error_message_does_not_expose_api_key():
    api_key = "super-secret-places-key"

    def handler(request):
        return httpx.Response(400, json={
            "error": {"message": f"Invalid key: {api_key}"}
        })

    provider = GooglePlacesProvider(
        api_key=api_key,
        transport=_transport(handler),
    )
    with pytest.raises(GooglePlacesError) as exc_info:
        provider.search("query")

    assert api_key not in str(exc_info.value)


def test_provider_name():
    def handler(request):
        return httpx.Response(200, json={"places": []})

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    assert provider.provider_name == "google_places"


def test_requests_remaining():
    def handler(request):
        return httpx.Response(200, json={"places": []})

    provider = GooglePlacesProvider(
        api_key="test-key",
        max_requests=10,
        transport=_transport(handler),
    )
    assert provider.requests_remaining == 10
    provider.search("query")
    assert provider.requests_remaining == 9


def test_place_without_name_is_skipped():
    response = {
        "places": [
            {"id": "test1", "displayName": {"text": ""}},
            {"id": "test2", "displayName": {"text": "Valid Co"}},
        ]
    }

    def handler(request):
        return httpx.Response(200, json=response)

    provider = GooglePlacesProvider(
        api_key="test-key",
        transport=_transport(handler),
    )
    candidates = provider.search("query")
    assert len(candidates) == 1
    assert candidates[0].company_name == "Valid Co"
