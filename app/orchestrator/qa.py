"""Brand QA — scores generated assets against the brief using Claude vision or mock."""

from __future__ import annotations

import json
import random
import re

import structlog

from app.config import get_settings

log = structlog.get_logger()


class QAResult:
    def __init__(self, overall_score: int, breakdown: dict, issues: list[str], recommendation: str):
        self.overall_score = overall_score
        self.breakdown = breakdown
        self.issues = issues
        self.recommendation = recommendation


async def score_asset(asset_url: str, parsed_brief: dict) -> QAResult:
    """Score an asset against the brief. Uses Claude vision if available, else mock."""
    settings = get_settings()

    if settings.anthropic_api_key and not settings.use_mocks:
        return await _score_with_claude(asset_url, parsed_brief, settings.anthropic_api_key)

    return _score_mock()


async def _score_with_claude(asset_url: str, parsed_brief: dict, api_key: str) -> QAResult:
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=api_key)

    prompt = f"""Score this generated brand asset against the original brief.

Brief summary:
{json.dumps(parsed_brief, indent=2)[:2000]}

Return ONLY valid JSON:
{{
  "tone_score": 0-100,
  "palette_match": 0-100,
  "composition": 0-100,
  "copy_compliance": 0-100,
  "overall_score": 0-100,
  "issues": ["string"],
  "recommendation": "approve" | "review" | "reject"
}}"""

    response = await client.messages.create(
        model="claude-sonnet-4-5-20250514",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "url", "url": asset_url}},
                {"type": "text", "text": prompt},
            ],
        }],
    )

    raw = response.content[0].text
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)

    data = json.loads(raw)
    log.info("qa.claude.done", score=data.get("overall_score"))

    return QAResult(
        overall_score=data.get("overall_score", 75),
        breakdown={
            "tone": data.get("tone_score", 75),
            "palette": data.get("palette_match", 75),
            "composition": data.get("composition", 75),
            "copy_compliance": data.get("copy_compliance", 75),
        },
        issues=data.get("issues", []),
        recommendation=data.get("recommendation", "review"),
    )


def _score_mock() -> QAResult:
    score = random.randint(72, 96)
    return QAResult(
        overall_score=score,
        breakdown={
            "tone": min(100, max(0, score + random.randint(-5, 5))),
            "palette": min(100, max(0, score + random.randint(-5, 5))),
            "composition": min(100, max(0, score + random.randint(-5, 5))),
            "copy_compliance": min(100, max(0, score + random.randint(-5, 5))),
        },
        issues=[] if score >= 85 else ["Minor palette deviation"],
        recommendation="approve" if score >= 85 else "review",
    )
