import pytest
from database.init_db import init_db
from database.session import SessionLocal
from intelligence.pipeline import process_company_intelligence
from intelligence.review_queue import get_review_queue

def test_full_phase3_pipeline_and_review_queue():
    init_db()
    
    pages = [
        {
            "url": "https://testwatertech.com/index.html",
            "title": "Test Water Tech Pvt Ltd - Mineral Water Plant",
            "text": "We manufacture automatic RFC machines and mineral water plants. Contact info@testwatertech.com or call 9876543210.",
            "emails": ["info@testwatertech.com"],
            "phones": ["9876543210"]
        }
    ]
    
    profile = process_company_intelligence(
        website="https://testwatertech.com",
        raw_pages=pages,
        company_name_hint="Test Water Tech Pvt Ltd",
        city_hint="Chennai",
        state_hint="Tamil Nadu"
    )
    
    assert profile.company_id is not None
    assert profile.canonical_name == "Test Water Tech Pvt Ltd"
    assert profile.normalized_name == "test water tech"
    assert profile.classifications["manufacturer"].value is True
    assert profile.classifications["manufacturer"].confidence >= 0.90
    
    # Verify contact quality
    emails = [c for c in profile.contacts if c.contact_type == "email"]
    assert len(emails) == 1
    assert emails[0].contact_value == "info@testwatertech.com"
    assert emails[0].sub_type == "generic_business"
    
    # Check database persistence, review queue access, and evidence traceability
    with SessionLocal() as db:
        from sqlalchemy import select
        from database.models import EvidenceRecord
        
        items = get_review_queue(db)
        # Should return a list without breaking
        assert isinstance(items, list)
        
        # Verify EvidenceRecord table traceability (company -> page -> URL -> evidence text)
        evidence_rows = db.scalars(select(EvidenceRecord).where(EvidenceRecord.company_id == profile.company_id)).all()
        assert len(evidence_rows) > 0
        assert any(ev.entity_type == "classification" for ev in evidence_rows)

