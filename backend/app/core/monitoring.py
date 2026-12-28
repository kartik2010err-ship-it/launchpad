"""Error reporting to Sentry, off unless SENTRY_DSN is set.

Users are students, so reports carry as little personal data as possible:
no IP addresses, cookies, request bodies or stack-frame variables, no
Authorization header, and any
email address in a message or exception is blanked out before sending.
Reports identify the account only by its numeric id.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.core.config import Settings

log = logging.getLogger(__name__)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_SENSITIVE_HEADERS = {"authorization", "cookie", "x-forwarded-for", "x-real-ip"}


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return EMAIL.sub("[email]", value)
    if isinstance(value, dict):
        return {k: _redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


def scrub_event(event: dict, _hint: dict | None = None) -> dict:
    request = event.get("request") or {}
    request.pop("data", None)
    request.pop("cookies", None)
    request.pop("query_string", None)
    headers = request.get("headers")
    if isinstance(headers, dict):
        request["headers"] = {k: v for k, v in headers.items() if k.lower() not in _SENSITIVE_HEADERS}
    user = event.get("user")
    if isinstance(user, dict):
        event["user"] = {"id": user["id"]} if "id" in user else {}
    for key in ("message", "logentry", "exception", "breadcrumbs", "extra"):
        if key in event:
            event[key] = _redact(event[key])
    return event


def init_monitoring(settings: Settings, **overrides: Any) -> bool:
    """Start Sentry if configured. Returns whether it is on."""

    if not settings.sentry_dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment_name,
        release=settings.version,
        send_default_pii=False,
        traces_sample_rate=0.0,  # errors only: stays well inside the free plan
        max_request_body_size="never",
        # Stack-frame variables include the raw request (and its token), so
        # they are never attached. The traceback itself is enough to debug.
        include_local_variables=False,
        before_send=scrub_event,
        **overrides,
    )
    log.info("Error reporting is on (%s)", settings.environment_name)
    return True


def capture(exc: BaseException) -> None:
    """Report an exception if monitoring is on; does nothing otherwise."""

    try:
        import sentry_sdk

        sentry_sdk.capture_exception(exc)
    except Exception:  # noqa: BLE001 — reporting must never break a request
        pass
