"""The command tests' fixtures: open a project's world for a person and call a command, with no entry."""
import contextlib
import dataclasses
import pathlib
import sys
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from time import monotonic

import pytest
from sqlalchemy import event, text

from app.identity.proven import ProvenPerson
from app.admin import commands as commands_admin
from app.views import commands as commands_views
from app.projects.world import in_project
from app.identity.proven import person_of_session
from app.infrastructure.sessions import outside_projects
from app.rounds import commands as commands_rounds
from app.tickets import commands as commands_tickets
from app.infrastructure.errors import DomainError
from tests.build import NO_PERSON_ID, SECTION_TITLE, person_id, proven

# The elements of the two checks of the `section` fixture.
FIRST = "أول"
SECOND = "ثان"


def proved(token, *, now=None, renew=True) -> ProvenPerson:
    """Return the proven person of a session's token, through the proof an entry uses: for a test about sessions."""
    return person_of_session(token, ip=None, lang="en", now=now, renew=renew)


@pytest.fixture
def world(project):
    """Return a factory that opens the test project's world: `with world("owner") as ctx:`, then call a command.

    `world(None)` opens it for nobody, which `in_project` refuses as it refuses a person who is no member.
    """

    def open_world(person="owner", *, lang="en"):
        return in_project(project, proven(person, lang=lang))

    return open_world


@pytest.fixture
def section(build):
    """Return the section USR (the users) with its two checks: USR-001 holds `FIRST` and USR-002 holds `SECOND`."""
    return build.section(SECTION_TITLE, "USR", checks=(FIRST, SECOND))


@pytest.fixture
def items_section(build):
    """Return the section the tickets' tests open their tickets in: the items, its checks ITM."""
    return build.section("الأصناف", "ITM")


def twice_at_once(job: Callable[[], object], hold: Callable[[Callable], None], lock_key: int) -> list:
    """Call `job` in two threads, each its own session, the second while the first is held; return both results.

    `hold(pause)` makes the first thread call `pause()` inside its job, after its reads. The first is
    released once the second waits on the advisory lock `lock_key` (the fix) or has ended (no fix), so both outcomes
    are deterministic; a timeout fails the test, never passes it.
    """
    inside, release, results = threading.Event(), threading.Event(), {}

    def pause():
        if threading.current_thread().name == "first":
            inside.set()
            assert release.wait(10), "the test did not release the first"

    hold(pause)

    def go(name):
        results[name] = job()

    first = threading.Thread(target=go, args=("first",), name="first")
    second = threading.Thread(target=go, args=("second",), name="second")
    first.start()
    assert inside.wait(10), "the first never reached its pause"
    second.start()
    deadline = monotonic() + 10
    with outside_projects() as session:
        while second.is_alive() and not session.scalar(text(
                "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND objid = :key AND NOT granted "
                "AND database = (SELECT oid FROM pg_database WHERE datname = current_database())"), {"key": lock_key}):
            session.commit()
            assert monotonic() < deadline, "the second neither waited on the lock nor ended"
    release.set()
    first.join(10)
    second.join(10)
    assert not first.is_alive() and not second.is_alive(), "a job did not finish"
    assert set(results) == {"first", "second"}, "a job raised"
    return [results["first"], results["second"]]


def wait_for_contender(backend: int, future: Future, reached: threading.Event | None = None) -> None:
    """Return once the contender's session waits on a lock, or once `reached` is set; fail when it does neither.

    `backend` is the contender's `pg_backend_pid()`, which a stand-in of the test records; PostgreSQL's
    `pg_stat_activity` says whether that backend waits on a lock. `reached` is a point the test names: with the
    protection broken, the contender gets there without waiting, and the test's own asserts then fail by name. The
    wait fails when the contender's future ended first, and when 10 s pass: a deadline never passes the test.
    """
    reached = reached or threading.Event()
    deadline = monotonic() + 10
    with outside_projects() as session:
        while monotonic() < deadline:
            if reached.wait(0.01):
                return
            if future.done():
                raise AssertionError("the contender ended before it waited on a lock") from future.exception()
            waiting = session.scalar(text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                                     {"pid": backend})
            if waiting == "Lock":
                return
            session.commit()  # PostgreSQL's statistics snapshot advances only with a new transaction
    pytest.fail("the contender neither waited on a lock nor reached the point the test names")


def while_the_first_is_held(world, monkeypatch, where, name, first, second):
    """Run `first`, held by a stand-in for `where.name` once it holds its lock, while `second` waits for it.

    `first` and `second` are (the person, an act of their world); a refusal the second raises is its answer. The stand-in
    calls the real function, then holds the first thread until the second waits on a lock: it waits at its first
    protected read with the lock kept, and ends before it waits without it (`wait_for_contender` fails on that, by its
    message). Return both answers.
    """
    reached, release, known, backend = threading.Event(), threading.Event(), threading.Event(), []
    real = getattr(where, name)

    def held(*args, **kwargs):
        answer = real(*args, **kwargs)
        if threading.current_thread().name.startswith("first"):
            reached.set()
            assert release.wait(15), "the test did not release the first"
        return answer

    monkeypatch.setattr(where, name, held)

    def act(person, job, record):
        try:
            with world(person) as ctx:
                if record:
                    ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
                    backend.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
                    known.set()
                return job(ctx)
        except DomainError as refusal:
            if not record:
                raise  # the first's refusal is the test's fault: it surfaces where `until` waits for it
            return refusal  # the second's: the world rolled back, and the refusal is its answer

    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="first") as firsts:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="second") as seconds:
            started = firsts.submit(act, *first, False)
            try:
                until(reached, started, "the first never reached its stand-in")
                contender = seconds.submit(act, *second, True)
                until(known, contender, "the second never opened its session")
                wait_for_contender(backend[0], contender)
            finally:
                release.set()
            return started.result(timeout=15), contender.result(timeout=15)


def until(event, future, message):
    """Wait for the event; when the job that should set it ends first, raise what the job raised (or `message`)."""
    deadline = monotonic() + 15
    while not event.wait(0.01):
        if future.done():
            future.result()
            raise AssertionError(message)
        assert monotonic() < deadline, message


def refused(call: Callable, *args, **kwargs) -> DomainError:
    """Call the command and return the refusal it answers; fail when it answers."""
    with pytest.raises(DomainError) as caught:
        call(*args, **kwargs)
    return caught.value


def read_bell(who):
    """Return the person's bell: their notifications across their projects."""
    return commands_views.my_notifications(proven(who))


def logged_details(admin, event_type: str) -> list[str]:
    """Return the detail of every security event of this type, oldest first, as the admin reads the whole log."""
    return [e.detail for e in reversed(commands_admin.admin_security_log(admin).events)
            if e.event_type == event_type]


def read_check(world, code, scope="all"):
    """Return the check page as the owner reads it."""
    with world("owner") as ctx:
        return commands_views.check_page(ctx, code, scope)


def read_ticket(world, code, who="owner"):
    """Return the ticket page as the person reads it: its allowed actions and its lanes' `mine` are theirs."""
    with world(who) as ctx:
        return commands_tickets.ticket_page(ctx, code)


def read_lookups(world, who="owner"):
    """Return the lookups of the project's frame, as the person reads them."""
    with world(who) as ctx:
        return commands_views.bootstrap(ctx).lookups


def read_tickets(world, who="owner", **filters):
    """Return one kind's tab of the tickets table as the person reads it; `filters` are `TicketFilters`' fields."""
    with world(who) as ctx:
        return commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(**filters))


def read_ticket_codes(world, who="owner", **filters):
    """Return the codes of one kind's tab of the tickets table, in the order the person reads them."""
    return [row.code for row in read_tickets(world, who, **filters).rows]


def read_board(world, who="owner"):
    """Return the tickets' board as the person reads it: its cards' `mine` and `pool` are theirs."""
    with world(who) as ctx:
        return commands_tickets.board(ctx)


def read_counts(world, node_id):
    """Return the counts of a section's or branch's page."""
    with world("owner") as ctx:
        return commands_views.node_page(ctx, node_id).counts


def read_rounds(world):
    """Return the rounds of the rounds page, newest first."""
    with world("owner") as ctx:
        return commands_rounds.round_list(ctx).rounds


def read_node_checks(world, node_id):
    """Return every check row of a node's page, place by place in tree order, each place's read as its act sends it."""
    with world("owner") as ctx:
        page = commands_views.node_page(ctx, node_id)
        return [row for place in [page.own, *page.children] if place.checks
                for row in commands_views.place_checks(ctx, node_id, place.id, "all", "all", 0, 200, None).rows]


def read_next(world, round_id, code):
    """Return where "save and next" goes after the check, as the route answers it after a save."""
    with world("owner") as ctx:
        return commands_rounds.next_check(ctx, round_id, code)


def read_round_page(world, who="owner", **asked):
    """Return the round's page as the person reads it; `asked` are `round_page`'s open_node, at, scope, with_window."""
    with world(who) as ctx:
        return commands_views.round_page(ctx, **asked)


def read_window(world, node_id, scope="all", offset=0, limit=104, at=None):
    """Return a window of the place's tiles, as the map's card reads it when it opens."""
    with world("owner") as ctx:
        return commands_views.tile_page(ctx, node_id, scope, offset, limit, at)


def read_card(world, code, who="owner"):
    """Return what a tile's hover card shows."""
    with world(who) as ctx:
        return commands_views.tile_card(ctx, code)


@pytest.fixture
def count_queries():
    """Counts SQL statements a block runs against the database."""

    @contextlib.contextmanager
    def counter(slug):
        from app.infrastructure.db import get_engine

        engine = get_engine()
        statements: list[str] = []

        def listener(_conn, _cursor, statement, *_args):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", listener)
        try:
            yield statements
        finally:
            event.remove(engine, "before_cursor_execute", listener)

    return counter


# The app's code: a statement's places are its frames under it.
_APP = pathlib.Path(__file__).resolve().parents[2] / "app"


@dataclasses.dataclass(frozen=True)
class Sent:
    """A statement a block sent: its text, its values, and the app's frames that sent it, innermost first."""

    statement: str
    values: str
    places: tuple[str, ...]


def _app_places() -> tuple[str, ...]:
    """Return the frames under `api/app` of the current stack, innermost first, as `file.py · function`."""
    places = []
    frame = sys._getframe(1)
    while frame is not None:
        path = pathlib.PurePath(frame.f_code.co_filename)
        if _APP in path.parents:
            places.append(f"{path.relative_to(_APP).as_posix()} · {frame.f_code.co_name}")
        frame = frame.f_back
    return tuple(places)



# The row `trace_statements` keeps where a transaction begins: no statement is sent for it.
BEGUN = "BEGIN"


@pytest.fixture
def trace_statements():
    """Keep each SQL statement a block runs, with its values and the app's places that sent it, as `Sent` rows.

    A transaction's start is a row too, `BEGUN`, so a reader sees which statements share a transaction.
    """

    @contextlib.contextmanager
    def tracer(slug):
        from app.infrastructure.db import get_engine

        engine = get_engine()
        sent: list[Sent] = []

        def listener(_conn, _cursor, statement, parameters, *_args):
            sent.append(Sent(statement, repr(parameters), _app_places()))

        def began(_conn):
            sent.append(Sent(BEGUN, "", _app_places()))

        event.listen(engine, "before_cursor_execute", listener)
        event.listen(engine, "begin", began)
        try:
            yield sent
        finally:
            event.remove(engine, "before_cursor_execute", listener)
            event.remove(engine, "begin", began)

    return tracer


@pytest.fixture
def count_rows():
    """Counts the rows the SELECT statements of a block return from the database."""

    @contextlib.contextmanager
    def counter():
        from app.infrastructure.db import get_engine

        engine = get_engine()
        rows: list[int] = []

        def listener(_conn, cursor, statement, *_args):
            if statement.lstrip().upper().startswith(("SELECT", "WITH")) and cursor.rowcount > 0:
                rows.append(cursor.rowcount)

        event.listen(engine, "after_cursor_execute", listener)
        try:
            yield rows
        finally:
            event.remove(engine, "after_cursor_execute", listener)

    return counter
