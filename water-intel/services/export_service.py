"""
Excel Export Service for Water-Intel.

Generates a beautifully styled, multi-worksheet .xlsx workbook covering:
- Companies
- Contacts
- Products & Capabilities
- Classifications
- Evidence / Source URLs
- Discovery Provenance (Google Places metadata)
"""
from __future__ import annotations

import io
import json
from datetime import datetime
from typing import Optional, List

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    Company,
    CompanyContact,
    CompanyProduct,
    CompanyClassification,
    EvidenceRecord,
)


def _apply_header_style(ws, headers: List[str]):
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="medium", color="0284C7"),
    )

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border

    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"


def _format_worksheet(ws, min_width: int = 12, max_width: int = 50):
    body_font = Font(name="Segoe UI", size=10)
    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        is_alt = (row_idx % 2 == 0)
        for cell in row:
            cell.font = body_font
            cell.border = thin_border
            if is_alt:
                cell.fill = alt_fill
            if cell.value is not None and isinstance(cell.value, (int, float)):
                if isinstance(cell.value, float):
                    cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(vertical="center")

    # Auto-adjust column width
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val = cell.value
            if val is not None:
                val_str = str(val)
                # Cap line length at first line break
                if "\n" in val_str:
                    val_str = val_str.split("\n")[0]
                max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(min(max_len + 3, max_width), min_width)


def generate_excel_export(
    db: Session,
    company_ids: Optional[List[int]] = None,
) -> bytes:
    """
    Generate an Excel workbook with 6 sheets for all (or specified) companies.
    Returns bytes of the resulting .xlsx file.
    """
    wb = openpyxl.Workbook()
    # Remove default sheet
    default_sheet = wb.active
    wb.remove(default_sheet)

    # Base query for companies
    comp_stmt = select(Company).order_by(Company.id)
    if company_ids:
        comp_stmt = comp_stmt.where(Company.id.in_(company_ids))
    companies: List[Company] = db.scalars(comp_stmt).all()
    comp_map = {c.id: c.canonical_name for c in companies}
    active_company_ids = set(comp_map.keys())

    # =========================================================================
    # Sheet 1: Companies
    # =========================================================================
    ws_comp = wb.create_sheet(title="Companies")
    comp_headers = [
        "Company ID",
        "Canonical Name",
        "Normalized Name",
        "Domain",
        "Website",
        "City",
        "District",
        "State",
        "Address",
        "GSTIN",
        "Needs Review",
        "Review Reasons",
        "Overall Confidence",
        "First Discovered",
        "Last Verified",
    ]
    _apply_header_style(ws_comp, comp_headers)

    for c in companies:
        reasons_str = ", ".join(c.review_reasons) if c.review_reasons else ""
        ws_comp.append([
            c.id,
            c.canonical_name,
            c.normalized_name,
            c.domain or "",
            c.website or "",
            c.city or "",
            c.district or "",
            c.state or "",
            c.address or "",
            c.gstin or "",
            "YES" if c.needs_review else "NO",
            reasons_str,
            c.overall_confidence if c.overall_confidence is not None else 1.0,
            c.first_discovered,
            c.last_verified,
        ])
    _format_worksheet(ws_comp)

    # =========================================================================
    # Sheet 2: Contacts
    # =========================================================================
    ws_contacts = wb.create_sheet(title="Contacts")
    contact_headers = [
        "Contact ID",
        "Company ID",
        "Company Name",
        "Contact Type",
        "Contact Value",
        "Sub Type",
        "Confidence",
        "Source URL",
        "Verified At",
    ]
    _apply_header_style(ws_contacts, contact_headers)

    cont_stmt = select(CompanyContact).order_by(CompanyContact.company_id, CompanyContact.id)
    if company_ids:
        cont_stmt = cont_stmt.where(CompanyContact.company_id.in_(company_ids))
    contacts: List[CompanyContact] = db.scalars(cont_stmt).all()

    for cont in contacts:
        ws_contacts.append([
            cont.id,
            cont.company_id,
            comp_map.get(cont.company_id, f"Company #{cont.company_id}"),
            cont.contact_type,
            cont.contact_value,
            cont.sub_type or "",
            cont.confidence if cont.confidence is not None else 1.0,
            cont.source_url or "",
            cont.verified_at,
        ])
    _format_worksheet(ws_contacts)

    # =========================================================================
    # Sheet 3: Products
    # =========================================================================
    ws_prods = wb.create_sheet(title="Products")
    prod_headers = [
        "Product ID",
        "Company ID",
        "Company Name",
        "Product Code",
        "Product Name",
        "Status",
        "Confidence",
        "Evidence URLs",
        "Evidence Excerpts",
    ]
    _apply_header_style(ws_prods, prod_headers)

    prod_stmt = select(CompanyProduct).order_by(CompanyProduct.company_id, CompanyProduct.id)
    if company_ids:
        prod_stmt = prod_stmt.where(CompanyProduct.company_id.in_(company_ids))
    products: List[CompanyProduct] = db.scalars(prod_stmt).all()

    for p in products:
        urls_str = "\n".join(p.evidence_urls) if p.evidence_urls else ""
        excerpts_str = "\n---\n".join(str(e) for e in p.evidence_excerpts) if p.evidence_excerpts else ""
        ws_prods.append([
            p.id,
            p.company_id,
            comp_map.get(p.company_id, f"Company #{p.company_id}"),
            p.product_code,
            p.product_name,
            p.status,
            p.confidence if p.confidence is not None else 0.0,
            urls_str,
            excerpts_str,
        ])
    _format_worksheet(ws_prods)

    # =========================================================================
    # Sheet 4: Classifications
    # =========================================================================
    ws_class = wb.create_sheet(title="Classifications")
    class_headers = [
        "Classification ID",
        "Company ID",
        "Company Name",
        "Classification",
        "Value",
        "Confidence",
        "Evidence Details",
    ]
    _apply_header_style(ws_class, class_headers)

    class_stmt = select(CompanyClassification).order_by(CompanyClassification.company_id, CompanyClassification.id)
    if company_ids:
        class_stmt = class_stmt.where(CompanyClassification.company_id.in_(company_ids))
    classifications: List[CompanyClassification] = db.scalars(class_stmt).all()

    for cl in classifications:
        ev_snippets = []
        if cl.evidence and isinstance(cl.evidence, list):
            for ev_item in cl.evidence:
                if isinstance(ev_item, dict):
                    txt = ev_item.get("text", "")
                    u = ev_item.get("url", "")
                    ev_snippets.append(f"{u}: {txt}")
                else:
                    ev_snippets.append(str(ev_item))
        ws_class.append([
            cl.id,
            cl.company_id,
            comp_map.get(cl.company_id, f"Company #{cl.company_id}"),
            cl.classification,
            "TRUE" if cl.value is True else ("FALSE" if cl.value is False else "UNKNOWN"),
            cl.confidence if cl.confidence is not None else 0.0,
            "\n".join(ev_snippets),
        ])
    _format_worksheet(ws_class)

    # =========================================================================
    # Sheet 5: Evidence & Source URLs
    # =========================================================================
    ws_ev = wb.create_sheet(title="Evidence & Source URLs")
    ev_headers = [
        "Evidence ID",
        "Company ID",
        "Company Name",
        "Entity Type",
        "Source URL",
        "Excerpt",
        "Confidence",
        "Created At",
    ]
    _apply_header_style(ws_ev, ev_headers)

    ev_stmt = select(EvidenceRecord).order_by(EvidenceRecord.company_id, EvidenceRecord.id)
    if company_ids:
        ev_stmt = ev_stmt.where(EvidenceRecord.company_id.in_(company_ids))
    ev_records: List[EvidenceRecord] = db.scalars(ev_stmt).all()

    for ev in ev_records:
        ws_ev.append([
            ev.id,
            ev.company_id,
            comp_map.get(ev.company_id, f"Company #{ev.company_id}"),
            ev.entity_type,
            ev.source_url,
            ev.excerpt[:1000] if ev.excerpt else "",
            ev.confidence if ev.confidence is not None else 1.0,
            ev.created_at,
        ])
    _format_worksheet(ws_ev)

    # =========================================================================
    # Sheet 6: Discovery Provenance
    # =========================================================================
    ws_prov = wb.create_sheet(title="Discovery Provenance")
    prov_headers = [
        "Evidence ID",
        "Company ID",
        "Company Name",
        "Provider",
        "Place ID",
        "Business Name",
        "Formatted Address",
        "Phone",
        "Website",
        "Google Maps URL",
        "Business Status",
        "Place Types",
        "Discovery Category",
        "Discovery City",
        "Discovery Query",
        "Recorded At",
    ]
    _apply_header_style(ws_prov, prov_headers)

    # Filter evidence records for entity_type == 'discovery_provenance'
    for ev in ev_records:
        if ev.entity_type != "discovery_provenance":
            continue
        try:
            p_data = json.loads(ev.excerpt) if ev.excerpt else {}
        except Exception:
            p_data = {}

        types_val = p_data.get("place_types", [])
        types_str = ", ".join(types_val) if isinstance(types_val, list) else str(types_val)

        ws_prov.append([
            ev.id,
            ev.company_id,
            comp_map.get(ev.company_id, f"Company #{ev.company_id}"),
            p_data.get("provider", "google_places"),
            p_data.get("place_id", ""),
            p_data.get("business_name", ""),
            p_data.get("formatted_address", ""),
            p_data.get("phone", ""),
            p_data.get("website", ""),
            p_data.get("maps_uri", ev.source_url),
            p_data.get("business_status", ""),
            types_str,
            p_data.get("discovery_category", ""),
            p_data.get("discovery_city", ""),
            p_data.get("discovery_query", ""),
            ev.created_at,
        ])
    _format_worksheet(ws_prov)

    # Save to memory buffer
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
