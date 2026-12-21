"""
Statewide Discovery Pass 2 for Water-Intel:
Comprehensive search across all 38 Tamil Nadu districts, SIPCOT industrial parks,
SIDCO estates, and clusters across all 5 categories to discover missed real companies.

DISCOVER -> DEDUPLICATE -> STORE IN SUPABASE -> ENRICH -> SAVE EVIDENCE
"""
import sys
import time
from typing import List, Dict, Any, Set

sys.path.insert(0, ".")

from sqlalchemy import select, func, text
from database.session import SessionLocal
from database.models import Company, EvidenceRecord, CrawlPage, CompanyProduct, CompanyClassification
from discovery.providers.google_places import GooglePlacesProvider, GooglePlacesError
from discovery.directory_filter import is_directory_domain
from discovery.pipeline import _resolve_or_create_company, _persist_discovery_provenance
from discovery.tamil_nadu_districts import TAMIL_NADU_DISTRICTS, get_all_districts, get_localities_for_district
from crawler.crawler import SiteCrawler
from intelligence.pipeline import process_company_intelligence
from intelligence.normalization import normalize_domain

# High-yield alternate query variants per category
CATEGORY_VARIATIONS: Dict[str, List[str]] = {
    "packaged_water": [
        "commercial RO water plant manufacturer",
        "water treatment plant equipment manufacturer",
        "industrial mineral water plant machine",
        "drinking water plant setup manufacturer",
    ],
    "rfc": [
        "automatic bottle filling and capping machine",
        "liquid bottle filling machine manufacturer",
        "water bottle filling machine supplier",
        "automatic rinsing filling machine",
    ],
    "bopp": [
        "automatic bottle labeling machine manufacturer",
        "BOPP labelling machine supplier",
        "shrink sleeve applicator machine manufacturer",
        "sticker labeling machine manufacturer",
    ],
    "shrink_wrapping": [
        "shrink wrapping packaging machine manufacturer",
        "bottle shrink tunnel machine manufacturer",
        "PE film bottle wrapping machine",
        "automatic carton and bottle shrink wrapper",
    ],
    "jar": [
        "20 litre water can plant manufacturer",
        "water jar washing and filling machine",
        "automatic jar filling line manufacturer",
        "5 gallon bottle filling machine supplier",
    ]
}

def run_pass():
    provider = GooglePlacesProvider()
    
    districts_searched: Set[str] = set()
    localities_searched: Set[str] = set()
    queries_executed = 0
    candidates_found = 0
    new_companies_created = 0
    existing_matches = 0
    rejected_count = 0
    crawl_successes = 0
    errors_list: List[str] = []
    
    all_districts = get_all_districts()
    
    # Priority order: first weak districts (<10 companies), then medium (10-30), then major hubs
    weak_priority = [
        "Perambalur", "Nagapattinam", "Ramanathapuram", "Dharmapuri", "Kallakurichi",
        "Mayiladuthurai", "Pudukkottai", "Theni", "Tenkasi", "Tirupathur",
        "Tiruvarur", "Ariyalur", "Sivaganga", "Viluppuram", "Cuddalore",
        "Ranipet", "Tiruvannamalai", "The Nilgiris", "Thoothukudi", "Chengalpattu",
        "Tirunelveli", "Karur", "Dindigul", "Kanniyakumari", "Tiruvallur",
        "Thanjavur", "Namakkal", "Vellore", "Salem", "Kancheepuram",
        "Erode", "Tiruchirappalli", "Madurai", "Krishnagiri", "Virudhunagar",
        "Tiruppur", "Coimbatore", "Chennai"
    ]

    print("============================================================")
    print("STARTING FULL TAMIL NADU 38-DISTRICT DISCOVERY PASS 2")
    print("============================================================")
    sys.stdout.flush()

    for dist_name in weak_priority:
        districts_searched.add(dist_name)
        localities = get_localities_for_district(dist_name, max_priority=3)
        
        for loc in localities:
            loc_label = f"{loc.name}, {dist_name}"
            localities_searched.add(loc_label)
            
            for cat, q_list in CATEGORY_VARIATIONS.items():
                for query in q_list:
                    queries_executed += 1
                    try:
                        cands = provider.search(
                            query=query,
                            location=f"{loc.name}, Tamil Nadu",
                            max_results=5,
                            category=cat
                        )
                    except GooglePlacesError as g_err:
                        err_msg = g_err.safe_message.lower()
                        if "quota" in err_msg or "resource_exhausted" in err_msg or "429" in err_msg:
                            print("\nGOOGLE PLACES QUOTA SAFETY LIMIT REACHED")
                            sys.stdout.flush()
                            return _print_report(
                                districts_searched, localities_searched, queries_executed,
                                candidates_found, new_companies_created, existing_matches,
                                rejected_count, crawl_successes, errors_list, "QUOTA_PAUSED"
                            )
                        errors_list.append(f"Places error on '{query}' in {loc_label}: {g_err.safe_message}")
                        continue
                    except Exception as exc:
                        errors_list.append(f"Unexpected search error on '{query}' in {loc_label}: {exc}")
                        continue
                    
                    time.sleep(0.3)
                    
                    if not cands:
                        continue
                        
                    candidates_found += len(cands)
                    
                    # Filter and deduplicate candidates within query
                    seen_domains_in_query = set()
                    
                    for cand in cands:
                        dom = (cand.domain or "").lower()
                        if not dom and cand.url:
                            dom = normalize_domain(cand.url)
                            cand.domain = dom
                            
                        if is_directory_domain(dom) or is_directory_domain(cand.url):
                            rejected_count += 1
                            continue
                            
                        if not dom and not cand.website:
                            rejected_count += 1
                            continue
                            
                        if dom and dom in seen_domains_in_query:
                            continue
                        if dom:
                            seen_domains_in_query.add(dom)

                        # Resolve or create in Database with transaction safety
                        db = SessionLocal()
                        created_comp = None
                        try:
                            res = _resolve_or_create_company(cand, db)
                            db.commit()
                            
                            if res == "created":
                                new_companies_created += 1
                                print(f"[+ NEW] {cand.company_name} ({cand.domain}) in {loc_label} [{cat}]")
                                sys.stdout.flush()
                            elif res in ("matched", "updated"):
                                existing_matches += 1
                                
                            if cand.domain:
                                created_comp = db.scalars(
                                    select(Company).where(Company.domain == cand.domain).limit(1)
                                ).first()
                        except Exception as db_exc:
                            db.rollback()
                            errors_list.append(f"DB error resolving {cand.domain}: {db_exc}")
                        finally:
                            db.close()
                            
                        # Crawl website if eligible (crawl failures NEVER stop discovery)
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
                                        crawl_successes += 1
                                        
                                    # Run Phase 3 Company Intelligence
                                    try:
                                        process_company_intelligence(
                                            website=web_url,
                                            company_name_hint=cand.company_name or None,
                                            city_hint=cand.city or loc.name,
                                            state_hint="Tamil Nadu",
                                            db_session=db
                                        )
                                    except Exception:
                                        pass
                            except Exception as c_exc:
                                db.rollback()
                                errors_list.append(f"Crawl non-fatal on {cand.domain}: {c_exc}")
                            finally:
                                db.close()

    return _print_report(
        districts_searched, localities_searched, queries_executed,
        candidates_found, new_companies_created, existing_matches,
        rejected_count, crawl_successes, errors_list, "COMPLETED"
    )

def _print_report(
    districts, localities, queries, candidates, new_companies,
    matched, rejected, crawl_successes, errors, status
):
    db = SessionLocal()
    try:
        current_total = db.scalar(select(func.count(Company.id))) or 0
    finally:
        db.close()

    print("\n============================================================")
    print("DISCOVERY PASS REPORT")
    print("============================================================")
    print(f"Districts searched: {len(districts)}")
    print(f"Localities searched: {len(localities)}")
    print(f"Queries executed: {queries}")
    print(f"Candidates found: {candidates}")
    print(f"New companies: {new_companies}")
    print(f"Existing matches: {matched}")
    print(f"Rejected: {rejected}")
    print(f"Current total companies: {current_total}")
    print(f"Crawl successes: {crawl_successes}")
    print(f"Errors: {len(errors)}")
    print(f"Completion status: {status}")
    print("============================================================\n")
    sys.stdout.flush()

if __name__ == "__main__":
    run_pass()
