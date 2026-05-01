"""Brand Asset Studio — FastAPI backend."""

from __future__ import annotations

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import assets, brands, jobs, uploads
from app.config import get_settings

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ],
)

settings = get_settings()

app = FastAPI(
    title="Brand Asset Studio API",
    version="0.1.0",
    description="Brief parsing → capability-driven routing → asset generation orchestration",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(uploads.router)
app.include_router(jobs.router)
app.include_router(assets.router)
app.include_router(brands.router)


@app.get("/healthz")
async def healthz():
    return {
        "status": "ok",
        "use_mocks": settings.use_mocks,
        "storage_backend": settings.storage_backend,
        "has_anthropic_key": bool(settings.anthropic_api_key),
    }
