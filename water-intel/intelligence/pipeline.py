from __future__ import annotations
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from sqlalchemy import select, delete
from sqlalchemy.orm import Session, selectinload

from database.session import SessionLocal
from database.models import (
    Company, CompanyAlias, CompanyContact, CompanyProduct,
    CompanyClassification, CompanyRelationship, EvidenceRecord, EntityMatch,
    CompanyEnrichmentRecord, CrawlPage
)
from intelligence.schemas import CompanyMasterProfile
from intelligence.normalization import (
    normalize_domain, normalize_email, classify_email,
    normalize_phone, classify_phone, normalize_company_name
)
from intelligence.entity_resolution import match_entities
from intelligence.classifier import classify_company
from intelligence.product_classifier import classify_product_capabilities
from intelligence.relationship_detector import detect_relationships
from intelligence.review_queue import evaluate_review_status

def process_company_intelligence(
    website: str,
    raw_pages: Optional[List[dict]] = None,
    company_name_hint: Optional[str] = None,
    city_hint: Optional[str] = None,
    state_hint: Optional[str] = None,
    gstin_hint: Optional[str] = None,
    db_session: Optional[Session] = None
) -> CompanyMasterProfile:
    """
    Executes Phase 3 Company Intelligence Pipeline:
    NORMALIZATION -> ENTITY RESOLUTION -> CLASSIFICATION -> PRODUCT CLASSIFICATION -> RELATIONSHIPS -> REVIEW QUEUE -> PERSISTENCE
    """
    db = db_session or SessionLocal()
    should_close_db = db_session is None
    
    try:
        norm_domain = normalize_domain(website)
        
        # Fetch raw crawl pages if not explicitly passed
        if not raw_pages:
            db_pages = db.scalars(select(CrawlPage).where(CrawlPage.company_domain == norm_domain)).all()
            raw_pages = [
                {
                    "url": p.url,
                    "title": p.title or "",
                    "text": p.text or "",
                    "emails": p.emails or [],
                    "phones": p.phones or []
                }
                for p in db_pages
            ]
            
        # Determine canonical company name
        inferred_name = company_name_hint
        if not inferred_name and raw_pages:
            for p in raw_pages:
                if p.get("title"):
                    title = p["title"].strip()
                    # Clean common website title suffixes e.g., "Apex Water - Mineral Water Plant Manufacturer"
                    name_part = title.split("-")[0].split("|")[0].split("::")[0].strip()
                    if name_part and len(name_part) > 2:
                        inferred_name = name_part
                        break
        if not inferred_name:
            inferred_name = norm_domain.split(".")[0].title() if norm_domain else "Unknown Company"
            
        orig_name, norm_name = normalize_company_name(inferred_name)
        
        # Extract and normalize contacts
        extracted_emails = sorted(set(e for p in raw_pages for e in p.get("emails", []) if e))
        extracted_phones = sorted(set(p for pg in raw_pages for p in pg.get("phones", []) if p))
        
        contacts_data = []
        for e in extracted_emails:
            ne = normalize_email(e)
            if ne:
                st = classify_email(ne)
                contacts_data.append({
                    "contact_type": "email",
                    "contact_value": ne,
                    "sub_type": st,
                    "source_url": website,
                    "confidence": 0.95
                })
        for ph in extracted_phones:
            nph = normalize_phone(ph)
            if nph:
                st = classify_phone(nph)
                contacts_data.append({
                    "contact_type": "phone",
                    "contact_value": nph,
                    "sub_type": st,
                    "source_url": website,
                    "confidence": 0.90
                })
                
        # 1. ENTITY RESOLUTION / DEDUPLICATION
        target_entity_dict = {
            "name": orig_name,
            "domain": norm_domain,
            "website": website,
            "gstin": gstin_hint,
            "emails": [c["contact_value"] for c in contacts_data if c["contact_type"] == "email"],
            "phones": [c["contact_value"] for c in contacts_data if c["contact_type"] == "phone"],
            "city": city_hint,
            "state": state_hint
        }
        
        existing_companies = db.scalars(
            select(Company).options(selectinload(Company.contacts))
        ).all()
        matched_company = None
        match_results_log = []
        
        for existing in existing_companies:
            existing_dict = {
                "name": existing.canonical_name,
                "domain": existing.domain,
                "website": existing.website,
                "gstin": existing.gstin,
                "emails": [c.contact_value for c in existing.contacts if c.contact_type == "email"],
                "phones": [c.contact_value for c in existing.contacts if c.contact_type == "phone"],
                "city": existing.city,
                "state": existing.state
            }
            res = match_entities(target_entity_dict, existing_dict)
            if res.match_state != "not_match":
                match_results_log.append({
                    "existing_company_id": existing.id,
                    "match_state": res.match_state,
                    "match_score": res.match_score,
                    "match_reasons": res.match_reasons
                })
                if res.match_state == "confirmed_match" and not matched_company:
                    matched_company = existing
                    
        # 2. CLASSIFICATIONS & PRODUCT CAPABILITIES
        classifications = classify_company(raw_pages)
        product_caps = classify_product_capabilities(raw_pages)
        relationships = detect_relationships(raw_pages, source_company_name=orig_name)
        
        # 3. REVIEW QUEUE EVALUATION
        needs_review, review_reasons = evaluate_review_status(
            classifications, product_caps, match_results_log
        )
        
        # Overall confidence calculation
        active_confs = [item.confidence for item in classifications.values() if item.value is True]
        overall_conf = round(sum(active_confs) / len(active_confs), 2) if active_confs else 0.50
        if needs_review:
            overall_conf = min(overall_conf, 0.70)
            
        # 4. DATABASE PERSISTENCE
        now = datetime.now(timezone.utc)
        if matched_company:
            comp = matched_company
            comp.last_verified = now
            if city_hint: comp.city = city_hint
            if state_hint: comp.state = state_hint
            if gstin_hint: comp.gstin = gstin_hint
            comp.needs_review = comp.needs_review or needs_review
            existing_reasons = set(comp.review_reasons or [])
            existing_reasons.update(review_reasons)
            comp.review_reasons = list(existing_reasons)
        else:
            comp = Company(
                canonical_name=orig_name,
                normalized_name=norm_name,
                website=website,
                domain=norm_domain,
                city=city_hint,
                state=state_hint,
                gstin=gstin_hint,
                needs_review=needs_review,
                review_reasons=review_reasons,
                overall_confidence=overall_conf,
                first_discovered=now,
                last_verified=now
            )
            db.add(comp)
            db.flush()
            
        # Update / Insert Contacts
        existing_contact_vals = {c.contact_value for c in comp.contacts}
        for cd in contacts_data:
            if cd["contact_value"] not in existing_contact_vals:
                db.add(CompanyContact(
                    company_id=comp.id,
                    contact_type=cd["contact_type"],
                    contact_value=cd["contact_value"],
                    sub_type=cd["sub_type"],
                    source_url=cd["source_url"],
                    confidence=cd["confidence"],
                    verified_at=now
                ))
                
        # Clean existing child records for re-processing
        db.execute(delete(CompanyClassification).where(CompanyClassification.company_id == comp.id))
        db.execute(delete(CompanyProduct).where(CompanyProduct.company_id == comp.id))
        db.execute(delete(EvidenceRecord).where(EvidenceRecord.company_id == comp.id))
        
        # Update Classifications & Evidence Traceability Records
        for cls_name, cls_item in classifications.items():
            db.add(CompanyClassification(
                company_id=comp.id,
                classification=cls_name,
                value=cls_item.value,
                confidence=cls_item.confidence,
                evidence=[e.model_dump() for e in cls_item.evidence]
            ))
            for ev in cls_item.evidence:
                db.add(EvidenceRecord(
                    company_id=comp.id,
                    entity_type="classification",
                    source_url=ev.url,
                    excerpt=ev.text,
                    confidence=cls_item.confidence,
                    created_at=now
                ))
            
        # Update Product Capabilities & Evidence Traceability Records
        for p_code, p_item in product_caps.items():
            db.add(CompanyProduct(
                company_id=comp.id,
                product_code=p_code,
                product_name=p_code.replace("_", " ").title(),
                status=p_item.status,
                confidence=p_item.confidence,
                evidence_urls=p_item.evidence_urls,
                evidence_excerpts=p_item.evidence_excerpts
            ))
            for url, excerpt in zip(p_item.evidence_urls, p_item.evidence_excerpts):
                db.add(EvidenceRecord(
                    company_id=comp.id,
                    entity_type="product",
                    source_url=url,
                    excerpt=excerpt,
                    confidence=p_item.confidence,
                    created_at=now
                ))
            
        # Update Relationships & Evidence Traceability Records
        for rel in relationships:
            db.add(CompanyRelationship(
                source_company_id=comp.id,
                target_company_name=rel.target_company_name[:255] if rel.target_company_name else None,
                relationship_type=(rel.relationship_type or "unknown")[:50],
                product_category=rel.product_category[:100] if rel.product_category else None,
                evidence_url=rel.evidence_url,
                evidence_text=rel.evidence_text,
                confidence=rel.confidence,
                created_at=now
            ))
            if rel.evidence_url and rel.evidence_text:
                db.add(EvidenceRecord(
                    company_id=comp.id,
                    entity_type="relationship",
                    source_url=rel.evidence_url,
                    excerpt=rel.evidence_text,
                    confidence=rel.confidence,
                    created_at=now
                ))
            
        # Log entity matches
        for m_log in match_results_log:
            db.add(EntityMatch(
                company_id_1=comp.id,
                company_id_2=m_log["existing_company_id"],
                match_score=m_log["match_score"],
                match_state=m_log["match_state"],
                match_reasons=m_log["match_reasons"],
                created_at=now
            ))
            
        db.commit()
        
        # Build Master Profile Pydantic return
        profile = CompanyMasterProfile(
            company_id=comp.id,
            canonical_name=comp.canonical_name,
            normalized_name=comp.normalized_name,
            website=comp.website,
            domain=comp.domain,
            city=comp.city,
            state=comp.state,
            gstin=comp.gstin,
            contacts=[
                {
                    "contact_type": c.contact_type,
                    "contact_value": c.contact_value,
                    "sub_type": c.sub_type,
                    "source_url": c.source_url,
                    "confidence": c.confidence,
                    "verified_at": c.verified_at.isoformat() if c.verified_at else None
                } for c in comp.contacts
            ],
            classifications=classifications,
            product_capabilities=product_caps,
            relationships=relationships,
            needs_review=comp.needs_review,
            review_reasons=comp.review_reasons,
            overall_confidence=comp.overall_confidence,
            first_discovered=comp.first_discovered.isoformat() if comp.first_discovered else None,
            last_verified=comp.last_verified.isoformat() if comp.last_verified else None
        )
        return profile
        
    finally:
        if should_close_db:
            db.close()
