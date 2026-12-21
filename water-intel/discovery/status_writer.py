"""
Discovery Status Writer — Water-Intel Observability Layer.

Writes an atomic `data/discovery_status.json` file after every meaningful
progress event during the statewide discovery run.

This file is SEPARATE from the checkpoint system. It is a monitoring artifact
only and does not affect discovery state or correctness.

Safe to use from any thread/context; writes are atomic via a temp-file rename.
Never writes secrets, DATABASE_URL, API keys, or tokens.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

DEFAULT_STATUS_FILE = Path("data/discovery_status.json")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class DiscoveryStatusWriter:
    """
    Atomically writes a human-readable status JSON after every progress event.

    Usage::

        writer = DiscoveryStatusWriter()
        writer.update(
            status="running",
            district="Chennai",
            locality="Ambattur",
            category="packaged_water",
            query="RO water plant manufacturer",
            session_requests=42,
            request_limit=5000,
            completed_units=150,
            companies_total=88,
            message="Querying Google Places",
        )

    All fields are optional — only pass what is known at the call site.
    """

    STATUS_RUNNING = "running"
    STATUS_WAITING = "waiting"
    STATUS_RETRYING = "retrying"
    STATUS_PAUSED = "paused"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    def __init__(self, filepath: Path | str = DEFAULT_STATUS_FILE):
        self.filepath = Path(filepath)
        self._state: dict[str, Any] = {
            "status": "initializing",
            "started_at": _utcnow(),
            "last_activity": _utcnow(),
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(self, **kwargs: Any) -> None:
        """Update status state and flush atomically to disk."""
        self._state["last_activity"] = _utcnow()
        for k, v in kwargs.items():
            if v is not None:
                self._state[k] = v
        self._flush()

    def heartbeat(self, message: str = "Still working...") -> None:
        """Emit a lightweight heartbeat — updates last_activity and message only."""
        self._state["last_activity"] = _utcnow()
        self._state["message"] = message
        self._flush()

    def mark_querying(
        self,
        district: str,
        locality: str,
        category: str,
        query: str,
        provider: str = "google_places",
        session_requests: Optional[int] = None,
        request_limit: Optional[int] = None,
    ) -> None:
        """Emit status: currently querying Google Places."""
        self.update(
            status=self.STATUS_RUNNING,
            district=district,
            locality=locality,
            category=category,
            query=query,
            provider=provider,
            session_requests=session_requests,
            request_limit=request_limit,
            current_operation="querying_places",
            current_company=None,
            current_website=None,
            crawl_page=None,
            crawl_total=None,
            message=f"Querying Google Places: '{query}' in {locality}",
        )

    def mark_crawling(
        self,
        company_name: str,
        website: str,
        page: Optional[int] = None,
        total_pages: Optional[int] = None,
    ) -> None:
        """Emit status: currently crawling a company website."""
        crawl_msg = f"Crawling {website}"
        if page is not None and total_pages is not None:
            crawl_msg += f" (page {page}/{total_pages})"
        self.update(
            status=self.STATUS_RUNNING,
            current_company=company_name,
            current_website=website,
            current_operation="crawling",
            crawl_page=page,
            crawl_total=total_pages,
            message=f"STILL WORKING — {crawl_msg}",
        )

    def mark_crawl_blocked(self, website: str, reason: str) -> None:
        self.update(
            status=self.STATUS_RUNNING,
            current_operation="crawl_blocked",
            current_website=website,
            message=f"CRAWL BLOCKED — {reason} on {website}. Continuing.",
            error=reason,
        )

    def mark_db_error(self, short_error: str) -> None:
        self.update(
            status=self.STATUS_RETRYING,
            current_operation="db_retry",
            message="DATABASE CONNECTION RETRY — rollback + reconnect",
            error=short_error,
        )

    def mark_db_recovered(self) -> None:
        self.update(
            status=self.STATUS_RUNNING,
            current_operation=None,
            message="Database connection recovered — resuming normally",
            error=None,
        )

    def mark_checkpoint(
        self,
        completed_units: int,
        session_requests: int,
        district: str,
        locality: str,
    ) -> None:
        ts = _utcnow()
        self.update(
            completed_units=completed_units,
            session_requests=session_requests,
            last_checkpoint=ts,
            message=(
                f"CHECKPOINT SAVED — {completed_units} units | "
                f"{session_requests}/5000 requests | {district} / {locality}"
            ),
        )

    def mark_completed(self, summary: dict) -> None:
        self.update(
            status=self.STATUS_COMPLETED,
            current_operation=None,
            current_company=None,
            current_website=None,
            message="FULL TAMIL NADU DISCOVERY COMPLETE",
            final_summary=summary,
        )
        logger.info("Discovery completed. Status written to %s", self.filepath)

    def mark_failed(self, error: str) -> None:
        self.update(
            status=self.STATUS_FAILED,
            message=f"Discovery FAILED: {error}",
            error=error,
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _flush(self) -> None:
        """Atomically write the current state to disk."""
        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.filepath.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2, default=str)
            tmp.replace(self.filepath)
        except Exception as exc:
            # Never crash the discovery run due to status write failure
            logger.debug("Status write failed (non-fatal): %s", exc)
