"""Photoroom API adapter — remove_background, replace_background, expand."""

from __future__ import annotations

import time
from typing import Any

import httpx
import structlog

from app.config import get_settings
from app.tools.base import ToolAdapter, ToolResult

log = structlog.get_logger()


class PhotoroomAdapter(ToolAdapter):
    name = "photoroom"
    BASE_URL = "https://image-api.photoroom.com/v2/edit"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        if not settings.photoroom_api_key:
            raise RuntimeError("PHOTOROOM_API_KEY not set")

        start = time.monotonic()
        headers = {"x-api-key": settings.photoroom_api_key}

        async with httpx.AsyncClient(timeout=30) as client:
            files = {}
            if input_image:
                files["imageFile"] = ("image.png", input_image, "image/png")

            data: dict[str, str] = {}
            if operation == "remove_background":
                data["outputSize"] = "original"
            elif operation == "replace_background":
                data["background.prompt"] = params.get("prompt", "studio background")
            elif operation == "expand":
                data["padding"] = params.get("padding", "20%")

            resp = await client.post(self.BASE_URL, headers=headers, files=files, data=data)
            resp.raise_for_status()

        latency = int((time.monotonic() - start) * 1000)
        log.info("photoroom.done", operation=operation, latency_ms=latency)

        return ToolResult(
            image_bytes=resp.content,
            cost_cents=10 if operation == "remove_background" else 12,
            latency_ms=latency,
        )
