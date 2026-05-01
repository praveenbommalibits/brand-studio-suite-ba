from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BriefConstraint(BaseModel):
    key: str
    label: str
    value: Any
    source_quote: str
    confidence: float = Field(ge=0.0, le=1.0)


class ExtractedColor(BaseModel):
    label: str
    hex: str
    confidence: float = Field(ge=0.0, le=1.0)


class ChannelRequest(BaseModel):
    name: str
    format: str = "JPG"
    aspect_ratio: str = "1:1"
    target_resolution_px: tuple[int, int] = (1080, 1080)
    target_dpi: int | None = None
    variant_count: int = 1
    # Front-end compat aliases
    resolution: str | None = None
    count: int | None = None


class ParsedBrief(BaseModel):
    brand_name: str | None = None
    campaign_name: str | None = None
    campaign_theme: str | None = None
    extracted_palette: list[ExtractedColor] = []
    channels: list[ChannelRequest] = []
    constraints: list[BriefConstraint] = []
    must_include: list[str] = []
    must_exclude: list[str] = []
    tone_inferred: list[str] = []
    deadline: str | None = None
    ambiguities: list[str] = []
    raw_brief_excerpt: str = ""
