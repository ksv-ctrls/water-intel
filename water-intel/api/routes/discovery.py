"""
Discovery API endpoints:
- Options & defaults for discovery controls (5 categories, cities, provider availability)
- Run discovery in background with real-time progress and summary tracking
- Retrieve discovery run history and status
"""
import uuid
import threading
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from config.settings import settings
from database.session import SessionLocal
from discovery.taxonomy import CATEGORIES, DEFAULT_CITIES

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/discovery", tags=["Discovery"])

# In-memory store for recent discovery tasks
DISCOVERY_TASKS: Dict[str, Dict[str, Any]] = {}


class DiscoveryRunRequest(BaseModel):
    category: str = Field(..., description="One of: packaged_water, rfc, bopp, shrink_wrapping, jar")
    city: Optional[str] = Field(None, description="City name (e.g. Chennai, Coimbatore)")
    max_queries: int = Field(1, ge=1, le=10, description="Max keyword queries to run")
    max_results: int = Field(5, ge=1, le=50, description="Max results per query")
    no_crawl: bool = Field(False, description="Skip website crawling (discovery only)")
    provider: str = Field("both", description="'both', 'places-only', or 'openserp-only'")


def _execute_discovery_job(task_id: str, req: DiscoveryRunRequest):
    from discovery.pipeline import run_discovery_pipeline

    task = DISCOVERY_TASKS[task_id]
    task["status"] = "running"
    task["started_at"] = datetime.now(timezone.utc).isoformat()
    task["logs"].append(f"Started discovery for category '{req.category}', city '{req.city or 'all'}'")

    openserp_provider = None
    places_provider = None

    if req.provider != "places-only":
        try:
            from seo.providers.openserp import OpenSERPProvider
            openserp_provider = OpenSERPProvider()
            task["logs"].append(f"OpenSERP provider initialized ({settings.openserp_base_url})")
        except Exception as exc:
            task["logs"].append(f"OpenSERP not available: {exc}")

    if req.provider != "openserp-only":
        try:
            from discovery.providers.google_places import GooglePlacesProvider
            places_provider = GooglePlacesProvider()
            task["logs"].append("Google Places provider initialized")
        except Exception as exc:
            task["logs"].append(f"Google Places not available: {exc}")

    if openserp_provider is None and places_provider is None:
        task["status"] = "failed"
        task["error"] = "No discovery provider is available"
        task["finished_at"] = datetime.now(timezone.utc).isoformat()
        return

    # Run in a dedicated DB session
    with SessionLocal() as db:
        try:
            summary = run_discovery_pipeline(
                openserp_provider=openserp_provider,
                places_provider=places_provider,
                category=req.category,
                city=req.city,
                max_queries=req.max_queries,
                max_results=req.max_results,
                no_crawl=req.no_crawl,
                db_session=db,
            )
            task["status"] = "completed"
            task["finished_at"] = datetime.now(timezone.utc).isoformat()
            task["summary"] = {
                "provider_used": summary.provider_used,
                "queries_executed": summary.queries_executed,
                "candidates_discovered": summary.candidates_discovered,
                "candidates_rejected": summary.candidates_rejected,
                "directories_ignored": summary.directories_ignored,
                "companies_matched": summary.companies_matched,
                "companies_created": summary.companies_created,
                "companies_updated": summary.companies_updated,
                "websites_crawled": summary.websites_crawled,
                "contacts_extracted": summary.contacts_extracted,
                "products_extracted": summary.products_extracted,
                "classifications_created": summary.classifications_created,
                "review_queue_items": summary.review_queue_items,
                "failures": summary.failures,
            }
            task["logs"].append(
                f"Discovery completed successfully! Discovered: {summary.candidates_discovered}, "
                f"Created: {summary.companies_created}, Matched: {summary.companies_matched}, "
                f"Crawled: {summary.websites_crawled}, Classifications: {summary.classifications_created}"
            )
        except Exception as exc:
            logger.exception("Discovery job failed")
            task["status"] = "failed"
            task["error"] = str(exc)
            task["finished_at"] = datetime.now(timezone.utc).isoformat()
            task["logs"].append(f"Discovery error: {exc}")


@router.get("/options")
def get_discovery_options() -> Dict[str, Any]:
    categories_list = [
        {"code": code, "name": info["name"]}
        for code, info in CATEGORIES.items()
    ]
    return {
        "categories": categories_list,
        "cities": DEFAULT_CITIES,
        "providers": {
            "google_places_configured": bool(settings.google_places_api_key),
            "openserp_configured": bool(settings.openserp_base_url),
        },
        "defaults": {
            "category": "rfc",
            "city": "Chennai",
            "max_queries": 1,
            "max_results": 5,
            "no_crawl": False,
            "provider": "places-only" if settings.google_places_api_key else "both",
        },
    }


@router.post("/run")
def trigger_discovery(req: DiscoveryRunRequest, background_tasks: BackgroundTasks) -> Dict[str, Any]:
    if req.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid category '{req.category}'")

    task_id = str(uuid.uuid4())[:8]
    DISCOVERY_TASKS[task_id] = {
        "task_id": task_id,
        "parameters": req.model_dump(),
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "started_at": None,
        "finished_at": None,
        "summary": None,
        "error": None,
        "logs": [],
    }

    # Run in background
    background_tasks.add_task(_execute_discovery_job, task_id, req)

    return {
        "task_id": task_id,
        "status": "pending",
        "message": f"Discovery task {task_id} initiated for {req.category}",
    }


@router.get("/tasks/{task_id}")
def get_task_status(task_id: str) -> Dict[str, Any]:
    task = DISCOVERY_TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.get("/history")
def get_discovery_history() -> List[Dict[str, Any]]:
    # Return last 10 tasks in reverse chronological order
    tasks = list(DISCOVERY_TASKS.values())
    tasks.sort(key=lambda x: x["created_at"], reverse=True)
    return tasks[:10]
