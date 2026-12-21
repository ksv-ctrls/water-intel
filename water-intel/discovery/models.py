from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class SearchResult:
    """Legacy search result — preserved for backward compatibility."""
    title: str
    url: str
    snippet: str = ""
    rank: int | None = None
    raw: dict[str, Any] | None = None


@dataclass
class DiscoveryCandidate:
    """
    Normalized discovery candidate from any provider (OpenSERP, Google Places, etc.).

    This is the common representation that feeds into the company ingestion pipeline.
    All providers normalize their results into DiscoveryCandidate objects.

    CRITICAL: source metadata (rank, query, place_id) is observational data only.
    It must NOT be used to infer company classification.
    """
    source: str  # "openserp", "google_places", "manual", etc.
    url: str = ""
    domain: str = ""
    company_name: str = ""
    website: str = ""

    # Contact / location
    phone: str = ""
    address: str = ""
    city: str = ""
    state: str = ""

    # Search-result metadata
    query: str = ""
    rank: Optional[int] = None
    title: str = ""
    snippet: str = ""

    # Google Places metadata
    place_id: str = ""
    maps_uri: str = ""
    business_status: str = ""
    types: list[str] = field(default_factory=list)

    # Discovery metadata
    category: str = ""
    evidence_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    # Pipeline state
    is_directory: bool = False
    rejected: bool = False
    reject_reason: str = ""
