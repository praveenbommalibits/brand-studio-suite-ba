"""Asset endpoints — approve, reject, regenerate."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.workers.tasks import _mock_asset, store

router = APIRouter(prefix="/api", tags=["assets"])


def _find_asset(asset_id: str) -> tuple[dict, dict] | None:
    """Find an asset across all jobs. Returns (job, asset) or None."""
    for job in store.jobs.values():
        for a in job.get("assets", []):
            if a["id"] == asset_id:
                return job, a
    return None


@router.post("/assets/{asset_id}/approve")
async def approve_asset(asset_id: str):
    result = _find_asset(asset_id)
    if not result:
        raise HTTPException(404, "Asset not found")

    job, asset = result
    asset["status"] = "approved"
    job["approved_count"] = sum(1 for a in job["assets"] if a["status"] == "approved")
    return asset


@router.post("/assets/{asset_id}/reject")
async def reject_asset(asset_id: str, body: dict):
    result = _find_asset(asset_id)
    if not result:
        raise HTTPException(404, "Asset not found")

    job, asset = result
    asset["status"] = "rejected"
    asset["rejection_reason"] = body.get("reason", "")
    job["approved_count"] = sum(1 for a in job["assets"] if a["status"] == "approved")
    return asset


@router.post("/assets/{asset_id}/regenerate")
async def regenerate_asset(asset_id: str, body: dict | None = None):
    result = _find_asset(asset_id)
    if not result:
        raise HTTPException(404, "Asset not found")

    job, old_asset = result
    # Find the matching task from the plan
    task = None
    if job.get("plan"):
        for t in job["plan"]["tasks"]:
            if t["channel"] == old_asset["channel"]:
                task = t
                break

    if task:
        fresh = _mock_asset(job["id"], task)
    else:
        fresh = {**old_asset, "alignment_score": min(100, old_asset["alignment_score"] + 5)}

    # Replace in-place, keeping the original ID
    fresh["id"] = old_asset["id"]
    fresh["status"] = "pending"
    idx = next(i for i, a in enumerate(job["assets"]) if a["id"] == asset_id)
    job["assets"][idx] = fresh
    return fresh
