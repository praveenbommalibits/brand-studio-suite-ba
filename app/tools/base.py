"""Base tool adapter — all tool integrations implement this interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ToolAdapter(ABC):
    """Abstract base for external tool adapters."""

    name: str

    @abstractmethod
    async def execute(
        self,
        operation: str,
        input_image: bytes | None,
        params: dict[str, Any],
    ) -> ToolResult:
        ...


class ToolResult:
    """Result from a tool execution."""

    def __init__(
        self,
        image_bytes: bytes | None = None,
        image_url: str | None = None,
        metadata: dict[str, Any] | None = None,
        cost_cents: int = 0,
        latency_ms: int = 0,
    ):
        self.image_bytes = image_bytes
        self.image_url = image_url
        self.metadata = metadata or {}
        self.cost_cents = cost_cents
        self.latency_ms = latency_ms
