"""Which checks joined a running round by an act, and who holds them there.

An act tells through `tell_after` (an act on checks that exist) or `tell_new` (checks the act made), never by hand.
"""
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple, TypeVar

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.db import utcnow
from app.rounds.models import Round
from app.checks.models import Check, Node
from app.identity.models import Person
from app.checks.shapes import JoinedRound
from app.rounds import holders, parts
from app.rounds.progress import in_running_round
from app.checks.tree import is_live, places_under
from app.rounds.state import Pair

# made once: a fresh alias adapts its columns again on each use
_HOME, _ABOVE = aliased(Node), aliased(Node)

# What the act given to `tell_after` answers, handed back as it is.
Done = TypeVar("Done")

# The checks an act moves: their ids, or a place, which names every check at it and below it.
Checks = list[int] | Node


class _Place(NamedTuple):
    """A node a line can name: its id, its path and its title."""
    id: int
    path: str
    title: str


def _named(checks: Checks) -> tuple[Select | None, list[int] | None]:
    """Return the checks as `holders.held` takes them: (the places, None) for a place, (None, the ids) for ids.

    A place is named by its nodes, never as a list of the check ids under it: PostgreSQL estimated that list joined to
    the running rounds at 2 rows where it was 10,000, and read each check again by its id (30,002 of a section's
    42,614 buffers).
    """
    return (None, checks) if isinstance(checks, list) else (places_under(checks), None)


def _among(checks: Checks) -> ColumnElement[bool]:
    """Return the condition "the check is one of these", on the check's own row."""
    places, ids = _named(checks)
    return Check.id.in_(ids) if ids is not None else Check.node_id.in_(places)


def _counted_pairs(session: Session, checks: Checks) -> set[Pair]:
    """Return the pairs (running round, check) of these checks that their round counts now. One query.

    A check is counted when it is live and in the round's scope, taking one of its languages (`tree.is_live`,
    `progress.in_running_round`), the same rule the balances read.
    """
    return {(r, c) for r, c in session.execute(
        select(Round.id, Check.id).select_from(Check).join(Round, Round.project_id == Check.project_id)
        .where(Round.status == "running", _among(checks), is_live(), in_running_round(Round.id, Round.scope)))}


def _held_nodes(session: Session, joined: set[Pair], checks: Checks) -> dict[tuple[int, int], list[int]]:
    """Return {(round, holder): the node of each joined check they hold there}. One query."""
    h = holders.held(sorted({r for r, _ in joined}), *_named(checks))
    groups: dict[tuple[int, int], list[int]] = defaultdict(list)
    for round_id, check_id, node_id, holder_id in session.execute(
            select(h.c.round_id, h.c.check_id, h.c.node_id, h.c.holder_id).where(h.c.holder_id.is_not(None))):
        if (round_id, check_id) in joined:
            groups[(round_id, holder_id)].append(node_id)
    return groups


def _places_above(session: Session, node_ids: set[int]) -> dict[int, set[_Place]]:
    """Return {node: the places at it and above it}. One query, over the nodes alone, which a tree holds few of."""
    above = defaultdict(set)
    for home_id, node_id, path, title in session.execute(
            select(_HOME.id, _ABOVE.id, _ABOVE.path, _ABOVE.title).select_from(_HOME)
            .join(_ABOVE, _HOME.path.like(_ABOVE.path + "%")).where(_HOME.id.in_(node_ids))):
        above[home_id].add(_Place(node_id, path, title))
    return above


def _shared_place(above: dict[int, set[_Place]], node_ids: list[int]) -> _Place | None:
    """Return the deepest place over all of these nodes, or None when they share no section."""
    return max(set.intersection(*(above[n] for n in set(node_ids))), key=lambda place: len(place.path), default=None)


def _tell(session: Session, done_by: Person, before: set[Pair], checks: Checks,
          at: datetime) -> list[JoinedRound]:
    """Tell each holder the checks that joined their part by this act, and return every round they joined.

    `before` is `_counted_pairs` read before the act; the empty set for checks the act made. One line a holder and a
    round (`parts.checks_joined`); no line to the person who did it or to a place in the pool. Four reads however many checks:
    the pairs after, their holders, their rounds, their places.
    """
    joined = _counted_pairs(session, checks) - before
    if not joined:
        return []
    groups = _held_nodes(session, joined, checks)
    rounds = {rnd.id: rnd for rnd in session.scalars(select(Round).where(Round.id.in_({r for r, _ in joined})))}
    above = _places_above(session, {n for nodes in groups.values() for n in nodes}) if groups else {}
    for (round_id, holder_id), nodes in sorted(groups.items()):
        rnd, place = rounds[round_id], _shared_place(above, nodes)
        parts.checks_joined(session, rnd, place.title if place else f"#{rnd.number}", place.id if place else None,
                                 len(nodes), holder_id, done_by, at)
    counts = Counter(r for r, _ in joined)
    return [JoinedRound(round=rnd.number, checks=counts[rnd.id]) for rnd in sorted(rounds.values(), key=lambda r: r.number)]


def tell_after(session: Session, done_by: Person, checks: Checks,
               act: Callable[[], Done]) -> tuple[Done, list[JoinedRound]]:
    """Run an act on checks that exist, tell each holder the ones it made counted in a running round; return both.

    The act's own answer, and every round its checks joined. Which of the checks their running rounds count is
    read before the act and after it, and only the difference joined. The caller holds the project's write lock
    already (`checks.held_check`, `tree.held_node`), so no other write moves the count between the two reads.
    """
    before = _counted_pairs(session, checks)
    done = act()
    return done, _tell(session, done_by, before, checks, utcnow())


def tell_new(session: Session, done_by: Person, checks: list[int], at: datetime) -> list[JoinedRound]:
    """Tell each holder the checks an act made that joined their part, and return every round they joined.

    A check the act made was counted in no round before it. A batch calls this once for the whole act.
    """
    return _tell(session, done_by, set(), checks, at)
