from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from discovery.taxonomy import CATEGORIES

GENERIC = {"info", "sales", "contact", "enquiry", "inquiry", "support", "admin", "office", "marketing", "business", "hello", "accounts"}


@dataclass
class CompanyEnrichment:
    website: str
    title: str = ""
    emails: list[str] = None
    phones: list[str] = None
    products: list[str] = None
    category_hits: dict[str, list[str]] = None
    evidence: list[dict] = None
    crawl_status: str = "success"

    def to_dict(self):
        return asdict(self)


def extract_company(pages, website: str) -> CompanyEnrichment:
    pages = list(pages)
    emails = sorted(
        {e for p in pages for e in (p.emails or [])},
        key=lambda e: (0 if e.split("@")[0].lower() in GENERIC else 1, e),
    )
    phones = sorted({x for p in pages for x in (p.phones or [])})
    hits, evidence = {}, []
    for p in pages:
        hay = f"{p.title or ''} {p.text or ''}".lower()
        for key, cfg in CATEGORIES.items():
            matched = [t for t in cfg["terms"] if t.lower() in hay]
            if matched:
                hits.setdefault(key, []).extend(matched)
                term = matched[0]
                m = re.search(re.escape(term), p.text or "", re.I)
                excerpt = (p.text or "")[
                    max(0, (m.start() if m else 0) - 90) : (m.end() if m else 180) + 90
                ]
                evidence.append({
                    "url": p.url,
                    "category": key,
                    "matched_terms": sorted(set(matched)),
                    "excerpt": excerpt,
                })

    # Classify overall crawl_status
    if not pages:
        crawl_status = "empty_response"
    elif any(getattr(p, "crawl_status", None) == "cloudflare_challenge" for p in pages):
        crawl_status = "cloudflare_challenge"
    elif any(getattr(p, "crawl_status", None) == "dns_error" for p in pages):
        crawl_status = "dns_error"
    elif any(getattr(p, "crawl_status", None) == "robots_blocked" for p in pages):
        crawl_status = "robots_blocked"
    elif any(getattr(p, "crawl_status", None) == "http_error" for p in pages) and not any(
        getattr(p, "crawl_status", None) == "success" for p in pages
    ):
        crawl_status = "http_error"
    elif any(getattr(p, "crawl_status", None) == "empty_response" for p in pages) and not any(
        getattr(p, "crawl_status", None) == "success" for p in pages
    ):
        crawl_status = "empty_response"
    elif not emails and not phones and not hits:
        crawl_status = "extraction_empty"
    else:
        crawl_status = "success"

    return CompanyEnrichment(
        website=website,
        title=next((p.title for p in pages if p.title), ""),
        emails=emails,
        phones=phones,
        products=list(hits),
        category_hits={k: sorted(set(v)) for k, v in hits.items()},
        evidence=evidence,
        crawl_status=crawl_status,
    )
