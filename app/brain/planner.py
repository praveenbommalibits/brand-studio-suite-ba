"""Planner — converts a ParsedBrief into a list of Tasks."""

from __future__ import annotations

import structlog

from app.schemas.brief import ParsedBrief
from app.schemas.plan import Task, ToolChainStep

log = structlog.get_logger()


def build_tasks(parsed: ParsedBrief) -> list[Task]:
    """Generate one Task per channel × variant from the parsed brief."""
    tasks: list[Task] = []
    idx = 0

    for ch in parsed.channels:
        count = ch.count or ch.variant_count or 1
        w, h = ch.target_resolution_px or (1080, 1080)

        for v in range(1, count + 1):
            idx += 1
            task_id = f"task_{idx:03d}"

            # Determine what transformations this task needs
            needs: list[str] = []
            needs.append("bg_swap")       # always need scene generation
            if w > 2048 or h > 2048:
                needs.append("upscale")
            needs.append("qa_score")      # always QA at the end

            # Check for text overlay needs
            if parsed.must_include:
                needs.insert(-1, "text_overlay")

            # Build a placeholder tool chain — router will fill real tools
            chain = [
                ToolChainStep(
                    step=1, tool_name="remove-bg-v2",
                    operation="Isolate hero subject",
                    why="Brief requires hero subject to remain unobstructed across all variants.",
                    estimated_cost_cents=2,
                ),
                ToolChainStep(
                    step=2, tool_name="flux-pro-1.1",
                    operation="Generate scene background",
                    why="Editorial golden-hour aesthetic with brand palette adherence.",
                    estimated_cost_cents=6,
                ),
                ToolChainStep(
                    step=3, tool_name="compose+upscale-4x",
                    operation=f"Composite + upscale to {w}x{h}",
                    why=f"Target resolution {w}x{h} requires upscale from generation base.",
                    estimated_cost_cents=3,
                ),
                ToolChainStep(
                    step=4, tool_name="brand-qa-v3",
                    operation="Score against brand guidelines",
                    why="Validates palette match, tone, copy compliance, and constraint adherence.",
                    estimated_cost_cents=1,
                ),
            ]

            # Color directive from palette
            color_directive = None
            if parsed.extracted_palette:
                hexes = ", ".join(c.hex for c in parsed.extracted_palette[:4])
                color_directive = f"Use palette: {hexes}"

            tasks.append(Task(
                task_id=task_id,
                channel=ch.name,
                format=ch.format or "JPG",
                resolution=(w, h),
                target_dpi=ch.target_dpi,
                variant_index=v,
                color_directive=color_directive,
                needs=needs,
                tool_chain=chain,
            ))

    log.info("planner.built", task_count=len(tasks))
    return tasks
