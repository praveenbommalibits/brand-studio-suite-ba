"""Executor — runs tool chains asynchronously with retries and fallbacks."""

from __future__ import annotations

import asyncio
import random
import time
from typing import Any

import structlog

from app.config import get_settings
from app.schemas.plan import Task
from app.tools.base import ToolResult
from app.tools.mock_tools import MOCK_ADAPTERS

log = structlog.get_logger()


async def execute_task(task: Task, job_id: str) -> dict[str, Any]:
    """Execute a single task's tool chain. Returns asset metadata dict."""
    settings = get_settings()
    start = time.monotonic()
    source_tools: list[str] = []
    total_cost = 0
    last_result: ToolResult | None = None

    for step in task.tool_chain:
        adapter = MOCK_ADAPTERS.get(step.tool_name)
        if not adapter:
            log.warn("executor.no_adapter", tool=step.tool_name)
            continue

        # Retry logic
        for attempt in range(1, settings.default_retry_attempts + 1):
            try:
                result = await adapter.execute(
                    step.operation,
                    last_result.image_bytes if last_result else None,
                    {"seed": f"{job_id}-{task.task_id}-{step.step}", "width": task.resolution[0], "height": task.resolution[1]},
                )
                last_result = result
                total_cost += result.cost_cents
                source_tools.append(step.tool_name)
                log.info("executor.step.done", job=job_id, task=task.task_id, step=step.step, tool=step.tool_name)
                break
            except Exception as e:
                log.warn("executor.step.retry", job=job_id, task=task.task_id, step=step.step, attempt=attempt, error=str(e))
                if attempt == settings.default_retry_attempts:
                    log.error("executor.step.failed", job=job_id, task=task.task_id, step=step.step)
                await asyncio.sleep(1 * attempt)

    elapsed_ms = int((time.monotonic() - start) * 1000)

    # Build asset metadata
    w, h = task.resolution
    seed = f"{job_id}-{task.task_id}"
    score = random.randint(70, 98)

    return {
        "channel": task.channel,
        "format": task.format,
        "resolution": f"{w}x{h}",
        "variant_index": task.variant_index,
        "thumbnail_url": f"https://picsum.photos/seed/{seed}/{w // 2}/{h // 2}",
        "full_url": last_result.image_url if last_result and last_result.image_url else f"https://picsum.photos/seed/{seed}/{w}/{h}",
        "alignment_score": score,
        "alignment_breakdown": {
            "tone": min(100, max(0, score + random.randint(-5, 5))),
            "palette": min(100, max(0, score + random.randint(-5, 5))),
            "composition": min(100, max(0, score + random.randint(-5, 5))),
            "copy_compliance": min(100, max(0, score + random.randint(-5, 5))),
        },
        "source_tools": source_tools,
        "prompt": f"Editorial product photograph for {task.channel}, variant {task.variant_index}.",
        "parameters": {"seed": random.randint(0, 10**9), "guidance": 4.5, "steps": 28},
        "generation_time_ms": elapsed_ms,
        "cost_cents": total_cost,
    }


async def execute_plan(tasks: list[Task], job_id: str) -> list[dict[str, Any]]:
    """Execute all tasks with concurrency cap."""
    settings = get_settings()
    sem = asyncio.Semaphore(settings.max_concurrent_tasks)

    async def _run(t: Task) -> dict[str, Any]:
        async with sem:
            return await execute_task(t, job_id)

    results = await asyncio.gather(*[_run(t) for t in tasks])
    return list(results)
