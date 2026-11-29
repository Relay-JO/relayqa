"""Run the migrations on the configured PostgreSQL database.

The url is set by app/infrastructure/migrate.py, or read from RELAYQA_DATABASE_URL when alembic runs from the command line.
"""
from alembic import context
from sqlalchemy import create_engine, pool

from app.identity import models as identity_models  # noqa: F401 — and identity's tables
from app.infrastructure import models as infrastructure_models  # noqa: F401 — and infrastructure's tables
from app.projects import models as projects_models  # noqa: F401 — and projects' tables
from app.releases import models as releases_models  # noqa: F401 — and releases' tables
from app.checks import models as checks_models  # noqa: F401 — and checks' tables
from app.rounds import models as rounds_models  # noqa: F401 — and rounds' tables
from app.tickets import models as tickets_models  # noqa: F401 — and tickets' tables
from app.infrastructure.config import database_url
from app.infrastructure.db import Base

config = context.config
target_metadata = Base.metadata


def _run(connection) -> None:
    """Apply migrations in the supplied connection's transaction, leaving an outer transaction to its caller."""
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Use the startup runner's connection when supplied, or own a connection for the standalone Alembic CLI."""
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    url = config.get_main_option("sqlalchemy.url") or database_url()
    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            _run(connection)
    finally:
        engine.dispose()


run_migrations_online()
