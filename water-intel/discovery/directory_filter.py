"""
Directory and aggregator domain filtering.

Domains in DIRECTORY_DOMAINS are known aggregators, directories, or social platforms
whose listing pages should NOT be treated as company records.

SEO results from these domains are still stored as evidence/observations,
but they must NOT automatically create Company records.
"""
from __future__ import annotations

from urllib.parse import urlparse

# Known directory / aggregator / social domains
DIRECTORY_DOMAINS: set[str] = {
    # Indian B2B directories
    "indiamart.com",
    "dir.indiamart.com",
    "tradeindia.com",
    "exportersindia.com",
    "justdial.com",
    "sulekha.com",
    "yellowpages.in",
    "aajjo.com",
    "go4worldbusiness.com",
    "infoisinfo.co.in",
    "dial4trade.com",
    "grotal.com",
    "bizearch.com",

    # Global directories
    "alibaba.com",
    "thomasnet.com",
    "globalsources.com",
    "made-in-china.com",
    "kompass.com",
    "europages.com",
    "dnb.com",

    # Social / search / video
    "youtube.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "pinterest.com",
    "reddit.com",
    "quora.com",
    "medium.com",
    "blogspot.com",
    "wordpress.com",

    # Search engines
    "google.com",
    "google.co.in",
    "bing.com",
    "yahoo.com",
    "duckduckgo.com",

    # Wikipedia / reference
    "wikipedia.org",
    "en.wikipedia.org",

    # Map / review
    "maps.google.com",
    "yelp.com",
    "glassdoor.com",
    "glassdoor.co.in",
    "ambitionbox.com",
}


def _normalize_domain(domain: str) -> str:
    """Strip www. prefix and lowercase."""
    d = domain.strip().lower()
    if d.startswith("www."):
        d = d[4:]
    return d


def is_directory_domain(domain_or_url: str) -> bool:
    """
    Check if a domain or URL belongs to a known directory/aggregator.

    Returns True if the domain (or any parent domain) is in DIRECTORY_DOMAINS.
    """
    if not domain_or_url:
        return False

    # Extract domain from URL if needed
    text = domain_or_url.strip().lower()
    if text.startswith(("http://", "https://")):
        try:
            parsed = urlparse(text)
            domain = parsed.hostname or ""
        except Exception:
            return False
    else:
        domain = text

    domain = _normalize_domain(domain)
    if not domain:
        return False

    # Check exact match
    if domain in DIRECTORY_DOMAINS:
        return True

    # Check parent domains (e.g., dir.indiamart.com → indiamart.com)
    parts = domain.split(".")
    for i in range(1, len(parts) - 1):
        parent = ".".join(parts[i:])
        if parent in DIRECTORY_DOMAINS:
            return True

    return False
