"""Provider registry.

One function, one import site. Swapping the AI backend is an environment
variable, not a refactor.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from app.core.config import get_settings
from app.services.ai.base import ResearchAIProvider
from app.services.ai.heuristic import HeuristicProvider

_offline_only: ContextVar[bool] = ContextVar("ai_offline_only", default=False)


@lru_cache
def _configured() -> ResearchAIProvider:
    name = get_settings().ai_provider.lower()
    if name == "anthropic":
        # Imported lazily so the default install needs no network stack.
        from app.services.ai.anthropic_provider import AnthropicProvider

        return AnthropicProvider()
    return HeuristicProvider()


@lru_cache
def _offline() -> ResearchAIProvider:
    return HeuristicProvider()


def get_provider() -> ResearchAIProvider:
    return _offline() if _offline_only.get() else _configured()


@contextmanager
def offline_only():
    """Use the built-in engine inside this block, whatever is configured.

    For work no student asked for, such as building the demo data, so it
    never spends real AI money.
    """
    token = _offline_only.set(True)
    try:
        yield
    finally:
        _offline_only.reset(token)
