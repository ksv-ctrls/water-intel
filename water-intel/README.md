# Water Plant Supplier Intelligence

A free-first market intelligence and company discovery platform for water treatment, bottling plants, and packaging machinery manufacturers.

## Architecture Overview

```
DISCOVER (OpenSERP / Google Places)
   │
   ▼
NORMALIZE & DEDUPLICATE (Name & Domain normalization, Directory filtering)
   │
   ▼
RESOLVE OR CREATE COMPANY (Database: companies table)
   │
   ▼
CRAWL & EXTRACT (Phase 2: crawler, text, contact info, PDF links)
   │
   ▼
CLASSIFY & EVIDENCE (Phase 3: entity resolution, classifications, review queue)
```

## Discovery Providers

1. **OpenSERP (Primary — Free & Self-Hosted)**
   - Open-source, zero API cost, runs via Docker (`docker compose up -d`).
   - Broad web/SERP discovery across organic search results.
   - Configured via `OPENSERP_BASE_URL` (default: `http://localhost:7000`).

2. **Google Places API (New) (Secondary — Free Tier)**
   - High-precision business-entity discovery using Google Cloud's monthly free credit.
   - Queries Google Places API directly for verified business names, addresses, phone numbers, and websites.
   - Configured via `GOOGLE_PLACES_API_KEY`.

3. **Directory Filtering**
   - Automatically identifies and filters out directory/aggregator domains (IndiaMART, TradeIndia, Justdial, YellowPages, social media).
   - Prevents directories from being created as supplier companies while recording SEO evidence.

## Quick Start

### 1. Start Services

```bash
docker compose up -d
```
Starts PostgreSQL (port 5432) and OpenSERP (port 7000).

### 2. Configure Environment

Copy `.env.example` to `.env` and set your credentials:
```bash
cp .env.example .env
```

### 3. Initialize Database

```bash
python main.py init-db
```

### 4. Run Discovery Pipeline

Run the end-to-end discovery pipeline (queries search providers, resolves companies, crawls websites):

```bash
# Discovery for a category and city using OpenSERP and Google Places
python main.py run-discovery --category rfc --city Chennai

# OpenSERP only
python main.py run-discovery --category packaged_water --city Coimbatore --openserp-only

# Discovery without crawling websites
python main.py run-discovery --category bopp --no-crawl

# Google Places only
python main.py run-discovery --category jar --city Madurai --places-only
```

### 5. Other Commands

```bash
# Crawl and enrich a single website (Phase 2)
python enrich.py https://example.com --max-pages 15

# Classify and analyze an existing company domain (Phase 3)
python main.py run-phase3 example.com

# Inspect human review queue
python main.py review-queue

# Run SEO ranking collection (Phase 4)
python main.py run-seo --category rfc --city Chennai
```

## Running Tests

Run the full pytest suite:

```bash
pytest
```
All external HTTP requests are mocked across unit and integration tests.

## Database Safety

- **Production Safety**: Set `WATER_INTEL_ENV=production`. Production strictly requires PostgreSQL; it will never fall back to SQLite.
- **Migration Safety**: `python main.py init-db` idempotently creates missing tables without dropping or altering existing tables.
- **Classification Invariance**: Discovery candidate generation and SEO ranking collection never fabricate company classifications; classifications strictly require Phase 3 evidence collection.
