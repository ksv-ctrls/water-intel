from __future__ import annotations
from typing import List, Optional
from seo.providers.base import SEOProvider
from seo.schemas import SEORankingItem


class MockSEOProvider(SEOProvider):
    """
    Mock SEO provider for tests.
    Uses pre-defined result fixtures — never hits live search engines.
    Does NOT fabricate or imply company classifications.
    """

    def __init__(self, mock_results: Optional[List[dict]] = None):
        self._mock_results = mock_results or []

    @property
    def provider_name(self) -> str:
        return "mock"

    def search(
        self,
        query: str,
        max_results: int = 10,
        country: str = "in",
        language: str = "en",
        device: str = "desktop",
        location_name: Optional[str] = None,
    ) -> List[SEORankingItem]:
        """
        Return pre-defined mock results.
        Each mock result dict may have:
            position, ranking_url, serp_title, domain, snippet, search_result_type
        """
        items = []
        for i, r in enumerate(self._mock_results[:max_results], start=1):
            items.append(SEORankingItem(
                position=r.get("position", i),
                ranking_url=r.get("ranking_url", f"https://example{i}.com"),
                serp_title=r.get("serp_title"),
                domain=r.get("domain"),
                snippet=r.get("snippet"),
                search_result_type=r.get("search_result_type", "unknown"),
                language=language,
                country=country,
                device=device,
                location_context=r.get("location_context", location_name),
            ))
        return items
