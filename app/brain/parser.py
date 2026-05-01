"""Brief parser — turns unstructured brief + hero image into a ParsedBrief.

Uses Claude claude-sonnet-4-5 with structured output when ANTHROPIC_API_KEY is set,
falls back to a deterministic mock parser otherwise.
"""

from __future__ import annotations

import json
import re
import structlog

from app.config import get_settings
from app.schemas.brief import (
    BriefConstraint,
    ChannelRequest,
    ExtractedColor,
    ParsedBrief,
)
from app.brain.canonical_channels import CHANNELS, resolve_channel

log = structlog.get_logger()

# ── Claude system prompt — core IP ──────────────────────────────────────────

PARSER_SYSTEM_PROMPT = """\
You are an experienced creative director receiving a brief from a brand client.
Your job is to extract every structured detail from the brief into a precise JSON object.

Rules:
- Identify the brand and campaign if mentioned.
- Map every channel/format requirement to canonical names with standard resolutions.
  Known channels: Instagram Feed (1080x1080), Instagram Story (1080x1920),
  LinkedIn Post (1200x628), Facebook Post (1200x630), Twitter Post (1200x675),
  Web hero banner (1920x1080), Email header (1200x400), YouTube Thumbnail (1280x720),
  Pinterest Pin (1000x1500).
- Extract EVERY constraint as a structured object. Distinguish:
  * Hard technical constraints (DPI, resolution, format, license)
  * Identity constraints ("use the same model" → preserve_subject_identity)
  * Content constraints (must-include, must-exclude)
  * Stylistic constraints (palette, tone, visual style)
  * Operational constraints (deadline, budget)
- For each constraint, include the exact source_quote from the brief.
- Extract palette from explicit color references.
- Flag ambiguities — things that could be interpreted multiple ways. Don't guess silently.
- Set confidence honestly: explicit = 0.9+, strongly implied = 0.7-0.9, inferred = 0.5-0.7.

Return ONLY valid JSON matching this schema:
{
  "brand_name": string | null,
  "campaign_name": string | null,
  "campaign_theme": string | null,
  "extracted_palette": [{"label": string, "hex": string, "confidence": float}],
  "channels": [{"name": string, "format": string, "resolution": string, "count": int}],
  "constraints": [{"key": string, "label": string, "value": any, "source_quote": string, "confidence": float}],
  "must_include": [string],
  "must_exclude": [string],
  "tone_inferred": [string],
  "deadline": string | null,
  "ambiguities": [string]
}
"""


async def parse_brief(brief_text: str, hero_image_url: str | None = None) -> ParsedBrief:
    """Parse a brief into structured form. Uses Claude if API key is set, else mock."""
    settings = get_settings()

    if settings.anthropic_api_key and not settings.use_mocks:
        return await _parse_with_claude(brief_text, hero_image_url, settings.anthropic_api_key)

    log.info("parser.mock", brief_len=len(brief_text))
    return _parse_mock(brief_text)


async def _parse_with_claude(brief_text: str, hero_image_url: str | None, api_key: str) -> ParsedBrief:
    """Call Claude claude-sonnet-4-5 to parse the brief."""
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=api_key)

    messages: list[dict] = []
    content_parts: list[dict] = []

    if hero_image_url and hero_image_url.startswith("http"):
        content_parts.append({"type": "image", "source": {"type": "url", "url": hero_image_url}})

    content_parts.append({"type": "text", "text": f"Brief:\n\n{brief_text}"})
    messages.append({"role": "user", "content": content_parts})

    log.info("parser.claude.call", brief_len=len(brief_text))

    response = await client.messages.create(
        model="claude-sonnet-4-5-20250514",
        max_tokens=4096,
        system=PARSER_SYSTEM_PROMPT,
        messages=messages,
    )

    raw = response.content[0].text
    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)

    data = json.loads(raw)
    log.info("parser.claude.done", brand=data.get("brand_name"))

    return _dict_to_parsed_brief(data, brief_text)


def _dict_to_parsed_brief(data: dict, brief_text: str) -> ParsedBrief:
    """Convert a raw dict (from Claude or mock) into a validated ParsedBrief."""
    channels = []
    for ch in data.get("channels", []):
        spec = resolve_channel(ch.get("name", ""))
        res = ch.get("resolution", f"{spec.width}x{spec.height}" if spec else "1080x1080")
        channels.append(ChannelRequest(
            name=spec.canonical_name if spec else ch.get("name", "Unknown"),
            format=ch.get("format", "JPG"),
            resolution=res,
            count=ch.get("count", 1),
            aspect_ratio=spec.aspect_ratio if spec else "1:1",
            target_resolution_px=_parse_res(res),
            variant_count=ch.get("count", 1),
        ))

    constraints = [
        BriefConstraint(**c) for c in data.get("constraints", [])
    ]
    palette = [ExtractedColor(**c) for c in data.get("extracted_palette", [])]

    return ParsedBrief(
        brand_name=data.get("brand_name"),
        campaign_name=data.get("campaign_name"),
        campaign_theme=data.get("campaign_theme"),
        extracted_palette=palette,
        channels=channels,
        constraints=constraints,
        must_include=data.get("must_include", []),
        must_exclude=data.get("must_exclude", []),
        tone_inferred=data.get("tone_inferred", []),
        deadline=data.get("deadline"),
        ambiguities=data.get("ambiguities", []),
        raw_brief_excerpt=brief_text[:500],
    )


def _parse_res(res: str) -> tuple[int, int]:
    parts = res.lower().split("x")
    if len(parts) == 2:
        try:
            return (int(parts[0]), int(parts[1]))
        except ValueError:
            pass
    return (1080, 1080)


# ── Mock parser ─────────────────────────────────────────────────────────────

def _parse_mock(text: str) -> ParsedBrief:
    """Deterministic mock parser that extracts structure from brief text heuristically."""
    lower = text.lower()
    is_loma = "loma" in lower or "cold brew" in lower

    brand = "Loma Coffee Roasters" if is_loma else _extract_after(text, "brand:")
    campaign = (
        "Spring Cold Brew Launch — Sun in a Bottle"
        if is_loma
        else _extract_after(text, "campaign:")
    )

    # Channel detection
    channels = []
    channel_patterns = [
        (r"instagram\s*feed.*?(\d+)\s*variant", "Instagram Feed", "1080x1080"),
        (r"instagram\s*stor(?:y|ies).*?(\d+)\s*variant", "Instagram Story", "1080x1920"),
        (r"linkedin\s*post.*?(\d+)\s*variant", "LinkedIn Post", "1200x628"),
        (r"web\s*hero\s*banner.*?(\d+)", "Web hero banner", "1920x1080"),
        (r"email\s*header.*?(\d+)", "Email header", "1200x400"),
    ]
    for pattern, name, res in channel_patterns:
        m = re.search(pattern, lower)
        count = int(m.group(1)) if m else 0
        if count > 0 or name.lower().replace(" ", "") in lower.replace(" ", ""):
            channels.append(ChannelRequest(
                name=name, format="JPG", resolution=res,
                count=max(count, 1), aspect_ratio="1:1",
                target_resolution_px=_parse_res(res), variant_count=max(count, 1),
            ))

    if not channels:
        # Default channels if none detected
        for key, spec in list(CHANNELS.items())[:3]:
            channels.append(ChannelRequest(
                name=spec.canonical_name, format="JPG",
                resolution=f"{spec.width}x{spec.height}", count=2,
                aspect_ratio=spec.aspect_ratio,
                target_resolution_px=(spec.width, spec.height), variant_count=2,
            ))

    # Palette extraction
    palette = []
    hex_matches = re.findall(r"#[0-9A-Fa-f]{6}", text)
    labels = re.findall(r"(\w[\w\s]*?)\s*\(#[0-9A-Fa-f]{6}\)", text)
    for i, h in enumerate(hex_matches):
        palette.append(ExtractedColor(
            label=labels[i].strip() if i < len(labels) else f"Color {i+1}",
            hex=h.upper(), confidence=0.92,
        ))

    if is_loma and not palette:
        palette = [
            ExtractedColor(label="Terracotta", hex="#C26B4A", confidence=0.94),
            ExtractedColor(label="Cream", hex="#F2E8D5", confidence=0.91),
            ExtractedColor(label="Espresso", hex="#2A1810", confidence=0.97),
            ExtractedColor(label="Sage accent", hex="#A8B89E", confidence=0.78),
        ]

    # Constraints
    constraints = []
    dpi_match = re.search(r"(\d+)\s*dpi", lower)
    if dpi_match:
        constraints.append(BriefConstraint(
            key="min_dpi", label=f"Minimum {dpi_match.group(1)} DPI",
            value=int(dpi_match.group(1)),
            source_quote=_context_around(text, dpi_match.start(), 60),
            confidence=0.95,
        ))

    if "preserve" in lower and "label" in lower:
        constraints.append(BriefConstraint(
            key="preserve_subject_identity", label="Preserve product label legibility",
            value=True, source_quote="preserve label legibility", confidence=0.93,
        ))

    # Must include / exclude
    must_include = re.findall(r'must include[:\s]*["""](.+?)["""]', text, re.IGNORECASE)
    if not must_include:
        must_include = re.findall(r'include\s+["""](.+?)["""]', text, re.IGNORECASE)

    must_exclude = []
    excl_match = re.search(r"do not mention (.+?)\.(?:\s|$)", text, re.IGNORECASE)
    if excl_match:
        must_exclude = [s.strip() for s in excl_match.group(1).split(",")]

    # Tone
    tone_words = ["editorial", "warm", "hand-shot", "understated", "golden-hour",
                  "minimal", "bold", "playful", "premium", "organic"]
    tone = [w for w in tone_words if w in lower]

    # Deadline
    deadline = None
    dl_match = re.search(r"deadline\s+(\w+\s+\d+)", text, re.IGNORECASE)
    if dl_match:
        deadline = dl_match.group(1)

    # Ambiguities
    ambiguities = []
    if any(f in lower for f in ["söhne", "sohne"]):
        ambiguities.append(
            "Brief mentions 'Söhne' but no licensed source provided — substituting Inter Display as fallback."
        )

    return ParsedBrief(
        brand_name=brand or "Unknown Brand",
        campaign_name=campaign or "Untitled Campaign",
        campaign_theme="Editorial, hand-shot warmth. Hero product front and center.",
        extracted_palette=palette,
        channels=channels,
        constraints=constraints,
        must_include=must_include if must_include else (["Cold brewed slow.", "Bottle as hero"] if is_loma else []),
        must_exclude=must_exclude if must_exclude else (["Caffeine claims", "Competitor mentions"] if is_loma else []),
        tone_inferred=tone if tone else ["editorial", "warm"],
        deadline=deadline,
        ambiguities=ambiguities,
        raw_brief_excerpt=text[:500],
    )


def _extract_after(text: str, prefix: str) -> str | None:
    m = re.search(rf"{prefix}\s*(.+?)(?:\n|$)", text, re.IGNORECASE)
    return m.group(1).strip() if m else None


def _context_around(text: str, pos: int, radius: int) -> str:
    start = max(0, pos - radius)
    end = min(len(text), pos + radius)
    return text[start:end].strip()
