"""
Database coverage audit — uses actual confirmed column names.
"""
import sys
sys.path.insert(0, '.')
from sqlalchemy import text, func, select
from database.session import SessionLocal
from database.models import Company, CompanyClassification, CompanyContact, EvidenceRecord

with SessionLocal() as db:

    # 1. Total
    total = db.scalar(select(func.count(Company.id)))
    print(f"Total companies: {total}")

    # 2. By Water-Intel category (classification column, value column holds the category)
    print("\n=== BY WATER-INTEL CATEGORY (classification='water_intel_category') ===")
    rows = db.execute(text("""
        SELECT value, COUNT(DISTINCT company_id) as cnt
        FROM company_classifications
        WHERE classification = 'water_intel_category'
        GROUP BY value ORDER BY cnt DESC
    """)).fetchall()
    for r in rows:
        print(f"  {r[0]}: {r[1]}")

    # Also show all distinct classification types
    print("\n=== ALL CLASSIFICATION TYPES ===")
    cls_types = db.execute(text("""
        SELECT classification, COUNT(*) FROM company_classifications
        GROUP BY classification ORDER BY COUNT(*) DESC
    """)).fetchall()
    for r in cls_types:
        print(f"  {r[0]}: {r[1]}")

    unclassified = db.scalar(text("""
        SELECT COUNT(*) FROM companies c
        WHERE NOT EXISTS (
            SELECT 1 FROM company_classifications cc WHERE cc.company_id=c.id
        )
    """))
    print(f"\nCompanies with NO classification at all: {unclassified}")

    # 3. By district
    print("\n=== BY DISTRICT (companies.district column) ===")
    dist_rows = db.execute(text("""
        SELECT district, COUNT(*) as cnt FROM companies
        WHERE district IS NOT NULL AND district != ''
        GROUP BY district ORDER BY cnt DESC
    """)).fetchall()
    for r in dist_rows:
        print(f"  {r[0]}: {r[1]}")
    no_district = db.scalar(text(
        "SELECT COUNT(*) FROM companies WHERE district IS NULL OR district = ''"
    ))
    print(f"  (no district set): {no_district}")

    # 4. Websites
    w = db.scalar(select(func.count(Company.id)).where(Company.website.isnot(None)))
    print(f"\nWith websites: {w} / {total}")

    # 5. Phone numbers (contact_type='phone')
    ph = db.scalar(text("""
        SELECT COUNT(DISTINCT company_id) FROM company_contacts
        WHERE contact_type='phone' AND contact_value IS NOT NULL AND contact_value != ''
    """))
    print(f"With phone numbers: {ph}")

    # 6. Email (contact_type='email')
    em = db.scalar(text("""
        SELECT COUNT(DISTINCT company_id) FROM company_contacts
        WHERE contact_type='email' AND contact_value IS NOT NULL AND contact_value != ''
    """))
    print(f"With email addresses: {em}")

    # 7. Provenance
    prov = db.scalar(text(
        "SELECT COUNT(DISTINCT company_id) FROM evidence WHERE entity_type='discovery_provenance'"
    ))
    print(f"With discovery provenance: {prov}")

    # 8. Crawl results (crawl_pages joins via domain)
    cr = db.scalar(text("""
        SELECT COUNT(DISTINCT c.id) FROM companies c
        INNER JOIN crawl_pages cp ON cp.company_domain = c.domain
    """))
    print(f"With crawl results: {cr}")

    # 9. Needs review
    nr = db.scalar(text("SELECT COUNT(*) FROM companies WHERE needs_review = true"))
    print(f"Needs review: {nr}")

    # 10. Have website but never crawled
    no_crawl = db.scalar(text("""
        SELECT COUNT(*) FROM companies c
        WHERE c.domain IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM crawl_pages cp WHERE cp.company_domain = c.domain)
    """))
    print(f"Have domain, not yet crawled: {no_crawl}")

    # 11. Evidence totals
    ev_total = db.scalar(select(func.count(EvidenceRecord.id)))
    print(f"Total evidence records: {ev_total}")

    # 12. Contacts total
    ct_total = db.scalar(text("SELECT COUNT(*) FROM company_contacts"))
    print(f"Total contact records: {ct_total}")

    # 13. Google Places provenance breakdown (excerpt = locality)
    print("\n=== TOP DISCOVERY LOCALITIES (by provenance excerpt) ===")
    loc_rows = db.execute(text("""
        SELECT source_url, COUNT(DISTINCT company_id) as cnt
        FROM evidence WHERE entity_type='discovery_provenance'
        GROUP BY source_url ORDER BY cnt DESC LIMIT 20
    """)).fetchall()
    for r in loc_rows:
        print(f"  {str(r[0])[:80]}: {r[1]}")

print("\nAudit complete.")
