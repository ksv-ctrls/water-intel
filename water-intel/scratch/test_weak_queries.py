import sys
sys.path.insert(0, ".")
from discovery.providers.google_places import GooglePlacesProvider
from sqlalchemy import text
from database.session import SessionLocal

p = GooglePlacesProvider()
db = SessionLocal()

queries = [
    ("Nagapattinam", "packaged_water", "water treatment plant manufacturer"),
    ("Nagapattinam", "jar", "water jar filling machine"),
    ("Kallakurichi", "packaged_water", "RO water plant manufacturer"),
    ("Kallakurichi", "bopp", "labeling machine manufacturer"),
    ("Mayiladuthurai", "packaged_water", "mineral water plant"),
    ("Dharmapuri", "rfc", "bottle filling machine manufacturer"),
    ("Dharmapuri", "shrink_wrapping", "shrink wrapping machine"),
    ("Ramanathapuram", "packaged_water", "water treatment plant"),
    ("Ariyalur", "packaged_water", "RO plant commercial"),
    ("Tenkasi", "packaged_water", "mineral water plant manufacturer"),
]

for city, cat, q in queries:
    cands = p.search(query=q, location=city, max_results=5, category=cat)
    new_ones = []
    for c in cands:
        dom = c.domain or ""
        if dom:
            exists = db.execute(text("SELECT id FROM companies WHERE domain = :d"), {"d": dom}).first()
            if not exists:
                new_ones.append((c.company_name, dom, c.city))
    print(f"[{city} | {cat}] query='{q}' -> {len(cands)} candidates, {len(new_ones)} NEW")
    for n in new_ones:
        print(f"   + NEW: {n[0]} ({n[1]}) in {n[2]}")

db.close()
