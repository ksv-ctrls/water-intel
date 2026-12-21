from __future__ import annotations
from typing import List, Dict, Any, Optional
from sqlalchemy import select, or_, and_
from sqlalchemy.orm import Session, joinedload

from database.models import Company, CompanyClassification, CompanyProduct, CompanyRelationship, EntityMatch

def evaluate_review_status(
    classifications: Dict[str, Any],
    product_capabilities: Dict[str, Any],
    match_results: Optional[List[dict]] = None
) -> tuple[bool, List[str]]:
    """
    Evaluates whether a company record requires human review based on:
    1. Confidence < 0.75 for active classifications or product capabilities.
    2. Candidate match state == 'possible_match'.
    3. Conflicting evidence (e.g. website says dealer but directory says manufacturer).
    4. Insufficient evidence / missing key classification.
    """
    needs_review = False
    reasons: List[str] = []
    
    # 1. Low confidence classifications
    for cls_name, cls_item in classifications.items():
        val = getattr(cls_item, "value", None) if hasattr(cls_item, "value") else cls_item.get("value")
        conf = getattr(cls_item, "confidence", 0.0) if hasattr(cls_item, "confidence") else cls_item.get("confidence", 0.0)
        
        if val is True and conf < 0.75:
            needs_review = True
            reasons.append(f"low_confidence_classification:{cls_name} (conf={conf:.2f})")
            
    # 2. Low confidence product capabilities
    for prod_code, prod_item in product_capabilities.items():
        status = getattr(prod_item, "status", "unknown") if hasattr(prod_item, "status") else prod_item.get("status", "unknown")
        conf = getattr(prod_item, "confidence", 0.0) if hasattr(prod_item, "confidence") else prod_item.get("confidence", 0.0)
        
        if status == "detected" and conf < 0.75:
            needs_review = True
            reasons.append(f"low_confidence_product:{prod_code} (conf={conf:.2f})")
            
    # 3. Possible duplicates
    if match_results:
        for m in match_results:
            state = m.get("match_state") or getattr(m, "match_state", "")
            if state == "possible_match":
                needs_review = True
                reasons.append(f"possible_duplicate_match:score={m.get('match_score')}")

    # 4. Check conflicting evidence (e.g. manufacturer=True AND dealer=True)
    m_val = classifications.get("manufacturer", {}).value if hasattr(classifications.get("manufacturer"), "value") else classifications.get("manufacturer", {}).get("value")
    d_val = classifications.get("dealer", {}).value if hasattr(classifications.get("dealer"), "value") else classifications.get("dealer", {}).get("value")
    if m_val is True and d_val is True:
        m_conf = classifications.get("manufacturer", {}).confidence if hasattr(classifications.get("manufacturer"), "confidence") else classifications.get("manufacturer", {}).get("confidence", 0.0)
        d_conf = classifications.get("dealer", {}).confidence if hasattr(classifications.get("dealer"), "confidence") else classifications.get("dealer", {}).get("confidence", 0.0)
        if abs(m_conf - d_conf) < 0.20:
            needs_review = True
            reasons.append("conflicting_evidence:manufacturer_and_dealer_both_detected")

    # 5. Insufficient evidence overall (all classifications null)
    active_classifications = [k for k, v in classifications.items() if (getattr(v, "value", None) if hasattr(v, "value") else v.get("value")) is True and k != "unknown"]
    if not active_classifications:
        needs_review = True
        reasons.append("insufficient_evidence:no_active_classification")

    return needs_review, reasons


def get_review_queue(
    db: Session,
    reason_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
) -> List[dict]:
    """
    Retrieve companies needing review along with detailed context:
    - uncertain classifications
    - possible duplicates
    - conflicting evidence
    - insufficient evidence
    """
    stmt = select(Company).where(Company.needs_review == True)
    
    companies = db.scalars(stmt.offset(offset).limit(limit)).all()
    results = []
    
    for c in companies:
        # Check reasons
        if reason_filter and not any(reason_filter in r for r in (c.review_reasons or [])):
            continue
            
        # Get classifications
        classifications = {
            cls.classification: {
                "value": cls.value,
                "confidence": cls.confidence,
                "evidence": cls.evidence
            } for cls in c.classifications
        }
        
        # Get products
        products = {
            p.product_code: {
                "status": p.status,
                "confidence": p.confidence,
                "evidence_urls": p.evidence_urls,
                "evidence_excerpts": p.evidence_excerpts
            } for p in c.products
        }
        
        # Get possible duplicate entity matches
        match_stmt = select(EntityMatch).where(
            or_(EntityMatch.company_id_1 == c.id, EntityMatch.company_id_2 == c.id)
        )
        matches = db.scalars(match_stmt).all()
        possible_duplicates = [
            {
                "match_id": m.id,
                "other_company_id": m.company_id_2 if m.company_id_1 == c.id else m.company_id_1,
                "match_score": m.match_score,
                "match_state": m.match_state,
                "reasons": m.match_reasons
            } for m in matches if m.match_state == "possible_match"
        ]
        
        results.append({
            "company_id": c.id,
            "canonical_name": c.canonical_name,
            "domain": c.domain,
            "city": c.city,
            "state": c.state,
            "review_reasons": c.review_reasons,
            "overall_confidence": c.overall_confidence,
            "classifications": classifications,
            "products": products,
            "possible_duplicates": possible_duplicates
        })
        
    return results
