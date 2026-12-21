from __future__ import annotations
import re
from typing import Optional
from urllib.parse import urlsplit, urlunsplit, parse_qs, urlencode

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "ref", "source", "igshid", "s"
}


def normalize_seo_domain(url_or_domain: str) -> str:
    """
    Normalise a ranking URL or domain to bare domain (no www, no scheme,
    no path, no tracking params). Consistent with Phase 3 domain normalization.
    Examples:
        https://www.example.com/products?utm_source=google  →  example.com
        http://sub.example.co.in/                           →  sub.example.co.in
        example.com                                         →  example.com
    """
    if not url_or_domain:
        return ""
    text = url_or_domain.strip().lower()
    if not text.startswith(("http://", "https://")):
        text = "https://" + text
    parts = urlsplit(text)
    host = (parts.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def normalize_ranking_url(url: str) -> str:
    """
    Normalize a ranking URL by removing tracking parameters and fragments.
    Lowercase scheme and host. Preserve path.
    """
    if not url:
        return ""
    try:
        candidate = url.strip()
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        elif not candidate.startswith(("http://", "https://")):
            candidate = "https://" + candidate
        parts = urlsplit(candidate)
        host = (parts.hostname or "").lower().rstrip(".")
        if host.startswith("www."):
            host = host[4:]
        if not host:
            return ""
        port = f":{parts.port}" if parts.port else ""
        scheme = parts.scheme.lower()
        path = parts.path.rstrip("/") or "/"
        # Filter tracking query params
        if parts.query:
            params = parse_qs(parts.query, keep_blank_values=False)
            filtered = {k: v for k, v in params.items() if k.lower() not in TRACKING_PARAMS}
            filtered_qs = urlencode(filtered, doseq=True)
        else:
            filtered_qs = ""
        return urlunsplit((scheme, f"{host}{port}", path, filtered_qs, ""))
    except Exception:
        return url


def normalize_serp_title(title: Optional[str]) -> Optional[str]:
    """
    Normalize SERP title by stripping leading/trailing whitespace and
    collapsing internal whitespace.
    """
    if not title:
        return None
    return re.sub(r"\s+", " ", title.strip())


def normalize_position(position) -> Optional[int]:
    """
    Parse and validate a search result position.
    Returns None if position is invalid.
    """
    try:
        pos = int(position)
        return pos if pos > 0 else None
    except (TypeError, ValueError):
        return None


def normalize_search_result_type(raw_type: Optional[str]) -> str:
    """
    Normalize result type to supported values:
    organic, local, advertisement, directory, unknown.
    Defaults to unknown if unrecognized.
    """
    valid_types = {"organic", "local", "advertisement", "directory", "unknown"}
    if not raw_type:
        return "unknown"
    lowered = raw_type.strip().lower()
    return lowered if lowered in valid_types else "unknown"
