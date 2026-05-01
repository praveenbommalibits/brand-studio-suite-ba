"""Packager — ZIPs approved assets with manifest."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timezone

import structlog

log = structlog.get_logger()


def package_job(job_id: str, brand_slug: str, campaign_slug: str, assets: list[dict]) -> bytes:
    """Create a ZIP of approved assets with manifest and cost summary."""
    buf = io.BytesIO()

    manifest_entries = []
    total_cost = 0

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for a in assets:
            if a.get("approval_status", a.get("status")) != "approved":
                continue

            channel_slug = a["channel"].lower().replace(" ", "_")
            variant = a.get("variant_index", 1)
            ext = a.get("format", "jpg").lower()
            filename = f"{brand_slug}_{campaign_slug}_{channel_slug}_v{variant}_{a.get('resolution', '1080x1080')}.{ext}"

            # In production, we'd download the actual image bytes here.
            # For now, write a placeholder.
            zf.writestr(filename, f"[placeholder for {a.get('full_url', 'image')}]")

            manifest_entries.append({
                "filename": filename,
                "channel": a["channel"],
                "variant": variant,
                "resolution": a.get("resolution"),
                "alignment_score": a.get("alignment_score", 0),
                "cost_cents": a.get("cost_cents", 0),
            })
            total_cost += a.get("cost_cents", 0)

        # Write manifest
        zf.writestr("manifest.json", json.dumps({
            "job_id": job_id,
            "brand": brand_slug,
            "campaign": campaign_slug,
            "assets": manifest_entries,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2))

        # Write cost summary
        zf.writestr("cost_summary.json", json.dumps({
            "total_cost_cents": total_cost,
            "asset_count": len(manifest_entries),
            "avg_cost_per_asset_cents": total_cost // max(len(manifest_entries), 1),
        }, indent=2))

    log.info("packager.done", job=job_id, assets=len(manifest_entries))
    return buf.getvalue()
