"""The kept large project: built once, reused while what it is built from is the same.

The tiny build these tests keep is the commands' own, through `tests/build.py`: one section, one check and one round.
"""
import json
import os

import pytest
from sqlalchemy import create_engine, text

from app.infrastructure import db, migrate
from tests import pg
from tests.build import Build, new_project
from tests.performance import kept


@pytest.fixture
def kept_name(pg_admin, pg_template):
    """Return a kept database's name of this test alone, dropped at the end whatever it became.

    Not under this process's prefix: a leftover check that this process's own databases pass for any other reason.
    """
    name = f"relayqa_kept_test_{os.getpid()}"
    yield name
    if _exists(pg_admin, name):
        pg.execute_admin(pg_admin, f'ALTER DATABASE "{name}" IS_TEMPLATE false')
    pg.drop(pg_admin, name)


@pytest.fixture
def builds():
    """Return a tiny build, one section, one check and one round, that counts its calls."""
    calls: list[int] = []

    def build() -> dict:
        new_project("kept", "Kept")
        kept_project = Build("kept")
        kept_project.check(kept_project.section().id)
        kept_project.round()
        calls.append(1)
        return {"made": 1}

    build.calls = calls
    return build


def _exists(admin: str, name: str) -> int:
    return _read(admin, "SELECT count(*) FROM pg_database WHERE datname = :name", name)


def _read(admin: str, sql: str, name: str):
    engine = pg._admin_engine(admin)
    try:
        with engine.connect() as conn:
            return conn.execute(text(sql), {"name": name}).scalar()
    finally:
        engine.dispose()


def _comment(admin: str, name: str) -> dict:
    return json.loads(_read(admin, "SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = :name",
                            name))


def _on_kept(admin: str, name: str, sql: str) -> None:
    """Run one statement in the kept database itself; a template accepts connections."""
    engine = create_engine(pg.url_for(admin, name), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(sql))
    finally:
        engine.dispose()


def test_a_kept_project_is_built_once_and_reused(pg_admin, kept_name, builds):
    # Mutation: in kept._kept, choose "build" always; the build runs twice.
    assert kept.kept(pg_admin, builds, "k1", kept_name) == {"made": 1}
    assert kept.kept(pg_admin, builds, "k1", kept_name) == {"made": 1}
    assert len(builds.calls) == 1
    assert _read(pg_admin, "SELECT datistemplate FROM pg_database WHERE datname = :name", kept_name) is True


def test_a_change_of_the_build_builds_it_again(pg_admin, kept_name, builds):
    kept.kept(pg_admin, builds, "k1", kept_name)
    kept.kept(pg_admin, builds, "k2", kept_name)
    assert len(builds.calls) == 2
    assert _comment(pg_admin, kept_name)["build"] == "k2"


def _files(directory, large: bytes, build: bytes):
    """Write the two files the key reads, the large project's and the builder's, and return them as the key takes them."""
    directory.mkdir()
    (directory / "large.py").write_bytes(large)
    (directory / "build.py").write_bytes(build)
    return directory / "large.py", directory / "build.py"


def test_the_build_key_reads_past_line_ends(tmp_path):
    # A rebase wrote large_project.py with CRLF and the key changed, a build of 14 minutes for no change.
    # Mutation: in kept.build_key, hash the bytes as read; the assert fails.
    lf = _files(tmp_path / "lf", b"TICKETS = 100\nKINDS = 3\n", b"PASSWORD = 1\nSECTION = 2\n")
    crlf = _files(tmp_path / "crlf", b"TICKETS = 100\r\nKINDS = 3\r\n", b"PASSWORD = 1\r\nSECTION = 2\r\n")
    assert kept.build_key(lf) == kept.build_key(crlf)


def test_a_change_to_either_file_moves_the_build_key(tmp_path):
    # The build is large_project.py and the commands it calls through tests/build.py: a change to a default of
    # build.py writes other rows, so the kept project is built again. Mutation: in kept.build_key, read the first
    # file alone; the second assert fails.
    same = _files(tmp_path / "same", b"TICKETS = 100\n", b"PASSWORD = 1\n")
    large = _files(tmp_path / "large", b"TICKETS = 101\n", b"PASSWORD = 1\n")
    builder = _files(tmp_path / "builder", b"TICKETS = 100\n", b"PASSWORD = 2\n")
    assert kept.build_key(same) != kept.build_key(large)
    assert kept.build_key(same) != kept.build_key(builder)


# A stored revision that is not the head: the kept project reads as made before the newest migration.
OLDER_REVISION = "0000"


def test_a_new_revision_upgrades_it_without_a_build(pg_admin, kept_name, builds):
    # Mutation: in kept._kept, treat a revision change as "build"; the build runs twice.
    kept.kept(pg_admin, builds, "k1", kept_name)
    said = json.dumps({**_comment(pg_admin, kept_name), "revision": OLDER_REVISION}).replace("'", "''")
    pg.execute_admin(pg_admin, f"COMMENT ON DATABASE \"{kept_name}\" IS '{said}'")
    assert kept.kept(pg_admin, builds, "k1", kept_name) == {"made": 1}
    assert len(builds.calls) == 1
    assert _comment(pg_admin, kept_name)["revision"] == migrate.head()


def _ctids(admin: str, name: str) -> list[str]:
    """Return where each balance of the kept database lies in its table."""
    engine = create_engine(pg.url_for(admin, name))
    try:
        with engine.connect() as conn:
            return conn.execute(text("SELECT ctid::text FROM round_progress ORDER BY ctid")).scalars().all()
    finally:
        engine.dispose()


def test_an_upgraded_kept_project_keeps_no_dead_row(pg_admin, kept_name, builds):
    # An upgrade that wrote the balances again left their old rows dead,
    # and two pages went over their buffers. An update writes a row's new version beside the old one; only a full
    # VACUUM writes the table again from (0,1). Mutation: in kept._take, drop `_compact(url)`; this fails.
    kept.kept(pg_admin, builds, "k1", kept_name)
    _on_kept(pg_admin, kept_name, "UPDATE round_progress SET tested = tested")
    assert _ctids(pg_admin, kept_name) == ["(0,2)"]  # the dead row is there before the upgrade
    said = json.dumps({**_comment(pg_admin, kept_name), "revision": OLDER_REVISION}).replace("'", "''")
    pg.execute_admin(pg_admin, f"COMMENT ON DATABASE \"{kept_name}\" IS '{said}'")
    kept.kept(pg_admin, builds, "k1", kept_name)
    assert _ctids(pg_admin, kept_name) == ["(0,1)"]


def test_a_kept_project_the_rules_disagree_with_is_built_again(pg_admin, kept_name, builds):
    # Mutation: in kept._kept, skip _differences on "reuse"; the build runs once.
    kept.kept(pg_admin, builds, "k1", kept_name)
    _on_kept(pg_admin, kept_name, "UPDATE round_progress SET tested = tested + 1")  # its one check has no result
    kept.kept(pg_admin, builds, "k1", kept_name)
    assert len(builds.calls) == 2


def test_a_built_kept_project_holds_its_tickets_in_id_order(pg_admin, kept_name):
    # a fresh build's events alternated between two pages, and the round page read 4,183 buffers for 103.
    # A full VACUUM keeps a table's order. Mutation: in kept._take, drop `_order(url)`; the rows read [2, 1].
    def build() -> dict:
        from app.infrastructure.sessions import across_projects

        new_project("kept", "Kept")
        kept_project = Build("kept")
        section = kept_project.section().id
        for title in ("first", "second"):
            kept_project.ticket(kind="enhancement", title=title, node=section)
        with across_projects() as session:
            session.execute(text("UPDATE tickets SET title = 'moved' WHERE id = (SELECT min(id) FROM tickets)"))
        return {"made": 1}

    kept.kept(pg_admin, build, "k1", kept_name)
    engine = create_engine(pg.url_for(pg_admin, kept_name))
    try:
        with engine.connect() as conn:
            found = conn.execute(text("SELECT id FROM tickets ORDER BY ctid")).scalars().all()
    finally:
        engine.dispose()
    assert len(found) == 2
    assert found == sorted(found)


def test_a_build_holds_no_statement_ceiling(pg_admin, kept_name, builds, monkeypatch):
    # a bulk insert of the large project passed the server's 30 seconds, and the build stopped.
    # Mutation: in kept._built, drop the line that sets the two ceilings to 0; the first assert fails.
    seen = []
    before = (db.STATEMENT_TIMEOUT_MS, db.LOCK_TIMEOUT_MS)
    monkeypatch.setattr(db, "_limited", False)  # the test turns the ceilings on, as the app does when it is built

    def build() -> dict:
        from app.infrastructure.sessions import outside_projects

        db.limit_statements()
        made = builds()
        with outside_projects() as session:
            seen.append((session.scalar(text("SHOW statement_timeout")), session.scalar(text("SHOW lock_timeout"))))
        return made

    kept.kept(pg_admin, build, "k1", kept_name)
    assert seen == [("0", "0")]
    assert (db.STATEMENT_TIMEOUT_MS, db.LOCK_TIMEOUT_MS) == before


def test_a_built_kept_project_keeps_no_dead_row(pg_admin, kept_name, builds):
    # a fresh build left its dead rows, and went over 4 ceilings of the budget.
    # Mutation: in kept._take, drop `_compact(url)` on the build path; this fails with ["(0,2)"].
    def build() -> dict:
        from app.infrastructure.sessions import across_projects

        made = builds()
        with across_projects() as session:
            session.execute(text("UPDATE round_progress SET tested = tested"))
        return made

    kept.kept(pg_admin, build, "k1", kept_name)
    assert _ctids(pg_admin, kept_name) == ["(0,1)"]
