"""Per-student monthly AI limits and the site-wide monthly spending cap."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.assistant import AIUsage
from app.models.project import User
from app.seed import run as seed_run
from app.services import research_assistant_service
from app.services.ai import usage
from app.services.ai.anthropic_provider import AnthropicProvider

REPLY = json.dumps({"reply": "Start from what you will change.", "follow_ups": [], "guide_ids": []})


@pytest.fixture(scope="module", autouse=True)
def seeded() -> None:
    seed_run()


@pytest.fixture(autouse=True)
def empty_ledger():
    with SessionLocal() as db:
        db.query(AIUsage).delete()
        db.commit()
    yield


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def auth(client: TestClient, email: str, password: str = "coach1234") -> dict[str, str]:
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def ask(client: TestClient, headers: dict, text: str = "How do I pick a control group?") -> dict:
    cid = client.post("/assistant/conversations", json={"project_id": None}, headers=headers).json()["id"]
    r = client.post(f"/assistant/conversations/{cid}/messages", json={"content": text}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


class FakeAnthropic:
    """Serves the provider's HTTP calls and counts them."""

    def __init__(self, status: int = 200, input_tokens: int = 1000, output_tokens: int = 200) -> None:
        self.calls = 0
        self.status = status
        self.usage = {"input_tokens": input_tokens, "output_tokens": output_tokens}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.status != 200:
            return httpx.Response(self.status)
        return httpx.Response(200, json={"content": [{"type": "text", "text": REPLY}], "usage": self.usage})


def ai_on(monkeypatch, fake: FakeAnthropic, *, limit: int = 40, budget: float = 25.0) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "anthropic_model", "claude-sonnet-4-6")
    monkeypatch.setattr(settings, "ai_student_monthly_limit", limit)
    monkeypatch.setattr(settings, "ai_monthly_budget_usd", budget)
    provider = AnthropicProvider(client=httpx.Client(transport=httpx.MockTransport(fake)))
    monkeypatch.setattr(research_assistant_service, "get_provider", lambda: provider)


def user_id(email: str) -> int:
    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).one().id


def ledger() -> list[AIUsage]:
    with SessionLocal() as db:
        return db.query(AIUsage).order_by(AIUsage.id).all()


# ------------------------------------------------------------------ off -- #


def test_with_no_key_the_ai_is_off_and_nothing_is_counted(client: TestClient) -> None:
    headers = auth(client, "ava@example.edu")
    assert ask(client, headers)["offline"] is True
    status = client.get("/ai/usage", headers=headers).json()
    assert status["ai_on"] is False and status["used"] == 0 and status["limit"] == 40
    assert ledger() == []


def test_usage_needs_a_sign_in(client: TestClient) -> None:
    assert client.get("/ai/usage").status_code == 401


# ------------------------------------------------------------- ledger -- #


def test_each_real_reply_is_recorded_against_the_student_and_priced(client: TestClient, monkeypatch) -> None:
    fake = FakeAnthropic(input_tokens=1000, output_tokens=200)
    ai_on(monkeypatch, fake)
    headers = auth(client, "ava@example.edu")
    assert ask(client, headers)["offline"] is False
    [row] = ledger()
    assert row.user_id == user_id("ava@example.edu")
    assert row.feature == "assistant" and row.model == "claude-sonnet-4-6"
    assert (row.input_tokens, row.output_tokens) == (1000, 200)
    assert row.cost_microusd == 1000 * 3 + 200 * 15  # $3 / $15 per million tokens
    status = client.get("/ai/usage", headers=headers).json()
    assert status == {**status, "ai_on": True, "used": 1, "remaining": 39}


def test_a_failed_call_costs_nothing_and_is_not_counted(client: TestClient, monkeypatch) -> None:
    ai_on(monkeypatch, FakeAnthropic(status=500))
    assert ask(client, auth(client, "ava@example.edu"))["offline"] is True
    assert ledger() == []


# ---------------------------------------------------------- the limits -- #


def test_a_student_at_their_monthly_limit_gets_offline_guidance(client: TestClient, monkeypatch) -> None:
    fake = FakeAnthropic()
    ai_on(monkeypatch, fake, limit=2)
    ava = auth(client, "ava@example.edu")
    assert [ask(client, ava)["offline"] for _ in range(2)] == [False, False]
    third = ask(client, ava)
    assert third["offline"] is True and third["provider"] == "heuristic"
    assert fake.calls == 2, "no request is sent once the student is at the limit"
    status = client.get("/ai/usage", headers=ava).json()
    assert status["used"] == 2 and status["remaining"] == 0
    # Someone else's allowance is untouched.
    assert ask(client, auth(client, "maya@example.edu"))["offline"] is False
    assert fake.calls == 3


def test_the_monthly_cap_pauses_the_ai_for_everyone(client: TestClient, monkeypatch) -> None:
    fake = FakeAnthropic()
    ai_on(monkeypatch, fake, budget=0.05)
    with SessionLocal() as db:  # $0.04 already spent this month
        db.add(AIUsage(user_id=None, feature="assistant", model="claude-sonnet-4-6", cost_microusd=40_000))
        db.commit()
    # The next reply could cost up to 1,600 output tokens x $15/M = $0.024, which would pass $0.05.
    for email in ("ava@example.edu", "maya@example.edu"):
        assert ask(client, auth(client, email))["offline"] is True
    assert fake.calls == 0
    status = client.get("/ai/usage", headers=auth(client, "ava@example.edu")).json()
    assert status["used"] == 0 and status["paused_for_everyone"] is True


def test_last_months_spending_does_not_count(client: TestClient, monkeypatch) -> None:
    fake = FakeAnthropic()
    ai_on(monkeypatch, fake, budget=0.05, limit=1)
    old = usage.month_start().replace(year=usage.month_start().year - 1)
    with SessionLocal() as db:
        db.add(AIUsage(user_id=user_id("ava@example.edu"), feature="assistant", model="m", cost_microusd=900_000, created_at=old))
        db.commit()
    assert ask(client, auth(client, "ava@example.edu"))["offline"] is False


def test_the_refusal_says_why(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_student_monthly_limit", 0)
    token = usage.set_requester(user_id("ava@example.edu"))
    try:
        decision = usage.check("assistant", 1600, 2000)
    finally:
        usage.reset_requester(token)
    assert decision.allowed is False and decision.reason == "student_limit"
    assert "offline guidance" in decision.message and decision.message == usage.last_notice()


def test_deleting_an_account_keeps_the_months_spend(client: TestClient, monkeypatch) -> None:
    fake = FakeAnthropic()
    ai_on(monkeypatch, fake)
    email, password = f"spend-{uuid.uuid4().hex[:8]}@example.com", "spend-pass-123"
    r = client.post(
        "/auth/register",
        json={"name": "Spender", "email": email, "password": password, "birth_month": 1, "birth_year": 2008},
    )
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert ask(client, headers)["offline"] is False
    r = client.post("/auth/delete-account", json={"password": password, "confirm": "DELETE"}, headers=headers)
    assert r.status_code == 204, r.text
    [row] = ledger()
    assert row.user_id is None and row.cost_microusd > 0


# ---------------------------------------------------------------- maths -- #


def test_prices(monkeypatch) -> None:
    assert usage.cost_microusd(1_000_000, 0, "claude-sonnet-4-6") == 3_000_000
    assert usage.cost_microusd(0, 1_000_000, "claude-haiku-5-5") == 500_000
    assert usage.prices("some-future-model") == usage.UNKNOWN_MODEL_PRICE  # cautious when unsure
    monkeypatch.setattr(get_settings(), "ai_price_output_per_mtok", 1.0)
    assert usage.prices("claude-sonnet-4-6") == (3.0, 1.0)


def test_cached_tokens_are_priced_as_cache_reads_and_writes(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "anthropic_model", "claude-sonnet-4-6")
    usage.record("assistant", {"input_tokens": 100, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 1000, "output_tokens": 10})
    [row] = ledger()
    assert row.input_tokens == 2100
    assert row.cost_microusd == round(100 * 3 + 1000 * 3 * 0.1 + 1000 * 3 * 1.25 + 10 * 15)


def test_months_roll_over_at_the_new_year() -> None:
    december = datetime(2026, 12, 29, 23, 0, tzinfo=timezone.utc)
    assert usage.month_start(december) == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert usage.next_month_start(december).isoformat() == "2027-01-01"


# ------------------------------------------------- the other AI features -- #


def test_project_tools_count_against_the_same_allowance(client: TestClient, monkeypatch) -> None:
    """The interview saves answers before asking the AI; the ledger still records it."""
    from app.services import project_service
    from app.services.ai import factory

    fake = FakeAnthropic()
    ai_on(monkeypatch, fake, limit=1)
    provider = AnthropicProvider(client=httpx.Client(transport=httpx.MockTransport(fake)))
    monkeypatch.setattr(project_service, "get_provider", lambda: provider)
    monkeypatch.setattr(factory, "get_provider", lambda: provider)
    ava = auth(client, "ava@example.edu")
    project_id = client.get("/projects", headers=ava).json()[0]["id"]
    r = client.post(f"/projects/{project_id}/interview", json={"answers": [{"question_key": "x_test", "answer": "Plants"}]}, headers=ava)
    assert r.status_code == 200, r.text
    [row] = ledger()
    assert row.feature == "interview" and row.user_id == user_id("ava@example.edu")
    # Limit reached: the next tool call is answered offline without a request.
    assert client.post(f"/projects/{project_id}/evaluate", headers=ava).status_code == 200
    assert fake.calls == 1 and len(ledger()) == 1
