"""Lớp AI: một giao diện chung, nhiều cách gọi (gói Pro qua CLI, API, mock)."""
from __future__ import annotations

from .base import AIError, AIProvider


def get_provider(settings: dict, override: str | None = None) -> AIProvider:
    name = override or settings["ai"]["provider"]
    if name == "claude_cli":
        from .claude_cli import ClaudeCLIProvider

        return ClaudeCLIProvider(settings["ai"])
    if name == "anthropic_api":
        from .anthropic_api import AnthropicAPIProvider

        return AnthropicAPIProvider(settings["ai"])
    if name == "mock":
        from .mock import MockProvider

        return MockProvider(settings["ai"])
    raise ValueError(f"ai.provider không hợp lệ: {name}")


__all__ = ["AIError", "AIProvider", "get_provider"]
