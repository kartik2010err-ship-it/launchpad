"""Schema migrations.

The production database holds real student work, so the migrations get the
same scrutiny as the code: they must describe the models exactly, upgrade a
database that predates them without touching its rows, cost nothing on a cold
start when there is nothing to do, and be reversible.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db import bootstrap
from app.db.session import Base, engine
from app.models import registry as _models  # noqa: F401
from app.seed import run as seed_run


@pytest.fixture(scope="module", autouse=True)
def leave_a_known_dataset():
    yield
    seed_run()


@contextmanager
def scratch_engine(tmp_path):
    """A brand-new empty database of the same kind the suite runs against."""

    url = get_settings().sqlalchemy_url
    if url.startswith("sqlite"):
        scratch = create_engine(f"sqlite:///{tmp_path / 'scratch.db'}")
        yield scratch
        scratch.dispose()
        return
    name = f"migcheck_{uuid.uuid4().hex[:10]}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    scratch = create_engine(make_url(url).set(database=name))
    try:
        yield scratch
    finally:
        scratch.dispose()
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE "{name}"'))
        admin.dispose()


def test_the_migrations_build_exactly_the_models(tmp_path):
    """If this fails, a model changed without a migration: run
    `alembic revision --autogenerate -m "..."` in backend/ and review it."""

    with scratch_engine(tmp_path) as scratch, scratch.begin() as connection:
        command.upgrade(bootstrap.alembic_config(connection), "head")
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)
    assert differences == [], f"models and migrations differ: {differences}"


def test_every_migration_can_be_reversed(tmp_path):
    with scratch_engine(tmp_path) as scratch, scratch.begin() as connection:
        config = bootstrap.alembic_config(connection)
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        assert [t for t in inspect(connection).get_table_names() if t != "alembic_version"] == []
        command.upgrade(config, "head")
        assert inspect(connection).has_table("users")


def test_a_database_from_before_migrations_is_upgraded_in_place():
    """Production's database was created by create_all, before Alembic. It
    must be stamped at the baseline and moved forward with its rows intact."""

    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        command.upgrade(bootstrap.alembic_config(connection), bootstrap.BASELINE_REVISION)
        connection.execute(text("DROP TABLE alembic_version"))  # what production looked like
        connection.execute(
            text(
                "INSERT INTO users (name, email, hashed_password, role, created_at) "
                "VALUES ('Existing Student', 'existing@school.org', 'x', 'student', CURRENT_TIMESTAMP)"
            )
        )

    bootstrap.prepare_database(force=True)

    assert bootstrap.current_revision() == bootstrap.head_revision()
    with engine.connect() as connection:
        emails = [row[0] for row in connection.execute(text("SELECT email FROM users"))]
        assert inspect(connection).has_table("password_reset_tokens")
    assert "existing@school.org" in emails, "an existing account was lost in the upgrade"
    assert len(emails) == 1, "a database with accounts must never be seeded"


def test_a_database_at_the_latest_revision_does_no_work(monkeypatch):
    bootstrap.migrate_to_head()

    def must_not_run():
        raise AssertionError("an up-to-date database must not be migrated again")

    monkeypatch.setattr(bootstrap, "migrate_to_head", must_not_run)
    bootstrap.prepare_database()


def test_a_database_newer_than_this_code_is_left_alone(monkeypatch, caplog):
    """After a rollback to an older deployment, or when an older preview shares
    the preview database with a newer one, the database is already at a
    revision this code has never heard of. Starting up must not fail."""

    bootstrap.migrate_to_head()
    head = bootstrap.head_revision()
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '9999_from_the_future'"))
    try:

        def must_not_run():
            raise AssertionError("a database newer than the code must not be migrated")

        monkeypatch.setattr(bootstrap, "migrate_to_head", must_not_run)
        with caplog.at_level("WARNING"):
            bootstrap.prepare_database()
        assert "newer than this code" in caplog.text
        assert bootstrap.current_revision() == "9999_from_the_future"
    finally:
        with engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = :head"), {"head": head})
