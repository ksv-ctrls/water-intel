"""
Tests for Water-Intel Admin Dashboard API and Excel Export.
Ensures UI endpoints and export generation function flawlessly against the database.
"""
import io
import openpyxl
import pytest
from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.app import app
from api.routes.stats import get_db as stats_get_db
from api.routes.companies import get_db as companies_get_db
from api.routes.review_queue import get_db as review_get_db
from api.routes.export import get_db as export_get_db
from database.models import (
    Base,
    Company,
    CompanyContact,
    CompanyProduct,
    CompanyClassification,
    EvidenceRecord,
)
from services.export_service import generate_excel_export


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Wire up FastAPI dependency overrides
    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[stats_get_db] = override_get_db
    app.dependency_overrides[companies_get_db] = override_get_db
    app.dependency_overrides[review_get_db] = override_get_db
    app.dependency_overrides[export_get_db] = override_get_db

    yield session

    app.dependency_overrides.clear()
    session.close()


@pytest.fixture
def client(db):
    return TestClient(app)


@pytest.fixture
def sample_company(db):
    """Seed a test company with contacts, products, classifications, and provenance."""
    comp = Company(
        canonical_name="Apex Water Technologies",
        normalized_name="apex water technologies",
        website="https://apexwater.example.com",
        domain="apexwater.example.com",
        city="Chennai",
        state="Tamil Nadu",
        address="123 Industrial Estate, Guindy, Chennai",
        gstin="33ABCDE1234F1Z5",
        needs_review=True,
        review_reasons=["low_confidence_classification:manufacturer (conf=0.60)"],
        overall_confidence=0.85,
    )
    db.add(comp)
    db.flush()

    contact = CompanyContact(
        company_id=comp.id,
        contact_type="email",
        contact_value="info@apexwater.example.com",
        sub_type="sales",
        confidence=1.0,
    )
    db.add(contact)

    prod = CompanyProduct(
        company_id=comp.id,
        product_code="rfc",
        product_name="Automatic RFC Plant",
        status="detected",
        confidence=0.95,
        evidence_urls=["https://apexwater.example.com/rfc"],
    )
    db.add(prod)

    cls_rec = CompanyClassification(
        company_id=comp.id,
        classification="manufacturer",
        value=True,
        confidence=0.60,
        evidence=[{"url": "https://apexwater.example.com", "text": "We manufacture bottling machines"}],
    )
    db.add(cls_rec)

    ev_rec = EvidenceRecord(
        company_id=comp.id,
        entity_type="discovery_provenance",
        source_url="https://maps.google.com/?cid=12345",
        excerpt='{"provider": "google_places", "place_id": "ChIJtest123", "business_name": "Apex Water", "formatted_address": "Chennai", "discovery_category": "rfc", "discovery_city": "Chennai"}',
        confidence=1.0,
    )
    db.add(ev_rec)

    db.commit()
    db.refresh(comp)
    return comp


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_dashboard_stats(client, sample_company):
    res = client.get("/api/stats")
    assert res.status_code == 200
    data = res.json()
    assert "totals" in data
    assert data["totals"]["companies"] >= 1
    assert "category_distribution" in data
    assert "rfc" in data["category_distribution"]
    assert "packaged_water" in data["category_distribution"]
    assert "bopp" in data["category_distribution"]
    assert "shrink_wrapping" in data["category_distribution"]
    assert "jar" in data["category_distribution"]
    assert "system_status" in data


def test_list_companies(client, sample_company):
    res = client.get("/api/companies")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1

    # Search filter
    res_search = client.get("/api/companies?search=Apex")
    assert res_search.status_code == 200
    assert any(c["canonical_name"] == "Apex Water Technologies" for c in res_search.json()["items"])

    # Category filter
    res_cat = client.get("/api/companies?category=rfc")
    assert res_cat.status_code == 200
    assert any(c["canonical_name"] == "Apex Water Technologies" for c in res_cat.json()["items"])

    # Review status filter
    res_review = client.get("/api/companies?needs_review=true")
    assert res_review.status_code == 200
    assert all(c["needs_review"] is True for c in res_review.json()["items"])


def test_get_company_details(client, sample_company):
    res = client.get(f"/api/companies/{sample_company.id}")
    assert res.status_code == 200
    data = res.json()
    assert data["canonical_name"] == "Apex Water Technologies"
    assert len(data["contacts"]) >= 1
    assert data["contacts"][0]["contact_value"] == "info@apexwater.example.com"
    assert len(data["products"]) >= 1
    assert data["products"][0]["product_code"] == "rfc"
    assert len(data["discovery_provenance"]) >= 1
    assert data["discovery_provenance"][0]["details"]["place_id"] == "ChIJtest123"


def test_patch_review_status(client, sample_company):
    # Verify company
    res = client.patch(
        f"/api/companies/{sample_company.id}/review",
        json={"needs_review": False, "resolution_note": "Verified by lead engineer"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["needs_review"] is False
    assert any("Verified by lead engineer" in r for r in data["review_reasons"])


def test_discovery_options(client):
    res = client.get("/api/discovery/options")
    assert res.status_code == 200
    data = res.json()
    cats = [c["code"] for c in data["categories"]]
    assert "packaged_water" in cats
    assert "rfc" in cats
    assert "bopp" in cats
    assert "shrink_wrapping" in cats
    assert "jar" in cats
    assert "Chennai" in data["cities"]


def test_review_queue_endpoint(client, sample_company):
    res = client.get("/api/review-queue")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert "reason_summary" in data


def test_excel_export_generation(db, sample_company):
    # Test service directly
    xlsx_bytes = generate_excel_export(db, company_ids=[sample_company.id])
    assert len(xlsx_bytes) > 1000

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    expected_sheets = [
        "Companies",
        "Contacts",
        "Products",
        "Classifications",
        "Evidence & Source URLs",
        "Discovery Provenance",
    ]
    assert wb.sheetnames == expected_sheets

    # Verify Companies sheet
    ws_comp = wb["Companies"]
    assert ws_comp.cell(row=1, column=1).value == "Company ID"
    assert ws_comp.cell(row=2, column=2).value == "Apex Water Technologies"

    # Verify Provenance sheet
    ws_prov = wb["Discovery Provenance"]
    assert ws_prov.cell(row=2, column=5).value == "ChIJtest123"


def test_excel_export_complete_filename_and_physical_file(client, sample_company):
    from api.routes.export import EXPORTS_DIR

    res = client.get("/api/export/excel")
    assert res.status_code == 200

    # 1. Verify Content-Type
    expected_content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert res.headers["content-type"] == expected_content_type

    # 2. Verify Content-Disposition has water_intel_complete.xlsx
    disposition = res.headers["content-disposition"]
    assert 'filename="water_intel_complete.xlsx"' in disposition

    # 3. Verify physical file was saved in exports/
    saved_file = EXPORTS_DIR / "water_intel_complete.xlsx"
    assert saved_file.exists()
    assert saved_file.stat().st_size > 1000

    # 4. Verify saved file with openpyxl by checking the six worksheets
    wb = openpyxl.load_workbook(saved_file, read_only=True)
    expected_sheets = [
        "Companies",
        "Contacts",
        "Products",
        "Classifications",
        "Evidence & Source URLs",
        "Discovery Provenance",
    ]
    assert wb.sheetnames == expected_sheets
    wb.close()


def test_excel_export_filtered_rfc_chennai(client, sample_company):
    from api.routes.export import EXPORTS_DIR

    res = client.get("/api/export/excel?category=rfc&city=Chennai")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'filename="water_intel_rfc_chennai.xlsx"' in res.headers["content-disposition"]

    saved_file = EXPORTS_DIR / "water_intel_rfc_chennai.xlsx"
    assert saved_file.exists()

    wb = openpyxl.load_workbook(saved_file, read_only=True)
    assert len(wb.sheetnames) == 6
    wb.close()


def test_excel_export_filtered_bopp_coimbatore(client, sample_company):
    from api.routes.export import EXPORTS_DIR

    res = client.get("/api/export/excel?category=bopp&city=Coimbatore")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'filename="water_intel_bopp_coimbatore.xlsx"' in res.headers["content-disposition"]

    saved_file = EXPORTS_DIR / "water_intel_bopp_coimbatore.xlsx"
    assert saved_file.exists()

    wb = openpyxl.load_workbook(saved_file, read_only=True)
    assert len(wb.sheetnames) == 6
    wb.close()


def test_excel_export_filtered_verified(client, sample_company):
    from api.routes.export import EXPORTS_DIR

    res = client.get("/api/export/excel?needs_review=false")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'filename="water_intel_verified.xlsx"' in res.headers["content-disposition"]

    saved_file = EXPORTS_DIR / "water_intel_verified.xlsx"
    assert saved_file.exists()

    wb = openpyxl.load_workbook(saved_file, read_only=True)
    assert len(wb.sheetnames) == 6
    wb.close()
