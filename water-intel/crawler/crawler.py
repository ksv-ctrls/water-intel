from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+91[\s\-]?)?(?:0\d{2,4}[\s\-]?)?\d{5}[\s\-]?\d{5}(?!\d)"
)
PDF_RE = re.compile(r"\.pdf(?:$|[?#])", re.I)

# Canonical Crawl Statuses
CRAWL_STATUS_SUCCESS = "success"
CRAWL_STATUS_DNS_ERROR = "dns_error"
CRAWL_STATUS_ROBOTS_BLOCKED = "robots_blocked"
CRAWL_STATUS_CLOUDFLARE_CHALLENGE = "cloudflare_challenge"
CRAWL_STATUS_HTTP_ERROR = "http_error"
CRAWL_STATUS_EMPTY_RESPONSE = "empty_response"
CRAWL_STATUS_EXTRACTION_EMPTY = "extraction_empty"


def is_cloudflare_challenge(
    status: Optional[int], html: str, headers: Optional[Mapping[str, str]] = None
) -> bool:
    """Detect Cloudflare, Turnstile, or anti-DDoS browser verification challenges."""
    if not html:
        return False
    lower = html.lower()

    # Title indicators
    if (
        "checking your browser before accessing" in lower
        or "just a moment..." in lower
        or "attention required! | cloudflare" in lower
        or "security check" in lower and "cloudflare" in lower
    ):
        return True

    # Challenge content markers
    if (
        "cf-chl-widget" in lower
        or "challenge-platform" in lower
        or "please wait for up to 5 seconds" in lower
        or "verifying you are human" in lower
        or "enable javascript and cookies to continue" in lower
    ):
        return True

    # Cloudflare headers or status codes with challenge signatures
    if status in (403, 503):
        if headers:
            server = headers.get("server", "").lower()
            if "cloudflare" in server and (
                "cf-ray" in headers
                or "cf-mitigated" in headers
                or "ray id" in lower
            ):
                return True
        if "cloudflare" in lower and (
            "ray id" in lower or "error 1020" in lower or "access denied" in lower
        ):
            return True

    return False


def classify_crawl_exception(exc: Exception) -> tuple[str, str]:
    """Map low-level network/socket exceptions to structured crawl statuses and messages."""
    msg = str(exc)
    exc_type = type(exc).__name__.lower()

    # DNS name resolution errors
    if (
        "getaddrinfo failed" in msg
        or "nameresolutionerror" in msg.lower()
        or "gaierror" in msg.lower()
        or "gaierror" in exc_type
        or "nameresolutionerror" in exc_type
        or (isinstance(exc, httpx.ConnectError) and ("getaddrinfo" in msg or "name resolution" in msg.lower()))
    ):
        return CRAWL_STATUS_DNS_ERROR, f"dns_error: {msg}"

    # Timeouts
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        return "timeout", f"timeout: {msg}"

    # SSL / TLS certificate errors
    if "ssl" in msg.lower() or "certificate" in msg.lower():
        return "ssl_error", f"ssl_error: {msg}"

    return "network_error", f"network_error: {msg}"


@dataclass
class PageResult:
    url: str
    status_code: int | None = None
    content_type: str = ""
    title: str = ""
    text: str = ""
    links: list[str] = field(default_factory=list)
    emails: set[str] = field(default_factory=set)
    phones: set[str] = field(default_factory=set)
    pdf_links: set[str] = field(default_factory=set)
    error: str | None = None
    crawl_status: str = CRAWL_STATUS_SUCCESS


class SiteCrawler:
    def __init__(
        self,
        start_url: str,
        max_pages: int = 20,
        delay: float = 0.5,
        timeout: float = 15,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self.start_url = urldefrag(start_url.strip())[0]
        self.max_pages, self.delay = max_pages, delay
        # Use explicit connect + read timeouts to prevent hanging sockets.
        # A server that accepts TCP but never sends data would stall the
        # runner indefinitely without a read timeout.
        _timeout = httpx.Timeout(connect=10.0, read=timeout, write=10.0, pool=5.0)
        self.client = httpx.Client(
            transport=transport,
            timeout=_timeout,
            follow_redirects=True,
            headers={"User-Agent": "WaterIntelResearchBot/0.1"},
        )
        # Cache robots.txt lookup per domain (fetch once, reuse for all pages)
        self._robots_cache: dict[str, bool] = {}

    def _same_domain(self, a: str, b: str) -> bool:
        return (urlsplit(a).hostname or "").lower().lstrip("www.") == (
            urlsplit(b).hostname or ""
        ).lower().lstrip("www.")

    def _robots_allowed(self, url: str) -> bool:
        """Fetch robots.txt via httpx (with timeout) instead of stdlib
        RobotFileParser.read() which has no timeout and can hang indefinitely.
        Result is cached per domain so robots.txt is only fetched once per site."""
        p = urlsplit(url)
        domain_key = f"{p.scheme}://{p.netloc}"
        if domain_key in self._robots_cache:
            return self._robots_cache[domain_key]
        robots_url = f"{domain_key}/robots.txt"
        try:
            resp = self.client.get(robots_url)
            if resp.status_code >= 400:
                # No robots.txt or server error — allow by default
                self._robots_cache[domain_key] = True
                return True
            rp = RobotFileParser()
            rp.parse(resp.text.splitlines())
            result = rp.can_fetch("WaterIntelResearchBot", url)
            self._robots_cache[domain_key] = result
            return result
        except Exception:
            self._robots_cache[domain_key] = True
            return True

    def crawl(self) -> list[PageResult]:
        queue, seen, results = deque([self.start_url]), set(), []
        while queue and len(results) < self.max_pages:
            url = urldefrag(queue.popleft())[0]
            if url in seen or not self._same_domain(url, self.start_url):
                continue
            seen.add(url)

            if not self._robots_allowed(url):
                results.append(
                    PageResult(
                        url=url,
                        error="robots_blocked",
                        crawl_status=CRAWL_STATUS_ROBOTS_BLOCKED,
                    )
                )
                continue

            try:
                r = self.client.get(url)
                ct = r.headers.get("content-type", "").lower()
                final_url = str(r.url)

                if "pdf" in ct or PDF_RE.search(url):
                    results.append(
                        PageResult(
                            url=final_url,
                            status_code=r.status_code,
                            content_type=ct,
                            error="pdf_deferred",
                            crawl_status="pdf_deferred",
                        )
                    )
                    continue

                html = r.text or ""
                headers = dict(r.headers)

                # 1. Cloudflare / anti-bot interstitial challenge
                if is_cloudflare_challenge(r.status_code, html, headers):
                    results.append(
                        PageResult(
                            url=final_url,
                            status_code=r.status_code,
                            content_type=ct,
                            title=self._extract_title(html),
                            text=self._extract_text(html),
                            error="cloudflare_challenge",
                            crawl_status=CRAWL_STATUS_CLOUDFLARE_CHALLENGE,
                        )
                    )
                    continue

                # 2. HTTP error response (e.g., 500, 404, 502)
                if r.status_code >= 400:
                    results.append(
                        PageResult(
                            url=final_url,
                            status_code=r.status_code,
                            content_type=ct,
                            title=self._extract_title(html),
                            text=self._extract_text(html),
                            error=f"http_error: {r.status_code}",
                            crawl_status=CRAWL_STATUS_HTTP_ERROR,
                        )
                    )
                    continue

                # 3. Empty response body
                if not html.strip():
                    results.append(
                        PageResult(
                            url=final_url,
                            status_code=r.status_code,
                            content_type=ct,
                            error="empty_response",
                            crawl_status=CRAWL_STATUS_EMPTY_RESPONSE,
                        )
                    )
                    continue

                # 4. Successful parse
                result = self._parse_html(final_url, r.status_code, ct, html)
                result.crawl_status = CRAWL_STATUS_SUCCESS
                result.error = None
                results.append(result)

                for link in result.links:
                    if link not in seen and len(seen) + len(queue) < self.max_pages * 3:
                        queue.append(link)
                time.sleep(self.delay)

            except Exception as exc:
                status, err_msg = classify_crawl_exception(exc)
                results.append(
                    PageResult(url=url, error=err_msg, crawl_status=status)
                )

        self.client.close()
        return results

    def _extract_title(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        return soup.title.get_text(" ", strip=True) if soup.title else ""

    def _extract_text(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        return soup.get_text(" ", strip=True)[:50000]

    def _parse_html(
        self, url: str, status: int | None, content_type: str, html: str
    ) -> PageResult:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        text = soup.get_text(" ", strip=True)
        links, pdf_links = set(), set()
        for a in soup.find_all("a", href=True):
            href = urldefrag(urljoin(url, a["href"]))[0]
            if href.startswith(("http://", "https://")) and self._same_domain(
                href, self.start_url
            ):
                links.add(href)
                if PDF_RE.search(href):
                    pdf_links.add(href)
        return PageResult(
            url=url,
            status_code=status,
            content_type=content_type,
            title=title,
            text=text[:50000],
            links=sorted(links),
            emails={e.lower() for e in EMAIL_RE.findall(html)},
            phones={
                re.sub(r"\s+", " ", p).strip() for p in PHONE_RE.findall(text)
            },
            pdf_links=pdf_links,
            crawl_status=CRAWL_STATUS_SUCCESS,
        )
