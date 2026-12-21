from __future__ import annotations

import logging
import re
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from config.settings import settings
from discovery.models import DiscoveryCandidate

logger = logging.getLogger(__name__)


class GooglePlacesError(RuntimeError):
    """Raised for Google Places API errors — never exposes the API key."""

    def __init__(self, message: str):
        super().__init__(message)
        self.safe_message = message


class GooglePlacesProvider:
    """
    Discovery provider using the Google Places API (New).

    This is a business-entity discovery provider, NOT an SEO provider.
    It finds real businesses with verified addresses, phone numbers, and websites.

    CRITICAL RULES:
    - Google Places category/type does NOT determine industrial classification.
    - Classification must go through the Phase 3 evidence-based pipeline.
    - Never log or print the API key.
    - Respect GOOGLE_PLACES_MAX_REQUESTS limit.
    """

    BASE_URL = "https://places.googleapis.com/v1/places:searchText"

    # Field mask — only request what we need
    FIELD_MASK = ",".join([
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.websiteUri",
        "places.nationalPhoneNumber",
        "places.internationalPhoneNumber",
        "places.googleMapsUri",
        "places.businessStatus",
        "places.types",
    ])

    def __init__(
        self,
        api_key: Optional[str] = None,
        max_requests: Optional[int] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self._api_key = api_key if api_key is not None else settings.google_places_api_key
        self._max_requests = max_requests or settings.google_places_max_requests
        self._request_count = 0
        self._transport = transport

        if not self._api_key:
            raise GooglePlacesError(
                "Configure GOOGLE_PLACES_API_KEY before using Google Places provider."
            )

    @property
    def provider_name(self) -> str:
        return "google_places"

    @property
    def requests_remaining(self) -> int:
        return max(0, self._max_requests - self._request_count)

    def search(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: int = 20,
        category: str = "",
    ) -> list[DiscoveryCandidate]:
        """
        Search Google Places for businesses matching the query.

        Args:
            query: Text search query (e.g., "RFC machine manufacturer")
            location: City/area to restrict results (e.g., "Chennai")
            max_results: Maximum number of results
            category: Category code for metadata tracking

        Returns:
            List of DiscoveryCandidate objects
        """
        if self._request_count >= self._max_requests:
            raise GooglePlacesError(
                f"Google Places request limit reached ({self._max_requests}). "
                "Refusing to make additional requests."
            )

        # Build the text query — include location if provided
        text_query = query
        if location and location.strip():
            text_query = f"{query} in {location.strip()}"

        payload = {
            "textQuery": text_query,
            "maxResultCount": min(max_results, 20),  # API max is 20
            "languageCode": "en",
        }

        response_data = self._request(payload)
        self._request_count += 1

        places = response_data.get("places", [])
        if not isinstance(places, list):
            logger.warning("Google Places returned unexpected 'places' format.")
            return []

        candidates = []
        for place in places:
            candidate = self._place_to_candidate(place, query, category, location)
            if candidate:
                candidates.append(candidate)

        logger.info(
            "Google Places: query=%r location=%r → %d candidates (request %d/%d)",
            query, location, len(candidates),
            self._request_count, self._max_requests,
        )
        return candidates

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute a Google Places API request with safe error handling."""
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self._api_key,
            "X-Goog-FieldMask": self.FIELD_MASK,
        }

        try:
            with httpx.Client(
                transport=self._transport, timeout=30.0
            ) as client:
                response = client.post(
                    self.BASE_URL,
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException:
            raise GooglePlacesError(
                "Google Places request timed out."
            ) from None
        except httpx.HTTPError:
            raise GooglePlacesError(
                "Google Places request failed due to a network or transport error."
            ) from None

        if response.status_code >= 400:
            # Extract error message safely — never include API key
            try:
                error_body = response.json()
                error_msg = error_body.get("error", {}).get("message", "")
            except (ValueError, AttributeError):
                error_msg = ""

            safe_msg = self._redact_key(error_msg)
            raise GooglePlacesError(
                f"Google Places API returned HTTP {response.status_code}"
                f"{': ' + safe_msg if safe_msg else ''}."
            )

        try:
            result = response.json()
        except ValueError:
            raise GooglePlacesError(
                "Google Places returned an invalid JSON response."
            ) from None

        if not isinstance(result, dict):
            raise GooglePlacesError(
                "Google Places returned an unexpected response structure."
            )

        return result

    def _place_to_candidate(
        self,
        place: dict[str, Any],
        query: str,
        category: str,
        location: Optional[str],
    ) -> Optional[DiscoveryCandidate]:
        """Convert a Google Places result into a DiscoveryCandidate."""
        if not isinstance(place, dict):
            return None

        place_id = place.get("id", "")
        display_name = place.get("displayName", {})
        name = display_name.get("text", "") if isinstance(display_name, dict) else str(display_name)
        if not name:
            return None

        website = place.get("websiteUri", "")
        domain = ""
        if website:
            try:
                parsed = urlparse(website)
                domain = (parsed.hostname or "").lower()
                if domain.startswith("www."):
                    domain = domain[4:]
            except Exception:
                pass

        phone = (
            place.get("internationalPhoneNumber")
            or place.get("nationalPhoneNumber")
            or ""
        )

        return DiscoveryCandidate(
            source="google_places",
            url=website,
            domain=domain,
            company_name=name,
            website=website,
            phone=phone,
            address=place.get("formattedAddress", ""),
            city=location or "",
            place_id=place_id,
            maps_uri=place.get("googleMapsUri", ""),
            business_status=place.get("businessStatus", ""),
            types=place.get("types", []) if isinstance(place.get("types"), list) else [],
            query=query,
            category=category,
            raw=place,
        )

    def _redact_key(self, text: str) -> str:
        """Remove any accidental API key exposure from error messages."""
        if not text or not self._api_key:
            return text
        safe = str(text)[:500]
        safe = safe.replace(self._api_key, "<redacted>")
        # Also redact partial key patterns
        safe = re.sub(r"(?i)(key=)[^\s&\"']+", r"\1<redacted>", safe)
        return safe
