"""Decide who holds a round’s checks, how its parts change hands, and which holders hear about it."""
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import Integer, Text, func, insert, literal, or_, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure import permissions
from app.infrastructure.catalog import TESTER_ROLE
from app.infrastructure.errors import DomainError
from app.rounds.models import Round, RoundPart, RoundProgress
from app.checks.models import Check, Node
from app.projects.models import Membership
from app.identity.models import Person
from app.infrastructure.scope import PROJECT_KEY
from app.rounds import state
from app.rounds.holders import held
from app.projects.availability import back_at_work
from app.projects.memberships import assignable_to, roles_of
from app.projects.team import Ball, Team
from app.projects.work import is_free, is_mine, require_free, worker_id
from app.rounds.progress import in_running_round
from app.infrastructure.bell import detail, notify


def round_relations(rnd: Round, person: Person) -> frozenset[str]:
    """Return the person's relations to a round: its starter, or the owner of the agent that started it, or none."""
    started = rnd.started_by == person.id or any(agent.id == rnd.started_by for agent in person.agents)
    return frozenset({permissions.ROUND_STARTER}) if started else frozenset()


def starter_has_check_held_by(session: Session, person: Person, member: Person) -> bool:
    """Return whether a running round the person `person` or their agent started has a check the member holds. One query."""
    return session.scalar(
        select(RoundProgress.round_id).join(Round, Round.id == RoundProgress.round_id)
        .where(Round.status == "running", Round.started_by.in_([person.id, *(a.id for a in person.agents)]),
               RoundProgress.holder_id == member.id, RoundProgress.total > 0).limit(1)) is not None


def free_holder(person: Person, holder):
    """Return the SQL condition "a check this holder holds is free for this person".

    No one holds it, it is the person's work (`worker_id`), or its holder is away. `holder` is a column or
    a value.
    """
    away = select(Membership.person_id).where(Membership.removed_at.is_(None), Membership.away_since.is_not(None))
    return or_(holder.is_(None), holder == worker_id(person), holder.in_(away))


def holders(session: Session, rnd: Round, check_ids: list[int]) -> dict[int, int | None]:
    """Return {check id: the id of the person who holds it in the round, or None}. One query (`state.holders`)."""
    found = state.holders(session, {(rnd.id, check_id) for check_id in check_ids})
    return {check_id: found.get((rnd.id, check_id), (None, None))[0] for check_id in check_ids}


def require_taken(session: Session, holder_id: int | None, person: Person, code: str) -> None:
    """Refuse a result on a check that is not the person's work (a check is taken by a press).

    Raises:
        DomainError: CHECK_NOT_TAKEN for a check no one holds or an away person holds.
    """
    if is_mine(holder_id, person):
        return
    require_free(session, holder_id, person)
    raise DomainError("CHECK_NOT_TAKEN", code=code)


def require_mine(holder_ids, person: Person) -> None:
    """Refuse an act on a place of a round unless every check it holds is the person's work (`is_mine`).

    Raises:
        DomainError: PART_NOT_YOURS.
    """
    if not all(is_mine(holder_id, person) for holder_id in holder_ids):
        raise DomainError("PART_NOT_YOURS")


def _checks_held(session: Session, rnd: Round, node: Node | None, checks: list[Check]) -> dict[int | None, int]:
    """Return {holder: how many} of the round's checks at a place, or refuse a place that holds none.

    A place is a section or branch, the whole round (`checks` empty), or the checks picked: each must be one the round
    counts. Read from the balances for a section, a branch or the whole round; for checks, the rule
    (`progress.in_running_round`) and `held`. One query however many checks.

    Raises:
        DomainError: PART_NOT_IN_ROUND.
    """
    if checks:
        ids = [check.id for check in checks]
        h = held([rnd.id], list({check.node_id for check in checks}), ids)
        stmt = (select(h.c.holder_id, func.count()).select_from(Check).join(h, h.c.check_id == Check.id)
                .where(Check.id.in_(ids), Check.is_active.is_(True), in_running_round(rnd.id, rnd.scope))
                .group_by(h.c.holder_id))
        counts = {holder: count for holder, count in session.execute(stmt)}
        if sum(counts.values()) != len(ids):
            raise DomainError("PART_NOT_IN_ROUND", number=rnd.number)
        return counts
    stmt = (select(RoundProgress.holder_id, func.sum(RoundProgress.total)).where(RoundProgress.round_id == rnd.id)
            .group_by(RoundProgress.holder_id))
    if node is not None:
        stmt = stmt.join(Node, Node.id == RoundProgress.node_id).where(Node.path.like(node.path + "%"))
    counts = {holder: count for holder, count in session.execute(stmt) if count}
    if not counts:
        raise DomainError("PART_NOT_IN_ROUND", number=rnd.number)
    return counts


def _class_head(session: Session, rnd: Round, holder_id: int, act: str, done_by: Person) -> int | None:
    """Return the first part of the round's open class of this holder, act and `done_by`; none when a new part starts one.

    A class is open while its first part is not ended. One query, by `ix_round_parts_class`.
    """
    ended = aliased(RoundPart)
    return session.scalar(
        select(RoundPart.id).outerjoin(ended, ended.ends_part_id == RoundPart.id)
        .where(RoundPart.round_id == rnd.id, RoundPart.holder_id == holder_id, RoundPart.act == act,
               RoundPart.done_by == done_by.id, RoundPart.kept_part_id.is_(None), ended.id.is_(None))
        .order_by(RoundPart.id.desc()).limit(1))


def _act(session: Session, rnd: Round, node: Node | None, checks: list[Check], holder_id: int | None, act: str,
         done_by: Person, at: datetime, reason: str | None = None) -> None:
    """Write one act on a place of the round: the newest row on it decides who holds its checks.

    The place is a section or branch, the whole round (`checks` empty), or the checks picked: a part row for each, all
    of one class, written together, and the balances of the places they sit in written again once. `holder_id` is whose
    queue the place goes to (an agent's act puts it in its owner's), None for the round's pool.
    """
    kept = _class_head(session, rnd, holder_id, act, done_by) if holder_id is not None else None

    def part(check: Check | None) -> RoundPart:
        return RoundPart(round_id=rnd.id, node_id=node.id if node else None, check_id=check.id if check else None,
                         holder_id=holder_id, act=act, reason=reason, done_by=done_by.id, at=at, kept_part_id=kept)

    parts = [part(check) for check in checks] or [part(None)]
    session.add(parts[0])
    session.flush()
    if len(parts) > 1:
        # a class is its first part: the parts after it keep it, unless the holder's open class already has a head
        for later in parts[1:]:
            later.kept_part_id = kept or (parts[0].id if holder_id is not None else None)
        session.add_all(parts[1:])
        session.flush()
    state.hold_write_lock(session)
    if checks:
        state.rebalance(session, [rnd.id], list({check.node_id for check in checks}))
    else:
        state.merge(session, rnd.id, node.id if node else None, holder_id,
                    (kept or parts[0].id) if holder_id else None, at)


def assign_part(session: Session, rnd: Round, node: Node | None, checks: list[Check], holder: Person,
                done_by: Person, at: datetime) -> int:
    """Assign a place of the round to a tester, whoever holds it now, and return how many checks it holds.

    `rnd` comes from `rounds.hold_running`: the holders are read under the project's write lock, as they are now.

    Assigning is not an act of the work.

    Raises:
        DomainError: ASSIGNEE_IS_AN_AGENT, ASSIGNEE_NOT_A_TESTER.
    """
    if holder.kind == "agent":  # its work is its owner's: assign the owner, as a ticket's assignment says
        raise DomainError("ASSIGNEE_IS_AN_AGENT")
    if "test" not in assignable_to(holder, roles_of(session, rnd.project_id, holder.id)):
        raise DomainError("ASSIGNEE_NOT_A_TESTER")
    held = _checks_held(session, rnd, node, checks)
    _act(session, rnd, node, checks, holder.id, "assign", done_by, at)
    return sum(held.values())


def take_part(session: Session, rnd: Round, node: Node | None, checks: list[Check], done_by: Person,
              at: datetime) -> dict[int, int]:
    """Take a place of the round into one's own queue: from the pool, or from an away person.

    `rnd` comes from `rounds.hold_running`: the holders are read under the project's write lock, as they are now.

    Return {the away person's id: how many of their checks were taken}; the pool's checks and one's own are not in it.
    """
    held = _checks_held(session, rnd, node, checks)
    for holder_id in held:
        require_free(session, holder_id, done_by)
    taken_from: dict[int, int] = {}
    for holder_id, count in held.items():
        if holder_id is not None and not is_mine(holder_id, done_by):  # free, so away
            taken_from[holder_id] = taken_from.get(holder_id, 0) + count
    back_at_work(session, done_by, at)
    _act(session, rnd, node, checks, worker_id(done_by), "take", done_by, at)
    return taken_from


def give_back_part(session: Session, rnd: Round, node: Node | None, checks: list[Check], done_by: Person,
                   reason: str | None, at: datetime) -> int:
    """Give back a place of one's queue to the round's pool, with a written reason, and return how many checks.

    `rnd` comes from `rounds.hold_running`: the holders are read under the project's write lock, as they are now.

    Raises:
        DomainError: GIVE_BACK_REASON_REQUIRED.
    """
    reason = (reason or "").strip()
    if not reason:
        raise DomainError("GIVE_BACK_REASON_REQUIRED")
    held = _checks_held(session, rnd, node, checks)
    require_mine(held.keys(), done_by)
    back_at_work(session, done_by, at)
    _act(session, rnd, node, checks, None, "give_back", done_by, at, reason)
    return sum(held.values())


def give_back_all_parts(session: Session, person: Person, lost: frozenset[str], left: bool, reason: str,
                        at: datetime) -> dict[int, int]:
    """Give back to its round's pool every check the person holds in a running round of the session's project.

    Return {the id of the starter of the round whose pool received the checks: how many}, for the line the owners are
    told; none when `lost` holds no tester role, the one role that holds a round's checks. The act is `left`
    with no reason as they leave, `give_back` with the tool's reason as they lose the tester role. One
    row a class of parts the person holds a check by, never one a check; a colleague's newer part inside theirs still
    decides its checks. Called before the membership or the roles change. The rows are written by an INSERT, which the
    project's scope does not reach: the project is named here, so the person's checks in their other projects stay
    theirs. Two statements and the merge of their balances, one when they hold nothing.
    """
    if TESTER_ROLE not in lost:
        return {}
    held = session.execute(
        select(Round.started_by, func.sum(RoundProgress.total)).join(RoundProgress, RoundProgress.round_id == Round.id)
        .where(RoundProgress.project_id == session.info[PROJECT_KEY], RoundProgress.holder_id == person.id,
               Round.status == "running").group_by(Round.started_by)).all()
    starters = {starter: count for starter, count in held if count > 0}
    if not starters:
        return {}
    # a balance's part is the first part of its class (`holders.held`'s `kept_part`): one row a class ends every part of it
    # each empty column typed: under DISTINCT an untyped NULL is text
    ended = (select(RoundProgress.project_id, RoundProgress.round_id, *(literal(None, Integer) for _ in range(3)),
                    literal("left" if left else "give_back"), literal(None if left else reason, Text),
                    literal(person.id), literal(at),
                    RoundProgress.part_id)
             .join(Round, Round.id == RoundProgress.round_id)
             .where(RoundProgress.project_id == session.info[PROJECT_KEY], RoundProgress.holder_id == person.id,
                    RoundProgress.part_id.is_not(None), Round.status == "running").distinct())
    session.execute(insert(RoundPart).from_select(
        ["project_id", "round_id", "node_id", "check_id", "holder_id", "act", "reason", "done_by", "at",
         "ends_part_id"], ended))
    state.merge_holder(session, person.id, at)
    return starters


# What each of a check's actions asks of the check's holder: "free" (no one holds it, it is the person's
# work, or its holder is away), enforced by `require_free`; "mine" (it is the person's work), enforced by
# `require_mine` for a place and `require_taken` for a result; None, no lock (assigning is not an act of the work).
# `check_actions` offers by the same word its engine enforces. Its keys are `permissions.CHECK_ACTIONS`.
CHECK_LOCKS: dict[str, str | None] = {"record_result": "mine", "assign_part": None, "take_part": "free",
                                      "give_back_part": "mine"}


def check_actions(session: Session, rnd: Round | None, check: Check, person: Person,
                  roles: frozenset[str]) -> list[str]:
    """Return a check's actions in the round this person may take now: the table, their relations, and the lock.

    None in no round or a closed one. Each action's lock is its word in CHECK_LOCKS. Taking a check that is already
    the person's is the one exception: not offered, though `take_part` accepts it, since a place taken may mix the
    person's checks and the pool's.
    """
    if rnd is None or rnd.status != "running":
        return []
    return held_check_actions(session, rnd, holders(session, rnd, [check.id]).get(check.id), person, roles)


def held_check_actions(session: Session, rnd: Round, holder: int | None, person: Person,
                       roles: frozenset[str], away: Collection[int] | None = None) -> list[str]:
    """Return a check's actions in a running round for the holder already read (None: the pool), as `check_actions`.

    The tile's card reads the holder for its own line and asks this with it. A read of many
    checks passes `away`, the away members' ids it read once.
    """
    mine = is_mine(holder, person)
    admits = {None: True, "free": is_free(session, holder, person, away), "mine": mine}
    return [c for c in permissions.allowed_on(person, roles, round_relations(rnd, person), permissions.CHECK_ACTIONS)
            if admits[CHECK_LOCKS[c]] and not (c == "take_part" and mine)]


def unclear_ball(starter_id: int, writer_id: int, team: Team) -> Ball:
    """Return whose turn an "unclear" check is: the owners, the round's starter, the text's writer.

    The starter and the writer count while they are members. An agent's text is its owner's: the caller passes the owner.

    Away changes nothing: any of the three answers a question about a text, and the first rewrite settles it for all.
    """
    return Ball(frozenset(p for p in (starter_id, writer_id) if p in team.members), True)


def check_ball(holder_id: int | None, starter_id: int, team: Team) -> Ball:
    """Return whose turn a check of a running round that waits for a result is.

    Its holder; while they are away, the round's starter and the owners. In the round's pool (no holder, or a holder
    who left: `holders.held` reads none), its starter, or the owners while the starter is away or has left.
    """
    if team.here(holder_id):
        return Ball(frozenset({holder_id}), False)
    starter = frozenset({starter_id}) if team.here(starter_id) else frozenset()
    if holder_id is not None:
        return Ball(starter, True)
    return Ball(starter, False) if starter else Ball(frozenset(), True)


def blocked_ball(starter_id: int, team: Team) -> Ball:
    """Return whose turn a check blocked by a note is: the round's starter, or the owners while they are not here.

    Nothing in the tool lifts such a block, so someone must decide on it.
    """
    return Ball(frozenset({starter_id}), False) if team.here(starter_id) else Ball(frozenset(), True)


def parts_assigned(session: Session, rnd: Round, place: str, checks: int, holder_id: int, done_by: Person,
                   at: datetime, node_id: int | None = None) -> None:
    """Tell a tester that a part of a round was assigned to them: how many checks, of which place, in which round."""
    if holder_id != done_by.id:
        notify(session, "parts_assigned", holder_id, done_by=done_by.id, project_id=rnd.project_id, at=at,
               detail=detail(checks=checks, place=place, round=rnd.number, round_id=rnd.id,
                             node_id=node_id))


def checks_joined(session: Session, rnd: Round, place: str, node_id: int | None, checks: int, holder_id: int,
                  done_by: Person, at: datetime) -> None:
    """Tell a holder that checks joined their part of a running round: how many, of which place, in which round."""
    if holder_id != done_by.id:
        notify(session, "checks_joined", holder_id, done_by=done_by.id, project_id=rnd.project_id, at=at,
               detail=detail(checks=checks, place=place, round=rnd.number, round_id=rnd.id, node_id=node_id))


def parts_given_back(session: Session, rnd: Round, checks: int, reason: str, done_by: Person, at: datetime) -> None:
    """Tell a round's pool's owner that a tester gave checks back to it, with the reason: the starter, or an agent's owner."""
    owner_id = worker_id(session.get(Person, rnd.started_by))
    if owner_id != done_by.id:
        notify(session, "parts_given_back", owner_id, done_by=done_by.id, project_id=rnd.project_id, at=at,
               detail=detail(checks=checks, round=rnd.number, round_id=rnd.id, reason=reason))
