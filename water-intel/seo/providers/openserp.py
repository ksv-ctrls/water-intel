from __future__ import annotations

import logging
import re
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from config.settings import settings
from seo.providers.base import SEOProvider
from seo.schemas import SEORankingItem

logger = logging.getLogger(__name__)


class OpenSERPError(RuntimeError):
    """Raised for OpenSERP connection, HTTP, or response errors."""

    def __init__(self, message: str):
        super().__init__(message)
        self.safe_message = message


class OpenSERPProvider(SEOProvider):
    """
    SEO provider backed by a self-hosted OpenSERP instance.

    OpenSERP is free/open-source and requires no API key.
    See https://github.com/karust/openserp

    CRITICAL: SEO results are factual SERP observations only.
    They do NOT create or imply company classifications.
    """

    # OpenSERP endpoints per engine
    GOOGLE_ENDPOINT = "/google/search"

    def __init__(
        self,
        base_url: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self._base_url = (base_url or settings.openserp_base_url).rstrip("/")
        self._transport = transport
        if not self._base_url:
            raise RuntimeError(
                "Configure OPENSERP_BASE_URL before using OpenSERP provider."
            )

    @property
    def provider_name(self) -> str:
        return "openserp_google"

    def search(
        self,
        query: str,
        max_results: int = 10,
        country: str = "in",
        language: str = "en",
        device: str = "desktop",
        location_name: Optional[str] = None,
    ) -> list[SEORankingItem]:
        if max_results < 1:
            raise ValueError("max_results must be greater than zero.")

        params: dict[str, Any] = {
            "text": query,
            "lang": language,
            "limit": max_results,
        }

        payload = self._request(self.GOOGLE_ENDPOINT, params)
        return self._parse_results(
            payload, country, language, device, location_name
        )

    def _request(
        self,
        path: str,
        params: dict[str, Any],
    ) -> list[dict[str, Any]]:
        url = f"{self._base_url}{path}"
        try:
            with httpx.Client(
                transport=self._transport, timeout=30.0
            ) as client:
                response = client.get(url, params=params)
        except httpx.TimeoutException:
            raise OpenSERPError(
                "OpenSERP request timed out."
            ) from None
        except httpx.HTTPError:
            raise OpenSERPError(
                "OpenSERP request failed due to a network or transport error."
            ) from None

        if response.status_code >= 400:
            raise OpenSERPError(
                f"OpenSERP returned HTTP {response.status_code}."
            )

        try:
            payload = response.json()
        except ValueError:
            raise OpenSERPError(
                "OpenSERP returned an invalid JSON response."
            ) from None

        # OpenSERP returns a JSON array of results
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            # Some versions may wrap results in a dict
            return payload.get("results", payload.get("items", []))

        raise OpenSERPError(
            "OpenSERP returned an unexpected response structure."
        )

    @staticmethod
    def _parse_results(
        items: list[dict[str, Any]],
        country: str,
        language: str,
        device: str,
        location_name: Optional[str],
    ) -> list[SEORankingItem]:
        """
        Convert OpenSERP response items into normalized SEORankingItem objects.

        OpenSERP google search response items typically have:
          - url: str
          - title: str
          - description: str
          - position: int (1-based)
        """
        results: list[SEORankingItem] = []
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue

            url = item.get("url") or item.get("link") or ""
            if not isinstance(url, str) or not url.strip():
                continue

            # Position: use item's position if available, else index order
            position = item.get("position", index)
            if not isinstance(position, int) or position < 1:
                position = index

            # Extract domain from URL
            try:
                domain = urlparse(url).hostname or ""
                if domain.startswith("www."):
                    domain = domain[4:]
            except Exception:
                domain = ""

            results.append(
                SEORankingItem(
                    position=position,
                    ranking_url=url,
                    serp_title=item.get("title"),
                    domain=domain,
                    snippet=item.get("description") or item.get("snippet"),
                    search_result_type="organic",
                    language=language,
                    country=country,
                    device=device,
                    location_context=location_name,
                )
            )
        return results
