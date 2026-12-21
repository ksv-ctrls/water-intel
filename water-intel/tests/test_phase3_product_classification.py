import pytest
from intelligence.product_classifier import classify_product_capabilities

def test_product_capability_classification_taxonomy():
    pages = [
        {
            "url": "https://apexwater.com/products/bottling",
            "title": "Automatic Bottling Machinery",
            "text": "Our automatic 3-in-1 monoblock RFC machine handles bottle washing, filling and capping. We also manufacture BOPP labelling machine and automatic shrink wrapping machine for 20L jar filling plants."
        }
    ]
    res = classify_product_capabilities(pages)
    
    # Check Packaged Water
    assert res["packaged_water"].status in ("detected", "unknown")
    
    # Check RFC
    assert res["rfc"].status == "detected"
    assert res["rfc"].confidence >= 0.85
    assert len(res["rfc"].evidence_urls) > 0
    assert len(res["rfc"].evidence_excerpts) > 0
    
    # Check BOPP
    assert res["bopp"].status == "detected"
    
    # Check Shrink Wrapper
    assert res["shrink_wrapper"].status == "detected"
    
    # Check Jar
    assert res["jar"].status == "detected"
