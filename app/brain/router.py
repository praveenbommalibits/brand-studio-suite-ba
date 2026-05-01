"""Capability router — picks the best tool chain for each task based on the catalog."""

from __future__ import annotations

import structlog

from app.schemas.brief import BriefConstraint
from app.schemas.plan import Task, ToolChainStep
from app.schemas.tool import ToolCapability

log = structlog.get_logger()

# Operation mapping: need → catalog operation
NEED_TO_OP: dict[str, str] = {
    "bg_swap": "replace_background",
    "remove_bg": "remove_background",
    "recompose": "generate",
    "text_overlay": "render_template",
    "upscale": "upscale",
    "qa_score": "qa_score",
    "generate": "generate",
    "remix": "remix",
}


def route_task(
    task: Task,
    catalog: list[ToolCapability],
    constraints: list[BriefConstraint],
) -> tuple[list[ToolChainStep], list[str]]:
    """Route a single task through the catalog. Returns (tool_chain, unmet_reasons)."""
    chain: list[ToolChainStep] = []
    unmet: list[str] = []
    step = 0

    # Extract constraint flags
    constraint_keys = {c.key for c in constraints}
    needs_commercial = "commercial_license_required" in constraint_keys
    needs_identity = "preserve_subject_identity" in constraint_keys

    min_dpi = 72
    for c in constraints:
        if c.key == "min_dpi" and isinstance(c.value, (int, float)):
            min_dpi = int(c.value)

    # Step 1: Always remove background first
    step += 1
    bg_tool = _pick_best(catalog, "remove_background", task, needs_commercial, needs_identity, min_dpi)
    if bg_tool:
        chain.append(ToolChainStep(
            step=step, tool_name=bg_tool.tool_name, operation="Isolate hero subject",
            why=f"{bg_tool.tool_name} selected for background removal — preserves subject identity: {bg_tool.preserves_subject_identity}.",
            estimated_cost_cents=bg_tool.avg_cost_cents,
        ))
    else:
        chain.append(ToolChainStep(
            step=step, tool_name="remove-bg-v2", operation="Isolate hero subject",
            why="Default background removal tool.", estimated_cost_cents=2,
        ))

    # Step 2: Generate scene / background
    step += 1
    gen_op = "remix" if needs_identity else "generate"
    gen_tool = _pick_best(catalog, gen_op, task, needs_commercial, needs_identity, min_dpi)
    if not gen_tool:
        gen_tool = _pick_best(catalog, "generate", task, needs_commercial, False, min_dpi)
    if gen_tool:
        chain.append(ToolChainStep(
            step=step, tool_name=gen_tool.tool_name, operation="Generate scene background",
            why=f"{gen_tool.tool_name} selected — supports palette constraint: {gen_tool.supports_palette_constraint}, DPI: {gen_tool.max_output_dpi}.",
            estimated_cost_cents=gen_tool.avg_cost_cents,
        ))
    else:
        unmet.append(f"No generation tool satisfies constraints for {task.channel}")
        chain.append(ToolChainStep(
            step=step, tool_name="flux-pro-1.1", operation="Generate scene background",
            why="Fallback generation tool.", estimated_cost_cents=6,
        ))

    # Step 3: Upscale if needed
    w, h = task.resolution
    if w > 2048 or h > 2048 or "upscale" in task.needs:
        step += 1
        up_tool = _pick_best(catalog, "upscale", task, needs_commercial, True, min_dpi)
        if up_tool:
            chain.append(ToolChainStep(
                step=step, tool_name=up_tool.tool_name,
                operation=f"Upscale to {w}x{h}",
                why=f"{up_tool.tool_name} selected — max output {up_tool.max_output_resolution_px[0]}x{up_tool.max_output_resolution_px[1]}.",
                estimated_cost_cents=up_tool.avg_cost_cents,
            ))
        else:
            chain.append(ToolChainStep(
                step=step, tool_name="compose+upscale-4x",
                operation=f"Composite + upscale to {w}x{h}",
                why="Default upscale.", estimated_cost_cents=3,
            ))

    # Step 4: Always QA
    step += 1
    chain.append(ToolChainStep(
        step=step, tool_name="brand-qa-v3", operation="Score against brand guidelines",
        why="Validates palette match, tone, copy compliance, and constraint adherence.",
        estimated_cost_cents=1,
    ))

    return chain, unmet


def _pick_best(
    catalog: list[ToolCapability],
    operation: str,
    task: Task,
    needs_commercial: bool,
    needs_identity: bool,
    min_dpi: int,
) -> ToolCapability | None:
    """Pick the best tool from catalog for a given operation, respecting constraints."""
    candidates = [t for t in catalog if t.operation == operation]

    # Filter by hard constraints
    filtered = []
    for t in candidates:
        if needs_commercial and not t.commercial_license_ok:
            continue
        if needs_identity and t.preserves_subject_identity == "no":
            continue
        if t.max_output_dpi < min_dpi:
            continue
        # Check aspect ratio
        w, h = task.resolution
        ar = _aspect_ratio_str(w, h)
        if "any" not in t.supports_aspect_ratios and ar not in t.supports_aspect_ratios:
            continue
        filtered.append(t)

    if not filtered:
        return None

    # Score: lower cost + lower latency = better
    filtered.sort(key=lambda t: (t.avg_cost_cents, t.avg_latency_ms))
    return filtered[0]


def _aspect_ratio_str(w: int, h: int) -> str:
    from math import gcd
    g = gcd(w, h)
    return f"{w // g}:{h // g}"
