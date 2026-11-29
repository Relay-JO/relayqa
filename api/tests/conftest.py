"""The fixtures every test can ask for: the database, the test project, `build`, the clock and the rich project.

Every test gets a new temp data folder and the tests' mailbox, so it never touches the real data/ or a mail server.
RELAYQA_DATA_DIR is set before any call, and config reads it at call time, not import time, so there is no default path a
test could leak into.
"""
import contextlib
import copy
import shutil
import zlib
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import composition as composition  # first: it seals the tables the files below read
from app.infrastructure.db import utcnow
from app.identity import mail
from tests import one_writer, pg
from tests.build import PEOPLE, Build, new_project
from tests.mailbox import Mailbox
from tests.rich_project import build_rich_project

one_writer.install()

# What every test gets as its database url until it asks for one: a port nothing listens on, so a test that reaches
# for the database without asking fails at once, and never connects to whatever RELAYQA_DATABASE_URL held (the
# development or the real database). On Windows a connect to port 1 waits about 131 s instead of being refused:
# `connect_timeout` makes it fail within 2 s.
NO_DATABASE_URL = "postgresql+psycopg://no-database@127.0.0.1:1/none?connect_timeout=2"

# The test project every test that takes project gets.
ALPHA = {"slug": "alpha", "name": "مشروع ألفا"}


def shard_of(nodeid: str, total: int) -> int:
    """Return the shard, 1 to `total`, that runs the test of this node id.

    crc32, not hash(): Python salts a string's hash in each process, and every xdist worker must keep the same tests.
    """
    return zlib.crc32(nodeid.encode()) % total + 1


def pytest_addoption(parser):
    """Add `--shard i/n`: run the i-th of n shards of the tests, as CI's `api` jobs do."""
    parser.addoption("--shard", default=None, help="i/n: run the i-th of n shards, by a hash of each test's node id")


def pytest_collection_modifyitems(config, items):
    """Keep the tests of the shard `--shard` names, and report the others deselected."""
    chosen = config.getoption("--shard")
    if chosen is None:
        return
    index, total = (int(number) for number in chosen.split("/"))
    if not 1 <= index <= total:
        raise pytest.UsageError(f"--shard {chosen}: the shard must be 1 to {total}")
    config.hook.pytest_deselected(items=[entry for entry in items if shard_of(entry.nodeid, total) != index])
    items[:] = [entry for entry in items if shard_of(entry.nodeid, total) == index]


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAYQA_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


@pytest.fixture(autouse=True)
def mailbox():
    """Give every test the mailbox as its sender, so no test reaches a mail server."""
    box = Mailbox()
    before = mail.use_sender(box)
    yield box
    mail.use_sender(before)


@pytest.fixture
def database_template():
    """Return the name of the database each test's copy is made from; None is the empty, migrated template.

    A test module overrides it to start its tests from a database that already holds data.
    """
    return None


def _state_follows_the_history(url: str) -> None:
    """Fail when a running round's stored state is not what the rules give: a write forgot to post.

    Every test is a case: what it did through the tool is worked out again from the history and compared, row by row.
    A database migrated below the stored state (a test of a migration) holds no table to compare. The comparison works
    every pair out by the rules, which a page no longer does: the large project's statement stop is not its budget.
    """
    from tests.performance import kept

    differ = kept._differences(url)
    assert not differ, f"the stored state or patterns differ from the history (key, stored, by the rules): {differ[:5]}"


@pytest.fixture(scope="session")
def pg_admin():
    """Return the maintenance url of `test-db`, read once per run."""
    return pg.admin_url()


@pytest.fixture(scope="session")
def pg_template(pg_admin):
    """Return this run's template database url, migrated once; every test's database is a copy of it."""
    from app.infrastructure import migrate
    from app.infrastructure.db import dispose_engines

    url = pg.create_template(pg_admin)
    migrate.upgrade_to_head(url)
    dispose_engines()
    yield url
    pg.drop(pg_admin, pg.TEMPLATE)
    pg.release_process()


@pytest.fixture
def make_database(pg_admin, pg_template):
    """Return a factory for fresh databases copied from the template, all dropped when the test ends.

    The factory takes the name of another template database to copy from, in place of the empty one.
    """
    made: list[str] = []

    def make(template: str | None = None) -> str:
        name, url = pg.clone(pg_admin, template or pg.TEMPLATE)
        made.append(name)
        return url

    yield make
    for name in made:
        pg.drop(pg_admin, name)


@pytest.fixture(autouse=True)
def no_database():
    """Point RELAYQA_DATABASE_URL at nothing for every test: a test gets a database only by asking for one.

    Its own MonkeyPatch, not the test's: it is set up before every other fixture and undone after them all.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("RELAYQA_DATABASE_URL", NO_DATABASE_URL)
        yield


@pytest.fixture
def database(no_database, database_template, request):
    """Give the test its own fresh, migrated database, and point RELAYQA_DATABASE_URL at it for the whole test.

    Asked for by `project`, `world`, `client`, `raw_db`, `build` and `rich`, or by name. The databases are made before
    `monkeypatch` is asked for, so they are dropped after the test's patches are undone. A test that takes `project`
    gets a copy of `project_snapshot`, and one that takes `rich` a copy of `rich_snapshot`, unless its module sets a
    template of its own. The state check runs after it.
    """
    template = database_template
    if template is None and "rich" in request.fixturenames:
        template = request.getfixturevalue("rich_snapshot").name
    elif template is None and "project" in request.fixturenames:
        template = request.getfixturevalue("project_snapshot").name
    url = request.getfixturevalue("make_database")(template)
    request.getfixturevalue("monkeypatch").setenv("RELAYQA_DATABASE_URL", url)
    yield url
    from app.infrastructure.db import dispose_engines

    dispose_engines()
    _state_follows_the_history(url)


@pytest.fixture
def project(database, database_template, isolated_data_dir, request):
    """Return alpha, the test project: this test's database is a copy of `project_snapshot`, and its data folder too."""
    assert database_template is None, "a module with a template of its own builds its project itself"
    shutil.copytree(request.getfixturevalue("project_snapshot").data_dir, isolated_data_dir, dirs_exist_ok=True)
    return ALPHA["slug"]


@pytest.fixture
def build(project) -> Build:
    """Return the way to build this test's data in alpha, through the commands (tests/build.py)."""
    return Build(project)


@pytest.fixture
def clock(monkeypatch):
    """Return a block in which the tickets' writes stamp hours back or at a moment: the timeline is append-only.

    After the block they stamp the real time again, so a later write of the test is not stamped in the past.
    """
    now = utcnow()

    @contextlib.contextmanager
    def back(hours=0, at=None):
        moved = at or now - timedelta(hours=hours)
        with monkeypatch.context() as patch:
            for module in ("tickets", "lifecycle"):
                patch.setattr(f"app.tickets.{module}.utcnow", lambda: moved)
            yield moved

    return back


@pytest.fixture(scope="session")
def project_snapshot(pg_admin, pg_template, tmp_path_factory):
    """Build alpha, the test project with the people of PEOPLE, once a worker, through the commands: no app starts.

    No account and no session is made: an entry test proves its person when it first sends a request
    (tests/entries/conftest.py).
    """
    from app.infrastructure.db import dispose_engines

    name, url = pg.clone(pg_admin)
    data_dir = tmp_path_factory.mktemp("alpha") / "data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("RELAYQA_DATA_DIR", str(data_dir))
        patch.setenv("RELAYQA_DATABASE_URL", url)
        new_project(ALPHA["slug"], ALPHA["name"])
        dispose_engines()
    yield SimpleNamespace(name=name, data_dir=data_dir)
    pg.drop(pg_admin, name)


@pytest.fixture(scope="session")
def rich_snapshot(pg_admin, pg_template, tmp_path_factory):
    """Build alpha with every kind of data (`tests/rich_project.py`) once a worker, through `build`: no app starts.

    A test that takes `rich` gets a copy of its database and its data folder, so building it again is not needed.
    """
    from app.infrastructure.db import dispose_engines

    name, url = pg.clone(pg_admin)
    data_dir = tmp_path_factory.mktemp("rich") / "data"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("RELAYQA_DATA_DIR", str(data_dir))
        patch.setenv("RELAYQA_DATABASE_URL", url)
        facts = build_rich_project(ALPHA["slug"], ALPHA["name"])
        dispose_engines()
    yield SimpleNamespace(name=name, data_dir=data_dir, facts=facts)
    pg.drop(pg_admin, name)


@pytest.fixture
def rich(database, isolated_data_dir, rich_snapshot):
    """Return alpha with every kind of data: this test's database and data folder are copies of `rich_snapshot`.

    It answers the project's `build` and the facts a test asserts on (`build_rich_project`). A test that takes `rich`
    takes neither `project` nor `build`: alpha is `rich`'s.
    """
    shutil.copytree(rich_snapshot.data_dir, isolated_data_dir, dirs_exist_ok=True)
    return copy.deepcopy(rich_snapshot.facts)
