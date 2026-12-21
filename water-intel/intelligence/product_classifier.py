from __future__ import annotations
import re
from typing import List, Dict, Any
from intelligence.schemas import ProductCapabilityItem

PRODUCT_TAXONOMY = {
    "packaged_water": {
        "name": "Packaged Water Plant",
        "terms": [
            "packaged drinking water plant",
            "mineral water plant",
            "bottled water plant",
            "ro plant",
            "water treatment plant",
            "turnkey water plant",
            "drinking water treatment plant"
        ]
    },
    "rfc": {
        "name": "RFC (Rinsing Filling Capping)",
        "terms": [
            "rinsing filling capping machine",
            "rfc machine",
            "3-in-1",
            "3 in 1",
            "monoblock",
            "rotary rfc",
            "linear rfc",
            "automatic bottle filling machine",
            "water bottle filling machine"
        ]
    },
    "bopp": {
        "name": "BOPP Labelling Machine",
        "terms": [
            "bopp labelling",
            "bopp labeling",
            "opp labelling",
            "wrap-around labelling",
            "wrap around labeling",
            "hot-melt labelling",
            "hot melt labeling",
            "bopp bottle labelling machine"
        ]
    },
    "shrink_wrapper": {
        "name": "Shrink Wrapping Machine",
        "terms": [
            "shrink wrapper",
            "shrink wrapping machine",
            "shrink tunnel",
            "bottle group packing",
            "pe film packing",
            "automatic shrink wrapping machine"
        ]
    },
    "jar": {
        "name": "20L Jar Filling Machine",
        "terms": [
            "20l jar filling",
            "20 litre jar filling",
            "jar washing",
            "jar filling",
            "jar capping",
            "jar rfc",
            "20 litre water jar plant",
            "20l jar washing filling capping machine"
        ]
    }
}

def extract_product_excerpt(text: str, match_obj: re.Match, context_chars: int = 100) -> str:
    start = max(0, match_obj.start() - context_chars)
    end = min(len(text), match_obj.end() + context_chars)
    excerpt = text[start:end].replace("\n", " ").strip()
    return f"...{excerpt}..." if start > 0 else excerpt

def classify_product_capabilities(pages: List[dict]) -> Dict[str, ProductCapabilityItem]:
    """
    Classify product capabilities across the Water Intel taxonomy.
    
    pages is a list of dicts with url, title, text.
    """
    results: Dict[str, ProductCapabilityItem] = {}
    
    for code, info in PRODUCT_TAXONOMY.items():
        terms = info["terms"]
        evidence_urls = []
        evidence_excerpts = []
        matched_terms_found = set()
        
        for p in pages:
            url = p.get("url", "")
            title = p.get("title", "") or ""
            text = p.get("text", "") or ""
            content = f"{title} {text}".lower()
            
            for term in terms:
                pattern = r"\b" + re.escape(term) + r"\b"
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    matched_terms_found.add(term)
                    excerpt = extract_product_excerpt(f"{title} {text}", match)
                    if url not in evidence_urls:
                        evidence_urls.append(url)
                    if excerpt not in evidence_excerpts:
                        evidence_excerpts.append(excerpt)
        
        if matched_terms_found:
            # Confidence grows with term specificity / number of matches
            confidence = 0.95 if len(matched_terms_found) >= 2 or any(len(t) > 10 for t in matched_terms_found) else 0.85
            results[code] = ProductCapabilityItem(
                status="detected",
                confidence=confidence,
                evidence_urls=evidence_urls,
                evidence_excerpts=evidence_excerpts[:5]
            )
        else:
            results[code] = ProductCapabilityItem(
                status="unknown",
                confidence=0.0,
                evidence_urls=[],
                evidence_excerpts=[]
            )
            
    return results
