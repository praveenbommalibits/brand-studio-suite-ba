from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel


class AssetStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class AlignmentBreakdown(BaseModel):
    tone: float = 0
    palette: float = 0
    composition: float = 0
    copy_compliance: float = 0


class UploadedAssetOut(BaseModel):
    id: str
    url: str
    filename: str
    width: int | None = None
    height: int | None = None
    dpi: int | None = None
    size_bytes: int
    mime_type: str
    page_count: int | None = None
    extracted_text: str | None = None


class AssetOut(BaseModel):
    id: str
    job_id: str
    channel: str
    format: str
    resolution: str
    thumbnail_url: str
    full_url: str
    alignment_score: int = 0
    alignment_breakdown: AlignmentBreakdown = AlignmentBreakdown()
    source_tools: list[str] = []
    prompt: str = ""
    parameters: dict[str, Any] = {}
    generation_time_ms: int = 0
    cost_cents: int = 0
    status: AssetStatus = AssetStatus.pending
    rejection_reason: str | None = None
    created_at: str = ""


class BrandOut(BaseModel):
    id: str
    name: str
    logo_url: str | None = None
    dominant_palette: list[dict[str, Any]] = []
    tone_keywords: list[dict[str, Any]] = []
    campaigns_count: int = 0
    jobs_count: int = 0
    last_seen_at: str = ""
    past_job_ids: list[str] = []
