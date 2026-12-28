"""Bring the database to the latest migration, once per process.

Schema changes are Alembic migrations in ``backend/migrations/versions``.
There is no reliable "startup" on serverless hosting: every cold instance
boots on the request that woke it. So:

* ``ensure_database_ready()`` runs on the first request a process serves and
  remembers success. A failure is not remembered, so the next request tries
  again instead of the instance staying broken until it is recycled.
* A database already at the newest revision costs one query: the revision
  is read and compared, and nothing else happens.
* A database created before Alembic was adopted (it has tables but no
  ``alembic_version``) is stamped at the baseline revision, which is that
  schema exactly, and then upgraded. Nothing is rebuilt or dropped.
* Concurrent cold starts on Postgres take an advisory lock, so two
  instances never migrate or seed at the same time.

Seeding only ever happens through ``seed_if_empty``, and only into a database
with no accounts.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import String, Text, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.db.session import Base, engine

log = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
# The revision that describes the schema as it was before migrations existed.
BASELINE_REVISION = "0001"
# Arbitrary constant; identifies this app's lock among any others on the server.
_ADVISORY_LOCK_ID = 74_023_118
_lock = threading.Lock()
_ready = False


class AppState(Base):
    """Small key/value table for facts about the deployment itself."""

    __tablename__ = "app_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


def alembic_config(connection=None) -> Config:
    """Alembic's configuration, built in code so no ini file is needed at runtime."""

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def head_revision() -> str:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def current_revision() -> str | None:
    try:
        with engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()
    except SQLAlchemyError:
        return None


def migrate_to_head() -> None:
    """Apply every pending migration. Never drops data."""

    with _exclusive(), engine.begin() as connection:
        config = alembic_config(connection)
        revision = MigrationContext.configure(connection).get_current_revision()
        if revision is None and inspect(connection).has_table("users"):
            log.info("Database predates migrations; stamping it at baseline %s", BASELINE_REVISION)
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, "head")


def prepare_database(force: bool = False) -> None:
    """Migrate to the newest revision, then seed a never-used database."""

    if not force and current_revision() == head_revision():
        return
    migrate_to_head()
    if get_settings().seed_demo_data:
        from app.seed import seed_if_empty

        if seed_if_empty():
            log.info("Empty database detected — seeded demo data.")


def reset_schema() -> None:
    """Drop every table, including Alembic's bookkeeping, and rebuild from the
    migrations. Destroys all data: for tests and an explicit ``--reset`` only."""

    from app.models import registry as _models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    migrate_to_head()


@contextmanager
def _exclusive() -> Iterator[None]:
    """Serialize migration across instances that cold-start together.

    Postgres has a lock for exactly this; SQLite is single-process here and
    needs none.
    """

    if engine.dialect.name != "postgresql":
        yield
        return
    with engine.connect() as connection:
        connection.execute(text("SELECT pg_advisory_lock(:k)"), {"k": _ADVISORY_LOCK_ID})
        connection.commit()
        try:
            yield
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _ADVISORY_LOCK_ID})
            connection.commit()


def ensure_database_ready() -> None:
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        prepare_database()
        _ready = True
