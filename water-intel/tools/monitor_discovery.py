"""
Water-Intel Discovery Monitor — Live Log-Tail Status Reporter.

Reads the active task log + checkpoint + database to produce a continuously
updated, human-readable status view of the running statewide discovery job.

Run this SEPARATELY from the discovery process — it is READ-ONLY and will
never interfere with the active run.

Usage:
    py -3.14 tools/monitor_discovery.py --log <task_log_file> [--interval 30]

The log file for the current session is:
    C:\\Users\\Admin\\.gemini\\antigravity-ide\\brain\\<conv_id>\\.system_generated\\tasks\\task-1603.log

This script also writes data/discovery_status.json after each poll cycle,
so the UI and other agents can consume it programmatically.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Force UTF-8 output on Windows to avoid cp1252 UnicodeEncodeError
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── Paths ──────────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT_FILE = PROJECT_ROOT / "data" / "checkpoints" / "discovery_checkpoint.json"
STATUS_FILE = PROJECT_ROOT / "data" / "discovery_status.json"

# ── Log-line regex patterns ────────────────────────────────────────────────────
# Google Places query line:
#   INFO discovery.providers.google_places: Google Places: query='...' location='...' → N candidates (request X/5000)
RE_PLACES = re.compile(
    r"Google Places: query='([^']+)'\s+location='([^']+)'.*?(\d+)\s+candidates.*?request\s+(\d+)/(\d+)",
    re.IGNORECASE,
)

# Company created line:
#   INFO discovery.pipeline: Created company id=N: NAME (domain=DOMAIN, source=...)
RE_CREATED = re.compile(
    r"Created company id=(\d+):\s*(.+?)\s*\(domain=([^,]+),",
    re.IGNORECASE,
)

# Matched existing company line:
#   INFO discovery.pipeline: Matched existing company id=N: NAME
RE_MATCHED = re.compile(
    r"Matched existing company id=(\d+):\s*(.+)",
    re.IGNORECASE,
)

# HTTP GET (crawl) line:
#   INFO httpx: HTTP Request: GET https://domain.com/path "HTTP/1.1 200 OK"
RE_CRAWL = re.compile(
    r"HTTP Request: GET (https?://[^\s]+) \"HTTP/1\.1 (\d+)",
    re.IGNORECASE,
)

# robots.txt fetch (new per-page fetch — filter these out of crawl count):
RE_ROBOTS = re.compile(r"/robots\.txt", re.IGNORECASE)

# Error line:
RE_ERROR = re.compile(r"ERROR discovery\.batch_runner: (.+)", re.IGNORECASE)

# Crawl blocked (Cloudflare / robots):
RE_BLOCKED = re.compile(
    r"(robots_blocked|cloudflare_challenge|http_error|access denied)",
    re.IGNORECASE,
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_tail(filepath: Path, n: int = 200) -> list[str]:
    """Read the last N lines of a (potentially large) file efficiently."""
    if not filepath.exists():
        return []
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            # Efficient tail: read full lines from end
            f.seek(0, 2)
            size = f.tell()
            block = min(size, n * 300)  # ~300 bytes/line estimate
            f.seek(max(0, size - block))
            lines = f.readlines()
            return [l.rstrip("\r\n") for l in lines[-n:]]
    except Exception:
        return []


def _read_checkpoint() -> dict:
    if not CHECKPOINT_FILE.exists():
        return {}
    try:
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _read_db_company_count() -> Optional[int]:
    """Query DB for total company count. Returns None on any error."""
    try:
        # Add project root to path for imports
        if str(PROJECT_ROOT) not in sys.path:
            sys.path.insert(0, str(PROJECT_ROOT))
        # Lazy import to avoid startup cost every poll cycle
        from database.session import SessionLocal
        from database.models import Company
        from sqlalchemy import select, func
        with SessionLocal() as db:
            count = db.scalar(select(func.count(Company.id)))
            return int(count) if count is not None else None
    except Exception:
        return None


def _write_status(state: dict) -> None:
    """Atomically write status JSON."""
    try:
        STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATUS_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        tmp.replace(STATUS_FILE)
    except Exception:
        pass


# ── State extraction from log tail ────────────────────────────────────────────

def _parse_log(lines: list[str]) -> dict:
    """
    Walk log lines newest-first to extract current state fields.
    Returns a dict of partial state fields.
    """
    state: dict = {}
    crawl_pages: list[str] = []
    errors: list[str] = []

    for line in reversed(lines):
        # Google Places query (most recent)
        if "district" not in state or "query" not in state:
            m = RE_PLACES.search(line)
            if m:
                state.setdefault("query", m.group(1))
                state.setdefault("locality", m.group(2))
                state.setdefault("candidates_returned", int(m.group(3)))
                state.setdefault("session_requests", int(m.group(4)))
                state.setdefault("request_limit", int(m.group(5)))
                state.setdefault("current_operation", "querying_places")
                state.setdefault(
                    "message",
                    f"Querying Google Places: '{m.group(1)}' in {m.group(2)}",
                )

        # Most recent created company
        if "current_company" not in state:
            m = RE_CREATED.search(line)
            if m:
                state["current_company"] = m.group(2).strip()
                state["current_website"] = m.group(3).strip()

        # Most recent crawl GET (non-robots)
        if "current_website" not in state or "current_operation" not in state:
            m = RE_CRAWL.search(line)
            if m and not RE_ROBOTS.search(m.group(1)):
                state.setdefault("current_website", m.group(1).split("/")[2])
                state.setdefault("current_operation", "crawling")

        # Error lines
        m = RE_ERROR.search(line)
        if m:
            errors.append(m.group(1)[:120])

        # Collect crawl pages (for progress)
        m = RE_CRAWL.search(line)
        if m and not RE_ROBOTS.search(m.group(1)):
            crawl_pages.append(m.group(1))

    if crawl_pages:
        state["crawl_page"] = len(crawl_pages)

    if errors:
        state["last_error"] = errors[0]

    return state


# ── Printer ────────────────────────────────────────────────────────────────────

def _fmt_op(op: Optional[str]) -> str:
    ops = {
        "querying_places": "Querying Google Places",
        "crawling": "Crawling website",
        "crawl_blocked": "Crawl blocked — skipping",
        "db_retry": "Database connection retry",
        "contacts": "Extracting contacts",
        "classification": "Classifying company",
        "provenance": "Writing provenance",
        None: "—",
    }
    return ops.get(op, op or "—")


def _render(state: dict) -> str:
    """Render a human-readable status block (ASCII-safe for all terminals)."""
    sep = "=" * 52
    lines = [sep, " WATER-INTEL STATEWIDE DISCOVERY -- LIVE STATUS", sep]

    status = state.get("status", "unknown").upper()
    status_icon = {
        "RUNNING": "[RUN]",
        "WAITING": "[WAIT]",
        "RETRYING": "[RETRY]",
        "PAUSED": "[PAUSED]",
        "COMPLETED": "[DONE]",
        "FAILED": "[FAIL]",
    }.get(status, "[?]")

    lines.append(f" Status  : {status_icon} {status}")
    lines.append(f" Time    : {_utcnow()}")
    lines.append("")

    # Location
    if state.get("district"):
        lines.append(f" District: {state['district']}")
    if state.get("locality"):
        lines.append(f" Locality: {state['locality']}")
    if state.get("category"):
        lines.append(f" Category: {state['category']}")
    if state.get("query"):
        lines.append(f" Query   : {state['query']}")
    if state.get("provider"):
        lines.append(f" Provider: {state['provider']}")
    lines.append("")

    # Progress counters — clearly labelled
    req = state.get("session_requests", "?")
    lim = state.get("request_limit", 5000)
    lines.append(f" API requests (this session) : {req} / {lim}")

    units = state.get("completed_units", "?")
    lines.append(f" Completed search units      : {units}")

    total = state.get("total_units_planned")
    if total:
        pct = f" ({int(units / total * 100)}%)" if isinstance(units, int) else ""
        lines.append(f" Total units planned         : {total}{pct}")

    co_total = state.get("companies_total", "?")
    co_new = state.get("companies_created", "?")
    co_match = state.get("companies_matched", "?")
    lines.append(f" Companies in database       : {co_total}")
    lines.append(f"   → Created this session    : {co_new}")
    lines.append(f"   → Matched (existing)      : {co_match}")
    lines.append("")

    # Current activity
    lines.append(f" Current operation  : {_fmt_op(state.get('current_operation'))}")
    if state.get("current_company"):
        lines.append(f" Current company    : {state['current_company']}")
    if state.get("current_website"):
        lines.append(f" Website            : {state['current_website']}")
    cp = state.get("crawl_page")
    ct = state.get("crawl_total")
    if cp:
        lines.append(f" Crawl progress     : {cp} pages" + (f" / {ct}" if ct else ""))
    lines.append("")

    # Message / heartbeat
    msg = state.get("message", "")
    if msg:
        lines.append(f" >>  {msg}")

    if state.get("last_error"):
        lines.append(f" !!  Last error: {state['last_error'][:100]}")

    if state.get("last_checkpoint"):
        lines.append(f" OK  Last checkpoint: {state['last_checkpoint']}")

    lines.append(sep)
    return "\n".join(lines)


# ── Main loop ──────────────────────────────────────────────────────────────────

def monitor(log_path: Path, interval: int = 30) -> None:
    print(f"\nMonitoring: {log_path}")
    print(f"Status file: {STATUS_FILE}")
    print(f"Refresh: every {interval}s  (Ctrl+C to stop)\n")

    # Track company counts across cycles
    last_db_count = None
    session_created = 0
    session_matched = 0

    while True:
        lines = _read_tail(log_path, n=300)
        cp = _read_checkpoint()
        db_count = _read_db_company_count()
        if db_count is not None:
            last_db_count = db_count

        parsed = _parse_log(lines)

        # Never overwrite a terminal status written by the runner itself
        existing_status = {}
        try:
            if STATUS_FILE.exists():
                existing_status = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
        if existing_status.get("status") in ("completed", "failed"):
            # Runner already wrote the final state — just display it
            print(_render(existing_status))
            print()
            print("[Discovery run already completed. Reading final status from status file.]")
            print(f"[To monitor a new run, pass the new task log path.]")
            break

        # Check if log has recent activity
        is_running = bool(lines)

        # Count company events in tail
        tail_text = "\n".join(lines)
        session_created = len(RE_CREATED.findall(tail_text))
        session_matched = len(RE_MATCHED.findall(tail_text))

        state: dict = {
            "status": "running" if is_running else "unknown",
            "provider": "google_places",
            "request_limit": 5000,
            "completed_units": cp.get("total_completed", "?"),
            "last_checkpoint": cp.get("updated_at", "?"),
            "companies_total": last_db_count,
            "companies_created": session_created,
            "companies_matched": session_matched,
            "last_activity": _utcnow(),
            "log_file": str(log_path),
        }
        state.update(parsed)

        # Compute category from query if not set
        if "query" in state and "category" not in state:
            q = state["query"].lower()
            if "bopp" in q or "labelling" in q or "labeling" in q:
                state["category"] = "bopp"
            elif "shrink" in q:
                state["category"] = "shrink_wrapping"
            elif "jar" in q or "20 liter" in q:
                state["category"] = "jar"
            elif "rinsing" in q or "filling capping" in q or "rfc" in q:
                state["category"] = "rfc"
            elif "water" in q or "mineral" in q or "ro water" in q:
                state["category"] = "packaged_water"

        _write_status(state)
        print(_render(state))
        print()

        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            print("\nMonitor stopped by user.")
            break


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Water-Intel Discovery Live Monitor")
    parser.add_argument(
        "--log",
        required=True,
        help="Path to the active task log file (task-1603.log)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=30,
        help="Polling interval in seconds (default: 30)",
    )
    args = parser.parse_args()

    log_path = Path(args.log)
    if not log_path.exists():
        print(f"ERROR: Log file not found: {log_path}")
        sys.exit(1)

    monitor(log_path, interval=args.interval)


if __name__ == "__main__":
    main()
