"""The PostgreSQL side of the backup (deploy/backup.sh), on test-db: a snapshot the backup holds gives pg_dump, which
imports it with --snapshot, the state the manifest's counts were read from. The counts are the query in
deploy/backup-counts.sql, the file the backup runs."""
import re
from pathlib import Path

from sqlalchemy import create_engine, text

COUNTS = (Path(__file__).resolve().parents[3] / "deploy" / "backup-counts.sql").read_text(encoding="utf-8")
# The form of an id pg_export_snapshot returns, as "00000003-0000001B-1": backup.sh checks it before pg_dump takes it.
SNAPSHOT_ID = re.compile(r"[0-9A-F]+-[0-9A-F]+-[0-9]+")


def test_postgres_gives_a_dump_that_imports_the_snapshot_the_counts_the_manifest_read(database, build):
    # pg_dump --snapshot imports the held snapshot as this second connection does; alpha is the project it holds
    engine = create_engine(database, isolation_level="REPEATABLE READ")
    try:
        with engine.connect() as holder, engine.connect() as dumper:
            snapshot = holder.execute(text("SELECT pg_export_snapshot()")).scalar_one()
            assert SNAPSHOT_ID.fullmatch(snapshot)
            manifest = holder.execute(text(COUNTS)).scalar_one()
            build.project("beta")
            dumper.execute(text(f"SET TRANSACTION SNAPSHOT '{snapshot}'"))
            dumped = dumper.execute(text(COUNTS)).scalar_one()
        with engine.connect() as later:
            live = [project["slug"] for project in later.execute(text(COUNTS)).scalar_one()]
    finally:
        engine.dispose()
    assert [project["slug"] for project in manifest] == ["alpha"] and dumped == manifest
    assert live == ["alpha", "beta"]  # the write committed while the snapshot was held
