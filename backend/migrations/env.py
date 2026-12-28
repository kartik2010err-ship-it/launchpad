"""Alembic environment.

Uses the application's own engine (and so its DATABASE_URL handling), or a
connection handed in through ``config.attributes["connection"]`` when the app
runs migrations itself during startup.
"""

from __future__ import annotations

from alembic import context

from app.db.session import Base, engine
from app.models import registry as _models  # noqa: F401  (populates Base.metadata)

config = context.config
target_metadata = Base.metadata


def _configure(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        # SQLite cannot ALTER most things in place; batch mode rebuilds the
        # table instead, so the same migration runs on SQLite and Postgres.
        render_as_batch=connection.dialect.name == "sqlite",
    )


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _configure(connection)
        with context.begin_transaction():
            context.run_migrations()
        return
    with engine.connect() as connection:
        _configure(connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline (SQL script) migrations are not supported; run against a database.")
run_migrations_online()
