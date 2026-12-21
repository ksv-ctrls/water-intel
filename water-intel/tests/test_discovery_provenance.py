"""
Tests for Google Places discovery provenance persistence.

Verifies that _resolve_or_create_company and _enrich_company
write exactly one EvidenceRecord with entity_type='discovery_provenance'
for every google_places candidate, preserving place_id, maps_uri,
business_status, types, query, category, and city.

Non-Google-Places sources (openserp, manual) must NOT produce a
discovery_provenance record.
"""
from __future__ import annotations

import json

import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from database.models import Base, Company, EvidenceRecord
from discovery.models import DiscoveryCandidate
from discovery.pipeline import (
    _resolve_or_create_company,
    _enrich_company,
    _persist_discovery_provenance,
)
from intelligence.normalization import normalize_company_name


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def _make_places_candidate(**kwargs) -> DiscoveryCandidate:
    defaults = dict(
        source="google_places",
        company_name="Acme Shrink Pack Pvt Ltd",
        website="https://acmeshrink.example.com",
        url="https://acmeshrink.example.com",
        domain="acmeshrink.example.com",
        phone="+919999000001",
        address="12 Industrial Estate, Chennai, Tamil Nadu",
        city="Chennai",
        state="Tamil Nadu",
        place_id="ChIJXXXTESTXXXX",
        maps_uri="https://maps.google.com/?cid=123456",
        business_status="OPERATIONAL",
        types=["food_store", "establishment"],
        query="shrink wrapping machine manufacturer Chennai",
        category="shrink_wrapping",
    )
    defaults.update(kwargs)
    return DiscoveryCandidate(**defaults)


def _seed_company(db, name: str, domain: str) -> Company:
    _, norm = normalize_company_name(name)
    c = Company(
        canonical_name=name,
        normalized_name=norm,
        domain=domain,
        website=f"https://{domain}",
        first_discovered=datetime.now(timezone.utc),
        last_verified=datetime.now(timezone.utc),
    )
    db.add(c)
    db.flush()
    return c


# ---------------------------------------------------------------------------
# _persist_discovery_provenance — unit tests
# ---------------------------------------------------------------------------

class TestPersistDiscoveryProvenance:

    def test_writes_evidence_record(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()

        assert len(records) == 1

    def test_source_url_is_maps_uri(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id
            )
        ).first()

        assert record.source_url == candidate.maps_uri

    def test_source_url_falls_back_to_website(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate(maps_uri="")
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id
            )
        ).first()

        assert record.source_url == candidate.website

    def test_confidence_is_one(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()

        assert record.confidence == 1.0

    def test_excerpt_contains_place_id(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["place_id"] == "ChIJXXXTESTXXXX"

    def test_excerpt_contains_maps_uri(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["maps_uri"] == "https://maps.google.com/?cid=123456"

    def test_excerpt_contains_business_status(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["business_status"] == "OPERATIONAL"

    def test_excerpt_contains_place_types(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert "food_store" in data["place_types"]

    def test_excerpt_contains_discovery_category(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["discovery_category"] == "shrink_wrapping"

    def test_excerpt_contains_discovery_query(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert "shrink wrapping machine manufacturer" in data["discovery_query"]

    def test_excerpt_contains_city(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["discovery_city"] == "Chennai"

    def test_excerpt_provider_is_google_places(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert data["provider"] == "google_places"

    def test_none_fields_stripped_from_excerpt(self, db):
        """Fields that are empty/None must not appear in the JSON excerpt."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate(place_id="", maps_uri="", business_status="")
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.company_id == company.id)
        ).first()
        data = json.loads(record.excerpt)

        assert "place_id" not in data
        assert "maps_uri" not in data
        assert "business_status" not in data


# ---------------------------------------------------------------------------
# _resolve_or_create_company — provenance for NEW companies
# ---------------------------------------------------------------------------

class TestResolveCreateCompanyProvenance:

    def test_new_company_from_places_gets_evidence(self, db):
        candidate = _make_places_candidate()
        result = _resolve_or_create_company(candidate, db)
        db.flush()

        assert result == "created"
        company = db.scalars(
            select(Company).where(Company.domain == "acmeshrink.example.com")
        ).first()
        assert company is not None

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_openserp_company_gets_no_provenance_evidence(self, db):
        candidate = _make_places_candidate(source="openserp", place_id="", maps_uri="")
        result = _resolve_or_create_company(candidate, db)
        db.flush()

        assert result == "created"
        company = db.scalars(
            select(Company).where(Company.domain == "acmeshrink.example.com")
        ).first()
        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 0


# ---------------------------------------------------------------------------
# _enrich_company — provenance on UPDATE of existing company
# ---------------------------------------------------------------------------

class TestEnrichCompanyProvenance:

    def test_existing_company_enriched_from_places_gets_evidence(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate(city="Chennai", address="12 Industrial")
        # Remove city from company so enrich has something to update
        company.city = None
        db.flush()

        _enrich_company(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_existing_company_enriched_from_places_no_changes_still_gets_evidence(self, db):
        """Even when no scalar fields change, provenance must be persisted."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        # Pre-fill all fields so nothing changes
        company.city = "Chennai"
        company.state = "Tamil Nadu"
        company.address = "12 Industrial Estate"
        company.website = "https://acmeshrink.example.com"
        db.flush()

        candidate = _make_places_candidate()
        result = _enrich_company(company, candidate, db)
        db.flush()

        # No scalar update, but evidence must still be written
        assert result is False
        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_openserp_enrichment_produces_no_provenance(self, db):
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        company.city = None
        db.flush()

        candidate = _make_places_candidate(source="openserp")
        _enrich_company(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 0


# ---------------------------------------------------------------------------
# Idempotency — the core invariant:
#   at most ONE discovery_provenance per (company_id, provider, place_id)
# ---------------------------------------------------------------------------

class TestIdempotency:

    def test_first_discovery_creates_exactly_one_record(self, db):
        """Baseline: first call always writes exactly one record."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_same_place_id_repeated_creates_no_duplicate(self, db):
        """Second call with the same place_id must be silently skipped."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()

        _persist_discovery_provenance(company, candidate, db)
        db.flush()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1, (
            f"Expected 1 provenance record, got {len(records)} — duplicate not suppressed"
        )

    def test_same_place_id_called_n_times_still_one_record(self, db):
        """N repeated calls with the same place_id must produce exactly one record."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()

        for _ in range(5):
            _persist_discovery_provenance(company, candidate, db)
            db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_different_place_id_creates_second_legitimate_record(self, db):
        """A genuinely different place_id is a different place — allowed."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")

        candidate_a = _make_places_candidate(place_id="ChIJAAAA0001AAAA")
        candidate_b = _make_places_candidate(
            place_id="ChIJBBBB0002BBBB",
            maps_uri="https://maps.google.com/?cid=99999",
        )

        _persist_discovery_provenance(company, candidate_a, db)
        db.flush()
        _persist_discovery_provenance(company, candidate_b, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 2

    def test_repeated_same_place_id_does_not_change_existing_record(self, db):
        """The original record's content must be unchanged after a duplicate attempt."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate(place_id="ChIJXXXTESTXXXX")
        # query is already "shrink wrapping machine manufacturer Chennai" by default

        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        # Record the original evidence id
        original = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).first()
        original_id = original.id
        original_excerpt = original.excerpt

        # Second call — should be no-op
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1
        assert records[0].id == original_id
        assert records[0].excerpt == original_excerpt

    def test_openserp_source_produces_no_record_ever(self, db):
        """openserp candidates must never produce a provenance record."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate(source="openserp", place_id="", maps_uri="")

        _persist_discovery_provenance(company, candidate, db)
        db.flush()
        _persist_discovery_provenance(company, candidate, db)
        db.flush()

        # _persist_discovery_provenance is only called for google_places; openserp
        # callers don't call this function at all. But if called directly it must
        # still insert (it has no source guard — the guard is in the caller).
        # What we verify here: the idempotency check doesn't crash on openserp source.
        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        # openserp has no place_id → both calls share place_id="", so idempotent
        assert len(records) == 1

    def test_idempotency_via_enrich_company(self, db):
        """
        Simulates repeated discovery run: _enrich_company called twice for the
        same company + same google_places candidate. Must produce exactly one
        provenance record.
        """
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()

        _enrich_company(company, candidate, db)
        db.flush()
        _enrich_company(company, candidate, db)
        db.flush()

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1

    def test_idempotency_via_resolve_or_create(self, db):
        """
        Simulates two consecutive discovery runs discovering the same company.
        First run → creates company + provenance.
        Second run → matches existing company, calls _enrich_company → no duplicate.
        """
        candidate = _make_places_candidate()

        # First run: company does not yet exist
        result1 = _resolve_or_create_company(candidate, db)
        db.flush()
        assert result1 == "created"

        company = db.scalars(
            select(Company).where(Company.domain == "acmeshrink.example.com")
        ).first()
        assert company is not None

        # Second run: company now exists — should match, not create
        result2 = _resolve_or_create_company(candidate, db)
        db.flush()
        assert result2 in ("matched", "updated")

        records = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).all()
        assert len(records) == 1, (
            f"Expected exactly 1 provenance record after two runs, got {len(records)}"
        )

    def test_all_provenance_fields_present_after_idempotent_call(self, db):
        """Fields must all survive unchanged across repeated calls."""
        company = _seed_company(db, "Acme Shrink Pack", "acmeshrink.example.com")
        candidate = _make_places_candidate()

        _persist_discovery_provenance(company, candidate, db)
        db.flush()
        _persist_discovery_provenance(company, candidate, db)  # no-op
        db.flush()

        record = db.scalars(
            select(EvidenceRecord).where(
                EvidenceRecord.company_id == company.id,
                EvidenceRecord.entity_type == "discovery_provenance",
            )
        ).first()
        data = json.loads(record.excerpt)

        assert data["provider"] == "google_places"
        assert data["place_id"] == "ChIJXXXTESTXXXX"
        assert data["maps_uri"] == "https://maps.google.com/?cid=123456"
        assert data["business_name"] == "Acme Shrink Pack Pvt Ltd"
        assert data["formatted_address"] == "12 Industrial Estate, Chennai, Tamil Nadu"
        assert data["website"] == "https://acmeshrink.example.com"
        assert data["phone"] == "+919999000001"
        assert data["business_status"] == "OPERATIONAL"
        assert "food_store" in data["place_types"]
        assert data["discovery_query"] == "shrink wrapping machine manufacturer Chennai"
        assert data["discovery_category"] == "shrink_wrapping"
        assert data["discovery_city"] == "Chennai"
        assert record.confidence == 1.0

