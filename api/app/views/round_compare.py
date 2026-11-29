"""The comparison of two rounds: each check's change between them, and the regressions by round."""
from sqlalchemy import and_, case, or_, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.i18n import DEFAULT_LANG
from app.rounds.models import CheckState, Result, Round
from app.tickets.models import Ticket
from app.checks.models import (
    Check,
    CheckVersion,
)
from app.views.shapes import CompareOut, CompareRow
from app.tickets.shapes import TicketBrief
from app.rounds.counted import every_result_in
from app.tickets.found import found_round
from app.rounds.rounds import get_round, round_brief, round_details
from app.tickets.tickets import ticket_brief

# How many of the newest rounds the comparison's two selects offer, beside the two compared.
COMPARE_PICKS = 20


# The order of a comparison's rows: the regression first, then what was fixed, what changed, what only one round checked
# (new in the later round, gone from it), and what did not move.
_CHANGE_ORDER = {"regression": 0, "fixed": 1, "changed": 2, "new": 3, "gone": 4, "same": 5}


# The results a pass moves to when it regresses; a move back from one of them to pass is a fix.
_WENT_WRONG = ("fail", "note")


def _change_of(result_a: str | None, result_b: str | None) -> str:
    """Return how a check moved: "fixed", "regression", "changed", "same", or "new" or "gone" when one round has no result."""
    if result_a is None:
        return "new"
    if result_b is None:
        return "gone"
    if result_a == result_b:
        return "same"
    if result_b == "pass" and result_a in _WENT_WRONG:
        return "fixed"
    if result_a == "pass" and result_b in _WENT_WRONG:
        return "regression"
    return "changed"


def regressions_by_round(session: Session, before: dict[int, int]) -> dict[int, list[int]]:
    """Return {round id: the ids of the checks that regressed in it}, given {round id: the round before it}. One query.

    `_change_of` says what a regression is; the statement reads only the rows that can be one. Python counts them, as a
    read counts no check state.
    """
    if not before:
        return {}
    later, earlier = aliased(CheckState), aliased(CheckState)
    stmt = (select(later.round_id, later.check_id, earlier.outcome, later.outcome)
            .join(earlier, and_(earlier.check_id == later.check_id, earlier.round_id == case(before, value=later.round_id)))
            .where(later.round_id.in_(before), later.outcome.in_(_WENT_WRONG)))
    found: dict[int, list[int]] = {round_id: [] for round_id in before}
    for round_id, check_id, was, now in session.execute(stmt):
        if _change_of(was, now) == "regression":
            found[round_id].append(check_id)
    return found


def _regression_tickets(session: Session, check_ids: list[int], round_b: int) -> dict[int, TicketBrief]:
    """Return, for each check given, its first ticket that a result of round b opened. One query, none for none."""
    if not check_ids:
        return {}
    parent = aliased(Ticket)
    stmt = (select(Ticket, parent.code).outerjoin(parent, Ticket.parent_ticket_id == parent.id)
            .where(Ticket.check_id.in_(check_ids), found_round() == round_b).order_by(Ticket.id))
    found: dict[int, TicketBrief] = {}
    for ticket, parent_code in session.execute(stmt):
        found.setdefault(ticket.check_id, ticket_brief(ticket, parent_code))
    return found


def changed_rows(session: Session, round_a: int, round_b: int, include_same: bool = False) -> list[CompareRow]:
    """Return the checks that have a result in both rounds and whose result changed, regressions first, by code.

    "fixed" is a move from fail or note to pass, and "regression" a move from pass to fail or note; a regression carries
    the ticket round b's result opened. With `include_same` the checks that did not move follow the others, and so do
    those with a result in one round only, "new" in the later round or "gone" from it. Two queries.
    """
    result_a = select(Result.check_id, Result.result).where(every_result_in(round_a)).subquery()
    result_b = select(Result.check_id, Result.result).where(every_result_in(round_b)).subquery()
    current = and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version)
    columns = (Check.id, Check.code, CheckVersion.element, result_a.c.result, result_b.c.result)
    if include_same:
        stmt = (select(*columns).join(CheckVersion, current)
                .outerjoin(result_a, result_a.c.check_id == Check.id)
                .outerjoin(result_b, result_b.c.check_id == Check.id)
                .where(or_(result_a.c.result.is_not(None), result_b.c.result.is_not(None))))
    else:
        # the default view keeps a check both rounds recorded whose result moved: it reads those rows alone, not every
        # check of the project
        stmt = (select(*columns).select_from(result_a)
                .join(result_b, result_b.c.check_id == result_a.c.check_id)
                .join(Check, Check.id == result_a.c.check_id).join(CheckVersion, current)
                .where(result_a.c.result != result_b.c.result))
    stmt = stmt.order_by(Check.code)
    moved = [(check_id, code, element, ra, rb, _change_of(ra, rb))
             for check_id, code, element, ra, rb in session.execute(stmt)]
    # a check one round alone recorded is no change of a result: it shows with the unchanged ones, in the full view
    kept = sorted((row for row in moved if include_same or row[5] not in ("same", "new", "gone")),
                  key=lambda row: _CHANGE_ORDER[row[5]])
    tickets = _regression_tickets(session, [row[0] for row in kept if row[5] == "regression"], round_b)
    return [CompareRow(code=code, element=element, result_a=ra, result_b=rb, change=change, ticket=tickets.get(check_id))
            for check_id, code, element, ra, rb, change in kept]


def compare_rounds(session: Session, round_a: int, round_b: int, lang: str = DEFAULT_LANG,
                   include_same: bool = False) -> CompareOut:
    """Return the checks whose result changed between two rounds, and whether they checked the same environment.

    Two rounds with no environment are the same environment; one with and one without are not. `rounds` is the page's
    two selects: the newest `COMPARE_PICKS` rounds and the two compared, newest first. Every round of the project grew
    with its history; an older one is compared by its address.
    """
    a, b = get_round(session, round_a), get_round(session, round_b)
    newest = select(Round.id).order_by(Round.number.desc()).limit(COMPARE_PICKS)
    everyone = list(session.scalars(select(Round).where(or_(Round.id.in_(newest), Round.id.in_([a.id, b.id])))
                                    .order_by(Round.number.desc())))
    details = round_details(session, everyone, lang)
    return CompareOut(
        round_a=round_brief(a, details), round_b=round_brief(b, details),
        environment_a=details.environment_names.get(a.environment_id),
        environment_b=details.environment_names.get(b.environment_id),
        same_environment=a.environment_id == b.environment_id, rows=changed_rows(session, a.id, b.id, include_same),
        rounds=[round_brief(r, details) for r in everyone])
