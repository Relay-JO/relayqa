"""Round progress: how far a round has come, by one rule for every page.

The rule. A running round counts the active checks under active nodes, and only those, within its
scope (the whole tree, the sections and branches it chose, or the checks it picked) and, among them, the
checks that take one of its product languages. A closed round counts every result it holds and keeps
the total it closed with, so a later deactivation rewrites nothing. "Unclear" is a question about the check's text and "blocked" says the check could not be checked, so neither counts as checked. A closed round counts what its check log said at its close.

Aggregated in SQL, a fixed number of queries however many checks there are.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, exists, false, func, literal, or_, select, true
from sqlalchemy.orm import Session, aliased

from app.rounds.models import (
    CheckState,
    Result,
    Round,
    RoundLanguage,
    RoundProgress,
    RoundScopeCheck,
    RoundScopeNode,
    StepResult,
)
from app.checks.models import (
    Check,
    CheckEvent,
    CheckEventLanguage,
    CheckVersion,
    Node,
    Step,
)
from app.projects.models import ProductLanguage
from app.rounds.shapes import Counts
from app.rounds.counted import counted_in, language_recorded, languages_left, rows_of, takes_a_language, takes_in_round
from app.checks.check_log import line_at
from app.rounds.stats import to_utc
from app.checks.tree import is_live, place_is_live


# made once: a fresh alias adapts its columns again on each use, Python each read pays
_KEPT = aliased(CheckState)
_CHOSEN, _SCOPED = aliased(Node), aliased(Node)
_LINE, _NAMED = aliased(CheckEvent), aliased(CheckEventLanguage)
_SPOKEN, _OWN = aliased(RoundLanguage), aliased(RoundLanguage)


def step_progress(stmt, round_ids=None, check_ids=None, status: str | None = None):
    """Return the statement with two aggregated joins that give each result its step progress.

    The joins carry the step count of the checked version and the recorded steps of each result, and "partial": a
    scenario on its current text left in the middle, at "note" with a step still without a result, or at "fail" with a
    step before its first failed one still without a result; or a check with a product language still to
    record, whatever its result so far but "unclear" and "blocked", which are not checked.
    The rule: read by `rounds/state.py` alone, which stores its four values for each check's counted row;
    `round_ids` and `check_ids` narrow its sums to the rows a write covers. A result on an
    older text is not partial: "text changed" is its mark. The query count stays the same. `status`: the rounds'
    (`counted.takes_in_round`).

    Returns:
        The statement, the step count, the recorded count and the partial condition.
    """
    total = (select(CheckVersion.check_id, CheckVersion.version, func.count(Step.id).label("n"))
             .join(Step, Step.check_version_id == CheckVersion.id).group_by(CheckVersion.id))
    recorded = select(StepResult.result_id, func.count(StepResult.id).label("n")).group_by(StepResult.result_id)
    first_fail = (select(StepResult.result_id, func.min(StepResult.step_no).label("n"))
                  .where(StepResult.result == "fail").group_by(StepResult.result_id))
    if round_ids is not None:  # a write: only the rows of its rounds and checks are summed
        mine = rows_of(round_ids, check_ids)
        recorded = recorded.where(StepResult.result_id.in_(mine))
        first_fail = first_fail.where(StepResult.result_id.in_(mine))
    if check_ids is not None:
        total = total.where(CheckVersion.check_id.in_(check_ids))
    total, recorded, first_fail = total.subquery(), recorded.subquery(), first_fail.subquery()
    up_to_fail = (select(StepResult.result_id, func.count(StepResult.id).label("n"))
                  .join(first_fail, first_fail.c.result_id == StepResult.result_id)
                  .where(StepResult.step_no <= first_fail.c.n).group_by(StepResult.result_id).subquery())
    stmt = (stmt.outerjoin(total, and_(total.c.check_id == Check.id, total.c.version == Check.current_version))
            .outerjoin(recorded, recorded.c.result_id == Result.id)
            .outerjoin(first_fail, first_fail.c.result_id == Result.id)
            .outerjoin(up_to_fail, up_to_fail.c.result_id == Result.id))
    steps_total = func.coalesce(total.c.n, 0)
    steps_recorded = func.coalesce(recorded.c.n, 0)
    # A "fail" stops at its first failed step: it is left in the middle only when a step before it has no result. With
    # no failed step recorded there is nothing to stop at, so any step left counts. A "note" does not stop a scenario:
    # any step left is.
    stopped_short = or_(and_(Result.result == "fail", first_fail.c.n.is_(None), steps_recorded < steps_total),
                        and_(Result.result == "fail", func.coalesce(up_to_fail.c.n, 0) < first_fail.c.n),
                        and_(Result.result == "note", steps_recorded < steps_total))
    partial = or_(and_(Check.check_kind == "scenario", Result.check_version == Check.current_version, stopped_short),
                  and_(Result.result.in_(("fail", "note", "pass", "na")), languages_left(status) > 0))
    return stmt, steps_total, steps_recorded, partial


def stored_progress(stmt):
    """Return the statement with each counted row's stored steps and whether it is partial: `step_progress`'s four.

    Read from `check_states`, which `rounds/state.py` writes by `step_progress` at each
    change. A row that is not its check's counted row, and a check with none, is not partial and has no step recorded;
    its steps are its current text's.
    """
    kept = _KEPT
    steps = (select(func.count(Step.id)).join(CheckVersion, CheckVersion.id == Step.check_version_id)
             .where(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version)
             .correlate(Check).scalar_subquery())
    stmt = stmt.outerjoin(kept, kept.result_id == Result.id)
    return (stmt, func.coalesce(kept.steps_total, steps), func.coalesce(kept.steps_recorded, 0),
            func.coalesce(kept.partial, False))


def _sum(column):
    """Return the sum of a balance's column, 0 over no row."""
    return func.coalesce(func.sum(column), 0)


def balance_sums():
    """Return the balances' total, then their sums in `counts_from`'s order (tested … blocked, the newest, partial)."""
    return (_sum(RoundProgress.total), _sum(RoundProgress.tested), _sum(RoundProgress.passed),
            _sum(RoundProgress.failed), _sum(RoundProgress.noted), _sum(RoundProgress.na),
            _sum(RoundProgress.unclear), _sum(RoundProgress.blocked), func.max(RoundProgress.last_tested_at),
            _sum(RoundProgress.partial))


def _scope_of(round_id, scope):
    """Return the condition "the check is in this round's scope", on Check, for a round id and a scope kind.

    Both may be columns (a query over many rounds) or values (one round). "tree" takes every check; "nodes" the checks
    under a chosen section or branch, at any depth; "list" the checks picked one by one. The one place the scope's tables
    are read.

    The path match is a prefix: `/4/` is a prefix of `/4/17/` and not of `/41/`, since every path ends with `/`.
    """
    home = _SCOPED
    under = place_in_scope(round_id, "nodes", home.path).where(home.id == Check.node_id)
    picked = exists().where(RoundScopeCheck.round_id == round_id, RoundScopeCheck.check_id == Check.id)
    return _by_scope(scope, true(), under, picked)


def _by_scope(scope, tree, nodes, picked):
    """Return the condition of the round's scope, given as a value or as a column."""
    if isinstance(scope, str):
        return {"tree": tree, "nodes": nodes, "list": picked}[scope]
    return or_(and_(scope == "tree", tree), and_(scope == "nodes", nodes), and_(scope == "list", picked))


def place_in_scope(round_id, scope, path):
    """Return the condition "a new check at this path would be in the round's scope": a hand-picked list takes none.

    `scope` and `path` are values or columns. Every path ends with `/`, so the prefix match is by whole nodes.
    """
    chosen = _CHOSEN
    over = select(literal(1)).select_from(RoundScopeNode).join(chosen, chosen.id == RoundScopeNode.node_id)
    if isinstance(path, str):
        over = over.where(literal(path).like(chosen.path + "%"))
    else:  # a place's column: its place is joined by the prefix, so every link is a join's own
        over = over.join(path.parent.entity, path.like(chosen.path + "%"))
    under = exists(over.where(RoundScopeNode.round_id == round_id))
    return _by_scope(scope, true(), under, false())


def chosen_places(round_id):
    """Return the number of sections and branches this round's scope chose."""
    return select(func.count(RoundScopeNode.node_id)).where(RoundScopeNode.round_id == round_id).scalar_subquery()


def counted_at_close(round_id, scope, closed_at):
    """Return the condition "this closed round counted the check at its close", on Check.

    The check's line of the check log at the close (`check_log.line_at`) says it was active and took one of the round's
    languages, and the check is in the round's scope. Read with values by `counted_in_round`, for the checks a read
    draws; with a round's columns by `state._balances_by_rule`, every closed round's balances (each rebuild, and the
    state check), and by `state.rebuild(closed=True)`, which writes a closed round's every pair again from it: an
    import, which holds no row.
    """
    line, named, spoken, own = _LINE, _NAMED, _SPOKEN, _OWN
    # each inner EXISTS names its own tables: left to correlate by itself, a round given as a column was read in its
    # own FROM, any round of the project
    takes = or_(line.languages != "some", ~exists().where(own.round_id == round_id).correlate_except(own),
                exists(select(literal(1)).select_from(named)
                       .join(spoken, spoken.product_language_id == named.product_language_id)
                       .where(named.check_event_id == line.id, spoken.round_id == round_id))
                .correlate_except(named, spoken))
    return and_(_scope_of(round_id, scope),
                exists().where(line.id == line_at(Check.id, closed_at), line.is_active.is_(True), takes)
                .correlate_except(line, named, spoken, own))


def in_running_round(round_id, scope):
    """Return the condition "the check is in this running round": in its scope, and taking one of its languages.

    Both may be columns (a query over many rounds) or values (one round). The one composition of a running round's
    checks: `in_scope` reads it for one round, `progress_of_rounds` over every round, and the pools over the rounds a
    person holds checks in. A check that names only languages the round does not have is shown in it, outside its
    count.
    """
    return and_(_scope_of(round_id, scope), takes_a_language(round_id))


def counted_in_round(rnd: Round):
    """Return the condition "the round counts this check", on Check outer-joined to its state in the round.

    A running round keeps no row for a check with no result: it counts its active checks in it (`in_running_round`).
    A closed round, by the check's row, else by its log's line at its close (`counted_at_close`). The rule the balances sum (`state._balances_by_rule`), for the checks a read draws.
    """
    if rnd.status == "running":
        return and_(Check.is_active.is_(True), in_running_round(rnd.id, rnd.scope))
    return func.coalesce(CheckState.counted, counted_at_close(rnd.id, rnd.scope, rnd.closed_at))


def in_scope(rnd: Round | None):
    """Return the condition "the check is in the round": in its scope and, while it runs, taking one of its languages.

    A check that names only languages the round does not have is shown in it, outside its count, and takes no result
    there. A closed round keeps its scope alone: what it holds was written at its close. With
    no round, every check is.
    """
    if rnd is None:
        return true()
    if rnd.status == "closed":
        return _scope_of(rnd.id, rnd.scope)
    return in_running_round(rnd.id, rnd.scope)


def counted_check(rnd: Round | None):
    """Return the condition for a check a running round counts: live, and in its scope."""
    return and_(is_live(), in_scope(rnd))


def _counted_in(rnd: Round | None, live):
    """Return the condition for the checks a round counts, to be applied on Check joined to the round's Result.

    A running round counts the checks that satisfy `live`; a closed round counts every check that holds a result in it,
    plus the live ones (its per-node total has no stored figure to fix). With no round, the live checks.
    """
    if rnd is not None and rnd.status == "closed":
        return or_(live, Result.id.is_not(None))
    return live


def counts_from(total: int, measures) -> Counts:
    """Build the counters from a row's total and its balances' sums, in `balance_sums`' order after the total."""
    tested, passed, failed, noted, na, unclear, blocked, last, partial = measures
    return Counts(total=total, tested=tested, passed=passed, failed=failed, noted=noted, na=na, unclear=unclear,
                  blocked=blocked, partial=partial, last_tested_at=to_utc(last))


def round_counts_place(status, place):
    """Return the condition "a round with this status counts the balances at this place", on a Node or an alias of it.

    A running round counts its live places alone (`tree.place_is_live`); a closed round counts every place, with the
    total it closed with. `status` is a value or the column `Round.status`, so a read over many rounds says it too. The
    one place the rule is written for a statement; `round_counts_live` is the same rule for a place already known live
    or not.
    """
    if isinstance(status, str):
        return true() if status == "closed" else place_is_live(place)
    return or_(status == "closed", place_is_live(place))


def round_counts_live(rnd: Round, live: bool) -> bool:
    """Return whether a round counts the balances at a place already known live (`live`) or not.

    The rule of `round_counts_place`, on rows in hand: a closed round counts every place, a running one its live places.
    """
    return rnd.status == "closed" or live


def live_check_total(session: Session, rnd: Round | None) -> int:
    """Return how many checks a running round counts now: its balances' totals at the live places.

    With no round, the active checks under active nodes.
    """
    if rnd is None:
        return session.scalar(select(func.count()).select_from(Check).where(is_live())) or 0
    return session.scalar(select(_sum(RoundProgress.total)).join(Node, Node.id == RoundProgress.node_id)
                          .where(RoundProgress.round_id == rnd.id, round_counts_place(rnd.status, Node))) or 0


def progress_of_round(session: Session, rnd: Round | None) -> Counts:
    """Return the counters of the whole round: the running round's, or a closed round's with its fixed total.

    One query. `rnd` is None when there is no round: the total is then the live checks and nothing is checked.
    """
    if rnd is None:
        return Counts(total=live_check_total(session, None))
    stmt = (select(*balance_sums()).select_from(RoundProgress).join(Node, Node.id == RoundProgress.node_id)
            .where(RoundProgress.round_id == rnd.id, round_counts_place(rnd.status, Node)))
    total, *measures = session.execute(stmt).one()
    if rnd.status == "closed" and rnd.checks_total is not None:
        total = rnd.checks_total
    return counts_from(total, measures)


def pass_rate(counts: Counts) -> int | None:
    """Return the share of the decided checks that passed, as a whole percent, or None while none is decided.

    The base is the checks that passed or failed; a note, an unclear and a blocked check are not in it.
    """
    decided = counts.passed + counts.failed
    return round(counts.passed * 100 / decided) if decided else None


def not_checked(counts: Counts) -> int:
    """Return how many of the counted checks hold no result that counts: none yet, or "unclear".

    Pass, fail, note, not applicable and blocked each count; blocked has its own colour, so it is not in this number.
    """
    return max(0, counts.total - counts.passed - counts.failed - counts.noted - counts.na - counts.blocked)


def progress_of_rounds(session: Session, round_ids: list[int] | None = None) -> dict[int, Counts]:
    """Return the counters of the rounds in two queries, as {round_id: Counts}: every round, or the ones named.

    Read from the balances: a running round's at its live places, a closed round's at every place, with the total
    it closed with. A read across projects names the rounds it needs.
    """
    stmt = (select(RoundProgress.round_id, *balance_sums()).join(Round, Round.id == RoundProgress.round_id)
            .join(Node, Node.id == RoundProgress.node_id)
            .where(round_counts_place(Round.status, Node)).group_by(RoundProgress.round_id))
    rounds = select(Round.id, Round.status, Round.checks_total)
    if round_ids is not None:
        stmt = stmt.where(RoundProgress.round_id.in_(round_ids))
        rounds = rounds.where(Round.id.in_(round_ids))
    measured = {row[0]: row[1:] for row in session.execute(stmt)}
    empty = (0, 0, 0, 0, 0, 0, 0, 0, None, 0)
    out = {}
    for round_id, status, checks_total in session.execute(rounds):
        total, *measures = measured.get(round_id, empty)
        out[round_id] = counts_from(checks_total if status == "closed" and checks_total is not None else total, measures)
    return out


def finished_checks(session: Session, round_ids: list[int]) -> set[tuple[int, int]]:
    """Return the (round id, check id) pairs that need nothing more in these rounds.

    Read from the stored state: checked on the current text in every language the check takes, and not a scenario
    left in the middle. "Unclear" and a block that is not lifted are finished for the holder: the first is its three
    people's, the second waits on what blocks it. A lifted block, or a result on an older text, is not. One
    query, none for no round.
    """
    if not round_ids:
        return set()
    return set(session.execute(select(CheckState.round_id, CheckState.check_id).where(
        CheckState.round_id.in_(round_ids), CheckState.finished.is_(True))).all())


def partial_codes(session: Session, rounds: list[Round]) -> dict[int, list[str]]:
    """Return {round id: the codes of its partial checks, in code order} for these running rounds, shown before they close.

    One query however many rounds, none for none. The same checks each round counts. Read from the states.
    """
    codes: dict[int, list[str]] = {rnd.id: [] for rnd in rounds}
    if not codes:
        return codes
    stmt = (select(CheckState.round_id, Check.code).join(Check, Check.id == CheckState.check_id)
            .join(Round, Round.id == CheckState.round_id)
            .where(CheckState.round_id.in_(list(codes)), CheckState.partial.is_(True), CheckState.counted.is_(True),
                   is_live(), in_running_round(Round.id, Round.scope))
            .order_by(CheckState.round_id, Check.code))
    for round_id, code in session.execute(stmt):
        codes[round_id].append(code)
    return codes


def partial_rows(session: Session, rnd: Round) -> list[tuple[str, str, int, int]]:
    """Return the partial checks of a round as (code, element, steps total, steps recorded), in code order.

    One query, the same checks as `partial_codes`, read from the round's states; its text is the check version its
    result was recorded on, as its steps are: a check has one state a round, and
    `state.post` writes whether it is partial and its steps. Joined from the counted results,
    the report read all 5,000 of them to find 21.
    """
    tested = and_(CheckVersion.check_id == Check.id, CheckVersion.version == Result.check_version)
    stmt = (select(Check.code, CheckVersion.element, CheckState.steps_total, CheckState.steps_recorded)
            .select_from(CheckState).join(Result, Result.id == CheckState.result_id)
            .join(Check, Check.id == CheckState.check_id).join(CheckVersion, tested)
            .where(CheckState.round_id == rnd.id, CheckState.partial.is_(True), _counted_in(rnd, counted_check(rnd)))
            .order_by(Check.code))
    return [tuple(row) for row in session.execute(stmt)]


def languages_left_in(session: Session, round_ids: list[int], codes: list[str]) -> dict[tuple[int, str], list[str]]:
    """Return, for each (round id, check code) with a language left, the names of the languages it still waits for.

    A language left is one the check takes in the round and has no row yet. One query. In the languages' order. A check
    that is partial by its steps alone has no language left, and is not a key. The one place that says which languages
    a partial check waits for: the round's report and My tasks read it.
    """
    # every round with every check and language: the conditions below keep the triples the check takes and has no row for
    stmt = (select(Round.id, Check.code, ProductLanguage.name).select_from(Round)
            .join(Check, Check.project_id == Round.project_id)
            .join(ProductLanguage, ProductLanguage.project_id == Round.project_id)
            .where(Round.id.in_(round_ids), Check.code.in_(codes), takes_in_round(Round.id, Check.id, ProductLanguage.id),
                   ~language_recorded(Round.id, Check.id, ProductLanguage.id))
            .order_by(Round.id, Check.code, ProductLanguage.sort_order))
    left: dict[tuple[int, str], list[str]] = {}
    for round_id, code, name in session.execute(stmt):
        left.setdefault((round_id, code), []).append(name)
    return left


@dataclass(frozen=True)
class Tile:
    """A check as a tile of the map.

    Its counted result in the round, and whether it is partial, with its steps recorded and the languages it still
    waits for, and whether its result is on an older text.
    """
    result: str | None
    partial: bool
    steps_total: int
    steps_recorded: int
    languages_left: tuple[str, ...]
    tested_at: datetime
    tester_id: int
    note: str | None
    # The result was recorded on an older text: the check was rewritten after it, and is checked again.
    text_changed: bool


def tiles_of(session: Session, round_ids: list[int], check_ids: list[int]) -> dict[tuple[int, int], Tile]:
    """Return {(round id, check id): its tile} for every one of these checks with a counted result in these rounds.

    A check with none is not a key: its tile is empty. Two queries however many rounds and checks: the results with
    their step progress (`step_progress`), and the languages left of the partial ones. A check partial in several
    languages keeps the row with the fewest steps recorded, as `partial_rows` does.
    """
    if not round_ids or not check_ids:
        return {}
    stmt, total, recorded, partial = stored_progress(
        select(Result.round_id, Result.check_id, Check.code, Result.result, Result.tested_at, Result.tester_id,
               Result.note, Result.check_version < Check.current_version).select_from(Result)
        .join(Check, Check.id == Result.check_id).where(counted_in(round_ids), Result.check_id.in_(check_ids)))
    rows: dict[tuple[int, int], tuple] = {}
    for row in session.execute(stmt.add_columns(total, recorded, partial).order_by(Result.round_id, Check.id, recorded)):
        rows.setdefault((row[0], row[1]), row)
    left = languages_left_in(session, round_ids, [row[2] for row in rows.values() if row[10]])
    return {key: Tile(result=result, partial=bool(is_partial), steps_total=steps_total, steps_recorded=steps_recorded,
                      languages_left=tuple(left.get((key[0], code), ())), tested_at=tested_at, tester_id=tester_id,
                      note=note, text_changed=bool(text_changed))
            for key, (_, _, code, result, tested_at, tester_id, note, text_changed, steps_total, steps_recorded,
                      is_partial) in rows.items()}
