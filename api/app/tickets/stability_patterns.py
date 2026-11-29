"""The checks' stability patterns: the rules of the seven patterns, and the one writer of `check_patterns`.

A check's pattern in a window moves when a round closes (its environment's window gains a round and may lose its oldest)
and when a ticket of the check closes "fixed" or leaves that close (a fix inside the window). Each writer works the
windows it moves out again by the rules (`by_the_rules`) and writes what differs, in the change's own transaction. Both
run under the project's write lock (`write_lock.hold_write_lock`), so two closes read each other's commit. Nothing else
moves a closed round's states, its environment or its release. `rebuild` writes every window again; `differences`
is the guard that every test of the suite runs at its end. The report (`report_stability.py`) reads the stored rows.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, delete, false, insert, or_, select, union
from sqlalchemy.orm import Session

from app.tickets.models import CheckPattern, Ticket
from app.rounds.models import CheckState, Round
from app.tickets.shapes import StabilityPattern
from app.infrastructure.scope import PROJECT_KEY
from app.rounds.counted import disputed_results, saved_twice
from app.tickets.found import found_round


# The rounds an environment's window holds, and the rules' numbers.
ROUNDS = 5
IN_A_ROW = 3
SWINGS = 2
UNCLEAR_AGAIN = 2


# Gravest first: a check is listed under the first of these it shows. A stored row keeps its place here.
PATTERNS: tuple[StabilityPattern, ...] = ("fix_did_not_hold", "broke_after_stable", "chronic_failure", "swing",
                                          "differs_by_environment", "conflict_in_round", "unclear_again")


# A window the filters make: (environment, release), each None for every one.
Window = tuple[int | None, int | None]


def same(column, value):
    """Return the condition "the column holds this value", none being NULL."""
    return column.is_(None) if value is None else column == value


def closed_rounds(session: Session) -> list:
    """Return the project's closed rounds, oldest first, as rows of what the rules read of them. One query.

    Rows, not the model: the rules read a round's id once for each of thousands of checks.
    """
    return session.execute(select(Round.id, Round.environment_id, Round.release_id, Round.started_at)
                           .where(Round.status == "closed").order_by(Round.number)).all()


def windows_of(rounds: list) -> set[Window]:
    """Return every window the filters can make over these rounds: every one, each environment, each release, each pair."""
    found: set[Window] = {(None, None)}
    for rnd in rounds:
        found |= {(rnd.environment_id, None), (None, rnd.release_id), (rnd.environment_id, rnd.release_id)}
    return found


def _strips_of(rounds: list, window: Window) -> dict[int | None, list]:
    """Return each environment's last 5 of these rounds the window admits, oldest first."""
    environment, release = window
    by_environment: dict[int | None, list] = defaultdict(list)
    for rnd in rounds:
        if environment in (None, rnd.environment_id) and release in (None, rnd.release_id):
            by_environment[rnd.environment_id].append(rnd)
    return {env: found[-ROUNDS:] for env, found in by_environment.items()}


def _candidates(ids: list[int], check_ids):
    """Return the subquery of the checks that may hold a pattern: a result but pass in these rounds, or one saved twice."""
    wrong = select(CheckState.check_id).where(CheckState.round_id.in_(ids), CheckState.outcome != "pass")
    if check_ids is not None:
        wrong = wrong.where(CheckState.check_id.in_(check_ids))
    return union(wrong, saved_twice(ids, check_ids)).subquery()


def _fixes(session: Session, checks: set[int], since: datetime) -> dict[int, list[tuple[datetime, int | None]]]:
    """Return {check id: (when, the environment found in) of each ticket closed "fixed" since then} of these checks.

    A fix before the oldest round of the windows is read by no rule: "a fix that did not hold" and "a conflict" read a
    fix inside a window alone. So the read is the fixes since then, by their own index, not every fix the project ever
    closed (each fix also looks up the round it was found in). One query.
    """
    found = select(Round.environment_id).where(Round.id == found_round()).scalar_subquery()
    fixes: dict[int, list] = defaultdict(list)
    stmt = select(Ticket.check_id, Ticket.closed_at, found).where(Ticket.close_reason == "fixed",
                                                                  Ticket.closed_at >= since)
    for check_id, closed_at, environment in session.execute(stmt):
        if check_id in checks:
            fixes[check_id].append((closed_at, environment))
    return fixes


def _did_not_hold(rounds: list, recorded: list, newest: str, fixes: list, environment: int | None) -> bool:
    """Return whether the newest recorded is fail, after a fix made inside the window for this environment or for none."""
    if newest != "fail":
        return False
    return any(env in (None, environment) and rounds[0].started_at <= at < recorded[-1].started_at for at, env in fixes)


def _broke(recorded: list[str]) -> bool:
    """Return whether the newest is fail and the 3 before it are pass."""
    return len(recorded) > IN_A_ROW and recorded[-1] == "fail" and all(r == "pass" for r in recorded[-IN_A_ROW - 1:-1])


def _chronic(recorded: list[str]) -> bool:
    """Return whether the 3 newest are fail."""
    return len(recorded) >= IN_A_ROW and all(r == "fail" for r in recorded[-IN_A_ROW:])


def _swings(recorded: list[str]) -> bool:
    """Return whether pass and fail changed places at least twice."""
    decided = [r for r in recorded if r in ("pass", "fail")]
    return sum(a != b for a, b in zip(decided, decided[1:])) >= SWINGS


@dataclass(frozen=True)
class Strip:
    """What one environment's strip of a check shows: its own patterns, and its newest recorded (release, outcome)."""
    shown: frozenset[str]
    newest: tuple[int | None, str]


def _strip(rounds: list, held: dict[int, str | None], fixes: list, environment: int | None) -> Strip | None:
    """Return what the check's strip over these rounds shows; None when it recorded nothing in them."""
    recorded = [r for r in rounds if held.get(r.id)]
    if not recorded:
        return None
    outcomes = [held[r.id] for r in recorded]
    shown = frozenset(name for name, holds in (
        ("fix_did_not_hold", _did_not_hold(rounds, recorded, outcomes[-1], fixes, environment)),
        ("broke_after_stable", _broke(outcomes)), ("chronic_failure", _chronic(outcomes)), ("swing", _swings(outcomes)),
        ("unclear_again", outcomes.count("unclear") >= UNCLEAR_AGAIN)) if holds)
    return Strip(shown, (recorded[-1].release_id, outcomes[-1]))


def _differs(strips: list[Strip]) -> bool:
    """Return whether, in one release, one environment's newest is pass and another's is fail."""
    outcomes: dict[int, set[str]] = defaultdict(set)
    for strip in strips:
        if strip.newest[0] is not None:
            outcomes[strip.newest[0]].add(strip.newest[1])
    return any({"pass", "fail"} <= found for found in outcomes.values())


def _conflicts(rows: list, fixes: dict[int, list]) -> set[int]:
    """Return the checks where two testers recorded pass and fail in one round and language, with no fix between them."""
    groups: dict[tuple, list] = defaultdict(list)
    for round_id, check_id, language, result, tester, at in rows:
        groups[(round_id, check_id, language)].append((result, tester, at))
    found = set()
    for (_, check_id, _), results in groups.items():
        for result_a, tester_a, at_a in results:
            for result_b, tester_b, at_b in results:
                if (result_a, result_b) == ("pass", "fail") and tester_a != tester_b and not any(
                        min(at_a, at_b) <= at <= max(at_a, at_b) for at, _ in fixes.get(check_id, [])):
                    found.add(check_id)
    return found


def _pattern_of(strips: list[Strip], conflicted: bool) -> StabilityPattern | None:
    """Return the check's gravest pattern over its strips, None for none."""
    shown: set[str] = set().union(*(strip.shown for strip in strips))
    if _differs(strips):
        shown.add("differs_by_environment")
    if conflicted:
        shown.add("conflict_in_round")
    return next((name for name in PATTERNS if name in shown), None)


def by_the_rules(session: Session, windows: set[Window], check_ids=None) -> dict[tuple, int]:
    """Return {(check id, environment, release): the pattern's place in PATTERNS} of these windows, by the rules.

    Every check with a pattern, live or not, or the checks given (a list or a subquery). Five queries however many
    windows; an environment's strip over the same rounds is worked out once for all the windows that share it.
    """
    rounds = closed_rounds(session)
    strips = {window: _strips_of(rounds, window) for window in windows}
    ids = sorted({r.id for by_env in strips.values() for found in by_env.values() for r in found})
    if not ids:
        return {}
    candidates = _candidates(ids, check_ids)
    outcomes: dict[int, dict[int, str | None]] = defaultdict(dict)
    for round_id, check_id, outcome in session.execute(
            select(CheckState.round_id, CheckState.check_id, CheckState.outcome)
            .where(CheckState.round_id.in_(ids), CheckState.check_id.in_(select(candidates)))):
        outcomes[check_id][round_id] = outcome
    if not outcomes:
        return {}
    rows = disputed_results(session, ids, check_ids)
    fixes = _fixes(session, set(outcomes), min(r.started_at for r in rounds if r.id in ids))
    worked: dict[tuple, Strip | None] = {}
    found: dict[tuple, int] = {}
    for window, by_env in strips.items():
        in_window = {r.id for found_rounds in by_env.values() for r in found_rounds}
        conflicted = _conflicts([row for row in rows if row[0] in in_window], fixes)
        keyed = [(env, found_rounds, tuple(r.id for r in found_rounds)) for env, found_rounds in by_env.items()]
        for check_id, held in outcomes.items():
            pattern = _pattern_of(_strips_shown(worked, check_id, held, keyed, fixes.get(check_id, [])),
                                  check_id in conflicted)
            if pattern:
                found[(check_id, *window)] = PATTERNS.index(pattern)
    return found


def _strips_shown(worked: dict, check_id: int, held: dict, keyed: list, fixes: list) -> list[Strip]:
    """Return the check's strips that recorded something, each worked out once for every window sharing its rounds."""
    shown = []
    for env, found_rounds, key in keyed:
        if (check_id, key) not in worked:
            worked[(check_id, key)] = _strip(found_rounds, held, fixes, env)
        if worked[(check_id, key)] is not None:
            shown.append(worked[(check_id, key)])
    return shown


# ── the stored rows ──


# (check id, environment, release) -> (the row's id, the pattern's place in `PATTERNS`)
Stored = dict[tuple, tuple[int, int]]


def _stored(session: Session, windows: set[Window], check_ids: list[int] | None) -> Stored:
    """Return {(check, environment, release): (row id, rank)} of these windows, of these checks when given. One query."""
    in_windows = or_(false(), *(and_(same(CheckPattern.environment_id, env), same(CheckPattern.release_id, rel))
                                for env, rel in windows))
    stmt = select(CheckPattern.id, CheckPattern.check_id, CheckPattern.environment_id, CheckPattern.release_id,
                  CheckPattern.rank).where(in_windows)
    if check_ids is not None:
        stmt = stmt.where(CheckPattern.check_id.in_(check_ids))
    return {(check_id, env, rel): (row_id, rank) for row_id, check_id, env, rel, rank in session.execute(stmt)}


def _write(session: Session, windows: set[Window], check_ids: list[int] | None) -> None:
    """Write these windows' rows, of these checks when given, as the rules give them: what differs alone."""
    old = _stored(session, windows, check_ids)
    new = by_the_rules(session, windows, check_ids)
    gone = [row_id for key, (row_id, rank) in old.items() if new.get(key) != rank]
    fresh = [key for key, rank in new.items() if old.get(key, (None, None))[1] != rank]
    if gone:
        session.execute(delete(CheckPattern).where(CheckPattern.id.in_(gone))
                        .execution_options(synchronize_session=False))
    if fresh:
        project = session.info[PROJECT_KEY]
        session.execute(insert(CheckPattern), [
            {"project_id": project, "check_id": key[0], "environment_id": key[1], "release_id": key[2],
             "rank": new[key]} for key in fresh])


def round_closed(session: Session, rnd: Round) -> None:
    """Write the patterns of the windows a closed round moves: its environment's or all, its release's or all.

    Every check that may hold a pattern in them is worked out again, not the checks with a result in the rounds that
    came in or left alone: a closed round holds a result for nearly every check, so finding those read 9,487 buffers
    of the newest round's states to spare almost none.
    """
    _write(session, {(None, None), (rnd.environment_id, None), (None, rnd.release_id),
                     (rnd.environment_id, rnd.release_id)}, None)


def fix_moved(session: Session, check_id: int) -> None:
    """Write a check's patterns in every window: one of its tickets closed "fixed", or left that close."""
    _write(session, windows_of(closed_rounds(session)), [check_id])


def rebuild(session: Session) -> None:
    """Write every window of the session's project again, and delete the rows of a window no round makes any more."""
    _write(session, windows_of(closed_rounds(session)) | _all_windows(session), None)


def differences(session: Session) -> list[tuple[tuple, int | None, int | None]]:
    """Return every (check, environment, release) whose stored pattern is not the rules', as (key, stored, by the rules)."""
    stored = {key: rank for key, (_, rank) in _stored(session, _all_windows(session), None).items()}
    computed = by_the_rules(session, windows_of(closed_rounds(session)))
    return [(key, stored.get(key), computed.get(key)) for key in sorted(set(stored) | set(computed), key=str)
            if stored.get(key) != computed.get(key)]


def _all_windows(session: Session) -> set[Window]:
    """Return every window a stored row names. One query."""
    return {(env, rel) for env, rel in session.execute(
        select(CheckPattern.environment_id, CheckPattern.release_id).distinct())}
