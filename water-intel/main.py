import argparse
import json
import logging
from pathlib import Path
import pandas as pd

from config.settings import settings
from database.init_db import init_db
from database.session import SessionLocal
from discovery.query_generator import generate_queries
from intelligence.pipeline import process_company_intelligence
from intelligence.review_queue import get_review_queue

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def main():
    parser = argparse.ArgumentParser(description="Water Plant Supplier Intelligence")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db")

    q = sub.add_parser("generate-queries")
    q.add_argument("--category", required=True)
    q.add_argument("--city", default=None)
    q.add_argument("--state", default="Tamil Nadu")

    # Phase 3 Commands
    p3 = sub.add_parser("run-phase3", help="Run Phase 3 Company Intelligence on a domain/website")
    p3.add_argument("--url", required=True, help="Website URL or domain")
    p3.add_argument("--name", default=None, help="Company name hint")
    p3.add_argument("--city", default=None, help="City hint")
    p3.add_argument("--state", default=None, help="State hint")

    rq = sub.add_parser("review-queue", help="Fetch companies needing human review")
    rq.add_argument("--reason", default=None, help="Filter review queue by reason substring")
    rq.add_argument("--limit", type=int, default=20)

    # Phase 4 SEO Commands
    seo = sub.add_parser("run-seo", help="Run Phase 4 SEO Intelligence collection")
    seo.add_argument("--category", default=None,
                     help="Category code (packaged_water, rfc, bopp, shrink_wrapping, jar)")
    seo.add_argument("--city", default=None, help="Target city name")
    seo.add_argument("--keyword", default=None, help="Specific keyword to search")
    seo.add_argument("--max-results", type=int, default=settings.seo_max_results,
                     help="Max results per query (configured by SEO_MAX_RESULTS)")
    seo.add_argument("--dry-run", action="store_true",
                     help="Generate queries without executing or storing any data")

    # Discovery Commands (NEW — free-first architecture)
    disc = sub.add_parser("run-discovery", help="Run discovery pipeline (OpenSERP + Google Places)")
    disc.add_argument("--category", default=None,
                      help="Category code (packaged_water, rfc, bopp, shrink_wrapping, jar)")
    disc.add_argument("--city", default=None, help="Target city name")
    disc.add_argument("--max-queries", type=int, default=1,
                      help="Max number of keyword queries to execute")
    disc.add_argument("--max-results", type=int, default=5,
                      help="Max results per query")
    disc.add_argument("--no-crawl", action="store_true",
                      help="Skip website crawling (discovery only)")
    disc.add_argument("--openserp-only", action="store_true",
                      help="Use only OpenSERP (skip Google Places)")
    disc.add_argument("--places-only", action="store_true",
                      help="Use only Google Places (skip OpenSERP)")

    # UI Command
    ui = sub.add_parser("run-ui", help="Start the Water-Intel web administration dashboard")
    ui.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    ui.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    ui.add_argument("--reload", action="store_true", help="Enable auto-reload")

    # Master Tamil Nadu Statewide Discovery Command
    batch = sub.add_parser("run-discovery-all", help="Execute Master Tamil Nadu statewide batch discovery across 38 districts x localities x 5 categories")
    batch.add_argument("--dry-run", action="store_true", help="Calculate planned search space and estimates without calling Google Places")
    batch.add_argument("--max-requests", type=int, default=None, help="Configurable maximum discovery request safety limit (default: 3000)")
    batch.add_argument("--category", default=None, help="Filter to specific category (packaged_water, rfc, bopp, shrink_wrapping, jar)")
    batch.add_argument("--district", default=None, help="Filter to specific Tamil Nadu district")
    batch.add_argument("--resume", action="store_true", default=True, help="Resume from last completed checkpoint (default: True)")
    batch.add_argument("--no-crawl", action="store_true", default=False, help="Skip website crawling (discovery only)")
    batch.add_argument("--crawl", action="store_true", default=False, help="Explicitly enable website crawling")
    batch.add_argument("--places-only", action="store_true", default=False, help="Use only Google Places API (skip OpenSERP)")
    batch.add_argument("--openserp-only", action="store_true", default=False, help="Use only OpenSERP (skip Google Places)")
    batch.add_argument("--delay", type=float, default=None, help="Pacing delay between API requests in seconds (default: 1.0)")
    batch.add_argument("--batch-size", type=int, default=None, help="Batch size for processing units (default: 25)")
    batch.add_argument(
        "--retry-zero-results",
        action="store_true",
        help="Retry only historical completed searches with zero candidates using alternate category queries",
    )

    args = parser.parse_args()

    if args.command == "init-db":
        init_db()
        print("Database initialized.")

    elif args.command == "generate-queries":
        rows = generate_queries(
            category=args.category,
            city=args.city,
            state=args.state,
        )
        out = Path("data/raw/queries.csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).drop_duplicates().to_csv(out, index=False)
        print(f"Generated {len(rows)} queries -> {out}")

    elif args.command == "run-phase3":
        init_db()
        profile = process_company_intelligence(
            website=args.url,
            company_name_hint=args.name,
            city_hint=args.city,
            state_hint=args.state
        )
        print("\n--- PHASE 3 COMPANY INTELLIGENCE MASTER PROFILE ---")
        print(json.dumps(profile.model_dump(), indent=2))

    elif args.command == "review-queue":
        init_db()
        with SessionLocal() as db:
            items = get_review_queue(db, reason_filter=args.reason, limit=args.limit)
            print(f"\nFound {len(items)} items in Human Review Queue:")
            print(json.dumps(items, indent=2))

    elif args.command == "run-seo":
        from database.health import verify_postgresql_db
        from database.session import engine as db_engine
        from seo.providers.factory import create_seo_provider
        from seo.collector import run_seo_collection

        if args.max_results < 1:
            parser.error("--max-results must be greater than zero")
        if not args.dry_run and not any((args.category, args.city, args.keyword)):
            parser.error("Real SEO collection requires --category, --city, or --keyword")

        provider = None
        if not args.dry_run:
            try:
                verify_postgresql_db(db_engine)
                provider = create_seo_provider()
                init_db()
            except (RuntimeError, ValueError) as exc:
                parser.exit(1, f"ERROR: {exc}\n")
        summary = run_seo_collection(
            provider=provider,
            category=args.category,
            city=args.city,
            keyword=args.keyword,
            max_results_per_query=args.max_results,
            dry_run=args.dry_run,
            search_engine="configured",
        )

        print("\n--- PHASE 4 SEO COLLECTION SUMMARY ---")
        print(json.dumps(summary.model_dump(), indent=2))

    elif args.command == "run-discovery":
        _run_discovery(args, parser)

    elif args.command == "run-ui":
        _run_ui(args)

    elif args.command == "run-discovery-all":
        from discovery.batch_runner import run_statewide_discovery
        no_crawl = args.no_crawl and not args.crawl
        run_statewide_discovery(
            dry_run=args.dry_run,
            max_requests=args.max_requests,
            category=args.category,
            district=args.district,
            resume=args.resume,
            no_crawl=no_crawl,
            places_only=args.places_only if not args.openserp_only else False,
            openserp_only=args.openserp_only,
            request_delay=args.delay,
            batch_size=args.batch_size,
            retry_zero_results=args.retry_zero_results,
        )


def _run_ui(args):
    """Start the Water-Intel admin dashboard server."""
    import uvicorn
    from database.health import verify_postgresql_db
    from database.session import engine as db_engine

    try:
        verify_postgresql_db(db_engine)
        init_db()
        print("Database verified and schema initialized.")
    except Exception as exc:
        logging.warning("Database preflight notice: %s", exc)

    print(f"\n=======================================================")
    print(f"[UI] Water-Intel Dashboard active: http://{args.host}:{args.port}")
    print(f"     API Documentation:       http://{args.host}:{args.port}/docs")
    print(f"=======================================================\n")
    uvicorn.run("api.app:app", host=args.host, port=args.port, reload=args.reload)


def _run_discovery(args, parser):
    """Execute the free-first discovery pipeline."""
    from database.health import verify_postgresql_db
    from database.session import engine as db_engine
    from discovery.pipeline import run_discovery_pipeline

    if args.max_results < 1:
        parser.error("--max-results must be greater than zero")
    if args.max_queries < 1:
        parser.error("--max-queries must be greater than zero")
    if not args.category:
        parser.error("--category is required for discovery")

    # Verify database
    try:
        verify_postgresql_db(db_engine)
        init_db()
    except (RuntimeError, ValueError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")

    # Create providers
    openserp_provider = None
    places_provider = None

    if not args.places_only:
        try:
            from seo.providers.openserp import OpenSERPProvider
            openserp_provider = OpenSERPProvider()
            print(f"OpenSERP provider ready ({settings.openserp_base_url})")
        except RuntimeError as exc:
            print(f"OpenSERP not available: {exc}")

    if not args.openserp_only:
        try:
            from discovery.providers.google_places import GooglePlacesProvider
            places_provider = GooglePlacesProvider()
            print("Google Places provider ready")
        except Exception as exc:
            safe_msg = getattr(exc, "safe_message", str(exc))
            print(f"Google Places not available: {safe_msg}")

    if openserp_provider is None and places_provider is None:
        parser.exit(1, "ERROR: No discovery provider is available.\n")

    print(f"\n--- RUNNING DISCOVERY ---")
    print(f"  Category:    {args.category}")
    print(f"  City:        {args.city or 'all'}")
    print(f"  Max queries: {args.max_queries}")
    print(f"  Max results: {args.max_results}")
    print(f"  Crawl:       {'no' if args.no_crawl else 'yes'}")
    print()

    summary = run_discovery_pipeline(
        openserp_provider=openserp_provider,
        places_provider=places_provider,
        category=args.category,
        city=args.city,
        max_queries=args.max_queries,
        max_results=args.max_results,
        no_crawl=args.no_crawl,
    )

    print("\n--- DISCOVERY PIPELINE SUMMARY ---")
    print(f"  Provider(s) used:       {summary.provider_used}")
    print(f"  Queries executed:       {summary.queries_executed}")
    print(f"  Candidates discovered:  {summary.candidates_discovered}")
    print(f"  Candidates rejected:    {summary.candidates_rejected}")
    print(f"  Directories ignored:    {summary.directories_ignored}")
    print(f"  Companies matched:      {summary.companies_matched}")
    print(f"  Companies created:      {summary.companies_created}")
    print(f"  Companies updated:      {summary.companies_updated}")
    print(f"  SEO results stored:     {summary.seo_results_stored}")
    print(f"  Websites crawled:       {summary.websites_crawled}")
    print(f"  Contacts extracted:     {summary.contacts_extracted}")
    print(f"  Products extracted:     {summary.products_extracted}")
    print(f"  Classifications:        {summary.classifications_created}")
    print(f"  Review queue items:     {summary.review_queue_items}")
    if summary.failures:
        print(f"  Failures:               {len(summary.failures)}")
        for f in summary.failures:
            print(f"    - {f}")
    print()


if __name__ == "__main__":
    main()
