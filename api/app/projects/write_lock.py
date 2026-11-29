"""The project's write lock (CONTEXT.md, Project write lock): what every write to a project's state waits for.

A PostgreSQL advisory lock held to the transaction's end (ADR 0004). Its order, the same in every write: the
all-project gate first (shared by every writer, exclusive for the end of all of a person's memberships), then the
projects' keys in the order of their ids, then any row lock. Every writer of a running round's state and balances
holds it (`state.post`, `state.open_round`, `state.post_result`, `rounds.close_round`), so a check created as a round
starts, or a round closed as a check changes, reads what the other committed instead of missing it: each statement
after the wait sees the other's rows (READ COMMITTED). What a write read before the wait is stale after it:
`hold_and_read` reads it again, once, and the roles the session kept are forgotten at each wait, so a write checks its
permission after the lock, on the roles read under it (`InProject.roles_under_lock`); a read checks first and takes no
lock. The lock is sent once in a transaction, however many modules of a write ask.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TypeVar

from sqlalchemy import Integer, func, inspect, literal, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session, SessionTransaction

from app.projects.models import Project
from app.infrastructure.scope import PROJECT_KEY

# The lock's first key, with the project's id as its second: any fixed number, the same in every server. The second
# key 0 is reserved for the shared/exclusive all-project gate.
WRITE_LOCK = 72510003

# A row `hold_and_read` reads again.
Row = TypeVar("Row")

# The session's `info` key of what the lock holds in the transaction (`_Held`).
_HELD = "write_lock_held"

# The session's `info` key of the roles it kept by person's id (`memberships.roles_in`), forgotten at each wait.
_KEPT_ROLES = "kept_roles"


@dataclass
class _Held:
    """What the session's transaction holds of the lock: the projects locked, and the rows loaded before a wait.

    `transaction` is the session's innermost transaction when the lock was sent: a savepoint rolled back gives back what
    was taken in it, so the lock counts as held only while that transaction is still open. `stale` are the identity
    keys of the rows the session held at each wait, until `hold_and_read` reads one again.
    """
    transaction: SessionTransaction
    projects: set[int] = field(default_factory=set)
    stale: set[tuple] = field(default_factory=set)


def _current(session: Session) -> SessionTransaction | None:
    """Return the session's innermost open transaction, or None."""
    return session.get_nested_transaction() or session.get_transaction()


def _held(session: Session) -> _Held | None:
    """Return what the lock holds in the session's open transaction, or None when the lock was not sent in it."""
    held = session.info.get(_HELD)
    if held is None or not held.transaction.is_active:
        return None
    transaction = _current(session)
    while transaction is not None and transaction is not held.transaction:
        transaction = transaction.parent
    return held if transaction is not None else None


def kept_roles(session: Session) -> dict[int, frozenset[str]]:
    """Return the roles the session keeps by person's id, read since the lock's last wait.

    A role change holds the same lock, so roles read before a wait may be stale after it: the lock forgets them each
    time it waits, and the next ask reads them as the lock lets it.
    """
    return session.info.setdefault(_KEPT_ROLES, {})


def hold_write_lock(session: Session, project_ids: list[int] | None = None, *, all_projects: bool = False) -> None:
    """Wait for, and hold to the transaction's end, the project's write lock.

    The session that sees every project locks them all, in the order of their ids, or the projects named. Lifecycle
    writes refresh the ticket after waiting, before resolving and checking its transition. Counter, membership and
    owner-grant writes that lead into these paths take the project lock before their row locks, so closing a ticket
    can lift blocks in the same order as a save.

    Writers first share key 0. Ending all memberships holds it exclusively instead, before reading memberships, so
    concurrent admissions cannot expand the lock scope during removal. Acquire the exclusive mode before any
    project locks; it protects every project, including projects created while removal is running.

    A call whose projects the transaction holds already sends nothing: the lock is held to the transaction's end, and
    a save reaches it from each module it writes. The exclusive gate is sent at each call. Each wait sent forgets the
    session's kept roles (`kept_roles`), so the roles asked after it are read as the lock lets them.
    """
    if all_projects:
        session.execute(select(func.pg_advisory_xact_lock(WRITE_LOCK, 0)))
        session.info.pop(_KEPT_ROLES, None)
        return
    project = session.info.get(PROJECT_KEY)
    if project_ids is not None:
        projects = sorted(project_ids)
    elif project is not None:
        projects = [project]
    else:
        projects = session.scalars(select(Project.id).order_by(Project.id)).all()
    held = _held(session)
    if held is not None and held.projects.issuperset(projects):
        return
    stale = set(session.identity_map.keys())
    session.info.pop(_KEPT_ROLES, None)
    session.execute(select(func.pg_advisory_xact_lock_shared(WRITE_LOCK, 0)))
    if held is None:  # after the first statement: a session begins its transaction with it
        held = session.info[_HELD] = _Held(_current(session))
    held.stale.update(stale)
    if projects:
        # Sort the input before evaluating the volatile lock expression, in one statement however many projects.
        project_id = func.unnest(literal(projects, ARRAY(Integer))).column_valued("project_id")
        session.execute(select(func.pg_advisory_xact_lock(WRITE_LOCK, project_id))
                        .order_by(project_id)).all()
        held.projects.update(projects)


def hold_and_read(session: Session, read: Callable[[], Row], *, key_share: bool = False) -> Row:
    """Wait for the project's write lock with nothing the caller changed flushed, then read the row; return it.

    `read` finds the row after the wait (None for none, which is returned as it is). A row the session held since
    before the lock's wait is read again once, or it would keep what another write committed meanwhile; a row loaded
    after the wait is read as the lock lets it, and is not. `key_share` also locks the row against a change of its key,
    as a ticket's lifecycle does, so that row is read again whenever it was loaded.
    """
    with session.no_autoflush:
        hold_write_lock(session)
        row = read()
        if row is not None:
            stale, key = _held(session).stale, inspect(row).identity_key
            if key_share or key in stale:
                session.refresh(row, with_for_update={"key_share": True} if key_share else None)
                stale.discard(key)
    return row
