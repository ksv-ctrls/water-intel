from __future__ import annotations
import re
from typing import List, Dict, Any, Optional
from intelligence.schemas import RelationshipItem

RELATIONSHIP_PATTERNS = [
    {
        "type": "dealer_for",
        "patterns": [
            r"\bauthorized\s+dealer\s+(?:for|of)\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
            r"\bsupplier\s+of\s+([A-Z0-9\&\s\.\-]+?)\s+(?:machinery|equipment|plants)",
            r"\bdealer\s+of\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
        ]
    },
    {
        "type": "distributes",
        "patterns": [
            r"\bdistributor\s+(?:for|of)\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
            r"\bchannel\s+partner\s+for\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
        ]
    },
    {
        "type": "OEM_for",
        "patterns": [
            r"\boem\s+(?:partner|supplier|manufacturer)\s+for\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
            r"\bmanufactures\s+oem\s+for\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
        ]
    },
    {
        "type": "imports",
        "patterns": [
            r"\bexclusive\s+importer\s+of\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:machinery|equipment|lines|plants|in|at|with|and|is|\.|\,|$))",
            r"\bimport(?:er|ing)\s+(?:of|from)\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:machinery|equipment|lines|plants|in|at|with|and|is|\.|\,|$))",
        ]
    },
    {
        "type": "represents",
        "patterns": [
            r"\brepresents?\s+([A-Z0-9\&\s\.\-]+?)\s+in\s+India\b",
            r"\bsole\s+representative\s+for\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
        ]
    },
    {
        "type": "manufactures",
        "patterns": [
            r"\bwe\s+manufacture\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:for|in|at|with|and|is|\.|\,|$))",
            r"\bmanufacturers\s+of\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:for|in|at|with|and|is|\.|\,|$))",
        ]
    },
    {
        "type": "integrates",
        "patterns": [
            r"\bintegrates?\s+([A-Z0-9\&\s\.\-]+?)\s+into\s+(?:complete|turnkey)",
            r"\bsystem\s+integrator\s+for\s+([A-Z0-9\&\s\.\-]+?)(?=\s+(?:in|at|with|and|is|for|\.|\,|$))",
        ]
    }
]

def extract_relationship_excerpt(text: str, match_obj: re.Match, context_chars: int = 100) -> str:
    start = max(0, match_obj.start() - context_chars)
    end = min(len(text), match_obj.end() + context_chars)
    excerpt = text[start:end].replace("\n", " ").strip()
    return f"...{excerpt}..." if start > 0 else excerpt

def detect_relationships(pages: List[dict], source_company_name: str = "") -> List[RelationshipItem]:
    """
    Extract OEM and supply chain relationships from scraped page text.
    Only extracts when explicit text evidence is present.
    """
    relationships: List[RelationshipItem] = []
    seen_keys = set()
    
    for p in pages:
        url = p.get("url", "")
        title = p.get("title", "") or ""
        text = p.get("text", "") or ""
        content = f"{title}\n{text}"
        
        for rule in RELATIONSHIP_PATTERNS:
            rel_type = rule["type"]
            for pat in rule["patterns"]:
                for match in re.finditer(pat, content, re.IGNORECASE):
                    target_name = match.group(1).strip()
                    # Clean up target name (remove trailing category words like 'machinery', 'lines', etc)
                    target_name = re.sub(r"\b(machinery|equipment|lines|plants|systems)\b", "", target_name, flags=re.IGNORECASE)
                    target_name = re.sub(r"\s+", " ", target_name).strip(" ,.-")
                    
                    if not target_name or len(target_name) < 2 or target_name.lower() in ("the", "our", "all", "various", "these", "packaging"):
                        continue
                    
                    key = (source_company_name.lower(), target_name.lower(), rel_type)
                    if key not in seen_keys:
                        seen_keys.add(key)
                        excerpt = extract_relationship_excerpt(content, match)
                        relationships.append(RelationshipItem(
                            source_company_name=source_company_name,
                            target_company_name=target_name,
                            relationship_type=rel_type,
                            product_category="Water Plant Equipment",
                            evidence_url=url,
                            evidence_text=excerpt,
                            confidence=0.88
                        ))
                        
    return relationships
