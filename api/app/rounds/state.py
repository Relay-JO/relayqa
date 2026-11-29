"""A check's state in a round, kept as rows: what every read of a round looks up.

What a read needs of a check with a result in a round is recorded when it changes, not worked out on every read from the
results' history: whether the round counts it, its counted result, its steps, and whether it is partial, walked and
finished. A running round keeps no row for a check with no result: whether it counts it is the rule
(`progress.in_running_round`), worked out where a read draws it. The history stays the
truth. `post` works the pairs a change touches out by the rules (`counted.result_by_the_rule`, `progress.step_progress`)
and writes what differs; `post_result` writes a result's pair; `close` fixes a round as it closes; each row holds
its check's choice of languages, written with it, which a closed round keeps; `rebuild`
writes every round again. `_write` is the one writer of the rows: every change goes through it. Who holds a check
is not stored: it is the rule over the parts (`holders.held`). An act on a part or a change of a membership moves the
balances alone (`merge`, `merge_holder`, `rebalance`), never a row a check (a part of one row
moved 50,000 rows). A write writes the fact it adds and the balances of the places it touches. A holder's parts by one
act are one class with one balance.
"""
from typing import NamedTuple

from sqlalchemy import and_, case, delete, exists, false, func, insert, literal, null, or_, select, true, tuple_, update
from sqlalchemy.dialects.postgresql import aggregate_order_by, array_agg
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.orm import Session, aliased

from app.infrastructure.db import UtcDateTime
from app.rounds.models import CheckState, Result, Round, RoundLanguage, RoundPart, RoundProgress
from app.checks.models import Check, Node
from app.infrastructure.scope import PROJECT_KEY
from app.checks.checks import ChecksChanged
from app.projects.memberships import MembershipChanged
from app.rounds.counted import choice_kept, history_in, languages_left, result_by_the_rule, rows_of, takes_in_round
from app.projects.write_lock import hold_write_lock
from app.rounds.holders import held
from app.rounds.progress import counted_at_close, in_running_round, step_progress

CHUNK = 1000  # pairs in one DELETE, balances in one INSERT

# A round's balances, in round_progress's columns, and the column each outcome adds to.
MEASURES = ("total", "tested", "passed", "failed", "noted", "na", "unclear", "blocked", "partial", "waiting")
OUTCOME_COLUMN = {"pass": "passed", "fail": "failed", "note": "noted", "na": "na", "unclear": "unclear",
                  "blocked": "blocked"}
# A held balance's last acts (`_last_acts`), and a balance's columns that are not sums, in the order every value after
# MEASURES comes in
LAST_ACTS = ("last_act_at", "last_act_check_id", "done_by_last_act_at")
FACTS = ("last_tested_at", "since", "acted_at", *LAST_ACTS)
NO_ACTS = (None,) * len(LAST_ACTS)  # the last acts of a balance no one holds
# (project, round, node, holder, part): the first part of a held check's class (`holders.held`'s `kept_part`), none for the pool's
Key = tuple[int, int, int, int | None, int | None]


class State(NamedTuple):
    """A row of `check_states` beside its pair, in the table's columns."""
    project_id: int
    node_id: int
    counted: bool
    result_id: int | None
    outcome: str | None
    tested_at: object
    steps_total: int
    steps_recorded: int
    partial: bool
    walked: bool
    finished: bool
    languages: str | None
    product_language_ids: list[int] | None


Pair = tuple[int, int]  # (round id, check id)


def on_checks_changed(session: Session, signal: ChecksChanged) -> None:
    """Update the running rounds' state for the checks that changed."""
    post(session, check_ids=signal.check_ids)


def on_membership_changed(session: Session, signal: MembershipChanged) -> None:
    """Move the balances of the running rounds for the people who joined a project or left it.

    A person who left no longer holds: their balances merge into the pool's. A person who joins or comes back holds
    again the checks of the parts that name them: one query, and the rebalance of those rounds at the places those
    parts are on and under (a check's part, its check's place), every place when one is on a whole round; none when no
    part names them. The rounds' every place took 462ms for a member who held a round's branches on the large project,
    122ms at their places alone.
    """
    if signal.change == "left":
        for person_id in signal.person_ids:
            merge_holder(session, person_id)
        return
    ended = aliased(RoundPart)
    named = session.execute(
        select(RoundPart.round_id, RoundPart.node_id, Check.node_id).join(Round, Round.id == RoundPart.round_id)
        .outerjoin(Check, Check.id == RoundPart.check_id)
        .outerjoin(ended, ended.ends_part_id == func.coalesce(RoundPart.kept_part_id, RoundPart.id))
        .where(RoundPart.project_id == signal.project_id, RoundPart.holder_id.in_(signal.person_ids),
               Round.status == "running", ended.id.is_(None)).distinct()).all()
    if not named:
        return
    rounds = sorted({round_id for round_id, _, _ in named})
    tops = {place if place is not None else check_place for _, place, check_place in named}
    if None in tops:  # a part on a whole round
        rebalance(session, rounds)
        return
    above, under = aliased(Node), aliased(Node)
    rebalance(session, rounds, select(under.id).join(above, under.path.like(above.path + "%")).where(above.id.in_(tops)))


def post(session: Session, round_ids: list[int] | None = None, check_ids: list[int] | None = None) -> None:
    """Write what changed of these running rounds' pairs with a result, and work the balances they touch out again.

    The pairs are worked out from the history by the rules. The rounds given, or every running round of the session's
    project (of every project, in the session that sees them all); the checks given, or every check. A pair with none has no row. The balances: of the checks' places in
    each round when checks are given (`rebalance`, one branch each), else of the rounds' every place. A closed round is
    left as its close fixed it. Under `write_lock.hold_write_lock`, held to the end of the transaction: two
    changes at once (two saves of a check, a check deactivated as a round starts) would each work their pairs out
    without the other's rows, and the later commit would keep a state the history does not give.
    """
    hold_write_lock(session)
    rounds = _rounds(session, round_ids, "running")
    _write(session, _stored(session, rounds, check_ids), _computed(session, rounds, check_ids, closed=False))
    # The places as values, read once by the checks' ids: given as a subquery, PostgreSQL read every check of each
    # balance's place to find them (100,700 buffers for a hundred checks, against 18,001 for the whole write).
    places = (list(session.scalars(select(Check.node_id).where(Check.id.in_(check_ids)).distinct()))
              if check_ids is not None else None)
    rebalance(session, select(Round.id).where(*rounds), places)


def open_round(session: Session, round_ids: list[int]) -> None:
    """Write a round's start: its balances, one row a place, from one grouped read of its checks.

    Takes 41ms for a large project, where writing 270,160 rows took 21.9s. No state row is written: a round that
    starts holds no result, and no part, so each check is the pool's (`held` is not joined).
    """
    hold_write_lock(session)
    _insert_balances(session, [Round.id.in_(round_ids)])


def post_result(session: Session, pairs: list[Pair], held: dict[Pair, tuple[int | None, int | None]] | None = None,
                recorded: Result | None = None) -> None:
    """Write a result, or blocks lifted: the pairs' rows by the rules, and their places' balances moved by the difference.

    A pair's share before its first result is its share as not recorded (`_blank`): a result changes which outcome a
    pair counts, never whether the round counts it. The same statements for one pair or many (the blocks a ticket's
    close lifts). Under `write_lock.hold_write_lock`, as `post`. `held` is `holders` of the pairs when the caller
    worked it out under the lock already, as a save does: a result moves no part, so it still holds. `recorded` is the
    result a save wrote, which moves its balance's last acts (`_acted`); blocks lifted write none.
    """
    hold_write_lock(session)
    wanted = set(pairs)
    rounds, checks = _rounds(session, sorted({r for r, _ in wanted}), "running"), sorted({c for _, c in wanted})
    old = {pair: row for pair, row in _stored(session, rounds, checks).items() if pair in wanted}
    new = {pair: row for pair, row in _computed(session, rounds, checks, closed=False).items() if pair in wanted}
    _write(session, old, new)
    before = {pair: old.get(pair) or _blank(new.get(pair)) for pair in wanted}
    after = {pair: new.get(pair) or _blank(old.get(pair)) for pair in wanted}
    held = holders(session, wanted) if held is None else held
    _move(session, _moves(before, after, wanted, held))
    row = new.get((recorded.round_id, recorded.check_id)) if recorded is not None else None
    if row is not None and row.counted:
        _acted(session, (row.project_id, recorded.round_id, row.node_id,
                         *held.get((recorded.round_id, recorded.check_id), (None, None))), recorded)


def language_added(session: Session, round_id: int, language_id: int) -> None:
    """Write a language added to a running round: its pairs that take it move, and its balances are worked out again.

    With a language of its own before, no counted result changes: no result is in the new language yet, and "no
    language" rows count as they did. Nor does whether a pair counts: a row is kept for a check with a counted result,
    which took a language of the round already. A pair whose check takes the new language is partial when its result
    is a pass, fail, note or N/A, and is neither walked nor finished: a language is left. One UPDATE
    (4.8s for 15,000 pairs by `post`). Nor does a result or a holder move, so each balance keeps its last acts and no
    result is read (`rebalance`'s `keep_acts`). A round's first language changes counted results: it
    goes through `post`.
    """
    hold_write_lock(session)
    others = session.scalar(select(func.count()).select_from(RoundLanguage).where(
        RoundLanguage.round_id == round_id, RoundLanguage.product_language_id != language_id))
    if others == 0:
        post(session, [round_id])
        return
    session.execute(update(CheckState).where(
        CheckState.round_id == round_id, takes_in_round(round_id, CheckState.check_id, language_id, "running")).values(
        partial=or_(CheckState.partial, CheckState.outcome.in_(("pass", "fail", "note", "na"))),
        walked=False, finished=False).execution_options(synchronize_session=False))
    rebalance(session, [round_id], keep_acts=True)


def _blank(row: State | None) -> State | None:
    """Return a pair's row with its result columns cleared: its share as not recorded."""
    if row is None:
        return None
    return row._replace(result_id=None, outcome=None, tested_at=None, steps_recorded=0, partial=False, walked=False,
                        finished=False)


def close(session: Session, rnd: Round) -> None:
    """Fix a round's state as it closes: a check holding its counted result counts, and its balance with it.

    The rows are those of the checks with a result; a check with none is the closed round's by its log
    (`progress.counted_at_close`). No one holds a check of a closed round: its balances are merged into the pool's,
    with no `since`. Nothing writes the round's rows again: a later change of a check changes no closed round. Each
    row holds its check's choice of languages, written with it while the round ran (`_computed`), which the
    round's report reads.
    """
    old = _stored(session, [Round.id == rnd.id], None)
    new = {pair: row._replace(counted=True) for pair, row in old.items()}
    _write(session, old, new)
    flipped = {pair for pair, row in old.items() if not row.counted}
    _move(session, _moves(old, new, flipped, holders(session, flipped)))
    merge(session, rnd.id, None, None, None, None)


def rebuild(session: Session, closed: bool = False) -> None:
    """Write every running round's state again from the history, and every closed round's when `closed` is set.

    A closed round is written as it counted at its close, by its check log (`progress.counted_at_close`), with every
    check holding a counted result. Its rows are then what its close would have fixed. The migration's fill
    (`app/infrastructure/migrate.py`) and an imported project's (`transfer.import_project`) write the closed rounds; the reconciliation
    writes the running ones. Then every balance, a closed round's too, is reconciled with the rule: a closed
    round's states stay as its close fixed them unless `closed` is set, and its balances follow its states either way.
    Already-canonical balances are left in place: rewriting them needlessly grows their indexes during an upgrade.
    """
    hold_write_lock(session)
    rounds = _rounds(session, None, "running")
    _write(session, _stored(session, rounds, None), _computed(session, rounds, None, closed=False))
    if closed:
        rounds = _rounds(session, None, "closed")
        _write(session, _stored(session, rounds, None), _computed(session, rounds, None, closed=True))
    if balance_differences(session):
        rebalance(session, select(Round.id).where(*_rounds(session, None, "running", "closed")))


def differences(session: Session) -> list[tuple[Pair, object, object]]:
    """Return every pair whose stored row is not the rules' row, as (pair, stored, by the rules).

    A running round's pairs with a result alone: a pair with none has no row; their choice of languages is a
    column like the others. And a closed round's rows whose choice of languages is not its check's log line at the
    close.
    """
    rounds = _rounds(session, None, "running")
    stored, computed = _stored(session, rounds, None), _computed(session, rounds, None, closed=False)
    differ = [(pair, stored.get(pair), computed.get(pair)) for pair in sorted(set(stored) | set(computed))
              if stored.get(pair) != computed.get(pair)]
    choice, named = choice_kept(CheckState.round_id, CheckState.check_id, "closed")
    kept = session.execute(
        select(CheckState.round_id, CheckState.check_id, CheckState.languages,
               CheckState.product_language_ids, choice, named)
        .where(CheckState.round_id.in_(select(Round.id).where(*_rounds(session, None, "closed"))),
               or_(CheckState.languages.is_distinct_from(choice),
                   CheckState.product_language_ids.is_distinct_from(named)))
        .order_by(CheckState.round_id, CheckState.check_id))
    return differ + [((r, c), (was, was_named), (now, now_named)) for r, c, was, was_named, now, now_named in kept]


def _rounds(session: Session, round_ids: list[int] | None, *statuses: str) -> list:
    """Return the conditions on Round of the rounds a write covers, its project named (an INSERT is not scoped)."""
    conditions = [Round.status.in_(statuses)]
    project = session.info.get(PROJECT_KEY)
    if project is not None:
        conditions.append(Round.project_id == project)
    if round_ids is not None:
        conditions.append(Round.id.in_(round_ids))
    return conditions


def _stored(session: Session, rounds: list, check_ids: list[int] | None) -> dict[Pair, State]:
    """Return the stored rows of these rounds' pairs, and of these checks when given. One query."""
    stmt = select(CheckState.round_id, CheckState.check_id, CheckState.project_id,
                  *(getattr(CheckState, name) for name in State._fields[1:])).where(
        CheckState.round_id.in_(select(Round.id).where(*rounds)))
    if check_ids is not None:
        stmt = stmt.where(CheckState.check_id.in_(check_ids))
    return {(row[0], row[1]): State(*row[2:]) for row in session.execute(stmt)}


def _computed(session: Session, rounds: list, check_ids: list[int] | None, closed: bool) -> dict[Pair, State]:
    """Return the rows of these rounds' pairs by the rules, and of these checks when given. One query.

    A running round's pairs are its checks with a counted result in it; it counts the active ones of its checks.
    A closed round, rebuilt, counts the checks it counted at its close (`progress.counted_at_close`) and every check
    with a counted result. Each row holds its check's choice of languages (`counted.choice_kept`).
    """
    ids = select(Round.id).where(*rounds)
    status = "closed" if closed else "running"
    if not closed and check_ids is None:  # the checks with a result alone: the steps of 50,000 took 78ms
        check_ids = select(Result.check_id).where(Result.id.in_(rows_of(ids)))
    if closed:
        in_round, counted = counted_at_close(Round.id, Round.scope, Round.closed_at), true()
    else:
        in_round, counted = false(), and_(Check.is_active.is_(True), in_running_round(Round.id, Round.scope))
    stmt = (select(Round.id, Check.id, Round.project_id, Check.node_id, case((counted, True), else_=False), Result.id,
                   Result.result, Result.tested_at)
            .select_from(Round).join(Check, Check.project_id == Round.project_id)
            .outerjoin(Result, and_(Result.check_id == Check.id,
                                    result_by_the_rule(Round.id, ids, check_ids, status)))
            .where(*rounds, or_(in_round, Result.id.is_not(None))))
    if check_ids is not None:
        stmt = stmt.where(Check.id.in_(check_ids))
    stmt, total, recorded, partial = step_progress(stmt, ids, check_ids, status)
    walked = and_(Result.id.is_not(None), Result.check_version == Check.current_version,
                  languages_left(status) == 0)
    choice, named = choice_kept(Round.id, Check.id, status)  # the check's choice, as `counted.choice_kept` keeps it
    stmt = stmt.add_columns(total, recorded, case((partial, True), else_=False), case((walked, True), else_=False),
                            choice, named)
    # row: round, check, then project, node, counted, result, outcome, tested at, steps, recorded (2 to 9), partial,
    # walked, the choice, its named ids (12, 13)
    return {(row[0], row[1]): State(*row[2:10], partial=bool(row[10]), walked=bool(row[11]),
                                    finished=bool(row[11] and not row[10]), languages=row[12],
                                    product_language_ids=row[13])
            for row in session.execute(stmt)}


def _write(session: Session, old: dict[Pair, State], new: dict[Pair, State]) -> None:
    """Write the pairs of `old` and `new` as `new` holds them: the one writer of `check_states`.

    A pair in `new` whose row differs, or is not stored, is written; a stored pair not in `new` is deleted; an equal row
    is left alone. `old` holds every stored row the write covers. The balances are the caller's: moved by the
    difference (`_moves`) or worked out again (`rebalance`).
    """
    gone = [pair for pair, row in old.items() if new.get(pair) != row]
    fresh = [pair for pair, row in new.items() if old.get(pair) != row]
    for start in range(0, len(gone), CHUNK):
        session.execute(delete(CheckState).where(tuple_(CheckState.round_id, CheckState.check_id).in_(
            gone[start:start + CHUNK])).execution_options(synchronize_session=False))
    if fresh:
        session.execute(insert(CheckState), [{"round_id": pair[0], "check_id": pair[1], **new[pair]._asdict()}
                                            for pair in fresh])


def holders(session: Session, pairs: set[Pair]) -> dict[Pair, tuple[int | None, int | None]]:
    """Return {pair: (its holder, the part its balance is kept by)} for the held pairs of running rounds. One query.

    The places read are the checks' own. Past CHUNK checks the rounds' every check is read (77ms for 50,000): a list of
    more would pass PostgreSQL's limit of 65,535 parameters, as `held` names the checks twice.
    """
    rounds = sorted({pair[0] for pair in pairs})
    if not rounds:
        return {}
    checks = sorted({pair[1] for pair in pairs})
    if len(checks) <= CHUNK:
        h = held(rounds, select(Check.node_id).where(Check.id.in_(checks)), checks)
    else:
        h = held(rounds)
    return {(r, c): (holder, kept) for r, c, holder, kept in session.execute(
        select(h.c.round_id, h.c.check_id, h.c.holder_id, h.c.kept_part).where(h.c.holder_id.is_not(None)))}


def _share(row: State) -> list[int]:
    """Return what a pair adds to its place's balance, in MEASURES' order: nothing unless the round counts it."""
    if not row.counted:
        return [0] * len(MEASURES)
    column = OUTCOME_COLUMN.get(row.outcome)
    return [1, int(column is not None and row.outcome not in ("unclear", "blocked")),
            *(int(column == name) for name in MEASURES[2:8]), int(row.partial), int(not row.finished)]


def _summed(rows) -> tuple:
    """Return the SQL sums of counted rows' shares in MEASURES' order: `_share` over a table's or a CTE's columns."""
    def count(condition):
        return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)

    # a check with no row (outer-joined) adds to the total and to `waiting` alone
    return (func.count(), count(and_(rows.outcome.is_not(None), rows.outcome.not_in(("unclear", "blocked")))),
            *(count(rows.outcome == code) for code in OUTCOME_COLUMN), count(func.coalesce(rows.partial, False)),
            count(func.coalesce(rows.finished, False).is_(False)))


def _moves(old: dict[Pair, State], new: dict[Pair, State], pairs: set[Pair],
           holders: dict[Pair, tuple[int | None, int | None]]) -> dict[Key, list[int]]:
    """Return how each balance moves: the new rows' shares minus the old rows', for the pairs written.

    `holders` is {pair: (holder, kept part)} (`holders`); a pair not in it is the pool's.
    """
    moves: dict[Key, list[int]] = {}
    for pair in pairs:
        for row, sign in ((old.get(pair), -1), (new.get(pair), 1)):
            if row is None or not row.counted:
                continue
            move = moves.setdefault((row.project_id, pair[0], row.node_id, *holders.get(pair, (None, None))),
                                    [0] * len(MEASURES))
            for i, n in enumerate(_share(row)):
                move[i] += sign * n
    # a balance whose sums stay is kept too: a result saved again moves no sum, and its place's newest result
    return moves


def _move(session: Session, moves: dict[Key, list[int]]) -> None:
    """Move the balances by `moves`, read the newest result of the places again, and drop a balance left at 0.

    A result and a close move no check to another holder, so `since` stays; a place left with no result (a block
    lifted) has none. Four statements, and one more for each thousand balances past the first; none when nothing moves.
    """
    if not moves:
        return
    rows = [_balance(key, move) for key, move in moves.items()]
    for start in range(0, len(rows), CHUNK):
        stmt = upsert(RoundProgress).values(rows[start:start + CHUNK])
        session.execute(stmt.on_conflict_do_update(
            constraint="uq_round_progress",
            set_={name: getattr(RoundProgress, name) + getattr(stmt.excluded, name) for name in MEASURES}))
    rounds, nodes = sorted({key[1] for key in moves}), sorted({key[2] for key in moves})
    touched = (RoundProgress.round_id.in_(rounds), RoundProgress.node_id.in_(nodes))
    # one grouped pass over the places' states a round at a time, joined: a subquery per balance timed out on a whole
    # round assigned
    for round_id in rounds:
        h = _held_by_check(round_id, nodes if len(nodes) <= CHUNK else None)
        keys = (CheckState.round_id, CheckState.node_id, h.c.holder_id.label("holder_id"),
                h.c.kept_part.label("part_id"))
        session.execute(update(RoundProgress).where(RoundProgress.round_id == round_id, RoundProgress.node_id.in_(nodes))
                        .values(last_tested_at=None).execution_options(synchronize_session=False))
        newest = (select(*keys, func.max(CheckState.tested_at).label("at"))
                  .select_from(CheckState).outerjoin(h, h.c.check_id == CheckState.check_id)
                  .where(CheckState.round_id == round_id, CheckState.node_id.in_(nodes), CheckState.counted.is_(True))
                  .group_by(*keys).subquery())
        session.execute(update(RoundProgress).where(
            RoundProgress.round_id == newest.c.round_id, RoundProgress.node_id == newest.c.node_id,
            RoundProgress.holder_id.is_not_distinct_from(newest.c.holder_id),
            RoundProgress.part_id.is_not_distinct_from(newest.c.part_id))
            .values(last_tested_at=newest.c.at).execution_options(synchronize_session=False))
    session.execute(delete(RoundProgress).where(*touched, RoundProgress.total == 0)
                    .execution_options(synchronize_session=False))


def _acted(session: Session, key: Key, result: Result) -> None:
    """Move a held balance's last acts by a result just saved, as `_last_acts`' rule does; none for the pool.

    The result is the newest, unless an earlier one of its tester's has the same time on a later check in tree order.
    The holder's moves when the holder saved it, the part's `done_by`'s when they did. One statement.
    """
    _project_id, round_id, node_id, holder_id, part_id = key
    if holder_id is None:
        return
    at = literal(result.tested_at, UtcDateTime)
    stored = select(Check.sort_order).where(Check.id == RoundProgress.last_act_check_id).scalar_subquery()
    recorded = select(Check.sort_order).where(Check.id == result.check_id).scalar_subquery()
    later = or_(RoundProgress.last_act_at.is_(None),
                tuple_(RoundProgress.last_act_at, stored, RoundProgress.last_act_check_id)
                < tuple_(at, recorded, literal(result.check_id)))
    mine = later if result.tester_id == holder_id else false()
    done_by = select(RoundPart.done_by).where(RoundPart.id == part_id).scalar_subquery()
    session.execute(update(RoundProgress).where(
        RoundProgress.round_id == round_id, RoundProgress.node_id == node_id, RoundProgress.holder_id == holder_id,
        RoundProgress.part_id == part_id).values(
        last_act_at=case((mine, at), else_=RoundProgress.last_act_at),
        last_act_check_id=case((mine, result.check_id), else_=RoundProgress.last_act_check_id),
        done_by_last_act_at=case((done_by == result.tester_id, func.greatest(RoundProgress.done_by_last_act_at, at)),
                                 else_=RoundProgress.done_by_last_act_at)).execution_options(synchronize_session=False))


def _balance(key: Key, measures) -> dict:
    """Return a row of round_progress: its key's columns, then its balances in MEASURES' order."""
    return {**dict(zip(("project_id", "round_id", "node_id", "holder_id", "part_id"), key)), **dict(zip(MEASURES, measures))}


def _balances_by_rule(session: Session, rounds: list, node_ids=None, acts: dict[Key, tuple] | None = None) -> dict[Key, tuple]:
    """Return every balance of these rounds by the rule, in MEASURES' order, then FACTS' (its newest result, its since, its newest act and its last acts).

    The checks each round counts, joined to their state where one is stored: a running round's active checks in it
    (`progress.in_running_round`); a closed round's by its row's `counted`, else by its log's line at its close
    (`progress.counted_at_close`). At the places given, or every place. Who holds each check is the rule
    (`holders.held`), joined a running round at a time by check (`_held_by_check`), and not read for a round with no
    part, whose checks are the pool's (a round's start: 53ms against 110ms at P12's size); a closed round's checks are
    the pool's, with no since. A pool's `since` is the earliest its checks came to it, none before any act. A held
    balance's last acts are `_last_acts`', or `acts` when given (a change that moves none of them). The rounds, two
    queries a running round with a part (one with `acts`), one a round with none, and one for the closed ones when
    there are.
    """
    out: dict[Key, tuple] = {}
    parted = exists().where(RoundPart.round_id == Round.id)
    found = session.execute(select(Round.id, Round.project_id, Round.scope, Round.status, parted).where(*rounds)).all()
    for round_id, project_id, scope, status, has_parts in found:
        if status != "running":
            continue
        stmt = (select().select_from(Check)
                .outerjoin(CheckState, and_(CheckState.round_id == round_id, CheckState.check_id == Check.id))
                .where(Check.project_id == project_id, Check.is_active.is_(True), in_running_round(round_id, scope)))
        last = acts
        if acts is None:
            last = {(project_id, round_id, *row[:3]): tuple(row[3:])
                    for row in session.execute(select(_last_acts(round_id, scope, node_ids)))} if has_parts else {}
        if has_parts:
            h = _held_by_check(round_id, node_ids)
            keys = (Check.node_id, h.c.holder_id, h.c.kept_part)
            stmt = stmt.outerjoin(h, h.c.check_id == Check.id)
            grouped, since = keys, func.min(h.c.came_at)
            acted = case((h.c.holder_id.is_not(None), func.max(h.c.came_at)))
        else:
            keys, grouped, since = (Check.node_id, null(), null()), (Check.node_id,), null()
            acted = null()
        stmt = (stmt.add_columns(*keys, *_summed(CheckState), func.max(CheckState.tested_at), since, acted)
                .group_by(*grouped))
        if node_ids is not None:
            stmt = stmt.where(Check.node_id.in_(node_ids))
        out.update({(project_id, round_id, *row[:3]): (*row[3:], *last.get((project_id, round_id, *row[:3]), NO_ACTS))
                    for row in session.execute(stmt)})
    closed = [round_id for round_id, _, _, status, _ in found if status == "closed"]
    if not closed:
        return out
    keys = (Check.project_id, Round.id, Check.node_id)
    counted = func.coalesce(CheckState.counted, counted_at_close(Round.id, Round.scope, Round.closed_at))
    stmt = (select(*keys, *_summed(CheckState), func.max(CheckState.tested_at)).select_from(Round)
            .join(Check, Check.project_id == Round.project_id)
            .outerjoin(CheckState, and_(CheckState.round_id == Round.id, CheckState.check_id == Check.id))
            .where(Round.id.in_(closed), counted).group_by(*keys))
    if node_ids is not None:
        stmt = stmt.where(Check.node_id.in_(node_ids))
    out.update({(*row[:3], None, None): (*row[3:], None, None, *NO_ACTS) for row in session.execute(stmt)})
    return out


def _held_by_check(round_id: int, node_ids=None):
    """Return `holders.held` of one running round, to be joined to its states by check alone.

    Joined by round and check over several rounds, PostgreSQL merged the rows by round and compared each state with
    every row of its round: past 10 minutes for a round of 50,000 checks.
    """
    return held([round_id], node_ids)


def _newest_acts(mine, theirs) -> tuple:
    """Return the SQL last acts over joined results and checks: the holder's time and check (`mine`), the part's `done_by`'s time (`theirs`).

    The newest is by time, then the later check in tree order on a tie.
    """
    newest = aggregate_order_by(Check.id, Result.tested_at.desc(), Check.sort_order.desc(), Check.id.desc())
    return (func.max(Result.tested_at).filter(mine), array_agg(newest).filter(mine)[1],
            func.max(Result.tested_at).filter(theirs))


def _last_acts(round_id: int, scope, node_ids=None):
    """Return a subquery of each held balance's last acts by the rule, at these places or every place.

    The rule: every result is its tester's act, whatever `counted` says, the history included; it belongs to the
    balance whose holder and kept part hold its check now (`holders.held`), on a check the round counts (active and
    in it, `progress.in_running_round`: a blocked result whose block was lifted stays an act). A balance's
    last acts are its holder's newest result there and its part's `done_by`'s newest (`_newest_acts`). One row a held
    balance with such a result: its node, holder and part, then the three. The round's results are named by the round
    as a value (`counted.history_in`): joined by the held rows' round, PostgreSQL took them for one row and read every
    result of every project (82,970 buffers against 65,768 for a round with its sections handed out on the large
    project).
    """
    h = _held_by_check(round_id, node_ids)
    part = aliased(RoundPart)
    mine, theirs = Result.tester_id == h.c.holder_id, Result.tester_id == part.done_by
    return (select(h.c.node_id, h.c.holder_id, h.c.kept_part, *_newest_acts(mine, theirs))
            .select_from(h).join(part, part.id == h.c.kept_part)
            .join(Result, and_(Result.check_id == h.c.check_id, history_in(round_id), or_(mine, theirs)))
            .join(Check, and_(Check.id == h.c.check_id, Check.is_active.is_(True), in_running_round(round_id, scope)))
            .group_by(h.c.node_id, h.c.holder_id, h.c.kept_part).subquery("last_acts"))


def _balances(session: Session, rounds: list) -> dict[Key, tuple]:
    """Return every stored balance of these rounds, in MEASURES' order, then FACTS'."""
    stmt = select(RoundProgress.project_id, RoundProgress.round_id, RoundProgress.node_id, RoundProgress.holder_id,
                  RoundProgress.part_id, *(getattr(RoundProgress, name) for name in (*MEASURES, *FACTS))
                  ).where(RoundProgress.round_id.in_(select(Round.id).where(*rounds)))
    return {tuple(row[:5]): tuple(row[5:]) for row in session.execute(stmt)}


def balance_differences(session: Session) -> list[tuple[Key, tuple | None, tuple | None]]:
    """Return every balance that is not the rule's sum, as (key, stored, by the rule): the reconciliation.

    Every round, running and closed, of the session's project, or of every project in the session that sees them all.
    """
    rounds = _rounds(session, None, "running", "closed")
    stored, summed = _balances(session, rounds), _balances_by_rule(session, rounds)
    return [(key, stored.get(key), summed.get(key)) for key in sorted(set(stored) | set(summed), key=str)
            if stored.get(key) != summed.get(key)]


def rebalance(session: Session, round_ids, node_ids=None, keep_acts: bool = False) -> None:
    """Write the balances of these rounds again by the rule, at these places or every place.

    The rebuild's last step; a change of a check (its branch, 13ms for 500 checks); a language added to a round (its
    every place); a member who comes back (their rounds). `round_ids` and `node_ids` are lists or selects.
    `keep_acts` keeps each balance's stored last acts, for a change that moves no result, no holder and no count of a
    check: the round's results are then not read (a language added to a recorded round: 361,599 buffers against
    465,609).
    """
    hold_write_lock(session)
    where = [RoundProgress.round_id.in_(round_ids)]
    if node_ids is not None:
        where.append(RoundProgress.node_id.in_(node_ids))
    acts = {tuple(row[:5]): tuple(row[5:]) for row in session.execute(
        select(RoundProgress.project_id, RoundProgress.round_id, RoundProgress.node_id, RoundProgress.holder_id,
               RoundProgress.part_id, *(getattr(RoundProgress, name) for name in LAST_ACTS))
        .where(*where, RoundProgress.holder_id.is_not(None)))} if keep_acts else None
    session.execute(delete(RoundProgress).where(*where).execution_options(synchronize_session=False))
    _insert_balances(session, [Round.id.in_(round_ids)], node_ids, acts)


def _insert_balances(session: Session, rounds: list, node_ids=None, acts: dict[Key, tuple] | None = None) -> None:
    """Insert the balances of these rounds by the rule (`_balances_by_rule`), at these places or every place."""
    rows = [{**_balance(key, values[:len(MEASURES)]), **dict(zip(FACTS, values[len(MEASURES):]))}
            for key, values in _balances_by_rule(session, rounds, node_ids, acts).items()]
    if rows:
        session.execute(insert(RoundProgress), rows)


def merge(session: Session, round_id: int, node_id: int | None, holder_id: int | None, part_id: int | None,
          since) -> None:
    """Move every balance at a place and under it into one a place, kept by this holder and part.

    An act on a place: its part is the newest over every check under it, so each check there is the new holder's.
    None for the whole round. One statement: the balances deleted and inserted again, summed by place; the newest
    result kept, `since` the value given (the act's time; none at a round's close), `acted_at` the act's time for a
    holder, none for the pool. A holder's last acts are read again, one statement more (`_holder_acted`): the
    balances deleted kept other holders', and the pool's none.
    """
    hold_write_lock(session)
    where = [RoundProgress.round_id == round_id]
    places = None
    if node_id is not None:
        path = select(Node.path).where(Node.id == node_id).scalar_subquery()
        places = select(Node.id).where(Node.path.like(path + "%"))
        where.append(RoundProgress.node_id.in_(places))
    _merged(session, where, literal(holder_id, RoundProgress.holder_id.type),
            literal(part_id, RoundProgress.part_id.type), lambda gone: literal(since, UtcDateTime),
            lambda gone: literal(since if holder_id is not None else None, UtcDateTime))
    if holder_id is not None:
        _holder_acted(session, round_id, places, holder_id, part_id)


def _holder_acted(session: Session, round_id: int, places, holder_id: int, part_id: int) -> None:
    """Write the last acts of a holder's balances at these places (every place for None), each check there theirs.

    By `_last_acts`' rule, read from the holder's and the part's `done_by`'s results in the round
    (`ix_results_tester_round`), never every result of the places. One statement.
    """
    done_by = select(RoundPart.done_by).where(RoundPart.id == part_id).scalar_subquery()
    mine, theirs = Result.tester_id == holder_id, Result.tester_id == done_by
    acts = (select(Check.node_id, *(act.label(name) for act, name in zip(_newest_acts(mine, theirs), LAST_ACTS)))
            .select_from(Result).join(Round, Round.id == Result.round_id)
            .join(Check, and_(Check.id == Result.check_id, Check.is_active.is_(True),
                              in_running_round(Round.id, Round.scope)))
            .where(Round.id == round_id, or_(mine, theirs)))
    if places is not None:
        acts = acts.where(Check.node_id.in_(places))
    acts = acts.group_by(Check.node_id).subquery("acts")
    session.execute(update(RoundProgress).where(
        RoundProgress.round_id == round_id, RoundProgress.node_id == acts.c.node_id,
        RoundProgress.holder_id == holder_id, RoundProgress.part_id == part_id)
        .values({name: acts.c[name] for name in LAST_ACTS}).execution_options(synchronize_session=False))


def merge_holder(session: Session, person_id: int, at=None) -> None:
    """Move a person's balances in the running rounds into the pool's at each place: they no longer hold.

    In the session's project, or in every project in the session that sees them all. `since` is the earliest of the
    pool's and theirs: theirs is `at` when given (a give-back ends their parts then), else when their part came (they
    left; the part still decides). One statement, under the lock of the projects they hold in; none when they hold
    nothing.
    """
    # named: a DELETE inside a CTE is not scoped, as an INSERT is not
    running = select(Round.id).where(*_rounds(session, None, "running"))
    theirs = (select(RoundProgress.round_id, RoundProgress.node_id)
              .where(RoundProgress.holder_id == person_id, RoundProgress.round_id.in_(running)))
    projects = list(session.scalars(select(RoundProgress.project_id).where(
        RoundProgress.holder_id == person_id, RoundProgress.round_id.in_(running)).distinct()))
    if not projects:
        return
    hold_write_lock(session, projects)
    where = [tuple_(RoundProgress.round_id, RoundProgress.node_id).in_(theirs),
             or_(RoundProgress.holder_id == person_id, RoundProgress.holder_id.is_(None))]

    def since(gone):
        mine = literal(at, UtcDateTime) if at is not None else gone.c.since
        return func.min(case((gone.c.holder_id == person_id, mine), else_=gone.c.since))

    _merged(session, where, null(), null(), since, lambda gone: null())


def _merged(session: Session, where: list, holder, part, since, acted) -> None:
    """Delete the balances `where` names and insert them again summed by place, kept by `holder` and `part`.

    `since(gone)` is the SQL `since` of a place over the deleted rows (`gone`), `acted(gone)` its `acted_at`. The last
    acts are left none: the pool keeps none, and `merge` reads a holder's again. One statement: a DELETE … RETURNING
    feeding an INSERT … SELECT (3.1ms for a section's 10 places).
    """
    gone = (delete(RoundProgress).where(*where)
            .returning(RoundProgress.project_id, RoundProgress.round_id, RoundProgress.node_id,
                       RoundProgress.holder_id, *(getattr(RoundProgress, name) for name in MEASURES),
                       RoundProgress.last_tested_at, RoundProgress.since).cte("gone"))
    place = (gone.c.project_id, gone.c.round_id, gone.c.node_id)
    rows = select(*place, holder, part, *(func.sum(gone.c[name]) for name in MEASURES),
                  func.max(gone.c.last_tested_at), since(gone), acted(gone)).group_by(*place)
    session.execute(insert(RoundProgress).from_select(
        ["project_id", "round_id", "node_id", "holder_id", "part_id", *MEASURES, "last_tested_at", "since", "acted_at"],
        rows))
