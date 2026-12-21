import pytest
from intelligence.entity_resolution import match_entities, calculate_name_similarity

def test_entity_resolution_exact_domain():
    e1 = {"name": "Apex Water Tech", "domain": "apexwater.com", "emails": ["info@apexwater.com"]}
    e2 = {"name": "Apex Water Technologies", "domain": "apexwater.com", "emails": ["sales@apexwater.com"]}
    res = match_entities(e1, e2)
    assert res.match_state == "confirmed_match"
    assert res.match_score == 1.0
    assert "exact_domain_match" in res.match_reasons


def test_entity_resolution_phone_match():
    e1 = {"name": "Apex Water", "domain": "apex1.com", "phones": ["+919876543210"]}
    e2 = {"name": "Apex Water Systems", "domain": "apex2.com", "phones": ["9876543210"]}
    res = match_entities(e1, e2)
    assert res.match_state == "confirmed_match"
    assert res.match_score >= 0.85
    assert any("exact_phone_match" in r for r in res.match_reasons)


def test_do_not_merge_solely_on_similar_names():
    # Requirement: DO NOT merge companies solely because their names are similar.
    e1 = {"name": "Apex Water Systems Pvt Ltd", "domain": "apexwater.com", "emails": ["info@apexwater.com"]}
    e2 = {"name": "Apex Water Systems India", "domain": "apexwaterindia.com", "emails": ["info@apexwaterindia.com"], "phones": ["+919111111111"]}
    res = match_entities(e1, e2)
    
    # Should NOT merge to confirmed_match solely based on name
    assert res.match_state != "confirmed_match"
    assert res.match_state == "possible_match"
    assert res.match_score <= 0.65


def test_gstin_exact_match():
    e1 = {"name": "Apex Water", "gstin": "33AAAAA0000A1Z5"}
    e2 = {"name": "Different Name Entirely", "gstin": "33AAAAA0000A1Z5"}
    res = match_entities(e1, e2)
    assert res.match_state == "confirmed_match"
    assert res.match_score == 1.0
