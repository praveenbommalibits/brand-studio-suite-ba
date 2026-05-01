from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel

from app.schemas.asset import AssetOut, UploadedAssetOut
from app.schemas.brief import ParsedBrief


class JobStatus(str, Enum):
    parsing = "parsing"
    awaiting_approval = "awaiting_approval"
    generating = "generating"
    review = "review"
    approved = "approved"
    rejected = "rejected"
    failed = "failed"
    cancelled = "cancelled"


class LogLevel(str, Enum):
    info = "info"
    success = "success"
    warn = "warn"
    error = "error"


class JobLogEntry(BaseModel):
    id: str
    ts: str
    tool: str
    message: str
    level: LogLevel


# -- Front-end plan shapes (flattened for UI compat) --

class PlanToolChainStep(BaseModel):
    step: int
    tool_name: str
    operation: str
    why: str
    estimated_cost_cents: int


class PlanTask(BaseModel):
    task_id: str
    channel: str
    format: str
    variant_index: int
    tool_chain: list[PlanToolChainStep]


class PlanUnmetConstraint(BaseModel):
    constraint: str
    reason: str


class JobPlan(BaseModel):
    total_assets: int
    estimated_cost_cents: int
    estimated_duration_seconds: int
    tasks: list[PlanTask]
    unmet_constraints: list[PlanUnmetConstraint]


# -- Request / Response --

class CreateJobRequest(BaseModel):
    hero_image_id: str
    brief_text: str | None = None
    brief_file_id: str | None = None
    brand_id: str | None = None


class CreateJobResponse(BaseModel):
    job_id: str
    status: JobStatus


class JobOut(BaseModel):
    id: str
    status: JobStatus
    brand_name: str | None = None
    brand_id: str | None = None
    campaign_name: str | None = None
    total_assets: int = 0
    completed_count: int = 0
    approved_count: int = 0
    total_cost_cents: int = 0
    thumbnails: list[str] = []
    hero_image: UploadedAssetOut
    brief_text: str | None = None
    brief_file: UploadedAssetOut | None = None
    parsed_brief: dict[str, Any] | None = None
    plan: JobPlan | None = None
    assets: list[AssetOut] = []
    logs: list[JobLogEntry] = []
    created_at: str
    updated_at: str


class PaginatedJobs(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class JobStatusPoll(BaseModel):
    job_id: str
    status: JobStatus
    current_step: str
    completed_count: int
    total_count: int
    recent_log_entries: list[JobLogEntry]


class ReparseBriefRequest(BaseModel):
    brief_text: str


class RejectAssetRequest(BaseModel):
    reason: str


class RegenerateAssetRequest(BaseModel):
    tweaks: dict[str, Any] | None = None


class DownloadResponse(BaseModel):
    url: str
    expires_at: str
