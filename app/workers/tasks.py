"""Background pipeline — in-memory store + async workers for v1.

Uses FastAPI BackgroundTasks. Migrate to Celery when needed.
"""

from __future__ import annotations

import asyncio
import random
import uuid
from datetime import datetime, timezone
from typing import Any

import structlog

log = structlog.get_logger()


# ── Helpers ─────────────────────────────────────────────────────────────────

def _id(prefix: str = "") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}" if prefix else uuid.uuid4().hex[:12]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _placeholder(seed: str, w: int = 600, h: int = 600) -> str:
    return f"https://picsum.photos/seed/{seed}/{w}/{h}"


# ── Sample brief ────────────────────────────────────────────────────────────

SAMPLE_BRIEF = """Brand: Loma Coffee Roasters
Campaign: Spring Cold Brew Launch — "Sun in a Bottle"

We're launching our new bottled cold brew on April 22. We need a multi-channel
asset pack that feels warm, sun-drenched, and editorial — think early morning
golden hour, not stock photography.

Channels and counts:
- Instagram Feed (1080x1080) — 4 variants
- Instagram Story (1080x1920) — 3 variants
- LinkedIn Post (1200x628) — 2 variants
- Web hero banner (1920x1080) — 1
- Email header (1200x400) — 1

Brand palette: muted terracotta (#C26B4A), soft cream (#F2E8D5), deep espresso
(#2A1810), and a sage accent (#A8B89E). Use Söhne for headlines and Inter for
body. Photography must feel hand-shot, never plasticky.

Copy must include "Cold brewed slow." Do not mention caffeine content,
competitors, or use any AI/tech language. Minimum 300 DPI for any print-ready
output.

The bottle must be the hero — preserve label legibility. Avoid hands obscuring
the logo. Deadline April 18 EOD."""


# ── Mock data builders (match front-end fixtures exactly) ───────────────────

def _mock_parsed_brief(text: str) -> dict:
    lower = text.lower()
    is_loma = "loma" in lower or "cold brew" in lower

    channels = [
        {"name": "Instagram Feed", "format": "JPG", "resolution": "1080x1080", "count": 4},
        {"name": "Instagram Story", "format": "JPG", "resolution": "1080x1920", "count": 3},
        {"name": "LinkedIn Post", "format": "JPG", "resolution": "1200x628", "count": 2},
        {"name": "Web hero banner", "format": "JPG", "resolution": "1920x1080", "count": 1},
        {"name": "Email header", "format": "JPG", "resolution": "1200x400", "count": 1},
    ]

    return {
        "brand_name": "Loma Coffee Roasters" if is_loma else "Northshore Outfitters",
        "campaign_name": "Spring Cold Brew Launch — Sun in a Bottle" if is_loma else "Summer Trail Edit",
        "campaign_theme": "Editorial, hand-shot, golden-hour warmth. Hero product front and center, copy understated.",
        "extracted_palette": [
            {"label": "Terracotta", "hex": "#C26B4A", "confidence": 0.94},
            {"label": "Cream", "hex": "#F2E8D5", "confidence": 0.91},
            {"label": "Espresso", "hex": "#2A1810", "confidence": 0.97},
            {"label": "Sage accent", "hex": "#A8B89E", "confidence": 0.78},
        ],
        "channels": channels,
        "constraints": [
            {"key": "min_dpi", "label": "Minimum 300 DPI for print-ready output", "value": 300,
             "source_quote": "Minimum 300 DPI for any print-ready output.", "confidence": 0.95},
            {"key": "preserve_subject_identity", "label": "Preserve product label legibility", "value": True,
             "source_quote": "The bottle must be the hero — preserve label legibility.", "confidence": 0.93},
            {"key": "banned_imagery", "label": "Avoid hands obscuring the logo", "value": ["hands_over_logo"],
             "source_quote": "Avoid hands obscuring the logo.", "confidence": 0.90},
            {"key": "banned_language", "label": "No tech/AI/competitor language, no caffeine claims",
             "value": ["ai", "tech", "competitor", "caffeine"],
             "source_quote": "Do not mention caffeine content, competitors, or use any AI/tech language.", "confidence": 0.95},
            {"key": "typography", "label": "Söhne for headlines, Inter for body",
             "value": {"display": "Söhne", "body": "Inter"},
             "source_quote": "Use Söhne for headlines and Inter for body.", "confidence": 0.88},
        ],
        "must_include": ["Cold brewed slow.", "Bottle as hero"],
        "must_exclude": ["Caffeine claims", "Competitor mentions", "AI/tech language"],
        "tone_inferred": ["editorial", "warm", "hand-shot", "understated"],
        "deadline": "2026-04-18T23:59:00Z" if is_loma else None,
        "ambiguities": [
            "Brief mentions 'Söhne' but no licensed source provided — substituting Inter Display as fallback.",
            "Sage accent confidence is moderate (0.78) — verify before final approval.",
        ],
    }


def _mock_plan(parsed: dict) -> dict:
    tasks = []
    i = 0
    for ch in parsed.get("channels", []):
        for v in range(1, ch.get("count", 1) + 1):
            i += 1
            tasks.append({
                "task_id": f"task_{i:03d}",
                "channel": ch["name"],
                "format": ch.get("format", "JPG"),
                "variant_index": v,
                "tool_chain": [
                    {"step": 1, "tool_name": "remove-bg-v2", "operation": "Isolate hero subject",
                     "why": "Brief requires hero subject to remain unobstructed across all variants.",
                     "estimated_cost_cents": 2},
                    {"step": 2, "tool_name": "flux-pro-1.1", "operation": "Generate scene background",
                     "why": "Editorial golden-hour aesthetic with brand palette adherence.",
                     "estimated_cost_cents": 6},
                    {"step": 3, "tool_name": "compose+upscale-4x",
                     "operation": f"Composite + upscale to {ch.get('resolution', '1080x1080')}",
                     "why": f"Target resolution {ch.get('resolution', '1080x1080')} requires upscale.",
                     "estimated_cost_cents": 3},
                    {"step": 4, "tool_name": "brand-qa-v3", "operation": "Score against brand guidelines",
                     "why": "Validates palette match, tone, copy compliance, and constraint adherence.",
                     "estimated_cost_cents": 1},
                ],
            })

    total = len(tasks)
    return {
        "total_assets": total,
        "estimated_cost_cents": total * 12,
        "estimated_duration_seconds": total * 18,
        "tasks": tasks,
        "unmet_constraints": [],
    }


def _mock_asset(job_id: str, task: dict) -> dict:
    score = 70 + random.randint(0, 28)
    seed = f"{job_id}-{task['task_id']}"
    ch = task["channel"]

    if "Story" in ch:
        w, h = 540, 960
    elif "Banner" in ch or "Web hero" in ch:
        w, h = 960, 540
    elif "LinkedIn" in ch:
        w, h = 800, 418
    elif "Email" in ch:
        w, h = 800, 267
    else:
        w, h = 600, 600

    return {
        "id": _id("a"),
        "job_id": job_id,
        "channel": ch,
        "format": task.get("format", "JPG"),
        "resolution": f"{w * 2}x{h * 2}",
        "thumbnail_url": _placeholder(seed, w, h),
        "full_url": _placeholder(seed, w * 2, h * 2),
        "alignment_score": score,
        "alignment_breakdown": {
            "tone": min(100, max(0, score + random.randint(-5, 5))),
            "palette": min(100, max(0, score + random.randint(-5, 5))),
            "composition": min(100, max(0, score + random.randint(-5, 5))),
            "copy_compliance": min(100, max(0, score + random.randint(-5, 5))),
        },
        "source_tools": [s["tool_name"] for s in task.get("tool_chain", [])],
        "prompt": f"Editorial product photograph for {ch}, variant {task.get('variant_index', 1)}.",
        "parameters": {"seed": random.randint(0, 10**9), "guidance": 4.5, "steps": 28,
                       "negative": "AI-looking, plasticky, hand over logo, low-contrast"},
        "generation_time_ms": 14000 + random.randint(0, 9000),
        "cost_cents": sum(s.get("estimated_cost_cents", 0) for s in task.get("tool_chain", [])),
        "status": "pending",
        "created_at": _now(),
    }


def _seed_logs(job_id: str) -> list[dict]:
    tools = ["brief-parser", "router", "remove-bg-v2", "flux-pro-1.1", "brand-qa-v3"]
    msgs = [
        "Parsed 5 channels, 11 variants",
        "Routed tasks to Flux Pro pipeline",
        "Subject isolation complete",
        "Generated background variant",
        "Brand alignment scored",
    ]
    return [
        {"id": _id("log"), "ts": _now(), "tool": t, "message": f"{m} ({job_id})",
         "level": "success" if i == len(tools) - 1 else "info"}
        for i, (t, m) in enumerate(zip(tools, msgs))
    ]


# ── In-memory store ─────────────────────────────────────────────────────────

class Store:
    """In-memory data store — replaces DB for v1."""

    def __init__(self):
        self.jobs: dict[str, dict[str, Any]] = {}
        self.uploads: dict[str, dict[str, Any]] = {}
        self.brands: dict[str, dict[str, Any]] = {}
        self._seed()

    def _seed(self):
        """Seed with demo data matching the front-end fixtures."""
        # Seed brand
        self.brands["brand_loma"] = {
            "id": "brand_loma",
            "name": "Loma Coffee Roasters",
            "logo_url": None,
            "dominant_palette": [
                {"hex": "#C26B4A", "weight": 0.34},
                {"hex": "#F2E8D5", "weight": 0.27},
                {"hex": "#2A1810", "weight": 0.22},
                {"hex": "#A8B89E", "weight": 0.11},
                {"hex": "#8B5E3C", "weight": 0.06},
            ],
            "tone_keywords": [
                {"keyword": "editorial", "count": 7},
                {"keyword": "warm", "count": 6},
                {"keyword": "hand-shot", "count": 4},
                {"keyword": "understated", "count": 3},
                {"keyword": "golden-hour", "count": 3},
            ],
            "campaigns_count": 3,
            "jobs_count": 4,
            "last_seen_at": _now(),
            "past_job_ids": ["job_demo01"],
        }

        # Seed hero uploads
        self.uploads["up_hero_loma"] = {
            "id": "up_hero_loma",
            "url": _placeholder("loma-hero", 1200, 1200),
            "filename": "loma-hero.jpg",
            "width": 4032, "height": 4032, "dpi": 300,
            "size_bytes": 3_812_440, "mime_type": "image/jpeg",
        }
        self.uploads["up_hero_north"] = {
            "id": "up_hero_north",
            "url": _placeholder("northshore-hero", 1200, 1200),
            "filename": "northshore-hero.jpg",
            "width": 4032, "height": 4032, "dpi": 300,
            "size_bytes": 2_500_000, "mime_type": "image/jpeg",
        }

        # Build seed jobs
        self._seed_finished_job()
        self._seed_awaiting_job()

    def _seed_finished_job(self):
        job_id = "job_demo01"
        parsed = _mock_parsed_brief(SAMPLE_BRIEF)
        plan = _mock_plan(parsed)

        assets = []
        for task in plan["tasks"]:
            asset = _mock_asset(job_id, task)
            asset["status"] = "approved" if asset["alignment_score"] >= 85 else "pending"
            assets.append(asset)

        approved = sum(1 for a in assets if a["status"] == "approved")

        self.jobs[job_id] = {
            "id": job_id,
            "status": "review",
            "brand_id": "brand_loma",
            "brand_name": "Loma Coffee Roasters",
            "campaign_name": "Spring Cold Brew Launch — Sun in a Bottle",
            "total_assets": len(assets),
            "completed_count": len(assets),
            "approved_count": approved,
            "total_cost_cents": sum(a["cost_cents"] for a in assets),
            "thumbnails": [a["thumbnail_url"] for a in assets[:4]],
            "hero_image": self.uploads["up_hero_loma"],
            "brief_text": SAMPLE_BRIEF,
            "brief_file": None,
            "parsed_brief": parsed,
            "plan": plan,
            "assets": assets,
            "logs": _seed_logs(job_id),
            "created_at": _now(),
            "updated_at": _now(),
        }

    def _seed_awaiting_job(self):
        job_id = "job_demo02"
        brief_text = "Brand: Northshore Outfitters\nCampaign: Summer Trail Edit\nNeed Instagram + LinkedIn posts for the new merino base layer."

        parsed = _mock_parsed_brief(brief_text)
        plan = _mock_plan(parsed)

        self.jobs[job_id] = {
            "id": job_id,
            "status": "awaiting_approval",
            "brand_id": None,
            "brand_name": "Northshore Outfitters",
            "campaign_name": "Summer Trail Edit",
            "total_assets": plan["total_assets"],
            "completed_count": 0,
            "approved_count": 0,
            "total_cost_cents": 0,
            "thumbnails": [],
            "hero_image": self.uploads["up_hero_north"],
            "brief_text": brief_text,
            "brief_file": None,
            "parsed_brief": parsed,
            "plan": plan,
            "assets": [],
            "logs": [{
                "id": _id("log"), "ts": _now(), "tool": "brief-parser",
                "message": f"Parsing complete — {plan['total_assets']} tasks queued, awaiting approval.",
                "level": "success",
            }],
            "created_at": _now(),
            "updated_at": _now(),
        }


# Singleton
store = Store()


# ── Background pipeline workers ────────────────────────────────────────────

def _push_log(job: dict, tool: str, message: str, level: str = "info"):
    job["logs"].append({"id": _id("log"), "ts": _now(), "tool": tool, "message": message, "level": level})
    job["updated_at"] = _now()


async def run_parsing_pipeline(job_id: str):
    """Background: parse brief → build plan → set awaiting_approval."""
    job = store.jobs.get(job_id)
    if not job:
        return

    _push_log(job, "brief-parser", "Reading brief...")
    await asyncio.sleep(0.9)
    _push_log(job, "brief-parser", "Identifying brand and campaign...")
    await asyncio.sleep(0.7)
    _push_log(job, "brief-parser", "Extracting palette and typography...")
    await asyncio.sleep(0.7)
    _push_log(job, "brief-parser", "Mapping channels to tool chains...")
    await asyncio.sleep(0.9)

    parsed = _mock_parsed_brief(job.get("brief_text", ""))
    plan = _mock_plan(parsed)

    job["parsed_brief"] = parsed
    job["plan"] = plan
    job["brand_name"] = parsed["brand_name"]
    job["campaign_name"] = parsed["campaign_name"]
    job["total_assets"] = plan["total_assets"]
    job["status"] = "awaiting_approval"

    _push_log(job, "brief-parser",
              f"Plan ready — {plan['total_assets']} tasks, est ${plan['estimated_cost_cents'] / 100:.2f} USD",
              "success")


async def run_generation_pipeline(job_id: str):
    """Background: generate assets for all tasks in the plan."""
    job = store.jobs.get(job_id)
    if not job or not job.get("plan"):
        return

    job["status"] = "generating"
    tasks = job["plan"]["tasks"]
    _push_log(job, "router", f"Dispatching {len(tasks)} tasks")

    for task in tasks:
        await asyncio.sleep(1.1)
        asset = _mock_asset(job_id, task)
        job["assets"].append(asset)
        job["completed_count"] = len(job["assets"])
        job["total_cost_cents"] += asset["cost_cents"]
        job["thumbnails"] = [a["thumbnail_url"] for a in job["assets"][:4]]

        score = asset["alignment_score"]
        level = "success" if score >= 85 else ("info" if score >= 70 else "warn")
        _push_log(job, "brand-qa-v3",
                  f"{task['channel']} v{task['variant_index']} → score {score}", level)

    job["status"] = "review"
    _push_log(job, "orchestrator", "All assets generated, awaiting review", "success")
