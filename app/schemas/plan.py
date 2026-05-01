from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ToolChainStep(BaseModel):
    step: int
    tool_name: str
    operation: str
    why: str
    parameters: dict[str, Any] = {}
    estimated_cost_cents: int = 0


class Task(BaseModel):
    task_id: str
    channel: str
    format: str
    resolution: tuple[int, int] = (1080, 1080)
    target_dpi: int | None = None
    variant_index: int = 1
    color_directive: str | None = None
    background_directive: str | None = None
    overlay_copy: dict[str, Any] | None = None
    needs: list[str] = []
    tool_chain: list[ToolChainStep] = []


class UnmetConstraint(BaseModel):
    constraint_key: str
    reason: str
    affected_tasks: list[str] = []


class GenerationPlan(BaseModel):
    total_assets: int
    estimated_cost_cents: int
    estimated_duration_seconds: int
    tasks: list[Task]
    unmet_constraints: list[UnmetConstraint] = []
