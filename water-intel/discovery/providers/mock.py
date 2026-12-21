from discovery.models import SearchResult
from discovery.providers.base import SearchProvider


class MockSearchProvider(SearchProvider):
    name = "mock"

    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        return [
            SearchResult(
                title="Example Water Machinery Manufacturer",
                url="https://example.com/products/rfc?utm_source=test",
                snippet=f"Mock result for: {query}",
                rank=1,
                raw={"mock": True},
            )
        ][:limit]
