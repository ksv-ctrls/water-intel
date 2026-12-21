import pytest
from intelligence.relationship_detector import detect_relationships

def test_oem_and_dealer_relationship_detection():
    pages = [
        {
            "url": "https://chennaidealers.com/about",
            "title": "Chennai Bottling Supplies",
            "text": "We are an authorized dealer for Krones AG in South India. We also act as exclusive importer of Sacmi packaging lines."
        }
    ]
    rels = detect_relationships(pages, source_company_name="Chennai Bottling Supplies")
    
    assert len(rels) >= 2
    types = [r.relationship_type for r in rels]
    targets = [r.target_company_name.lower() for r in rels]
    
    assert "dealer_for" in types
    assert any("krones" in t for t in targets)
    assert "imports" in types or "dealer_for" in types
