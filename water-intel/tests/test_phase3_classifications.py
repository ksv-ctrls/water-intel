import pytest
from intelligence.classifier import classify_company

def test_manufacturer_classification_strong_evidence():
    pages = [
        {
            "url": "https://apexwater.com/about",
            "title": "About Us - Apex Water Systems",
            "text": "We operate a state-of-the-art manufacturing facility in Chennai. We manufacture automatic RFC machines and mineral water plants."
        }
    ]
    res = classify_company(pages)
    assert res["manufacturer"].value is True
    assert res["manufacturer"].confidence >= 0.90
    assert len(res["manufacturer"].evidence) > 0
    assert "manufacture" in res["manufacturer"].evidence[0].text.lower()


def test_dealer_and_integrator_classification():
    pages = [
        {
            "url": "https://hydrodealers.com/about",
            "title": "Hydro Dealers - Water Treatment",
            "text": "We are an authorized dealer of Grundfos pumps. We also specialize in complete turnkey solutions and system integration of bottled water plants."
        }
    ]
    res = classify_company(pages)
    assert res["dealer"].value is True
    assert res["dealer"].confidence >= 0.85
    assert res["turnkey_provider"].value is True
    assert res["system_integrator"].value is True
    assert res["manufacturer"].value is None  # Must NOT assume manufacturer without evidence!


def test_multiple_classifications_for_one_company():
    pages = [
        {
            "url": "https://combo.com/company",
            "title": "Combo Systems",
            "text": "Our manufacturing unit produces high speed RFC machines. We are also an exclusive importer of European BOPP labellers."
        }
    ]
    res = classify_company(pages)
    assert res["manufacturer"].value is True
    assert res["importer"].value is True


def test_insufficient_evidence_classification():
    pages = [
        {
            "url": "https://unknown.com",
            "title": "Welcome to Water Solutions",
            "text": "Contact us for all your water needs in Tamil Nadu."
        }
    ]
    res = classify_company(pages)
    assert res["manufacturer"].value is None
    assert res["manufacturer"].confidence == 0.0
    assert res["manufacturer"].evidence == []
    assert res["unknown"].value is True


def test_directory_false_positive_prevention():
    # Requirement 6: "manufacturer directory" does not automatically mean manufacturer = True
    pages = [
        {
            "url": "https://directorylisting.com/page",
            "title": "IndiaMART Manufacturer Directory",
            "text": "Browse our B2B directory of manufacturers and list of manufacturers in Chennai."
        }
    ]
    res = classify_company(pages)
    assert res["manufacturer"].value is None
    assert res["manufacturer"].confidence == 0.0
    assert res["manufacturer"].evidence == []

