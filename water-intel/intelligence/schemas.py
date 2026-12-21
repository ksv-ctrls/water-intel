from __future__ import annotations
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class ClassificationEvidence(BaseModel):
    url: str
    text: str

class ClassificationItem(BaseModel):
    value: Optional[bool] = None
    confidence: float = 0.0
    evidence: List[ClassificationEvidence] = Field(default_factory=list)

class ProductCapabilityItem(BaseModel):
    status: str = "unknown"  # "detected", "not_detected", "unknown"
    confidence: float = 0.0
    evidence_urls: List[str] = Field(default_factory=list)
    evidence_excerpts: List[str] = Field(default_factory=list)

class ContactItem(BaseModel):
    contact_type: str  # "email", "phone"
    contact_value: str
    sub_type: str  # "generic_business", "sales", "enquiry", "support", "accounts", "named_business_email", "unknown", "mobile", "landline"
    source_url: Optional[str] = None
    confidence: float = 1.0
    verified_at: Optional[str] = None

class RelationshipItem(BaseModel):
    source_company_id: Optional[int] = None
    source_company_name: Optional[str] = None
    target_company_id: Optional[int] = None
    target_company_name: str
    relationship_type: str  # "manufactures", "OEM_for", "distributes", "dealer_for", "imports", "integrates", "supplies", "services", "represents"
    product_category: Optional[str] = None
    evidence_url: Optional[str] = None
    evidence_text: Optional[str] = None
    confidence: float = 1.0

class EntityMatchSignal(BaseModel):
    signal_name: str
    weight: float
    matched_value: Optional[str] = None

class EntityMatchResult(BaseModel):
    match_state: str  # "confirmed_match", "possible_match", "not_match"
    match_score: float  # 0.0 to 1.0
    match_reasons: List[str] = Field(default_factory=list)

class CompanyMasterProfile(BaseModel):
    company_id: Optional[int] = None
    canonical_name: str
    normalized_name: str
    aliases: List[str] = Field(default_factory=list)
    website: Optional[str] = None
    domain: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    
    contacts: List[ContactItem] = Field(default_factory=list)
    classifications: Dict[str, ClassificationItem] = Field(default_factory=dict)
    product_capabilities: Dict[str, ProductCapabilityItem] = Field(default_factory=dict)
    relationships: List[RelationshipItem] = Field(default_factory=list)
    
    needs_review: bool = False
    review_reasons: List[str] = Field(default_factory=list)
    overall_confidence: float = 1.0
    
    first_discovered: Optional[str] = None
    last_verified: Optional[str] = None
