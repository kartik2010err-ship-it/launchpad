"""Error reporting: off by default, and never carries a student's personal data."""

from __future__ import annotations

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport

from app.core.config import Settings
from app.core.monitoring import init_monitoring, scrub_event
from app.main import app
from app.seed import run as seed_run


class Recorder(Transport):
    """Keeps reports in memory instead of sending them anywhere."""

    def __init__(self, options=None):
        super().__init__(options)
        self.events: list[dict] = []

    def capture_envelope(self, envelope):
        event = envelope.get_event()
        if event:
            self.events.append(event)


@pytest.fixture(scope="module", autouse=True)
def seeded():
    seed_run()


def test_monitoring_is_off_without_a_dsn():
    assert init_monitoring(Settings(sentry_dsn="", _env_file=None)) is False


def test_scrubbing_removes_tokens_bodies_and_emails():
    event = {
        "request": {
            "headers": {"Authorization": "Bearer secret.token", "User-Agent": "x", "Cookie": "a=b"},
            "data": {"password": "hunter22"},
            "cookies": {"a": "b"},
            "query_string": "email=ava@example.edu",
        },
        "user": {"id": 7, "email": "ava@example.edu", "ip_address": "1.2.3.4"},
        "message": "Email to ava@example.edu failed",
        "exception": {"values": [{"value": "no user maya.k@school.org"}]},
    }
    out = scrub_event(event)
    assert "Authorization" not in out["request"]["headers"] and "Cookie" not in out["request"]["headers"]
    assert "data" not in out["request"] and "cookies" not in out["request"]
    assert out["user"] == {"id": 7}
    assert "@" not in str(out["message"]) and "@" not in str(out["exception"])


def test_a_real_crash_is_reported_without_personal_data(monkeypatch):
    recorder = Recorder()
    init_monitoring(Settings(sentry_dsn="https://key@example.invalid/1", _env_file=None), transport=recorder)
    try:
        from app.api.routes import planning  # noqa: F401

        def boom(*_a, **_k):
            raise RuntimeError("lookup failed for ava@example.edu")

        route = next(r for r in app.routes if getattr(r, "path", "") == "/competitions")
        monkeypatch.setattr(route, "endpoint", boom)
        monkeypatch.setattr(route.dependant, "call", boom)
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/competitions", headers={"Authorization": "Bearer secret.token"})
        assert response.status_code == 500
        sentry_sdk.flush()
    finally:
        sentry_sdk.init()  # back to a disabled client for the rest of the suite

    assert recorder.events, "the crash should have been reported"
    report = str(recorder.events)
    assert "lookup failed" in report
    assert "ava@example.edu" not in report
    assert "secret.token" not in report
