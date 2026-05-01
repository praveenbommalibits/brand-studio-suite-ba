"""Job endpoints — create, list, detail, status poll, brief edit, plan approval, cancel, download."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.workers.tasks import (
    _id,
    _now,
    _push_log,
    run_generation_pipeline,
    run_parsing_pipeline,
    store,
)

router = APIRouter(prefix="/api", tags=["jobs"])


@router.get("/jobs")
async def list_jobs(page: int = 1, page_size: int = 50):
    items = sorted(store.jobs.values(), key=lambda j: j["updated_at"], reverse=True)
    return {
        "items": items,
        "total": len(items),
        "page": page,
        "page_size": page_size,
    }


@router.post("/jobs")
async def create_job(body: dict, background_tasks: BackgroundTasks):
    hero_id = body.get("hero_image_id")
    hero = store.uploads.get(hero_id) if hero_id else None
    if not hero:
        raise HTTPException(400, "hero image not uploaded")

    brief_file_id = body.get("brief_file_id")
    brief_file = store.uploads.get(brief_file_id) if brief_file_id else None
    brief_text = body.get("brief_text") or (brief_file.get("extracted_text") if brief_file else "") or ""

    job_id = _id("job")
    job = {
        "id": job_id,
        "status": "parsing",
        "brand_id": body.get("brand_id"),
        "brand_name": None,
        "campaign_name": None,
        "total_assets": 0,
        "completed_count": 0,
        "approved_count": 0,
        "total_cost_cents": 0,
        "thumbnails": [],
        "hero_image": hero,
        "brief_text": brief_text,
        "brief_file": brief_file,
        "parsed_brief": None,
        "plan": None,
        "assets": [],
        "logs": [],
        "created_at": _now(),
        "updated_at": _now(),
    }
    store.jobs[job_id] = job

    background_tasks.add_task(run_parsing_pipeline, job_id)

    return {"job_id": job_id, "status": "parsing"}


@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/jobs/{job_id}/status")
async def get_job_status(job_id: str):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    status = job["status"]
    if status == "parsing":
        step = job["logs"][-1]["message"] if job["logs"] else "Reading brief..."
    elif status == "awaiting_approval":
        step = "Plan ready — awaiting your approval"
    elif status == "generating":
        step = f"Generating {job['completed_count'] + 1} of {job['total_assets']}"
    elif status == "review":
        step = "All assets generated"
    elif status == "approved":
        step = "Pack approved"
    else:
        step = status

    return {
        "job_id": job_id,
        "status": status,
        "current_step": step,
        "completed_count": job["completed_count"],
        "total_count": job["total_assets"],
        "recent_log_entries": job["logs"][-12:],
    }


@router.patch("/jobs/{job_id}/brief")
async def reparse_brief(job_id: str, body: dict, background_tasks: BackgroundTasks):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    job["brief_text"] = body.get("brief_text", job["brief_text"])
    job["status"] = "parsing"
    job["parsed_brief"] = None
    job["plan"] = None
    job["assets"] = []
    job["completed_count"] = 0
    _push_log(job, "brief-parser", "Re-parsing edited brief...")

    background_tasks.add_task(run_parsing_pipeline, job_id)
    return job


@router.post("/jobs/{job_id}/approve_plan")
async def approve_plan(job_id: str, background_tasks: BackgroundTasks):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    if job.get("plan", {}).get("unmet_constraints"):
        raise HTTPException(409, {"unmet_constraints": job["plan"]["unmet_constraints"]})

    background_tasks.add_task(run_generation_pipeline, job_id)
    return {"ok": True}


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    job["status"] = "cancelled"
    _push_log(job, "orchestrator", "Job cancelled by user", "warn")
    return {"ok": True}


@router.get("/jobs/{job_id}/download")
async def download_job(job_id: str):
    job = store.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    job["status"] = "approved"
    return {
        "url": f"data:text/plain,Asset%20pack%20{job_id}%20(mock%20download)",
        "expires_at": datetime.now(timezone.utc).isoformat(),
    }
