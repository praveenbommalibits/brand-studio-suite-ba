"""Bannerbear API adapter — template-based rendering."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
import structlog

from app.config import get_settings
from app.tools.base import ToolAdapter, ToolResult

log = structlog.get_logger()

# Channel → env var mapping for template IDs
TEMPLATE_MAP = {
    "Instagram Feed": "bannerbear_template_ig_feed",
    "Instagram Story": "bannerbear_template_ig_story",
    "LinkedIn Post": "bannerbear_template_linkedin",
}


class BannerbearAdapter(ToolAdapter):
    name = "bannerbear"
    BASE_URL = "https://api.bannerbear.com/v2"

    async def execute(self, operation: str, input_image: bytes | None, params: dict[str, Any]) -> ToolResult:
        settings = get_settings()
        if not settings.bannerbear_api_key:
            raise RuntimeError("BANNERBEAR_API_KEY not set")

        start = time.monotonic()
        headers = {"Authorization": f"Bearer {settings.bannerbear_api_key}"}

        channel = params.get("channel", "Instagram Feed")
        template_attr = TEMPLATE_MAP.get(channel, "bannerbear_template_ig_feed")
        template_id = getattr(settings, template_attr, "")
        if not template_id:
            raise RuntimeError(f"No Bannerbear template configured for {channel}")

        # Build modifications
        modifications = []
        if params.get("hero_url"):
            modifications.append({"name": "hero_image", "image_url": params["hero_url"]})
        if params.get("headline"):
            modifications.append({"name": "headline", "text": params["headline"]})
        if params.get("palette_hex"):
            modifications.append({"name": "bg_color", "color": params["palette_hex"]})

        async with httpx.AsyncClient(timeout=60) as client:
            # Create image
            resp = await client.post(
                f"{self.BASE_URL}/images",
                headers=headers,
                json={"template": template_id, "modifications": modifications},
            )
            resp.raise_for_status()
            data = resp.json()

            # Poll until complete
            uid = data["uid"]
            for _ in range(30):
                await asyncio.sleep(2)
                poll = await client.get(f"{self.BASE_URL}/images/{uid}", headers=headers)
                poll.raise_for_status()
                poll_data = poll.json()
                if poll_data.get("status") == "completed":
                    image_url = poll_data["image_url"]
                    # Download the image
                    img_resp = await client.get(image_url)
                    latency = int((time.monotonic() - start) * 1000)
                    log.info("bannerbear.done", latency_ms=latency)
                    return ToolResult(
                        image_bytes=img_resp.content, image_url=image_url,
                        cost_cents=5, latency_ms=latency,
                    )

        raise RuntimeError("Bannerbear render timed out")
