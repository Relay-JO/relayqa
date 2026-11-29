"""the schema of a new install

Revision ID: 0001
Revises:
Create Date: 2026-11-23 12:00:00.000000
"""
from pathlib import Path

from alembic import op

# 0001: the whole schema and its lookups, run from the file beside this one on the migration's own connection, so
# it commits or rolls back with the startup's one transaction. It seeds no person: the first run makes the admin.
# It has no downgrade, and no database from before 1.0.0 upgrades to it.

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = Path(__file__).with_name("0001_baseline.sql")


def upgrade() -> None:
    # The driver's own cursor: a script of many statements and no parameters runs as one, and a `%` in it stays a `%`.
    with op.get_bind().connection.cursor() as cursor:
        cursor.execute(SCHEMA.read_text(encoding="utf-8"))
