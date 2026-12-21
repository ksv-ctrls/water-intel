"""
Persistent, Non-Destructive Checkpoint Manager for Water-Intel Statewide Discovery.

Maintains an idempotent record of completed search units:
(district, locality, category, query_variant, provider)

Enables instantaneous resumption after interruption without repeating completed searches.
State is stored in a structured JSON file at `data/checkpoints/discovery_checkpoint.json`.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Set

logger = logging.getLogger(__name__)

DEFAULT_CHECKPOINT_FILE = Path("data/checkpoints/discovery_checkpoint.json")


def make_unit_key(
    district: str,
    locality: str,
    category: str,
    query_variant: str,
    provider: str,
) -> str:
    """Deterministic, normalized identity string for a search unit."""
    return (
        f"{district.strip().lower()}|"
        f"{locality.strip().lower()}|"
        f"{category.strip().lower()}|"
        f"{query_variant.strip().lower()}|"
        f"{provider.strip().lower()}"
    )


@dataclass
class SearchUnitRecord:
    key: str
    district: str
    locality: str
    category: str
    query: str
    provider: str
    status: str = "completed"
    candidates_count: int = 0
    new_companies_count: int = 0
    matched_companies_count: int = 0
    crawled_count: int = 0
    completed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)
    attempt_count: int = 1


class DiscoveryCheckpointManager:
    """Manages persistent search unit checkpoints in JSON format."""

    def __init__(self, filepath: Path | str = DEFAULT_CHECKPOINT_FILE):
        self.filepath = Path(filepath)
        self._units: Dict[str, SearchUnitRecord] = {}
        self._load()

    def _load(self) -> None:
        """Load checkpoint file if it exists."""
        if not self.filepath.exists():
            return
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            units_data = data.get("units", {})
            for key, rec in units_data.items():
                self._units[key] = SearchUnitRecord(
                    key=rec.get("key", key),
                    district=rec.get("district", ""),
                    locality=rec.get("locality", ""),
                    category=rec.get("category", ""),
                    query=rec.get("query", ""),
                    provider=rec.get("provider", "google_places"),
                    status=rec.get("status", "completed"),
                    candidates_count=rec.get("candidates_count", 0),
                    new_companies_count=rec.get("new_companies_count", 0),
                    matched_companies_count=rec.get("matched_companies_count", 0),
                    crawled_count=rec.get("crawled_count", 0),
                    completed_at=rec.get("completed_at", ""),
                    metadata=rec.get("metadata", {}),
                    attempt_count=rec.get("attempt_count", 1),
                )
            completed = sum(record.status == "completed" for record in self._units.values())
            failed = sum(record.status == "failed" for record in self._units.values())
            logger.info(
                "Loaded %d search units (%d completed, %d failed) from checkpoint %s",
                len(self._units),
                completed,
                failed,
                self.filepath,
            )
        except Exception as exc:
            logger.warning("Could not read checkpoint file %s: %s", self.filepath, exc)

    def is_completed(self, key: str) -> bool:
        """Returns True if the search unit is already marked completed."""
        return key in self._units and self._units[key].status == "completed"

    def mark_completed(
        self,
        district: str,
        locality: str,
        category: str,
        query: str,
        provider: str,
        candidates_count: int = 0,
        new_companies_count: int = 0,
        matched_companies_count: int = 0,
        crawled_count: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record completed search unit and persist atomically."""
        key = make_unit_key(district, locality, category, query, provider)
        previous = self._units.get(key)
        record = SearchUnitRecord(
            key=key,
            district=district,
            locality=locality,
            category=category,
            query=query,
            provider=provider,
            status="completed",
            candidates_count=candidates_count,
            new_companies_count=new_companies_count,
            matched_companies_count=matched_companies_count,
            crawled_count=crawled_count,
            completed_at=datetime.now(timezone.utc).isoformat(),
            metadata=metadata or {},
            attempt_count=(previous.attempt_count if previous else 0) + 1,
        )
        self._units[key] = record
        self._save()

    def mark_failed(
        self,
        district: str,
        locality: str,
        category: str,
        query: str,
        provider: str,
        error: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a failed attempt without preventing a later resume."""
        key = make_unit_key(district, locality, category, query, provider)
        previous = self._units.get(key)
        failure_metadata = dict(metadata or {})
        failure_metadata["error"] = error
        record = SearchUnitRecord(
            key=key,
            district=district,
            locality=locality,
            category=category,
            query=query,
            provider=provider,
            status="failed",
            completed_at=datetime.now(timezone.utc).isoformat(),
            metadata=failure_metadata,
            attempt_count=(previous.attempt_count if previous else 0) + 1,
        )
        self._units[key] = record
        self._save()

    def _save(self) -> None:
        """Save checkpoints to disk atomically."""
        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            temp_path = self.filepath.with_suffix(".tmp")
            payload = {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "total_completed": sum(
                    record.status == "completed" for record in self._units.values()
                ),
                "total_units": len(self._units),
                "units": {k: asdict(v) for k, v in self._units.items()},
            }
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            temp_path.replace(self.filepath)
        except Exception as exc:
            logger.exception("Failed to write discovery checkpoint to %s", self.filepath)
            raise RuntimeError(
                f"Failed to persist discovery checkpoint at {self.filepath}."
            ) from exc

    @property
    def completed_count(self) -> int:
        return sum(record.status == "completed" for record in self._units.values())

    def get_completed_keys(self) -> Set[str]:
        return set(self._units.keys())
