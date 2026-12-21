from __future__ import annotations
import re
from typing import List, Dict, Any, Optional
from intelligence.schemas import ClassificationItem, ClassificationEvidence

# Evidence phrase patterns for each classification
CLASSIFICATION_PATTERNS = {
    "manufacturer": {
        "strong": [
            r"\bwe\s+manufacture\b",
            r"\bour\s+manufacturing\s+(facility|unit|plant|factory)\b",
            r"\bmanufactured\s+by\s+us\b",
            r"\bin-house\s+(manufacturing|production)\b",
            r"\bmanufacturing\s+unit\b",
            r"\bour\s+factory\b",
            r"\bproduction\s+facility\b",
            r"\bstate-of-the-art\s+manufacturing\b",
            r"\bwe\s+are\s+a\s+leading\s+manufacturer\b",
            r"\bwe\s+are\s+the\s+manufacturer\b",
        ],
        "weak": [
            r"\bmanufacturer\s+of\b",
            r"\bmanufacturing\b",
            r"\bproduced\b",
        ]
    },
    "dealer": {
        "strong": [
            r"\bauthorized\s+dealer\b",
            r"\bdealer\s+of\b",
            r"\breseller\b",
            r"\bauthorized\b.*?\bdealer\b",
            r"\bstockist\b",
            r"\btrading\s+company\b",
        ],
        "weak": [
            r"\bsupplier\s+of\b",
            r"\bdealers\b",
        ]
    },
    "distributor": {
        "strong": [
            r"\bauthorized\s+distributor\b",
            r"\bdistributor\s+of\b",
            r"\bexclusive\s+distributor\b",
            r"\bchannel\s+partner\b",
            r"\bwholesaler\b",
        ],
        "weak": [
            r"\bdistributors\b",
            r"\bdistributing\b",
        ]
    },
    "system_integrator": {
        "strong": [
            r"\bsystem\s+integrator\b",
            r"\bintegration\s+of\s+multiple\s+machines\b",
            r"\bcomplete\s+bottling\s+line\s+integration\b",
            r"\bsystem\s+integration\b",
            r"\bplant\s+integration\b",
        ],
        "weak": [
            r"\bintegrated\s+solutions\b",
        ]
    },
    "turnkey_provider": {
        "strong": [
            r"\bturnkey\s+solutions?\b",
            r"\bturnkey\s+projects?\b",
            r"\bcomplete\s+turnkey\b",
            r"\bturnkey\s+water\s+plant\b",
            r"\bturnkey\s+execution\b",
            r"\binstallation\s+and\s+commissioning\s+of\s+complete\s+plants?\b",
        ],
        "weak": [
            r"\bturnkey\b",
        ]
    },
    "importer": {
        "strong": [
            r"\bimported\s+machinery\b",
            r"\bexclusive\s+importer\b",
            r"\bimported\s+from\b",
            r"\bimporting\s+high\s+quality\b",
            r"\binternational\s+machinery\s+brands\s+represented\b",
            r"\bdirect\s+importer\b",
        ],
        "weak": [
            r"\bimporter\b",
            r"\bimports\b",
        ]
    },
    "service_provider": {
        "strong": [
            r"\bannual\s+maintenance\b",
            r"\bamc\s+services?\b",
            r"\brepair\s+and\s+maintenance\b",
            r"\bafter\s+sales\s+service\b",
            r"\bservicing\s+of\s+water\s+plants?\b",
            r"\bplant\s+maintenance\s+services?\b",
            r"\boverhauling\s+and\s+servicing\b",
        ],
        "weak": [
            r"\bmaintenance\s+service\b",
            r"\bservice\s+provider\b",
        ]
    },
    "OEM": {
        "strong": [
            r"\boem\s+manufacturer\b",
            r"\boem\s+supplier\b",
            r"\boriginal\s+equipment\s+manufacturer\b",
            r"\bcontract\s+manufacturing\b",
            r"\bcustom\s+equipment\s+manufacturing\b",
            r"\bprivate\s+label\s+manufacturing\b",
            r"\boem\s+services?\b",
        ],
        "weak": [
            r"\boem\b",
        ]
    }
}

DIRECTORY_EXCLUSION_PATTERNS = [
    r"\b(?:manufacturer|manufacturers|manufacturing)\s+(?:directory|list|index|portal|yellowpages|suppliers|leads|listings)\b",
    r"\b(?:directory|list|catalog|index|portal|marketplace)\s+of\s+(?:manufacturers|manufacturing|suppliers)\b",
    r"\b(?:indiamart|tradeindia|aajjo|exportersindia|justdial|yellowpages)\b",
    r"\bfind\s+(?:manufacturers|suppliers|dealers)\b",
]

def is_directory_false_positive(excerpt: str) -> bool:
    for pat in DIRECTORY_EXCLUSION_PATTERNS:
        if re.search(pat, excerpt, re.IGNORECASE):
            return True
    return False

def extract_excerpt(text: str, match_obj: re.Match, context_chars: int = 120) -> str:
    start = max(0, match_obj.start() - context_chars)
    end = min(len(text), match_obj.end() + context_chars)
    excerpt = text[start:end].replace("\n", " ").strip()
    return f"...{excerpt}..." if start > 0 else excerpt

def classify_company(pages: List[dict]) -> Dict[str, ClassificationItem]:
    """
    Classify company across all supported classifications with explicit evidence.
    
    pages is a list of dicts:
      - url: str
      - title: str
      - text: str
    """
    results: Dict[str, ClassificationItem] = {}
    
    all_classifications = [
        "manufacturer", "OEM", "dealer", "distributor",
        "system_integrator", "turnkey_provider", "importer", "service_provider"
    ]
    
    for cls in all_classifications:
        patterns = CLASSIFICATION_PATTERNS.get(cls, {"strong": [], "weak": []})
        evidence_list: List[ClassificationEvidence] = []
        has_strong = False
        has_weak = False
        
        for p in pages:
            url = p.get("url", "")
            title = p.get("title", "") or ""
            text = p.get("text", "") or ""
            content = f"{title} {text}"
            
            # Check strong patterns
            for pat in patterns["strong"]:
                matches = list(re.finditer(pat, content, re.IGNORECASE))
                for m in matches:
                    excerpt = extract_excerpt(content, m)
                    if is_directory_false_positive(excerpt):
                        continue
                    has_strong = True
                    # Avoid duplicate evidence text
                    if not any(e.text == excerpt for e in evidence_list):
                        evidence_list.append(ClassificationEvidence(url=url, text=excerpt))
            
            # Check weak patterns only if no strong pattern yet
            if not has_strong:
                for pat in patterns["weak"]:
                    matches = list(re.finditer(pat, content, re.IGNORECASE))
                    for m in matches:
                        excerpt = extract_excerpt(content, m)
                        if is_directory_false_positive(excerpt):
                            continue
                        has_weak = True
                        if not any(e.text == excerpt for e in evidence_list):
                            evidence_list.append(ClassificationEvidence(url=url, text=excerpt))
        
        # Calculate value and confidence
        if has_strong and evidence_list:
            results[cls] = ClassificationItem(
                value=True,
                confidence=0.92,
                evidence=evidence_list[:5]  # Top 5 evidence clips
            )
        elif has_weak and evidence_list:
            # Weak evidence caps confidence at 0.60 (triggering review queue)
            results[cls] = ClassificationItem(
                value=True,
                confidence=0.60,
                evidence=evidence_list[:3]
            )
        else:
            # Insufficient evidence
            results[cls] = ClassificationItem(
                value=None,
                confidence=0.0,
                evidence=[]
            )

            
    # Check if all classifications are null/unknown
    if all(c.value is None for c in results.values()):
        results["unknown"] = ClassificationItem(
            value=True,
            confidence=0.50,
            evidence=[]
        )
    else:
        results["unknown"] = ClassificationItem(
            value=None,
            confidence=0.0,
            evidence=[]
        )
        
    return results
