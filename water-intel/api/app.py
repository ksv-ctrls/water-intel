"""
Water-Intel FastAPI Application.
Hosts REST API endpoints and serves the modern Admin Dashboard UI.
"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from api.routes.stats import router as stats_router
from api.routes.companies import router as companies_router
from api.routes.discovery import router as discovery_router
from api.routes.review_queue import router as review_queue_router
from api.routes.export import router as export_router

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Water-Intel Intelligence Platform",
    description="Automated intelligence, discovery, and verification dashboard for water plant suppliers.",
    version="1.0.0",
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# Include API routers
app.include_router(stats_router)
app.include_router(companies_router)
app.include_router(discovery_router)
app.include_router(review_queue_router)
app.include_router(export_router)

# Mount static assets
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "water-intel"}


@app.get("/")
def index_view():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Water-Intel API active. Static dashboard UI loading..."}
