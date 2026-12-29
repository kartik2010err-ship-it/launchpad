"""Per-student monthly AI limits and a site-wide monthly spending cap.

Every real AI request goes through ``check`` before it is sent and ``record``
after it comes back. When a request is not allowed, the caller falls back to
the built-in offline guidance, exactly as it does when the AI is unreachable,
and ``last_notice`` says why so the page can tell the student.

The requester is known from the request's sign-in token (``RequesterMiddleware``
sets it), so the provider code doesn't need a user passed through every call.
Requests with no signed-in user count only towards the spending cap.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime, timezone

import anyio
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.assistant import AIUsage

log = logging.getLogger(__name__)

# US dollars per million tokens (input, output). From Anthropic's price list.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5-6": (4.0, 20.0),
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-haiku-5-5": (0.1, 0.5),
    "claude-fable-5-2": (8.0, 40.0),
}
# For a model that isn't listed and has no override: assume it's expensive,
# so the cap trips early rather than late.
UNKNOWN_MODEL_PRICE = (10.0, 50.0)

_requester: ContextVar[int | None] = ContextVar("ai_requester", default=None)
_notice: ContextVar[str | None] = ContextVar("ai_notice", default=None)
# Ledger rows made during an HTTP request wait here and are written as the
# response starts, after the request's own database work is finished. Writing
# them mid-request from a second connection could wait on that request's own
# open transaction (SQLite locks the whole file).
_pending: ContextVar[list | None] = ContextVar("ai_pending", default=None)


def set_requester(user_id: int | None):
    return _requester.set(user_id)


def reset_requester(token) -> None:
    _requester.reset(token)


def last_notice() -> str | None:
    """Why the last request in this context was refused, if it was."""
    return _notice.get()


def ai_is_on() -> bool:
    settings = get_settings()
    return settings.ai_provider.lower() == "anthropic" and bool(settings.anthropic_api_key)


def prices(model: str | None = None) -> tuple[float, float]:
    settings = get_settings()
    base = PRICES.get(model or settings.anthropic_model)
    if base is None:
        base = UNKNOWN_MODEL_PRICE
    return (
        settings.ai_price_input_per_mtok if settings.ai_price_input_per_mtok is not None else base[0],
        settings.ai_price_output_per_mtok if settings.ai_price_output_per_mtok is not None else base[1],
    )


def cost_microusd(input_tokens: int, output_tokens: int, model: str | None = None) -> int:
    price_in, price_out = prices(model)
    # $/million tokens == micro-dollars per token.
    return round(input_tokens * price_in + output_tokens * price_out)


def month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


def next_month_start(now: datetime | None = None) -> date:
    start = month_start(now)
    return date(start.year + (start.month == 12), start.month % 12 + 1, 1)


@dataclass
class Decision:
    allowed: bool
    reason: str | None = None  # "student_limit" | "budget"
    message: str | None = None


def _reset_words() -> str:
    d = next_month_start()
    return f"{d.strftime('%B')} {d.day}"


def used_this_month(db, user_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(AIUsage).where(AIUsage.user_id == user_id, AIUsage.created_at >= month_start())
    ) or 0


def spent_this_month_microusd(db) -> int:
    return db.scalar(select(func.coalesce(func.sum(AIUsage.cost_microusd), 0)).where(AIUsage.created_at >= month_start())) or 0


def budget_allows(db, estimated_input_tokens: int, max_output_tokens: int) -> bool:
    """Would the month's spend stay within the cap even if this request cost the most it can?"""
    worst = cost_microusd(estimated_input_tokens, max_output_tokens)
    return spent_this_month_microusd(db) + worst <= get_settings().ai_monthly_budget_usd * 1_000_000


# A typical assistant request, for telling the page whether the cap has been reached.
TYPICAL_REQUEST = (4000, 1600)


def check(feature: str, max_output_tokens: int, estimated_input_tokens: int) -> Decision:
    """May a real AI request be sent now? Refusals are remembered for ``last_notice``."""
    settings = get_settings()
    user_id = _requester.get()
    _notice.set(None)
    with SessionLocal() as db:
        if user_id is not None and used_this_month(db, user_id) >= settings.ai_student_monthly_limit:
            decision = Decision(
                False,
                "student_limit",
                f"You've used all {settings.ai_student_monthly_limit} of your AI requests for this month. "
                f"Until {_reset_words()} you'll get the built-in offline guidance instead.",
            )
        else:
            if not budget_allows(db, estimated_input_tokens, max_output_tokens):
                decision = Decision(
                    False,
                    "budget",
                    "The AI is paused for everyone until "
                    f"{_reset_words()} because this month's spending limit has been reached. "
                    "You'll get the built-in offline guidance instead.",
                )
            else:
                return Decision(True)
    log.info("AI request refused (%s) for feature %s", decision.reason, feature)
    _notice.set(decision.message)
    return decision


def record(feature: str, usage: dict | None, model: str | None = None) -> None:
    """Write one completed request to the ledger, priced from the API's own token counts."""
    usage = usage or {}
    settings = get_settings()
    model = model or settings.anthropic_model
    fresh = int(usage.get("input_tokens") or 0)
    cache_write = int(usage.get("cache_creation_input_tokens") or 0)
    cache_read = int(usage.get("cache_read_input_tokens") or 0)
    output = int(usage.get("output_tokens") or 0)
    price_in, price_out = prices(model)
    # Cache writes cost 1.25x input, cache reads 0.1x.
    cost = round(fresh * price_in + cache_write * price_in * 1.25 + cache_read * price_in * 0.1 + output * price_out)
    row = {
        "user_id": _requester.get(),
        "feature": feature[:40],
        "model": model[:80],
        "input_tokens": fresh + cache_write + cache_read,
        "output_tokens": output,
        "cost_microusd": cost,
    }
    pending = _pending.get()
    if pending is not None:
        pending.append(row)
    else:
        write([row])


def write(rows: list[dict]) -> None:
    if not rows:
        return
    try:
        with SessionLocal() as db:
            db.add_all(AIUsage(**row) for row in rows)
            db.commit()
    except Exception:  # noqa: BLE001 — never lose the student's answer over bookkeeping
        log.exception("could not record AI usage")


def status_for(db, user_id: int) -> dict:
    settings = get_settings()
    used = used_this_month(db, user_id)
    paused = not budget_allows(db, *TYPICAL_REQUEST)
    return {
        "ai_on": ai_is_on(),
        "used": used,
        "limit": settings.ai_student_monthly_limit,
        "remaining": max(0, settings.ai_student_monthly_limit - used),
        "resets_on": next_month_start().isoformat(),
        "paused_for_everyone": paused,
    }


class RequesterMiddleware:
    """Remember who is signed in for this request, for the AI ledger only.

    Authentication itself still happens in the route dependencies; a token
    that fails to verify here simply leaves the requester unknown.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        user_id = None
        for name, value in scope.get("headers") or []:
            if name == b"authorization":
                raw = value.decode("latin-1")
                if raw.lower().startswith("bearer "):
                    from app.core.security import read_token_claims

                    claims = read_token_claims(raw.split(" ", 1)[1])
                    if claims and claims.get("sub") is not None:
                        try:
                            user_id = int(claims["sub"])
                        except (TypeError, ValueError):
                            user_id = None
                break
        rows: list[dict] = []
        written = False

        async def flush() -> None:
            nonlocal written
            if not written and rows:
                written = True
                await anyio.to_thread.run_sync(write, list(rows))

        async def send_after_recording(message) -> None:
            # By the time the response starts, the route and its database
            # session are done, so the ledger write can't wait on them.
            if message["type"] == "http.response.start":
                await flush()
            await send(message)

        token = _requester.set(user_id)
        pending_token = _pending.set(rows)
        try:
            await self.app(scope, receive, send_after_recording)
        finally:
            await flush()  # a request that failed before responding
            _pending.reset(pending_token)
            _requester.reset(token)
