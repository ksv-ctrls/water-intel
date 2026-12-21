import sys
sys.path.insert(0, ".")
from sqlalchemy import text
from database.session import SessionLocal

db = SessionLocal()
res = db.execute(text("SELECT id, canonical_name, domain, city, district, address FROM companies WHERE id = 202")).fetchall()
print("Company 202:", res)
db.close()
