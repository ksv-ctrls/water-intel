from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import DateTime, Integer, String, Text, JSON, Float, Boolean, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass

# Phase 1 & 2 Tables (Kept intact)
class DiscoveryResult(Base):
    __tablename__ = "discovery_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(120))
    title: Mapped[Optional[str]] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_url: Mapped[Optional[str]] = mapped_column(Text)
    domain: Mapped[Optional[str]] = mapped_column(String(255))
    snippet: Mapped[Optional[str]] = mapped_column(Text)
    rank: Mapped[Optional[int]] = mapped_column(Integer)
    raw_json: Mapped[Optional[dict]] = mapped_column(JSON)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)

class CrawlPage(Base):
    __tablename__ = "crawl_pages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_domain: Mapped[str] = mapped_column(String(255), index=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(Integer)
    content_type: Mapped[Optional[str]] = mapped_column(String(255))
    title: Mapped[Optional[str]] = mapped_column(Text)
    text: Mapped[Optional[str]] = mapped_column(Text)
    emails: Mapped[Optional[list]] = mapped_column(JSON)
    phones: Mapped[Optional[list]] = mapped_column(JSON)
    pdf_links: Mapped[Optional[list]] = mapped_column(JSON)
    error: Mapped[Optional[str]] = mapped_column(Text)
    crawled_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)

class CompanyEnrichmentRecord(Base):
    __tablename__ = "company_enrichments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    website: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    title: Mapped[Optional[str]] = mapped_column(Text)
    emails: Mapped[Optional[list]] = mapped_column(JSON)
    phones: Mapped[Optional[list]] = mapped_column(JSON)
    products: Mapped[Optional[list]] = mapped_column(JSON)
    category_hits: Mapped[Optional[dict]] = mapped_column(JSON)
    evidence: Mapped[Optional[list]] = mapped_column(JSON)
    enriched_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)


# Phase 3 Tables — Company Intelligence
class Company(Base):
    __tablename__ = "companies"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    website: Mapped[Optional[str]] = mapped_column(Text)
    domain: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    district: Mapped[Optional[str]] = mapped_column(String(120))
    state: Mapped[Optional[str]] = mapped_column(String(120))
    address: Mapped[Optional[str]] = mapped_column(Text)
    gstin: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    
    # Review queue flags
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    review_reasons: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    overall_confidence: Mapped[float] = mapped_column(Float, default=1.0)
    
    first_discovered: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)
    last_verified: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)
    
    # Relationships
    aliases: Mapped[List["CompanyAlias"]] = relationship("CompanyAlias", back_populates="company", cascade="all, delete-orphan")
    contacts: Mapped[List["CompanyContact"]] = relationship("CompanyContact", back_populates="company", cascade="all, delete-orphan")
    products: Mapped[List["CompanyProduct"]] = relationship("CompanyProduct", back_populates="company", cascade="all, delete-orphan")
    classifications: Mapped[List["CompanyClassification"]] = relationship("CompanyClassification", back_populates="company", cascade="all, delete-orphan")
    evidence_records: Mapped[List["EvidenceRecord"]] = relationship("EvidenceRecord", back_populates="company", cascade="all, delete-orphan")
    seo_results: Mapped[List["SEOResult"]] = relationship("SEOResult", back_populates="company")



class CompanyAlias(Base):
    __tablename__ = "company_aliases"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    alias: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[Optional[str]] = mapped_column(String(80))
    
    company: Mapped["Company"] = relationship("Company", back_populates="aliases")


class CompanyContact(Base):
    __tablename__ = "company_contacts"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_type: Mapped[str] = mapped_column(String(30), nullable=False)  # 'email', 'phone'
    contact_value: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sub_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'generic_business', 'sales', 'enquiry', 'support', 'accounts', 'named_business_email', 'unknown', 'mobile', 'landline'
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)
    
    company: Mapped["Company"] = relationship("Company", back_populates="contacts")


class CompanyProduct(Base):
    __tablename__ = "company_products"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    product_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # 'packaged_water', 'rfc', 'bopp', 'shrink_wrapper', 'jar'
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # 'detected', 'not_detected', 'unknown'
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_urls: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    evidence_excerpts: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    
    company: Mapped["Company"] = relationship("Company", back_populates="products")


class CompanyClassification(Base):
    __tablename__ = "company_classifications"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # 'manufacturer', 'OEM', 'dealer', 'distributor', 'system_integrator', 'turnkey_provider', 'importer', 'service_provider', 'unknown'
    value: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence: Mapped[Optional[list]] = mapped_column(JSON, default=list)  # list of {"url": "...", "text": "..."}
    
    company: Mapped["Company"] = relationship("Company", back_populates="classifications")


class CompanyRelationship(Base):
    __tablename__ = "company_relationships"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    target_company_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("companies.id", ondelete="SET NULL"), nullable=True, index=True)
    target_company_name: Mapped[Optional[str]] = mapped_column(String(255))
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'manufactures', 'OEM_for', 'distributes', 'dealer_for', 'imports', 'integrates', 'supplies', 'services', 'represents'
    product_category: Mapped[Optional[str]] = mapped_column(String(100))
    evidence_url: Mapped[Optional[str]] = mapped_column(Text)
    evidence_text: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)


class EvidenceRecord(Base):
    __tablename__ = "evidence"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'classification', 'product', 'relationship', 'contact'
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)
    
    company: Mapped["Company"] = relationship("Company", back_populates="evidence_records")


class EntityMatch(Base):
    __tablename__ = "entity_matches"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id_1: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id_2: Mapped[int] = mapped_column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    match_state: Mapped[str] = mapped_column(String(30), nullable=False)  # 'confirmed_match', 'possible_match', 'not_match'
    match_reasons: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=get_utc_now, nullable=False)


# Phase 4 Table — SEO Intelligence
class SEOResult(Base):
    __tablename__ = "seo_results"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    keyword: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    search_engine: Mapped[str] = mapped_column(String(50), default="google")
    position: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    ranking_url: Mapped[str] = mapped_column(Text, nullable=False)
    serp_title: Mapped[Optional[str]] = mapped_column(Text)
    domain: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    company_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("companies.id", ondelete="SET NULL"), nullable=True, index=True)
    snippet: Mapped[Optional[str]] = mapped_column(Text)
    search_result_type: Mapped[str] = mapped_column(String(50), default="unknown")  # 'organic', 'local', 'advertisement', 'directory', 'unknown'
    language: Mapped[str] = mapped_column(String(10), default="en")
    country: Mapped[str] = mapped_column(String(10), default="in")
    device: Mapped[str] = mapped_column(String(20), default="desktop")
    location_context: Mapped[Optional[str]] = mapped_column(String(120))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, nullable=False, index=True)
    source: Mapped[Optional[str]] = mapped_column(String(80))
    
    company: Mapped[Optional["Company"]] = relationship("Company", back_populates="seo_results")


