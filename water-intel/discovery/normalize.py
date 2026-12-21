from urllib.parse import urlsplit, urlunsplit
import tldextract


TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "ref", "source",
}


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())

    scheme = parts.scheme.lower() or "https"
    host = (parts.hostname or "").lower().rstrip(".")

    path = parts.path or "/"
    if path != "/":
        path = path.rstrip("/")

    # Keep only non-tracking query parameters.
    params = []
    if parts.query:
        for item in parts.query.split("&"):
            key = item.split("=", 1)[0].lower()
            if key not in TRACKING_PARAMS:
                params.append(item)

    query = "&".join(params)

    return urlunsplit((scheme, host, path, query, ""))


def extract_domain(url: str) -> str | None:
    ext = tldextract.extract(url)
    if not ext.domain or not ext.suffix:
        return None
    return f"{ext.domain}.{ext.suffix}".lower()
