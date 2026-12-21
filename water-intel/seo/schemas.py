from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field

class SEOSearchQuery(BaseModel):
    category: str
    keyword: str
    location: Optional[str] = None
    query_text: str
    search_engine: str = "google"

class SEORankingItem(BaseModel):
    position: int
    ranking_url: str
    serp_title: Optional[str] = None
    domain: Optional[str] = None
    snippet: Optional[str] = None
    search_result_type: str = "unknown"  # "organic", "local", "advertisement", "directory", "unknown"
    language: str = "en"
    country: str = "in"
    device: str = "desktop"
    location_context: Optional[str] = None
    company_id: Optional[int] = None

class SEOExecutionSummary(BaseModel):
    queries_generated: int = 0
    queries_executed: int = 0
    results_received: int = 0
    results_stored: int = 0
    results_skipped: int = 0
    companies_matched: int = 0
    unknown_domains: int = 0
    errors: List[str] = Field(default_factory=list)
