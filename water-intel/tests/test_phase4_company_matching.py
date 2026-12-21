import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base, Company
from seo.company_matcher import match_seo_domain_to_company
from datetime import datetime, timezone


@pytest.fixture
def in_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    yield db
    db.close()


def _seed_company(db, domain: str, name: str = "Test Company"):
    from datetime import datetime, timezone
    c = Company(
        canonical_name=name,
        normalized_name=name.lower().replace(" ", ""),
        domain=domain,
        website=f"https://{domain}",
        first_discovered=datetime.now(timezone.utc),
        last_verified=datetime.now(timezone.utc)
    )
    db.add(c)
    db.flush()
    return c


def test_known_domain_matches_company(in_memory_db):
    """Existing domain example.com → should return company_id"""
    company = _seed_company(in_memory_db, "example.com", "Apex Water")
    
    cid = match_seo_domain_to_company("https://www.example.com/products", in_memory_db)
    assert cid == company.id


def test_unknown_domain_returns_null(in_memory_db):
    """Unknown domain → company_id must be NULL; do NOT auto-create company"""
    cid = match_seo_domain_to_company("https://www.unknown-domain-xyz.com", in_memory_db)
    assert cid is None


def test_domain_match_does_not_create_company(in_memory_db):
    """Critical: domain matching must NOT auto-create Phase 3 Company records"""
    from sqlalchemy import select
    _ = match_seo_domain_to_company("https://newsite.com", in_memory_db)
    count = in_memory_db.scalars(select(Company.id)).all()
    assert len(count) == 0


def test_www_domain_normalizes_correctly(in_memory_db):
    """www.example.com and example.com resolve to the same company"""
    company = _seed_company(in_memory_db, "example.com", "Example Corp")
    cid = match_seo_domain_to_company("www.example.com", in_memory_db)
    assert cid == company.id
