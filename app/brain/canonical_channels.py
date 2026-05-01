"""Canonical channel definitions — single source of truth for channel name → resolution mapping."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChannelSpec:
    canonical_name: str
    aspect_ratio: str
    width: int
    height: int
    default_format: str = "JPG"
    default_dpi: int | None = None


CHANNELS: dict[str, ChannelSpec] = {
    "instagram_feed": ChannelSpec("Instagram Feed", "1:1", 1080, 1080),
    "instagram_story": ChannelSpec("Instagram Story", "9:16", 1080, 1920),
    "instagram_reel": ChannelSpec("Instagram Reel", "9:16", 1080, 1920),
    "linkedin_post": ChannelSpec("LinkedIn Post", "1.91:1", 1200, 628),
    "facebook_post": ChannelSpec("Facebook Post", "1.91:1", 1200, 630),
    "facebook_cover": ChannelSpec("Facebook Cover", "2.63:1", 820, 312),
    "twitter_post": ChannelSpec("Twitter Post", "16:9", 1200, 675),
    "web_hero_banner": ChannelSpec("Web hero banner", "16:9", 1920, 1080),
    "email_header": ChannelSpec("Email header", "3:1", 1200, 400),
    "youtube_thumbnail": ChannelSpec("YouTube Thumbnail", "16:9", 1280, 720),
    "pinterest_pin": ChannelSpec("Pinterest Pin", "2:3", 1000, 1500),
}

# Fuzzy aliases for the parser to resolve vague brief language
_ALIASES: dict[str, str] = {
    "ig feed": "instagram_feed",
    "ig story": "instagram_story",
    "ig stories": "instagram_story",
    "ig reel": "instagram_reel",
    "instagram": "instagram_feed",
    "linkedin": "linkedin_post",
    "facebook": "facebook_post",
    "fb": "facebook_post",
    "twitter": "twitter_post",
    "x post": "twitter_post",
    "web banner": "web_hero_banner",
    "hero banner": "web_hero_banner",
    "email": "email_header",
    "youtube": "youtube_thumbnail",
    "pinterest": "pinterest_pin",
}


def resolve_channel(raw: str) -> ChannelSpec | None:
    """Resolve a raw channel name from a brief to a canonical ChannelSpec."""
    key = raw.strip().lower().replace("-", "_").replace(" ", "_")
    if key in CHANNELS:
        return CHANNELS[key]
    if key in _ALIASES:
        return CHANNELS[_ALIASES[key]]
    # Substring match (normalize both sides)
    for alias, canon_key in _ALIASES.items():
        norm_alias = alias.replace(" ", "_")
        if norm_alias in key or key in norm_alias:
            return CHANNELS[canon_key]
    return None
