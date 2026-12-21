from __future__ import annotations
from abc import ABC, abstractmethod
from typing import List, Optional
from seo.schemas import SEORankingItem

class SEOProvider(ABC):
    """
    Abstract base class for all SEO search providers.
    Implementations must not alter Phase 3 classification logic.
    SEO results only record domain/URL appearances for search queries,
    not infer manufacturer/dealer/OEM status.
    """

    @abstractmethod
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
        Execute a search query and return ranked results.
        Must return only factual observations (position, URL, title, snippet).
        Must NOT infer or set company classification.
        """
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Returns the canonical provider name for storage."""
        ...
