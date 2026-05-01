"""Mock tool adapters — return placeholder images with realistic latency and cost."""

from __future__ import annotations

import asyncio
import random
from typing import Any

import structlog

from app.tools.base import ToolAdapter, ToolResult

log = structlog.get_logger()


def _placeholder_url(seed: str, w: int = 600, h: int = 600) -> str:
    return f"https://picsum.photos/seed/{seed}/{w}/{h}"


class MockMagnific(ToolAdapter):
    name = "mock_magnific"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(random.uniform(1.0, 3.0))
        seed = params.get("seed", "upscale")
        w = params.get("width", 2048)
        h = params.get("height", 2048)
        log.info("mock_magnific.done", operation=operation)
        return ToolResult(
            image_url=_placeholder_url(f"magnific-{seed}", w, h),
            cost_cents=20, latency_ms=random.randint(6000, 10000),
            metadata={"upscale_factor": 4},
        )


class MockFlux(ToolAdapter):
    name = "mock_flux"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(random.uniform(1.5, 3.0))
        seed = params.get("seed", "flux")
        log.info("mock_flux.done", operation=operation)
        return ToolResult(
            image_url=_placeholder_url(f"flux-{seed}", 1024, 1024),
            cost_cents=6, latency_ms=random.randint(10000, 15000),
            metadata={"model": "flux-pro-1.1", "steps": 28},
        )


class MockRecraft(ToolAdapter):
    name = "mock_recraft"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(random.uniform(1.0, 2.0))
        seed = params.get("seed", "recraft")
        log.info("mock_recraft.done", operation=operation)
        return ToolResult(
            image_url=_placeholder_url(f"recraft-{seed}", 1024, 1024),
            cost_cents=5, latency_ms=random.randint(4000, 8000),
            metadata={"palette_applied": True},
        )


class MockRemoveBg(ToolAdapter):
    name = "mock_remove_bg"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(random.uniform(0.5, 1.5))
        seed = params.get("seed", "rmbg")
        log.info("mock_remove_bg.done", operation=operation)
        return ToolResult(
            image_url=_placeholder_url(f"rmbg-{seed}", 1024, 1024),
            cost_cents=2, latency_ms=random.randint(1000, 3000),
        )


class MockBrandQA(ToolAdapter):
    name = "mock_brand_qa"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(random.uniform(0.3, 0.8))
        score = random.randint(70, 98)
        log.info("mock_brand_qa.done", score=score)
        return ToolResult(
            cost_cents=1, latency_ms=random.randint(500, 1500),
            metadata={
                "overall_score": score,
                "tone_score": score + random.randint(-5, 5),
                "palette_match": score + random.randint(-5, 5),
                "composition": score + random.randint(-5, 5),
                "copy_compliance": score + random.randint(-5, 5),
            },
        )


# Registry for mock adapters
MOCK_ADAPTERS: dict[str, ToolAdapter] = {
    "mock_magnific": MockMagnific(),
    "mock_flux": MockFlux(),
    "mock_recraft": MockRecraft(),
    "mock_remove_bg": MockRemoveBg(),
    "mock_brand_qa": MockBrandQA(),
    # Alias real tool names to mocks
    "photoroom": MockRemoveBg(),
    "bannerbear": MockFlux(),
    "ideogram": MockFlux(),
    "remove-bg-v2": MockRemoveBg(),
    "flux-pro-1.1": MockFlux(),
    "compose+upscale-4x": MockMagnific(),
    "brand-qa-v3": MockBrandQA(),
}
