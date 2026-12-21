from __future__ import annotations
import difflib
import re
from typing import List, Optional
from intelligence.schemas import EntityMatchResult
from intelligence.normalization import normalize_domain, normalize_email, normalize_phone, normalize_company_name

def calculate_name_similarity(norm_name1: str, norm_name2: str) -> float:
    """
    Calculate similarity between two normalized company names.
    Uses token set comparison and sequence matcher ratio.
    """
    if not norm_name1 or not norm_name2:
        return 0.0
    if norm_name1 == norm_name2:
        return 1.0
    
    tokens1 = set(norm_name1.split())
    tokens2 = set(norm_name2.split())
    
    if not tokens1 or not tokens2:
        return 0.0
    
    intersection = tokens1.intersection(tokens2)
    union = tokens1.union(tokens2)
    jaccard = len(intersection) / len(union)
    
    seq_ratio = difflib.SequenceMatcher(None, norm_name1, norm_name2).ratio()
    return max(jaccard, seq_ratio)

def match_entities(entity1: dict, entity2: dict) -> EntityMatchResult:
    """
    Match two company entity records using multi-signal deduplication.
    
    entity fields dict expected:
      - name: str
      - domain: str
      - website: str
      - gstin: str
      - emails: list[str]
      - phones: list[str]
      - city: str
      - state: str
      - social_urls: list[str]
      - products: list[str]
    """
    score = 0.0
    reasons = []
    
    # 1. GSTIN Match (Exact unique identifier)
    gstin1 = (entity1.get("gstin") or "").strip().upper()
    gstin2 = (entity2.get("gstin") or "").strip().upper()
    if gstin1 and gstin2 and len(gstin1) >= 10:
        if gstin1 == gstin2:
            return EntityMatchResult(
                match_state="confirmed_match",
                match_score=1.0,
                match_reasons=["exact_gstin_match"]
            )
    
    # 2. Exact Domain Match
    dom1 = normalize_domain(entity1.get("domain") or entity1.get("website") or "")
    dom2 = normalize_domain(entity2.get("domain") or entity2.get("website") or "")
    if dom1 and dom2 and dom1 == dom2:
        return EntityMatchResult(
            match_state="confirmed_match",
            match_score=1.0,
            match_reasons=["exact_domain_match"]
        )
    
    # 3. Email overlap or Email domain match
    emails1 = [normalize_email(e) for e in (entity1.get("emails") or []) if e]
    emails2 = [normalize_email(e) for e in (entity2.get("emails") or []) if e]
    email_overlap = set(emails1).intersection(set(emails2))
    if email_overlap:
        score += 0.90
        reasons.append(f"exact_email_match ({', '.join(email_overlap)})")
    else:
        # Check domain of named emails
        email_doms1 = {e.split("@")[1] for e in emails1 if "@" in e and e.split("@")[1] not in ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "rediffmail.com")}
        email_doms2 = {e.split("@")[1] for e in emails2 if "@" in e and e.split("@")[1] not in ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "rediffmail.com")}
        dom_overlap = email_doms1.intersection(email_doms2)
        if dom_overlap:
            score += 0.80
            reasons.append(f"email_domain_match ({', '.join(dom_overlap)})")
    
    # 4. Phone number match
    phones1 = [normalize_phone(p) for p in (entity1.get("phones") or []) if p]
    phones2 = [normalize_phone(p) for p in (entity2.get("phones") or []) if p]
    phone_overlap = set(phones1).intersection(set(phones2))
    if phone_overlap:
        score += 0.85
        reasons.append(f"exact_phone_match ({', '.join(phone_overlap)})")
    
    # 5. Social profile / directory URL match
    soc1 = {normalize_domain(u) for u in (entity1.get("social_urls") or []) if u}
    soc2 = {normalize_domain(u) for u in (entity2.get("social_urls") or []) if u}
    soc_overlap = soc1.intersection(soc2)
    if soc_overlap:
        score += 0.85
        reasons.append(f"social_profile_match ({', '.join(soc_overlap)})")
    
    # 6. Company Name Similarity
    _, norm_name1 = normalize_company_name(entity1.get("name") or "")
    _, norm_name2 = normalize_company_name(entity2.get("name") or "")
    name_sim = calculate_name_similarity(norm_name1, norm_name2)
    
    if name_sim >= 0.85:
        # Check location match to boost or prevent false positive
        city1 = (entity1.get("city") or "").strip().lower()
        city2 = (entity2.get("city") or "").strip().lower()
        if city1 and city2 and city1 == city2:
            score += 0.35
            reasons.append(f"name_similarity ({name_sim:.2f}) + city_match ({city1})")
        else:
            reasons.append(f"high_name_similarity ({name_sim:.2f})")
            # CRITICAL RULE: DO NOT merge companies solely because their names are similar.
            # If name similarity is high BUT no other hard signals (domain, phone, email, GSTIN) match,
            # cap score at 0.65 (possible_match) to trigger review queue instead of automatic merge!
            if score == 0:
                score = min(0.65, name_sim * 0.70)
    
    # Final state evaluation
    final_score = min(1.0, score)
    if final_score >= 0.85:
        state = "confirmed_match"
    elif final_score >= 0.50:
        state = "possible_match"
    else:
        state = "not_match"
        
    return EntityMatchResult(
        match_state=state,
        match_score=round(final_score, 2),
        match_reasons=reasons
    )
