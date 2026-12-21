"""
Master State-Wide Discovery Engine for Real Company Collection across Tamil Nadu.
Targets all 5 categories: packaged_water, rfc, bopp, shrink_wrapping, jar.
Strictly follows:
DISCOVER -> STORE -> ENRICH -> CLASSIFY -> SAVE EVIDENCE
"""
import sys
import time
import argparse
from typing import List, Dict, Any, Optional

sys.path.insert(0, ".")

from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from database.session import SessionLocal
from database.models import Company, EvidenceRecord, CrawlPage, CompanyProduct, CompanyClassification, CompanyContact
from discovery.providers.google_places import GooglePlacesProvider, GooglePlacesError
from discovery.directory_filter import is_directory_domain
from discovery.pipeline import _resolve_or_create_company, _persist_discovery_provenance
from crawler.crawler import SiteCrawler
from intelligence.pipeline import process_company_intelligence
from intelligence.normalization import normalize_domain

EXPANDED_BATCHES = [
    # --- COIMBATORE CORRIDOR ---
    {
        "district": "Coimbatore",
        "locality": "Kurichi SIDCO, Coimbatore",
        "category": "bopp",
        "queries": ["BOPP labelling machine manufacturer", "automatic bottle labeling machine manufacturer", "sticker labeling machine supplier"]
    },
    {
        "district": "Coimbatore",
        "locality": "Kurichi SIDCO, Coimbatore",
        "category": "rfc",
        "queries": ["automatic bottle filling capping machine", "rotary RFC machine manufacturer", "liquid bottle filling machine manufacturer"]
    },
    {
        "district": "Coimbatore",
        "locality": "Kurichi SIDCO, Coimbatore",
        "category": "shrink_wrapping",
        "queries": ["automatic shrink wrapping machine manufacturer", "bottle shrink packaging machine", "heat shrink tunnel machine"]
    },
    {
        "district": "Coimbatore",
        "locality": "Peelamedu, Coimbatore",
        "category": "jar",
        "queries": ["20 litre water jar filling machine", "automatic jar filling machine manufacturer", "water can filling machine manufacturer"]
    },
    {
        "district": "Coimbatore",
        "locality": "Ganapathy, Coimbatore",
        "category": "packaged_water",
        "queries": ["commercial RO water plant manufacturer", "industrial water treatment plant", "turnkey mineral water plant setup"]
    },

    # --- TIRUPPUR & ERODE CORRIDOR ---
    {
        "district": "Tiruppur",
        "locality": "Palladam, Tiruppur",
        "category": "bopp",
        "queries": ["bottle labeling machine manufacturer", "BOPP labelling machine supplier", "automatic labeling machinery"]
    },
    {
        "district": "Tiruppur",
        "locality": "Tiruppur",
        "category": "shrink_wrapping",
        "queries": ["automatic shrink wrapping machine manufacturer", "bottle group packing machine", "PE film shrink wrapper"]
    },
    {
        "district": "Erode",
        "locality": "Perundurai SIPCOT, Erode",
        "category": "rfc",
        "queries": ["automatic rinsing filling capping machine manufacturer", "bottle washing filling capping machine", "water bottling line manufacturer"]
    },
    {
        "district": "Erode",
        "locality": "Perundurai SIPCOT, Erode",
        "category": "jar",
        "queries": ["20L jar washing filling capping machine", "automatic water jar plant manufacturer", "5 gallon jar filling line"]
    },
    {
        "district": "Erode",
        "locality": "Bhavani, Erode",
        "category": "bopp",
        "queries": ["BOPP labeling machine manufacturer", "hot melt label applicator", "bottle labelling equipment"]
    },

    # --- SALEM & NAMAKKAL CORRIDOR ---
    {
        "district": "Salem",
        "locality": "Salem",
        "category": "rfc",
        "queries": ["bottle filling and capping machine manufacturer", "automatic liquid filling machine", "rotary bottle washing machine"]
    },
    {
        "district": "Salem",
        "locality": "Salem",
        "category": "bopp",
        "queries": ["BOPP labelling machine manufacturer", "automatic bottle labeling machine", "wrap around labeling machine"]
    },
    {
        "district": "Namakkal",
        "locality": "Tiruchengode, Namakkal",
        "category": "shrink_wrapping",
        "queries": ["shrink wrapping machine manufacturer", "bottle shrink wrapper machine", "automatic bundling shrink machine"]
    },
    {
        "district": "Namakkal",
        "locality": "Tiruchengode, Namakkal",
        "category": "jar",
        "queries": ["water jar filling machine manufacturer", "20 litre water can plant", "automatic jar washer filler"]
    },

    # --- MADURAI, VIRUDHUNAGAR & SIVAKASI CORRIDOR ---
    {
        "district": "Virudhunagar",
        "locality": "Sivakasi",
        "category": "bopp",
        "queries": ["BOPP labelling machine manufacturer", "roll fed BOPP label machine", "hot melt glue labeling machine manufacturer"]
    },
    {
        "district": "Virudhunagar",
        "locality": "Sivakasi",
        "category": "shrink_wrapping",
        "queries": ["shrink wrapping machine manufacturer", "printed shrink sleeve applicator manufacturer", "automatic shrink tunnel machine"]
    },
    {
        "district": "Madurai",
        "locality": "Kappalur Industrial Estate, Madurai",
        "category": "rfc",
        "queries": ["automatic bottle filling capping machine manufacturer", "rinsing filling capping machine", "water bottling plant machinery"]
    },
    {
        "district": "Madurai",
        "locality": "Kappalur Industrial Estate, Madurai",
        "category": "jar",
        "queries": ["20 litre jar filling machine manufacturer", "automatic jar filling machine", "commercial water can plant"]
    },
    {
        "district": "Madurai",
        "locality": "Madurai",
        "category": "packaged_water",
        "queries": ["commercial RO plant manufacturer", "industrial mineral water plant", "water treatment machinery manufacturer"]
    },

    # --- TRICHY, KARUR & THANJAVUR CORRIDOR ---
    {
        "district": "Tiruchirappalli",
        "locality": "Thuvakudi, Trichy",
        "category": "rfc",
        "queries": ["automatic bottle rinsing filling capping machine", "bottle filling machine manufacturer", "water bottling plant supplier"]
    },
    {
        "district": "Tiruchirappalli",
        "locality": "Thuvakudi, Trichy",
        "category": "bopp",
        "queries": ["BOPP labelling machine manufacturer", "bottle labeling machinery supplier", "automatic label applicator"]
    },
    {
        "district": "Karur",
        "locality": "Karur",
        "category": "shrink_wrapping",
        "queries": ["shrink wrapping machine manufacturer", "bottle packaging machinery", "shrink tunnel packaging machine"]
    },
    {
        "district": "Thanjavur",
        "locality": "Kumbakonam, Thanjavur",
        "category": "jar",
        "queries": ["20 litre water jar filling machine", "automatic jar filling plant", "water can filling machine supplier"]
    },

    # --- CHENNAI, KANCHIPURAM & TIRUVALLUR CORRIDOR ---
    {
        "district": "Kancheepuram",
        "locality": "Sriperumbudur, Kanchipuram",
        "category": "rfc",
        "queries": ["monoblock bottle filling machine manufacturer", "automatic rinsing filling capping machine", "water bottling line manufacturer"]
    },
    {
        "district": "Kancheepuram",
        "locality": "Sriperumbudur, Kanchipuram",
        "category": "bopp",
        "queries": ["rotary BOPP labelling machine manufacturer", "wrap around BOPP labeling machine", "high speed bottle labeling machine"]
    },
    {
        "district": "Kancheepuram",
        "locality": "Oragadam, Kanchipuram",
        "category": "shrink_wrapping",
        "queries": ["automatic high speed shrink wrapping machine", "matrix bottle shrink wrapper", "heavy duty shrink tunnel manufacturer"]
    },
    {
        "district": "Tiruvallur",
        "locality": "Gummidipoondi SIPCOT, Tiruvallur",
        "category": "jar",
        "queries": ["automatic 20 litre jar filling machine", "5 gallon water jar filling line", "commercial water can plant manufacturer"]
    },
    {
        "district": "Tiruvallur",
        "locality": "Thirumazhisai, Tiruvallur",
        "category": "packaged_water",
        "queries": ["turnkey mineral water plant manufacturer", "commercial RO water plant supplier", "drinking water treatment plant manufacturer"]
    },
    {
        "district": "Chennai",
        "locality": "Ambattur Industrial Estate, Chennai",
        "category": "bopp",
        "queries": ["BOPP labelling machine manufacturer", "automatic bottle labeling machine supplier", "hot melt glue labeling machine"]
    },
    {
        "district": "Chennai",
        "locality": "Ambattur Industrial Estate, Chennai",
        "category": "rfc",
        "queries": ["automatic rinsing filling capping machine manufacturer", "bottle washing filling capping plant", "rotary liquid filler supplier"]
    },
    {
        "district": "Chennai",
        "locality": "Guindy Industrial Estate, Chennai",
        "category": "shrink_wrapping",
        "queries": ["automatic shrink wrapping machine manufacturer", "bottle shrink wrapper equipment", "pack shrink tunnel machine"]
    },

    # --- KRISHNAGIRI & VELLORE CORRIDOR ---
    {
        "district": "Krishnagiri",
        "locality": "Hosur SIPCOT, Krishnagiri",
        "category": "rfc",
        "queries": ["automatic bottle filling capping machine manufacturer", "liquid filling line manufacturer", "water bottling machinery supplier"]
    },
    {
        "district": "Krishnagiri",
        "locality": "Hosur SIPCOT, Krishnagiri",
        "category": "bopp",
        "queries": ["automatic BOPP labelling machine manufacturer", "bottle labeling machine supplier", "sleeve labeling machine manufacturer"]
    },
    {
        "district": "Ranipet",
        "locality": "SIPCOT Ranipet",
        "category": "shrink_wrapping",
        "queries": ["shrink wrapping machine manufacturer", "bottle group packing machine", "industrial shrink wrapper supplier"]
    },
    {
        "district": "Vellore",
        "locality": "Vellore",
        "category": "jar",
        "queries": ["20 litre water jar filling machine manufacturer", "automatic jar filling plant", "commercial water can filling machine"]
    },

    # --- SOUTHERN BELT: THOOTHUKUDI & TIRUNELVELI ---
    {
        "district": "Thoothukudi",
        "locality": "SIPCOT Thoothukudi",
        "category": "packaged_water",
        "queries": ["desalination water plant manufacturer", "commercial RO plant supplier", "industrial mineral water plant setup"]
    },
    {
        "district": "Tirunelveli",
        "locality": "Gangaikondan SIPCOT, Tirunelveli",
        "category": "rfc",
        "queries": ["bottle rinsing filling capping machine manufacturer", "automatic bottle filling plant", "water bottling machine supplier"]
    },
    {
        "district": "Tirunelveli",
        "locality": "Tirunelveli",
        "category": "jar",
        "queries": ["20 litre water can filling machine", "automatic jar washing filling plant", "water jar plant machinery"]
    }
]

def run_batch(provider: GooglePlacesProvider, batch: Dict[str, Any]) -> Dict[str, Any]:
    district = batch["district"]
    locality = batch["locality"]
    category = batch["category"]
    queries = batch["queries"]
    
    total_candidates = []
    
    for q in queries:
        try:
            cands = provider.search(
                query=q,
                location=locality,
                max_results=5,
                category=category
            )
            total_candidates.extend(cands)
            time.sleep(0.4)
        except Exception:
            pass

    new_companies = 0
    matched_companies = 0
    rejected = 0
    websites_crawled = 0
    evidence_saved = 0
    
    seen_in_batch = set()
    unique_candidates = []
    
    for c in total_candidates:
        dom = (c.domain or "").lower()
        if not dom and c.url:
            dom = normalize_domain(c.url)
            c.domain = dom
            
        if is_directory_domain(dom) or is_directory_domain(c.url):
            rejected += 1
            continue
            
        if not dom and not c.website:
            rejected += 1
            continue
            
        if dom and dom in seen_in_batch:
            continue
        if dom:
            seen_in_batch.add(dom)
        unique_candidates.append(c)

    for cand in unique_candidates:
        db = SessionLocal()
        comp_id = None
        try:
            res = _resolve_or_create_company(cand, db)
            db.commit()
            
            if res == "created":
                new_companies += 1
            elif res in ("matched", "updated"):
                matched_companies += 1
                
            evidence_saved += 1
            
            if cand.domain:
                comp = db.scalars(select(Company).where(Company.domain == cand.domain).limit(1)).first()
                if comp:
                    comp_id = comp.id
        except Exception:
            db.rollback()
        finally:
            db.close()

        # Crawl and enrich if company has website
        web_url = cand.website or cand.url
        if web_url and cand.domain:
            db = SessionLocal()
            try:
                already_crawled = db.scalars(
                    select(CrawlPage).where(CrawlPage.company_domain == cand.domain).limit(1)
                ).first()
                
                if not already_crawled:
                    crawler = SiteCrawler(web_url, max_pages=5, delay=0.2)
                    pages = crawler.crawl()
                    crawled_ok = False
                    for page in pages:
                        ct = (page.content_type or "").lower()
                        if ct and not (ct.startswith("text/") or "html" in ct or "json" in ct):
                            continue
                        crawl_row = CrawlPage(
                            company_domain=cand.domain,
                            url=page.url[:2048] if page.url else web_url,
                            status_code=page.status_code,
                            content_type=page.content_type[:255] if page.content_type else None,
                            title=page.title,
                            text=page.text[:40000] if page.text else None,
                            emails=list(page.emails) if page.emails else [],
                            phones=list(page.phones) if page.phones else [],
                            pdf_links=list(page.pdf_links) if page.pdf_links else [],
                            error=page.error
                        )
                        db.add(crawl_row)
                        if page.status_code == 200 and not page.error:
                            crawled_ok = True
                    db.commit()
                    if crawled_ok:
                        websites_crawled += 1
                    
                    try:
                        profile = process_company_intelligence(
                            website=web_url,
                            company_name_hint=cand.company_name or None,
                            city_hint=cand.city or locality.split(",")[0],
                            state_hint="Tamil Nadu",
                            db_session=db
                        )
                        if profile:
                            evidence_saved += len(profile.classifications)
                    except Exception:
                        pass
            except Exception:
                db.rollback()
            finally:
                db.close()

    db = SessionLocal()
    try:
        current_total = db.scalar(select(func.count(Company.id))) or 0
    finally:
        db.close()

    report = {
        "locality": f"{district} / {locality}",
        "category": category,
        "queries": len(queries),
        "candidates": len(total_candidates),
        "new_companies": new_companies,
        "existing_matches": matched_companies,
        "rejected": rejected,
        "websites_crawled": websites_crawled,
        "evidence_saved": evidence_saved,
        "current_total": current_total,
        "status": "COMPLETED"
    }
    
    return report

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=1, help="Start batch index (1-based)")
    parser.add_argument("--end", type=int, default=len(EXPANDED_BATCHES), help="End batch index (inclusive)")
    args = parser.parse_args()

    start_idx = max(0, args.start - 1)
    end_idx = min(len(EXPANDED_BATCHES), args.end)

    provider = GooglePlacesProvider()

    for i, batch in enumerate(EXPANDED_BATCHES[start_idx:end_idx], args.start):
        rep = run_batch(provider, batch)
        print("----------------------------------------")
        print(f"District/locality: {rep['locality']}")
        print(f"Category: {rep['category']}")
        print(f"Queries: {rep['queries']}")
        print(f"Candidates: {rep['candidates']}")
        print(f"New companies: {rep['new_companies']}")
        print(f"Existing matches: {rep['existing_matches']}")
        print(f"Rejected: {rep['rejected']}")
        print(f"Websites crawled: {rep['websites_crawled']}")
        print(f"Evidence saved: {rep['evidence_saved']}")
        print(f"Current total companies: {rep['current_total']}")
        print(f"Status: {rep['status']}")
        print("----------------------------------------\n")
        sys.stdout.flush()

if __name__ == "__main__":
    main()
