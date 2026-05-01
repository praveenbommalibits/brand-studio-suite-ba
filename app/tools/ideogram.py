"""Ideogram API adapter — generate, remix, edit."""

from __future__ import annotations

import time
from typing import Any

import httpx
import structlog

from app.config import get_settings
from app.tools.base import ToolAdapter, ToolResult

log = structlog.get_logger()


class IdeogramAdapter(ToolAdapter):
    name = "ideogram"
    BASE_URL = "https://api.ideogram.ai/v1"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        if not settings.ideogram_api_key:
            raise RuntimeError("IDEOGRAM_API_KEY not set")

        start = time.monotonic()
        headers = {"Api-Key": settings.ideogram_api_key}

        prompt = params.get("prompt", "product photograph, editorial style")
        aspect = params.get("aspect_ratio", "ASPECT_1_1")
        model = "V_3"

        async with httpx.AsyncClient(timeout=60) as client:
            if operation == "generate":
                resp = await client.post(
                    f"{self.BASE_URL}/ideogram-v3/generate",
                    headers=headers,
                    json={
                        "image_request": {
                            "prompt": prompt,
                            "aspect_ratio": aspect,
                            "model": model,
                        }
                    },
                )
            elif operation == "remix":
                files = {}
                if input_image:
                    files["image_file"] = ("image.png", input_image, "image/png")
                resp = await client.post(
                    f"{self.BASE_URL}/remix",
                    headers=headers,
                    data={"prompt": prompt, "model": model},
                    files=files,
                )
            else:
                raise ValueError(f"Unknown Ideogram operation: {operation}")

            resp.raise_for_status()
            data = resp.json()

        image_url = data.get("data", [{}])[0].get("url", "")
        latency = int((time.monotonic() - start) * 1000)
        log.info("ideogram.done", operation=operation, latency_ms=latency)

        # Download image bytes
        image_bytes = None
        if image_url:
            async with httpx.AsyncClient() as dl:
                img_resp = await dl.get(image_url)
                image_bytes = img_resp.content

        return ToolResult(
            image_bytes=image_bytes, image_url=image_url,
            cost_cents=8 if operation == "generate" else 10,
            latency_ms=latency,
        )
