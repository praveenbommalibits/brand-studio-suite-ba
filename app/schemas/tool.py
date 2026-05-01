from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ToolCapability(BaseModel):
    tool_name: str
    operation: str

    max_output_resolution_px: tuple[int, int] = (2048, 2048)
    max_output_dpi: int = 300
    supports_aspect_ratios: list[str] = ["any"]
    preserves_subject_identity: Literal["no", "partial", "yes"] = "no"
    text_rendering_quality: Literal["none", "low", "medium", "high"] = "none"
    supports_palette_constraint: bool = False
    supports_inpaint: bool = False
    supports_upscale: bool = False
    commercial_license_ok: bool = True
    avg_cost_cents: int = 10
    avg_latency_ms: int = 5000
    cannot_satisfy: list[str] = []
