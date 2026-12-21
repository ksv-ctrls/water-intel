"""
Excel Export API endpoint.
Streams a formatted .xlsx file containing 6 distinct sheets:
Companies, Contacts, Products, Classifications, Evidence, and Discovery Provenance.

Also saves every generated Excel file to the project's exports/ directory and verifies
the six worksheets with openpyxl before returning.
"""
from pathlib import Path
from typing import Optional, List
import openpyxl
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.session import SessionLocal
from database.models import Company, CompanyProduct
from services.export_service import generate_excel_export
from discovery.taxonomy import CATEGORY_ALIASES

router = APIRouter(prefix="/api/export", tags=["Export"])

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def build_export_filename(
    category: Optional[str] = None,
    city: Optional[str] = None,
    needs_review: Optional[bool] = None,
) -> str:
    """
    Generate clean, standardized export filenames such as:
    - water_intel_complete.xlsx
    - water_intel_rfc_chennai.xlsx
    - water_intel_bopp_coimbatore.xlsx
    - water_intel_verified.xlsx
    """
    parts = ["water_intel"]
    if category:
        cat_clean = category.strip().lower().replace(" ", "_")
        cat_clean = CATEGORY_ALIASES.get(cat_clean, cat_clean)
        parts.append(cat_clean)
    if city:
        city_clean = city.strip().lower().replace(" ", "_")
        parts.append(city_clean)
    if needs_review is not None:
        parts.append("needs_review" if needs_review else "verified")

    if len(parts) == 1:
        parts.append("complete")

    return "_".join(parts) + ".xlsx"


def verify_saved_export(filepath: Path) -> List[str]:
    """
    Verify the saved file with openpyxl by opening it and checking the six worksheets.
    """
    wb = openpyxl.load_workbook(filepath, read_only=True)
    try:
        sheetnames = list(wb.sheetnames)
        required_sheets = [
            "Companies",
            "Contacts",
            "Products",
            "Classifications",
            "Evidence & Source URLs",
            "Discovery Provenance",
        ]
        missing = [s for s in required_sheets if s not in sheetnames]
        if missing:
            raise RuntimeError(
                f"Export verification failed: missing worksheets {missing} in {filepath.name}. Present: {sheetnames}"
            )
        return sheetnames
    finally:
        wb.close()


@router.get("/excel")
def export_excel(
    category: Optional[str] = Query(None, description="Optional category filter"),
    city: Optional[str] = Query(None, description="Optional city filter"),
    needs_review: Optional[bool] = Query(None, description="Optional review status filter"),
    db: Session = Depends(get_db),
):
    stmt = select(Company.id)
    if category:
        cat_key = category.strip().lower()
        cat_key = CATEGORY_ALIASES.get(cat_key, cat_key)
        stmt = stmt.where(
            Company.id.in_(
                select(CompanyProduct.company_id).where(
                    CompanyProduct.product_code == cat_key,
                    CompanyProduct.status == "detected",
                )
            )
        )
    if city:
        stmt = stmt.where(Company.city == city)
    if needs_review is not None:
        stmt = stmt.where(Company.needs_review == needs_review)

    company_ids: List[int] = list(db.scalars(stmt).all())

    # Generate workbook bytes using existing service
    xlsx_bytes = generate_excel_export(
        db,
        company_ids=company_ids if (category or city or needs_review is not None) else None,
    )

    # Build standardized filename
    filename = build_export_filename(
        category=category,
        city=city,
        needs_review=needs_review,
    )

    # Ensure exports/ directory exists under project root
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    saved_file_path = EXPORTS_DIR / filename

    # Save physical .xlsx file to exports/
    saved_file_path.write_bytes(xlsx_bytes)

    # Verify saved file with openpyxl (checking the six worksheets)
    verify_saved_export(saved_file_path)

    # Return response with required headers
    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"; filename*="UTF-8\'\'{filename}"',
        "Content-Type": content_type,
        "Cache-Control": "no-cache",
        "Access-Control-Expose-Headers": "Content-Disposition",
    }

    return Response(
        content=xlsx_bytes,
        media_type=content_type,
        headers=headers,
    )
