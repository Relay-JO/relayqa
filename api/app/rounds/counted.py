"""Define which results count, which languages a check takes in a round, and which blocks wait."""

from sqlalchemy import Integer, and_, any_, case, cast, exists, false, func, literal, not_, or_, select
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by
from sqlalchemy.orm import Session, aliased

from app.checks.check_log import line_at
from app.infrastructure.catalog import OUTCOME_ORDER
from app.rounds.models import CheckState, Result, Round, RoundLanguage
from app.checks.models import (
    Check,
    CheckEvent,
    CheckEventLanguage,
    CheckLanguage,
)


def counted_in(round_ids):
    """Return the condition "this result row is its check's outcome in one of these rounds", read from its stored state.

    For a read over several rounds at once: the tiles of a section read it for every running round of a person's projects.
    """
    return Result.id.in_(select(CheckState.result_id).where(CheckState.round_id.in_(round_ids)))


def walked_checks(round_id: int | None):
    """Return a subquery of the check ids checked on their current text in a round (none with no round), which "save and next" skips.

    Read from the stored state (`state.post` writes `walked` by the rule): a result on an older version does not count,
    a blocked check is skipped, a check with a product language still to record is not walked.
    """
    return select(CheckState.check_id).where(CheckState.round_id == _round_or_none(round_id),
                                             CheckState.walked.is_(True))


def _round_or_none(round_id):
    """Return the round id to compare with: no round matches no row, since no round has the id -1."""
    return round_id if round_id is not None else -1


def _value(x):
    """Return a column as it is, and a value (None included) as a bound literal of an integer."""
    return x if hasattr(x, "comparator") else literal(x, Integer)


# made once: a fresh alias adapts its columns again on each use, 249ms of Python a save
_OWN, _SPOKEN = aliased(RoundLanguage), aliased(RoundLanguage)
_RND, _CHECK, _NAMED = aliased(Round), aliased(Check), aliased(CheckLanguage)
_LINE, _LINE_NAMED = aliased(CheckEvent), aliased(CheckEventLanguage)
_TAKES_OWN, _TAKES_SPOKEN, _TAKES_NAMED = aliased(RoundLanguage), aliased(RoundLanguage), aliased(CheckLanguage)
_LANG = aliased(RoundLanguage)
_COUNT_OWN, _COUNT_SPOKEN, _COUNT_NAMED = aliased(RoundLanguage), aliased(RoundLanguage), aliased(CheckLanguage)
_COUNT_RND, _COUNT_CHECK = aliased(Round), aliased(Check)
_OTHER = aliased(Result)
_KEPT_CHECK, _KEPT_NAMED, _KEPT_RND = aliased(Check), aliased(CheckLanguage), aliased(Round)
_KEPT_LINE, _KEPT_LINE_NAMED = aliased(CheckEvent), aliased(CheckEventLanguage)
_SPOKEN_AT_CLOSE = aliased(RoundLanguage)


def _by_choice(round_id, language_id, choice, names_it, spoken=None):
    """Return the rule on a check's choice of languages, against the round's.

    "none", or a round with no language of its own, takes "no language" alone; "all" takes each of the round's
    languages; "some", each it names that the round has. `spoken`: the round's languages as an SQL array read once,
    NULL for none; without it, each is looked up.
    """
    own, has = _OWN, _SPOKEN
    if spoken is None:
        has_own = exists().where(own.round_id == round_id).correlate_except(own)
        has_it = (exists().where(has.round_id == round_id, has.product_language_id == language_id)
                  .correlate_except(has))
    else:
        has_own, has_it = spoken.is_not(None), language_id == any_(spoken)
    return or_(and_(language_id.is_(None), or_(choice == "none", ~has_own)),
               and_(language_id.is_not(None), choice != "none", has_it, or_(choice == "all", names_it)))


def takes_in_round(round_id, check_id, language_id, status: str | None = None):
    """Return the condition "in this round, this check takes this product language"; None is "no language".

    While the round runs, the check's choice against the round's languages (`_by_choice`); a closed round, its check
    log at its close (`line_at`). A closed round's result rows are read by the copy its close kept
    (`took_at_close`). Each argument may be a column or a value; every table is aliased.
    `status`: the caller knows the round's ("running": a write of its state; "closed": a closed round's report), and
    the other branch and the round's lookup are left out: the closed branch, planned seven times in a save's
    statement, took 21ms of planning; the lookup, made for each of a closed round's 22,006 results, 72ms of a report.
    """
    round_id, check_id, language_id = _value(round_id), _value(check_id), _value(language_id)
    rnd, check, named, line, line_named = _RND, _CHECK, _NAMED, _LINE, _LINE_NAMED
    names_it = (exists().where(named.check_id == check.id, named.product_language_id == language_id)
                .correlate_except(named))
    chosen = (exists().where(check.id == check_id, _by_choice(round_id, language_id, check.languages, names_it))
              .correlate_except(check))
    if status == "running":
        return chosen
    line_names_it = (exists().where(line_named.check_event_id == line.id, line_named.product_language_id == language_id)
                     .correlate_except(line_named))
    at_close = (exists().where(line.id == line_at(check_id, rnd.closed_at),
                               _by_choice(round_id, language_id, line.languages, line_names_it))
                .correlate_except(line))
    if status == "closed":  # the round is looked up for its close alone
        return exists().where(rnd.id == round_id, at_close).correlate_except(rnd)
    closed = at_close
    # a CASE, not an OR: PostgreSQL drew the OR's branches up into the scan of the results and ran the running one on a
    # closed round's every row (a report's testers 18ms → 172ms)
    return (exists().where(rnd.id == round_id, case((rnd.status == "running", chosen),
                                                    (rnd.status == "closed", closed), else_=false()))
            .correlate_except(rnd))


def takes_a_language(round_id):
    """Return the condition "the check takes one of this running round's languages", on Check.

    `_by_choice` asked whether any language is taken: "none" and "all" always take one (the round's or "no language"),
    "some" when it names one the round has. The form the grouped reads use (`progress.in_running_round`): 41ms for
    50,000 checks. `round_id` may be a column or a value.
    """
    own, spoken, named = _TAKES_OWN, _TAKES_SPOKEN, _TAKES_NAMED
    return or_(Check.languages != "some", ~exists().where(own.round_id == round_id).correlate_except(own),
               exists(select(literal(1)).select_from(named)
                      .join(spoken, spoken.product_language_id == named.product_language_id)
                      .where(named.check_id == Check.id, spoken.round_id == round_id))
               .correlate_except(named, spoken))


def takes_language(row=Result, status: str | None = None):
    """Return the condition "this result row is in a product language its check takes in its round", on Result.

    Public for the round report (18), which shows a lifted block. `row` is an alias of `Result` when the query reads
    the table twice; `status` as `takes_in_round`'s.
    """
    return takes_in_round(row.round_id, row.check_id, row.product_language_id, status)


def _latest_not_lifted(row=Result):
    """Return the condition "this row is its language's latest, and not a block that was lifted"."""
    # `is_latest` as it is, not `IS true`: so PostgreSQL reads `uq_results_latest` (WHERE is_latest); a section's
    # 5,000 checks took 6.7s on two other indexes
    return and_(row.is_latest, or_(row.block_lifted_at.is_(None), row.result != "blocked"))


def counts_for_its_language(row=Result, status: str | None = None):
    """Return the condition "this row counts for its product language": latest, not a lifted block, taken."""
    return and_(_latest_not_lifted(row), takes_language(row, status))


def languages_taken(round_id, check_id, status: str | None = None):
    """Return how many product languages the check takes in the round: "no language" counts as one.

    0 when it takes none of the round's languages: it is then not in the round (progress.in_scope). 1 with no round
    (`round_id` None). Both may be columns or values; no query per check. A running round counts from the check's choice
    and the round's languages, `_by_choice` summed; a closed round by the rule (`takes_in_round`): a section's 5,000
    checks took 6.7s by the rule. `status` as `takes_in_round`'s.
    """
    if round_id is None:
        return literal(1, Integer)
    round_id, check_id = _value(round_id), _value(check_id)
    lang, own, spoken, named, rnd, check = _LANG, _COUNT_OWN, _COUNT_SPOKEN, _COUNT_NAMED, _COUNT_RND, _COUNT_CHECK
    by_rule = (select(func.count()).select_from(lang)
               .where(lang.round_id == round_id, takes_in_round(round_id, check_id, lang.product_language_id, status))
               .correlate_except(lang).scalar_subquery())
    owned = select(func.count()).select_from(own).where(own.round_id == round_id).correlate_except(own).scalar_subquery()
    choice = select(check.languages).where(check.id == check_id).correlate_except(check).scalar_subquery()
    both = (select(func.count()).select_from(named)
            .join(spoken, spoken.product_language_id == named.product_language_id)
            .where(named.check_id == check_id, spoken.round_id == round_id)
            .correlate_except(named, spoken).scalar_subquery())
    running = exists().where(rnd.id == round_id, rnd.status == "running").correlate_except(rnd)
    by_choice = case((or_(choice == "none", owned == 0), 1), (choice == "all", owned), else_=both)
    if status == "running":
        return by_choice
    by_rule = case((takes_in_round(round_id, check_id, None, status), 1), else_=0) + by_rule
    return by_rule if status == "closed" else case((running, by_choice), else_=by_rule)


def choice_kept(round_id, check_id, status: str):
    """Return (the check's choice of languages, the ids it names) as a state row holds them.

    Two SQL values: the choice, and the named ids as an array in order when the choice is "some", else NULL.
    `status` "running": the check as it is now, what a running round's row holds; "closed": the check's log line at
    the round's close (`line_at`), what a closed round's rebuilt row holds and what the state check compares a
    closed round's row with. Both arguments may be columns or values.
    """
    round_id, check_id = _value(round_id), _value(check_id)
    if status == "running":
        check, named = _KEPT_CHECK, _KEPT_NAMED
        choice = select(check.languages).where(check.id == check_id).correlate_except(check).scalar_subquery()
        ids = (select(func.array_agg(aggregate_order_by(named.product_language_id, named.product_language_id)))
               .where(named.check_id == check_id).correlate_except(named).scalar_subquery())
    else:
        line, named, rnd = _KEPT_LINE, _KEPT_LINE_NAMED, _KEPT_RND
        closed_at = select(rnd.closed_at).where(rnd.id == round_id).correlate_except(rnd).scalar_subquery()
        at = line_at(check_id, closed_at)
        choice = select(line.languages).where(line.id == at).correlate_except(line).scalar_subquery()
        ids = (select(func.array_agg(aggregate_order_by(named.product_language_id, named.product_language_id)))
               .where(named.check_event_id == at).correlate_except(named).scalar_subquery())
    return choice, case((choice == "some", ids), else_=None)


def took_at_close(round_id: int):
    """Return the condition "this result row is in a language its check took at this closed round's close", on Result.

    Read from the round's state rows (`CheckState.languages`), the rule the same (`_by_choice`). The rows
    are read once (`MATERIALIZED`: without it PostgreSQL looked each result row's check up, 44,576 buffers against
    3,454 for a round of 22,006 results), and the round's languages once, as an array. A row whose check has no state
    row is not taken: a row that counts has one.
    """
    spoken = _SPOKEN_AT_CLOSE
    at_close = (select(CheckState.check_id, CheckState.languages,
                       CheckState.product_language_ids)
                .where(CheckState.round_id == round_id).cte("at_close").prefix_with("MATERIALIZED"))
    languages = cast(select(func.array_agg(spoken.product_language_id)).where(spoken.round_id == round_id)
                     .scalar_subquery(), ARRAY(Integer))
    names_it = Result.product_language_id == any_(at_close.c.product_language_ids)
    return exists().where(at_close.c.check_id == Result.check_id,
                          _by_choice(round_id, Result.product_language_id, at_close.c.languages,
                                     names_it, spoken=languages))


def languages_recorded(round_id, check_id, status: str | None = None):
    """Return how many of the check's languages have a row that counts for them in the round (0 with no round).

    Both may be columns or values. The rows are an alias of `Result`, so the count never correlates with the row of
    the query around it. `status` as `takes_in_round`'s.
    """
    other = _OTHER
    return (select(func.count(other.id))
            .where(other.round_id == _round_or_none(round_id), other.check_id == check_id,
                   counts_for_its_language(other, status))
            .scalar_subquery())


def languages_left(status: str | None = None):
    """Return, on a Result row, how many of its check's languages have no counting row in its round yet.

    `status` as `takes_in_round`'s.
    """
    return (languages_taken(Result.round_id, Result.check_id, status)
            - languages_recorded(Result.round_id, Result.check_id, status))


def _badness(column):
    """Return a column's place in OUTCOME_ORDER: the lower, the more it is the check's outcome."""
    return case({code: n for n, code in enumerate(OUTCOME_ORDER)}, value=column, else_=len(OUTCOME_ORDER))


def _ranked(round_ids=None, check_ids=None, status: str | None = None):
    """Return a select of the rows that are their check's outcome in their round, by the rule.

    Among the rows that count for their language, the worst by OUTCOME_ORDER, the latest on a tie. `round_ids` and
    `check_ids` (lists or selects) narrow the rows ranked to the pairs a write covers; the ranking's partition is the
    pair, so a narrowed ranking gives each pair the row the whole one gives it. `status` as `takes_in_round`'s.
    """
    ranked = select(Result.id, func.row_number().over(partition_by=(Result.round_id, Result.check_id),
                                                      order_by=(_badness(Result.result), Result.tested_at.desc(),
                                                                Result.id.desc())).label("n")).where(
        counts_for_its_language(status=status))
    if round_ids is not None:
        ranked = ranked.where(Result.round_id.in_(round_ids))
    if check_ids is not None:
        ranked = ranked.where(Result.check_id.in_(check_ids))
    ranked = ranked.subquery()
    return select(ranked.c.id).where(ranked.c.n == 1)


def result_by_the_rule(round_id, round_ids=None, check_ids=None, status: str | None = None):
    """Return the condition "this row is its check's outcome in this round", worked out from the history.

    The rule: among the rows that count for their language, the worst by OUTCOME_ORDER, the latest on a tie,
    even with a language left: the check is then partial (`progress.step_progress`), not unchecked.
    With no product language this is the latest row, as before, and a lifted block counts as no
    result. `round_id` may be a column. Read by `rounds/state.py` alone, which stores the row it
    names; every read looks it up there (`counted_result`). `status` as `takes_in_round`'s.
    """
    return and_(Result.round_id == round_id, Result.id.in_(_ranked(round_ids, check_ids, status)))


def counted_result():
    """Return the condition a result row satisfies when it counts: its check's outcome in its round.

    The row the check's stored state names (`check_states.result_id`), written at each change by the rule
    (`result_by_the_rule`). The one place that says which rows of `results` count; a query over many rounds adds it,
    and `result_in` adds it for one round. The other rows are a round's history.
    """
    kept = aliased(CheckState)
    return exists().where(kept.result_id == Result.id).correlate_except(kept)


def result_in(round_id: int | None, newest: int):
    """Return the condition "this result row is one of the `newest` latest that count in this round"; with no round, none.

    Its states name them, newest first, by `ix_check_states_round_tested`: a state's `tested_at` is its result's, and a
    closed round's state of a check never tested has none. Over every state of the round, PostgreSQL read every result
    of the database to keep a few (for 20: 18,056 buffers against 125 on the large project). A read of the round's
    every counted result takes `every_result_in`.
    """
    ids = (select(CheckState.result_id)
           .where(CheckState.round_id == _round_or_none(round_id), CheckState.tested_at.is_not(None))
           .order_by(CheckState.tested_at.desc(), CheckState.result_id.desc()).limit(newest))
    return Result.id.in_(ids)


def results_in_rounds(check_id: int, round_ids: list[int]):
    """Return `result_in`'s condition for one check over several rounds: its row that counts in one of them.

    For the check's history across a page of rounds: the read stops at the page, and reads the
    check's states alone, not every state of those rounds. No round, no row matches.
    """
    return Result.id.in_(select(CheckState.result_id).where(CheckState.check_id == check_id,
                                                            CheckState.round_id.in_(round_ids)))


def every_result_in(round_id: int | None):
    """Return `result_in`'s condition for a read of the round's every counted result; with no round, no row matches.

    The round's states name its result rows: their ids are read once (an InitPlan, by the round's index), and the
    results are found by their key. `result_in` made PostgreSQL hash every result of the project for such a read (261ms
    of the comparison at P12's size); for a read narrowed by its checks it stays the better plan.
    """
    ids = (select(func.array_agg(CheckState.result_id))
           .where(CheckState.round_id == _round_or_none(round_id)).scalar_subquery())
    return Result.id == any_(func.coalesce(ids, cast([], ARRAY(Integer))))


def history_in(round_id: int):
    """Return the condition "this result row is in this round", counted or not: the round's history, the round a value.

    A value, never a column of the query around it: PostgreSQL then reads the round's rows by their index and counts
    them right.
    """
    return Result.round_id == round_id


def rows_of(round_ids, check_ids=None):
    """Return a select of the ids of the result rows of these rounds, and of these checks when given: a write's history."""
    stmt = select(Result.id).where(Result.round_id.in_(round_ids))
    return stmt.where(Result.check_id.in_(check_ids)) if check_ids is not None else stmt


def language_rows_in(round_id: int | None, status: str | None = None):
    """Return the condition "this row counts for its language in this round": every language, one row each.

    `status` as `takes_in_round`'s; a closed round's rows are read by what its close kept (`took_at_close`).
    """
    if status == "closed":
        return and_(Result.round_id == round_id, _latest_not_lifted(), took_at_close(round_id))
    return and_(Result.round_id == _round_or_none(round_id), counts_for_its_language(status=status))


def language_recorded(round_id, check_id, language_id):
    """Return the condition "the check has a row that counts for this language in this round".

    Each argument may be a column or a value. Its negation, with `takes_in_round`, is a language the check still waits
    for (`progress.languages_left_in`).
    """
    return exists().where(Result.check_id == check_id, Result.product_language_id == language_id,
                          language_rows_in(round_id))


def latest_in(round_id: int, product_language_id: int | None):
    """Return the condition for the latest row of a round in one product language, the one a new save replaces."""
    language = (Result.product_language_id.is_(None) if product_language_id is None
                else Result.product_language_id == product_language_id)
    return and_(Result.round_id == round_id, Result.is_latest.is_(True), language)


def saves_since(result_id: int):
    """Return the condition "this row is that result's row or a later save of it": its check, round and language.

    A save writes a new row, so what a tester added after the first save is on the later rows.
    """
    first = aliased(Result)
    return exists().where(first.id == result_id, Result.id >= first.id, Result.round_id == first.round_id,
                          Result.check_id == first.check_id,
                          Result.product_language_id.is_not_distinct_from(first.product_language_id))


def latest_result_in(round_id: int | None, row=Result):
    """Return the condition "this result row is the latest save of its check in this round", a lifted block included.

    A save flips the latest row, whether it counts or not, so the unique index keeps one latest row per check. `row` is
    an alias of `Result` when the query reads the table twice.
    """
    return and_(row.round_id == _round_or_none(round_id), row.is_latest.is_(True))


def lifted_block_in(round_id: int | None, row=Result):
    """Return the condition "this row is the latest of its check in this round and a block that lifted"; no round, no row."""
    return and_(latest_result_in(round_id, row), row.block_lifted_at.is_not(None))


def blocked_by_a_note_in(round_ids):
    """Return the condition "this result row is a check's outcome in one of these rounds, and a block by a note".

    A block by a text with no ticket, on the check's current text: nothing in the tool lifts it, so it waits on
    the round's starter. A rewrite of the check ends it, as it ends any result (`walked_checks`).
    """
    return and_(Result.round_id.in_(round_ids), counted_result(), Result.check_version == Check.current_version,
                Result.result == "blocked", Result.blocked_by_ticket_id.is_(None))


def unclear_waiting():
    """Return the condition "this result row is an 'unclear' that waits": it counts, on the check's current text, in a running round.

    On Result joined to its Check and to its Round (the reader needs the round's number). A question about the check's
    text waits for a rewrite: a rewrite, a closed round or a later result ends it. The one place the rule is written;
    the "unclear" queue (`results.unclear_rows`) and the library's question mark read it. The round joins as a table
    and not as a subquery: the planner reads the queue and the counts that ask it far cheaper that way.
    """
    return and_(Round.status == "running", counted_result(), Result.result == "unclear",
                Result.check_version == Check.current_version)


def block_waiting_for(ticket_id: int):
    """Return the condition "this result row is a block that waits for this ticket in a running round".

    The latest "blocked" row that names the ticket and is not lifted yet, in a round that runs: a closed round keeps
    the block it closed with.
    """
    running = select(Round.id).where(Round.status == "running")
    return and_(Result.is_latest.is_(True), Result.result == "blocked", Result.blocked_by_ticket_id == ticket_id,
                Result.block_lifted_at.is_(None), Result.round_id.in_(running))


def earlier_result_in(round_id: int | None):
    """Return the condition "this result row is an earlier save in this round's history"; with no round, no row matches.

    Earlier for its own product language: a row that no longer counts for it, a lifted block, or a row of a language the
    check no longer takes. The latest row of each language is not history, whether it is the outcome or not.
    """
    return and_(Result.round_id == _round_or_none(round_id), not_(counts_for_its_language()))


def saved_twice(round_ids: list[int], check_ids=None):
    """Return the select of the checks with a pass or fail saved twice in these rounds.

    Of the checks given (a list or a subquery), or of every check: where the checks' stability looks for a conflict
    inside a round.
    """
    decided = and_(Result.round_id.in_(round_ids), Result.result.in_(("pass", "fail")))
    if check_ids is not None:
        decided = and_(decided, Result.check_id.in_(check_ids))
    return select(Result.check_id).where(decided, Result.is_latest.is_(False))


def disputed_results(session: Session, round_ids: list[int], check_ids=None) -> list:
    """Return (round, check, language, result, tester, when) of every pass or fail of a check saved twice in these rounds.

    The checks' stability reads a conflict inside a round from it; of the checks given (a list or a subquery),
    else of every check. One query.
    """
    decided = and_(Result.round_id.in_(round_ids), Result.result.in_(("pass", "fail")))
    return session.execute(select(Result.round_id, Result.check_id, Result.product_language_id, Result.result,
                                  Result.tester_id, Result.tested_at)
                           .where(decided, Result.check_id.in_(saved_twice(round_ids, check_ids)))).all()


def latest_of_rounds(round_ids):
    """Return the condition "this result is the latest of its check in one of these rounds"; `round_ids` may be a select."""
    return and_(Result.is_latest.is_(True), Result.round_id.in_(round_ids))
