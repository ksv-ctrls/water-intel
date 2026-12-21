"""Tests for crawler status classification, DNS failure handling, and Cloudflare challenge detection."""
from __future__ import annotations

import httpx
import pytest

from crawler.crawler import (
    CRAWL_STATUS_CLOUDFLARE_CHALLENGE,
    CRAWL_STATUS_DNS_ERROR,
    CRAWL_STATUS_EMPTY_RESPONSE,
    CRAWL_STATUS_EXTRACTION_EMPTY,
    CRAWL_STATUS_HTTP_ERROR,
    CRAWL_STATUS_ROBOTS_BLOCKED,
    CRAWL_STATUS_SUCCESS,
    SiteCrawler,
    classify_crawl_exception,
    is_cloudflare_challenge,
)
from extraction.company import extract_company


# ===== Cloudflare Detection Unit Tests =====


def test_is_cloudflare_challenge_title_markers():
    html_1 = "<html><head><title>Checking your browser before accessing. Just a moment...</title></head><body>Please wait...</body></html>"
    assert is_cloudflare_challenge(403, html_1) is True

    html_2 = "<html><head><title>Just a moment...</title></head><body>Verify you are human</body></html>"
    assert is_cloudflare_challenge(403, html_2) is True

    html_3 = "<html><head><title>Attention Required! | Cloudflare</title></head><body>Ray ID: 12345</body></html>"
    assert is_cloudflare_challenge(403, html_3) is True


def test_is_cloudflare_challenge_widget_markers():
    html = "<html><body><div id='cf-chl-widget-container'>Please wait for up to 5 seconds</div></body></html>"
    assert is_cloudflare_challenge(403, html) is True

    html_503 = "<html><body><form id='challenge-platform'>Challenge</form></body></html>"
    assert is_cloudflare_challenge(503, html_503) is True


def test_is_cloudflare_challenge_normal_page():
    html = "<html><head><title>Water Bottling Machine Manufacturer</title></head><body>Contact us for RFC machines</body></html>"
    assert is_cloudflare_challenge(200, html) is False
    assert is_cloudflare_challenge(403, html) is False


# ===== DNS Failure Classification Unit Tests =====


def test_classify_dns_error_getaddrinfo():
    exc = httpx.ConnectError("[Errno 11001] getaddrinfo failed")
    status, msg = classify_crawl_exception(exc)
    assert status == CRAWL_STATUS_DNS_ERROR
    assert "getaddrinfo failed" in msg


def test_classify_dns_error_gaierror():
    import socket

    exc = socket.gaierror(-2, "Name or service not known")
    status, msg = classify_crawl_exception(exc)
    assert status == CRAWL_STATUS_DNS_ERROR
    assert "dns_error" in msg.lower()
    assert "name or service not known" in msg.lower()


def test_classify_timeout_error():
    exc = httpx.TimeoutException("Request timed out")
    status, msg = classify_crawl_exception(exc)
    assert status == "timeout"


# ===== Mocked SiteCrawler Integration Tests =====


def test_crawler_handles_dns_failure(monkeypatch):
    """Verify crawler captures DNS failure without crashing and records dns_error status."""

    def mock_handler(request: httpx.Request):
        raise httpx.ConnectError(
            "[Errno 11001] getaddrinfo failed", request=request
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("https://standardpackautomation.co.in/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_DNS_ERROR
    assert "dns_error" in page.error
    assert "[Errno 11001] getaddrinfo failed" in page.error

    enrichment = extract_company(results, "https://standardpackautomation.co.in/")
    assert enrichment.crawl_status == CRAWL_STATUS_DNS_ERROR
    assert enrichment.title == ""
    assert enrichment.emails == []
    assert enrichment.phones == []


def test_crawler_handles_cloudflare_challenge(monkeypatch):
    """Verify crawler captures Cloudflare challenge and does not follow challenge links."""
    challenge_html = """
    <html>
      <head><title>Checking your browser before accessing. Just a moment...</title></head>
      <body>
        <div id="cf-chl-widget">Please wait for up to 5 seconds...</div>
        <a href="https://saipackindustries.com/cdn-cgi/challenge">Retry</a>
      </body>
    </html>
    """

    def mock_handler(request: httpx.Request):
        return httpx.Response(
            status_code=403,
            text=challenge_html,
            headers={"server": "cloudflare", "content-type": "text/html"},
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("https://saipackindustries.com/", max_pages=5, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1  # Should NOT follow /cdn-cgi/challenge link
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_CLOUDFLARE_CHALLENGE
    assert page.status_code == 403
    assert page.error == "cloudflare_challenge"
    assert "Checking your browser" in page.title

    enrichment = extract_company(results, "https://saipackindustries.com/")
    assert enrichment.crawl_status == CRAWL_STATUS_CLOUDFLARE_CHALLENGE
    assert "Checking your browser" in enrichment.title
    assert enrichment.products == []


def test_crawler_handles_robots_blocked(monkeypatch):
    """Verify crawler respects robots.txt and records robots_blocked status."""
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="hello"))
    crawler = SiteCrawler("https://www.centrapac.in/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: False)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_ROBOTS_BLOCKED
    assert page.error == "robots_blocked"

    enrichment = extract_company(results, "https://www.centrapac.in/")
    assert enrichment.crawl_status == CRAWL_STATUS_ROBOTS_BLOCKED


def test_crawler_handles_http_500_database_error(monkeypatch):
    """Verify crawler handles HTTP 500 without crashing and marks http_error."""
    error_html = "<html><head><title>Database Error</title></head><body>Error establishing a database connection</body></html>"

    def mock_handler(request: httpx.Request):
        return httpx.Response(
            status_code=500,
            text=error_html,
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("http://www.adhisakthi.com/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.status_code == 500
    assert page.crawl_status == CRAWL_STATUS_HTTP_ERROR
    assert page.error == "http_error: 500"
    assert page.title == "Database Error"

    enrichment = extract_company(results, "http://www.adhisakthi.com/")
    assert enrichment.crawl_status == CRAWL_STATUS_HTTP_ERROR
    assert enrichment.title == "Database Error"


def test_crawler_handles_empty_response(monkeypatch):
    """Verify crawler handles empty body response cleanly."""

    def mock_handler(request: httpx.Request):
        return httpx.Response(
            status_code=200,
            text="",
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("https://example.com/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_EMPTY_RESPONSE
    assert page.error == "empty_response"

    enrichment = extract_company(results, "https://example.com/")
    assert enrichment.crawl_status == CRAWL_STATUS_EMPTY_RESPONSE


def test_crawler_successful_extraction(monkeypatch):
    """Verify successful crawl extracts contacts and products and sets status=success."""
    html = """
    <html>
      <head><title>Acme Bottling Systems - Automatic RFC Machine Manufacturer</title></head>
      <body>
        <h1>Welcome to Acme Bottling</h1>
        <p>We manufacture automatic rinsing filling capping machine and shrink wrapping machine in Chennai.</p>
        <p>Email: sales@acmebottling.com | Phone: +91 98400 12345</p>
      </body>
    </html>
    """

    def mock_handler(request: httpx.Request):
        return httpx.Response(
            status_code=200,
            text=html,
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("https://acmebottling.com/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_SUCCESS
    assert page.error is None
    assert "sales@acmebottling.com" in page.emails

    enrichment = extract_company(results, "https://acmebottling.com/")
    assert enrichment.crawl_status == CRAWL_STATUS_SUCCESS
    assert "sales@acmebottling.com" in enrichment.emails
    assert len(enrichment.products) >= 1
    assert "rfc" in enrichment.products or "shrink_wrapping" in enrichment.products


def test_crawler_extraction_empty_on_unrelated_content(monkeypatch):
    """Verify successful HTTP 200 with no relevant content results in extraction_empty."""
    html = """
    <html>
      <head><title>Personal Cooking Blog</title></head>
      <body>
        <h1>My Favorite Chocolate Cake Recipes</h1>
        <p>Today we will bake a delicious chocolate cake with butter and sugar.</p>
      </body>
    </html>
    """

    def mock_handler(request: httpx.Request):
        return httpx.Response(
            status_code=200,
            text=html,
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(mock_handler)
    crawler = SiteCrawler("https://mycakeblog.com/", max_pages=3, transport=transport)
    monkeypatch.setattr(crawler, "_robots_allowed", lambda url: True)

    results = crawler.crawl()
    assert len(results) == 1
    page = results[0]
    assert page.crawl_status == CRAWL_STATUS_SUCCESS

    enrichment = extract_company(results, "https://mycakeblog.com/")
    assert enrichment.crawl_status == CRAWL_STATUS_EXTRACTION_EMPTY
    assert enrichment.products == []
    assert enrichment.emails == []
