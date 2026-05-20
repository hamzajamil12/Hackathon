"""
CIRO — FastAPI Application Entry Point
========================================
Bootstraps the FastAPI application, registers all routers, configures
CORS, sets up the async database engine on startup, and exposes the
health-check endpoint.

Run locally:
    uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

Environment:
    All configuration is loaded via pydantic-settings from the .env file.
    See backend/core/config.py → Settings for full reference.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.db.session import dispose_engine, init_db
from backend.api.proximity import router as proximity_router
from backend.api.signals import router as signals_router
from backend.api.traces import router as traces_router
from backend.api.simulation import router as simulation_router
from backend.api.simulation import incidents_router as incidents_situation_router
from backend.api.demo import router as demo_router


# ---------------------------------------------------------------------------
# Lifespan context — startup / shutdown hooks
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Async context manager executed once on startup and once on shutdown.

    Startup:
      - Initialise the async DB engine and create tables (dev mode).
      - Warm up any ML model caches.

    Shutdown:
      - Dispose of the DB connection pool gracefully.
    """
    await init_db()
    yield
    await dispose_engine()


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="CIRO — Crisis Intelligence & Response Orchestrator",
    description=(
        "AI-powered backend for real-time crisis signal fusion, truth verification, "
        "predictive simulation, and resource allocation using Vertex AI Agent Development Kit."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — allow the Expo mobile app and local dev origins
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Open for hackathon demo — restrict in production
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(proximity_router)
app.include_router(signals_router)
app.include_router(traces_router)
app.include_router(simulation_router)
app.include_router(incidents_situation_router)
app.include_router(demo_router)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """
    Lightweight liveness probe for container orchestration (Cloud Run / GKE).

    Returns:
        {"status": "ok", "version": "0.1.0"}
    """
    return {"status": "ok", "version": app.version}


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/", tags=["System"])
async def root() -> dict:
    """Redirect hint for API consumers."""
    return {
        "message": "Welcome to CIRO. Visit /docs for the interactive API reference.",
        "docs": "/docs",
    }
