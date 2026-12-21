from abc import ABC, abstractmethod
from discovery.models import SearchResult


class SearchProvider(ABC):
    name: str

    @abstractmethod
    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        raise NotImplementedError
