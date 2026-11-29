"""The tests' harness: a database only on request, a fresh copy each, a run on test-db alone, one writer a table."""
import os
import re
from time import monotonic

import pytest
from sqlalchemy import create_engine, delete, insert, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, make_transient_to_detached

from app.infrastructure import config
from app.infrastructure.scope import scope_unscoped
from app.releases.models import Release
from tests import conftest, one_writer, pg
from tests.app_source import APP


def test_a_test_that_asks_for_nothing_reaches_no_database():
    # Mutation: make `database` autouse again in tests/conftest.py; RELAYQA_DATABASE_URL names a copy and this fails.
    # Mutation: drop `?connect_timeout=2` from NO_DATABASE_URL; on Windows the connect waits about 131 s and the
    # last assertion fails.
    from app.infrastructure.db import new_session

    assert config.database_url() == conftest.NO_DATABASE_URL
    started = monotonic()
    # Linux refuses port 1 at once and names it; Windows waits, and connect_timeout ends the wait.
    with pytest.raises(OperationalError, match=r'"127\.0\.0\.1", port 1 failed|connection timeout expired'):
        with new_session() as session:
            session.execute(text("SELECT 1"))
    assert monotonic() - started < 5, "the connect waited past its timeout"


def test_a_test_that_asks_for_the_database_gets_its_own_copy(database):
    # the twin: the same read with the database asked for points at a copy on test-db
    assert database != conftest.NO_DATABASE_URL and "relayqa_t_" in database
    assert config.database_url() == database


def test_each_database_is_fresh_and_separate(make_database):
    first, second = make_database(), make_database()
    assert first != second
    one = create_engine(first)
    with one.begin() as conn:
        conn.execute(text("CREATE TABLE marker (id int)"))
    two = create_engine(second)
    with two.connect() as conn:
        assert conn.execute(text("SELECT to_regclass('marker')")).scalar() is None
    one.dispose()
    two.dispose()


def test_the_server_is_postgres_18_or_newer_with_code_point_ordering(make_database):
    engine = create_engine(make_database())
    with engine.connect() as conn:
        assert int(conn.execute(text("SHOW server_version_num")).scalar_one()) >= 180000
        # 'B' < 'a' only in code-point order; a language-aware collation puts 'a' first
        assert conn.execute(text("SELECT 'B' < 'a'")).scalar_one() is True
    engine.dispose()


def test_the_tools_connections_have_the_jit_off(database):
    # The JIT compiled a large round's statement for 5 of its 7 seconds.
    # The positive twin first: the server's own default is on, so "off" below is the tool's connection and nothing
    # else. Mutation: delete " -c jit=off" from db.CONNECTION_OPTIONS; the second assertion fails.
    from app.infrastructure.db import new_session

    plain = create_engine(database)
    with plain.connect() as conn:
        assert conn.execute(text("SHOW jit")).scalar_one() == "on"
    plain.dispose()
    with new_session() as session:
        assert session.execute(text("SHOW jit")).scalar_one() == "off"


@pytest.mark.parametrize("setting, query", [
    # a server that carries no such setting, as a contributor's own PostgreSQL; then the setting present but not on
    ("relayqa.not_set_on_any_server", {}),
    (pg.TEST_SERVER_SETTING, {"options": f"-c {pg.TEST_SERVER_SETTING}=off"}),
], ids=["absent", "off"])
def test_the_suite_stops_on_a_server_that_does_not_say_it_is_test_db(monkeypatch, setting, query):
    # Mutation: return the url from pg.admin_url without calling _require_test_server; the run goes on and this fails.
    url = make_url(pg.admin_url()).update_query_dict(query).render_as_string(hide_password=False)
    monkeypatch.setenv("RELAYQA_TEST_DATABASE_URL", url)
    monkeypatch.setattr(pg, "TEST_SERVER_SETTING", setting)
    with pytest.raises(pytest.exit.Exception) as stop:
        pg.admin_url()
    assert "RELAYQA_TEST_DATABASE_URL" in str(stop.value) and "test-db" in str(stop.value)


def test_the_url_of_test_db_is_accepted():
    # the positive twin: test-db carries the setting, so the refusals above are not a wrong path
    assert pg.admin_url() == os.environ["RELAYQA_TEST_DATABASE_URL"]


def test_the_databases_of_a_live_process_are_not_leftovers(pg_admin):
    # Two processes at once, pytest-xdist's workers included, must not drop each other's template: before a live
    # process held a connection under its own name, the one that started second dropped the first one's databases.
    live, dead = "relayqa_t_999991", "relayqa_t_999992"
    names = [f"{live}_template", f"{live}_1", f"{dead}_1"]
    other_process = create_engine(pg_admin, isolation_level="AUTOCOMMIT", connect_args={"application_name": live})
    try:
        with other_process.connect():
            pg.execute_admin(pg_admin, *[f'CREATE DATABASE "{name}"' for name in names])
            stale = pg.stale_databases(pg_admin)
        # the twin: a process with no connection left is cleaned up, so the check above is not an empty list
        assert f"{dead}_1" in stale
        assert f"{live}_template" not in stale and f"{live}_1" not in stale
        assert pg.TEMPLATE not in stale, "this process's own template is a leftover of nobody"
    finally:
        pg.execute_admin(pg_admin, *[f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)' for name in names])
        other_process.dispose()


def test_an_idle_database_of_another_name_is_not_a_leftover(pg_admin):
    # Mutation: drop the name form from pg.stale_databases; the idle database of another name is a leftover again.
    other, dead = "relayqa_other_idle", "relayqa_t_999993_1"
    try:
        pg.execute_admin(pg_admin, f'CREATE DATABASE "{other}"', f'CREATE DATABASE "{dead}"')
        stale = pg.stale_databases(pg_admin)
        # the twin: a dead process's database, idle the same way, is a leftover, so the list read is not empty
        assert dead in stale
        assert other not in stale
    finally:
        pg.execute_admin(pg_admin, *[f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)' for name in (other, dead)])


def test_the_test_project_is_built_through_the_commands_with_its_people(project, raw_db):
    # Mutation: drop the change_roles line of tests/build.py's new_project; the owner holds the developer role
    # too, and this fails.
    roles = raw_db.execute(text(
        "SELECT pe.key, r.role FROM membership_roles r JOIN memberships m ON m.id = r.membership_id "
        "JOIN people pe ON pe.id = m.person_id JOIN projects p ON p.id = m.project_id WHERE p.slug = :slug"),
        {"slug": project}).all()
    assert sorted(roles) == sorted((key, role) for key, _name, held in conftest.PEOPLE for role in held)
    assert raw_db.execute(text("SELECT count(*) FROM accounts")).scalar_one() == 0
    assert raw_db.execute(text("SELECT count(*) FROM sessions")).scalar_one() == 0
    assert config.project_attachments_dir(project).is_dir()


def test_the_state_check_names_a_stored_state_no_write_posted(build, database, raw_db):
    # Mutation: make tests/conftest.py's _state_follows_the_history return at once; this fails. That `database` calls
    # it after every test is the review's (testing.md § 4).
    build.section(checks=("Name",))
    build.round()
    raw_db.execute(text("UPDATE round_progress SET tested = tested + 1"))  # a balance no write posted
    raw_db.commit()
    with pytest.raises(AssertionError, match="stored state"):
        conftest._state_follows_the_history(database)
    raw_db.execute(text("UPDATE round_progress SET tested = tested - 1"))  # the test's own end check passes again
    raw_db.commit()


def _as_a_file_of(package_file: str, source: str, **names) -> None:
    """Run `source` as code of a file under api/app: the one-writer check takes its frames for that file's."""
    exec(compile(source, str(APP / package_file), "exec"), names)  # noqa: S102 — the test's own source


def _rows():
    """Return the names a planted write reaches: a release loaded (detached, with its key) and an unscoped session."""
    loaded = Release(id=1, name="kept", project_id=1)
    make_transient_to_detached(loaded)
    return {"Release": Release, "insert": insert, "update": update, "delete": delete, "loaded": loaded,
            "session": scope_unscoped(Session())}


@pytest.mark.parametrize("source, kind", [
    ("Release(name='r')", "a row built"),
    ("session.execute(insert(Release).values(name='r'))", "an insert statement"),
    ("session.execute(update(Release).values(name='r'))", "an update statement"),
    ("session.execute(delete(Release))", "a delete statement"),
    ("loaded.name = 'r'", "name set"),
    ("session.delete(loaded)", "a row deleted")])
def test_a_write_to_a_table_another_package_owns_fails_naming_both(source, kind):
    # Mutation: tests/one_writer.py's `judge` returns at once; each case fails.
    with pytest.raises(one_writer.ForeignWriteError, match=re.escape(
            f"releases (owner releases) written by rounds in rounds.state.<module>: {kind}")):
        _as_a_file_of("rounds/state.py", source, **_rows())


@pytest.mark.parametrize("source", ["Release(name='r')", "loaded.name = 'r'"])
def test_the_owner_writes_its_own_table(source):
    # the twin: the same writes from a file of releases pass (a statement or a delete would go on to the database)
    _as_a_file_of("releases/commands.py", source, **_rows())


def test_the_archive_import_copies_rows_with_no_decision():
    # Mutation: tests/one_writer.py's `_COPY` names another function; this fails, and so do the import's
    # round-trip tests of database/test_transfer.py, naming transfer.
    _as_a_file_of("transfer/transfer.py", "def import_project():\n    Release(name='r')\nimport_project()\n", **_rows())


def test_transfer_outside_the_import_is_judged():
    # the twin: the same row from another function of the same file is a write by transfer
    with pytest.raises(one_writer.ForeignWriteError, match="written by transfer in transfer.transfer.export_project"):
        _as_a_file_of("transfer/transfer.py", "def export_project():\n    Release(name='r')\nexport_project()\n",
                      **_rows())


def test_a_row_a_test_builds_itself_is_not_judged():
    # no frame of api/app is on the stack: the test is no package
    Release(name="r")
