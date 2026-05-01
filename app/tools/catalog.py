"""Tool catalog — source of truth for routing. Adding a new tool = adding a row + an adapter."""

from __future__ import annotations

from app.schemas.tool import ToolCapability

CATALOG: list[ToolCapability] = [
    # Photoroom — background removal
    ToolCapability(
        tool_name="photoroom", operation="remove_background",
        max_output_resolution_px=(4096, 4096), max_output_dpi=300,
        supports_aspect_ratios=["any"], preserves_subject_identity="yes",
        text_rendering_quality="none", supports_palette_constraint=False,
        supports_inpaint=False, supports_upscale=False,
        commercial_license_ok=True, avg_cost_cents=10, avg_latency_ms=3000,
        cannot_satisfy=[],
    ),
    # Photoroom — background replacement
    ToolCapability(
        tool_name="photoroom", operation="replace_background",
        max_output_resolution_px=(4096, 4096), max_output_dpi=300,
        supports_aspect_ratios=["any"], preserves_subject_identity="yes",
        text_rendering_quality="none", supports_palette_constraint=False,
        supports_inpaint=False, supports_upscale=False,
        commercial_license_ok=True, avg_cost_cents=12, avg_latency_ms=4000,
        cannot_satisfy=[],
    ),
    # Bannerbear — template rendering
    ToolCapability(
        tool_name="bannerbear", operation="render_template",
        max_output_resolution_px=(2048, 2048), max_output_dpi=150,
        supports_aspect_ratios=["1:1", "9:16", "1.91:1", "16:9", "4:1"],
        preserves_subject_identity="yes", text_rendering_quality="high",
        supports_palette_constraint=True, supports_inpaint=False,
        supports_upscale=False, commercial_license_ok=True,
        avg_cost_cents=5, avg_latency_ms=2000,
        cannot_satisfy=["min_dpi_above_150", "non_template_creative"],
    ),
    # Ideogram — generation
    ToolCapability(
        tool_name="ideogram", operation="generate",
        max_output_resolution_px=(2048, 2048), max_output_dpi=300,
        supports_aspect_ratios=["1:1", "9:16", "1.91:1", "16:9", "3:2", "2:3"],
        preserves_subject_identity="no", text_rendering_quality="medium",
        supports_palette_constraint=True, supports_inpaint=False,
        supports_upscale=False, commercial_license_ok=True,
        avg_cost_cents=8, avg_latency_ms=15000,
        cannot_satisfy=["preserve_subject_identity_strict"],
    ),
    # Ideogram — remix (image-to-image)
    ToolCapability(
        tool_name="ideogram", operation="remix",
        max_output_resolution_px=(2048, 2048), max_output_dpi=300,
        supports_aspect_ratios=["1:1", "9:16", "1.91:1", "16:9", "3:2", "2:3"],
        preserves_subject_identity="partial", text_rendering_quality="medium",
        supports_palette_constraint=True, supports_inpaint=False,
        supports_upscale=False, commercial_license_ok=True,
        avg_cost_cents=10, avg_latency_ms=18000,
        cannot_satisfy=["preserve_subject_identity_strict"],
    ),
    # Mock Magnific — upscale
    ToolCapability(
        tool_name="mock_magnific", operation="upscale",
        max_output_resolution_px=(8192, 8192), max_output_dpi=600,
        supports_aspect_ratios=["any"], preserves_subject_identity="yes",
        text_rendering_quality="high", supports_palette_constraint=False,
        supports_inpaint=False, supports_upscale=True,
        commercial_license_ok=True, avg_cost_cents=20, avg_latency_ms=8000,
        cannot_satisfy=[],
    ),
    # Mock Flux — alternative generation
    ToolCapability(
        tool_name="mock_flux", operation="generate",
        max_output_resolution_px=(2048, 2048), max_output_dpi=300,
        supports_aspect_ratios=["any"], preserves_subject_identity="partial",
        text_rendering_quality="low", supports_palette_constraint=True,
        supports_inpaint=True, supports_upscale=False,
        commercial_license_ok=True, avg_cost_cents=6, avg_latency_ms=12000,
        cannot_satisfy=[],
    ),
]


def get_catalog() -> list[ToolCapability]:
    return CATALOG
