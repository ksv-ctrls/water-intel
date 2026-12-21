from urllib.parse import urlsplit
import argparse
from crawler.crawler import SiteCrawler
from extraction.company import extract_company
from database.init_db import init_db
from database.session import SessionLocal
from database.models import CrawlPage,CompanyEnrichmentRecord

def enrich_website(url,max_pages=15):
    if not url.startswith(("http://","https://")): url="https://"+url
    domain=(urlsplit(url).hostname or "").lower().lstrip("www.")
    pages=SiteCrawler(url,max_pages=max_pages).crawl(); enrichment=extract_company(pages,url)
    with SessionLocal() as db:
        for p in pages: db.add(CrawlPage(company_domain=domain,url=p.url,status_code=p.status_code,content_type=p.content_type,title=p.title,text=p.text,emails=sorted(p.emails),phones=sorted(p.phones),pdf_links=sorted(p.pdf_links),error=p.error))
        db.add(CompanyEnrichmentRecord(website=url,domain=domain,title=enrichment.title,emails=enrichment.emails,phones=enrichment.phones,products=enrichment.products,category_hits=enrichment.category_hits,evidence=enrichment.evidence)); db.commit()
    return enrichment
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("url"); p.add_argument("--max-pages",type=int,default=15); a=p.parse_args(); init_db(); r=enrich_website(a.url,a.max_pages); print(r.to_dict())
