"""The wipe guard: ``reset_schema`` refuses any database that may be real.

The test suite and ``python -m app.seed --reset`` both wipe the database they
are pointed at. Settings are read from ``.env`` as well as the environment, so
a ``.env`` holding the production connection string would have turned an
ordinary test run into the deletion of every real account. These tests pin
down which databases can be wiped and prove that a refusal changes nothing.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db.bootstrap import ResetRefused, reset_refusal, reset_schema
from app.db.session import SessionLocal
from app.models.project import User
from app.seed import run as seed_run

BACKEND = Path(__file__).resolve().parents[1]
HOSTED = "postgresql+psycopg://owner:secret@ep-example-123456-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"


@pytest.fixture(scope="module", autouse=True)
def seeded() -> None:
    seed_run()


def _users() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(User)) or 0


@pytest.mark.parametrize(
    ("url", "environment", "allowed"),
    [
        ("sqlite:///./research_coach.db", "development", None),
        ("sqlite://", "preview", None),
        ("postgresql+psycopg://coach:coach@localhost:5432/research_coach", "development", None),
        ("postgresql+psycopg://coach:coach@127.0.0.1:5433/research_coach", "development", None),
        ("postgresql+psycopg://coach:coach@db:5432/research_coach", "development", None),
        (HOSTED, "development", "neondb"),
    ],
)
def test_throwaway_databases_can_be_wiped(url, environment, allowed):
    assert reset_refusal(make_url(url), environment, allowed) is None


@pytest.mark.parametrize(
    ("url", "environment", "allowed"),
    [
        # A hosted database, from a laptop or a preview deployment.
        (HOSTED, "development", None),
        (HOSTED, "preview", None),
        # Naming the wrong database is not permission.
        (HOSTED, "development", "otherdb"),
        (HOSTED, "development", ""),
        # Production and staging: never, whatever the database or override.
        (HOSTED, "production", "neondb"),
        (HOSTED, "staging", "neondb"),
        ("postgresql+psycopg://coach:coach@localhost:5432/research_coach", "production", None),
        ("sqlite:///./research_coach.db", "staging", None),
    ],
)
def test_databases_that_may_be_real_cannot_be_wiped(url, environment, allowed):
    assert reset_refusal(make_url(url), environment, allowed)


def test_a_refused_reset_changes_nothing(monkeypatch):
    before = _users()
    assert before > 0

    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    try:
        with pytest.raises(ResetRefused, match="production"):
            reset_schema()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

    assert _users() == before, "a refused reset still deleted accounts"


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        ({"ENVIRONMENT": "production"}, "this is the production environment"),
        ({"DATABASE_URL": HOSTED}, "is not a local database"),
    ],
)
def test_seed_reset_command_refuses_and_says_why(variables, expected):
    """``python -m app.seed --reset`` as someone would type it. The hosted URL
    case never connects: the refusal comes before any query."""

    before = _users()
    env = {**os.environ, **variables, "ALLOW_DATABASE_RESET": ""}
    result = subprocess.run(
        [sys.executable, "-m", "app.seed", "--reset"],
        cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode != 0, result.stdout
    assert expected in result.stderr
    assert "Nothing was changed" in result.stderr
    assert _users() == before
