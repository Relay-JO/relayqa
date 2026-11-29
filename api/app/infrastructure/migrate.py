"""Bring the database to the latest migration from inside the code.

Used on server start and for the tests' template. Schema changes commit in one transaction; the PostgreSQL
transaction's advisory lock makes another starter wait until they are durable or rolled back.
"""
import logging
from functools import cache

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from app.infrastructure import config
from app.infrastructure.db import CONNECTION_OPTIONS

logger = logging.getLogger(__name__)

# The advisory lock key the migrations hold: any fixed number, the same in every server.
MIGRATION_LOCK = 72510001


def _alembic_config() -> Config:
    """Return alembic's config for this code's migrations folder, with no database set."""
    cfg = Config(str(config.API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(config.API_ROOT / "alembic"))
    return cfg


@cache
def head() -> str:
    """Return the newest migration of this code, read once a process: reading it loads every migration file."""
    return ScriptDirectory.from_config(_alembic_config()).get_current_head()


def upgrade_to_head(url: str) -> None:
    """Commit the latest schema under the migration lock, in one transaction.

    Any failure propagates to startup; PostgreSQL rolls back the revision so a later startup discovers the same
    required work. The transaction also releases the lock on failure or disconnection.
    A database already at head is left as it is, with no alembic run.
    """
    cfg = _alembic_config()
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    engine = create_engine(url, connect_args={"options": CONNECTION_OPTIONS})
    before, phase = None, "lock"
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": MIGRATION_LOCK})
            before = MigrationContext.configure(connection).get_current_revision()
            if before == head():
                return  # at head: nothing to upgrade
            phase = "schema"
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
            phase = "commit"
    except Exception:
        logger.error("Database startup upgrade failed: phase=%s, before=%s; startup refused", phase, before)
        raise
    finally:
        engine.dispose()


def migrate() -> None:
    """Upgrade the database to the latest migration, on server start."""
    upgrade_to_head(config.database_url())
