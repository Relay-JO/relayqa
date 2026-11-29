"""A round's report: what it found, read in a fixed number of queries.

The round, its counts and its partial checks come from `rounds` and `progress`; the failed, the blocked, the tickets it
opened, the languages still left and who recorded what are read here. Nothing is written.
"""
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.tickets.models import Ticket
from app.rounds.models import Result, Round
from app.checks.models import Check, CheckVersion
from app.projects.models import ProductLanguage
from app.identity.models import Person
from app.tickets.shapes import TicketBrief
from app.reports.shapes import PartialRow, ReportRow, RoundReport, TesterCount
from app.releases.shapes import Stamp
from app.rounds import rounds
from app.tickets.found import found_round
from app.rounds.counted import language_rows_in, latest_result_in, takes_language
from app.identity.people import display_name, names_of, people_by_id
from app.rounds.progress import languages_left_in, partial_rows
from app.tickets.tickets import ticket_brief, ticket_briefs_for_checks
from app.views import round_compare
from app.rounds.rounds import previous_round


def _rows(session: Session, condition, people: dict[int, Person], lang: str) -> list[tuple[ReportRow, int]]:
    """Return a report row and its check's id for each result row that satisfies the condition, in check order.

    One query. The text of the check version the result was recorded on (glossary § Result), the code of the
    ticket a block waits for and the language's name are joined, the tester comes from `people`, an agent marked; the
    tickets come later, for all the rows at once.
    """
    blocker = aliased(Ticket)
    stmt = (
        select(Result, Check.code, CheckVersion.element, blocker.code, ProductLanguage.name)
        .join(Check, Check.id == Result.check_id)
        .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Result.check_version))
        .outerjoin(blocker, blocker.id == Result.blocked_by_ticket_id)
        .outerjoin(ProductLanguage, ProductLanguage.id == Result.product_language_id)
        .where(condition)
        .order_by(Check.code, ProductLanguage.sort_order, Result.id))
    return [(ReportRow(code=code, element=element, result=r.result, severity=r.severity, note=r.note,
                       blocked_by=blocked_by, block_lifted=r.block_lifted_at is not None, product_language=language,
                       tested=Stamp(at=r.tested_at, by=display_name(people[r.tester_id], lang),
                                    agent=people[r.tester_id].kind == "agent"), tickets=[]), r.check_id)
            for r, code, element, blocked_by, language in session.execute(stmt)]


def _with_tickets(session: Session, found: list[tuple[ReportRow, int]]) -> list[ReportRow]:
    """Return the rows with the tickets of their checks, which one call reads for all the rows."""
    tickets = ticket_briefs_for_checks(session, [check_id for _, check_id in found])
    return [row.model_copy(update={"tickets": tickets.get(check_id, [])}) for row, check_id in found]


def _opened_tickets(session: Session, rnd: Round) -> list[TicketBrief]:
    """Return the tickets opened by any result of the round, earlier ones included, oldest first. One query."""
    parent = aliased(Ticket)
    stmt = (select(Ticket, parent.code).outerjoin(parent, Ticket.parent_ticket_id == parent.id)
            .where(found_round() == rnd.id).order_by(Ticket.id))
    return [ticket_brief(ticket, parent_code) for ticket, parent_code in session.execute(stmt)]


def _languages_left(session: Session, rnd: Round, codes: list[str]) -> dict[str, list[str]]:
    """Return, for each check code given, the names of the languages it takes in the round with no row yet. One query."""
    return {code: names for (_, code), names in languages_left_in(session, [rnd.id], codes).items()}


def _testers(session: Session, rnd: Round, status: str, people: dict[int, Person],
             lang: str) -> list[TesterCount]:
    """Return each person who recorded a result in the round with how many latest results are theirs. One query.

    The humans come most first, each followed by their agents: an agent's owner is listed with their own
    count, even 0, so the agent always sits under them. `status` the round's.
    """
    counted = dict(session.execute(
        select(Result.tester_id, func.count()).where(language_rows_in(rnd.id, status)).group_by(Result.tester_id))
        .all())
    humans = {people[i].owner_id or i for i in counted}

    def row(person: Person) -> TesterCount:
        return TesterCount(name=display_name(person, lang), results=counted.get(person.id, 0),
                           agent=person.kind == "agent", owner=person.owner.name if person.owner else None)

    rows = {i: row(people[i]) for i in counted.keys() | humans}

    def most_first(ids) -> list[int]:
        return sorted(ids, key=lambda i: (-rows[i].results, rows[i].name))

    out = []
    for human_id in most_first(humans):
        out += [rows[human_id], *(rows[i] for i in most_first(i for i in counted if people[i].owner_id == human_id))]
    return out


def round_report(session: Session, rnd: Round, lang: str) -> RoundReport:
    """Return what the round found: counts, what failed and was blocked, the tickets it opened, what changed, who recorded.

    `failed` and `blocked` hold one row per product language, so a check that failed in two languages is two rows. A
    lifted block counts for nothing, yet the report shows it, marked lifted: `blocked` reads the latest "blocked" rows
    in a language the check takes, lifted or not. Fixed and regressions compare with `previous_round` and are empty
    for the first round on an environment.

    Sixteen queries at most, whatever the round's size or its languages: the people's names, the previous round, its
    comparison (2: the results, then the regressions' tickets), the rows that failed, the rows blocked, the tickets of
    their checks, the partial codes, the names of the round and of the previous one, read once (`round_details`), the
    tickets opened, the languages left, the testers, and the round as the list shows it (`rounds.round_shown`: its
    counts, its partial codes and its holders). Held by
    `tests/commands/test_query_counts.py::test_a_running_rounds_report_keeps_the_queries_its_docstring_names` and
    `::test_a_closed_rounds_report_keeps_the_queries_its_docstring_names`.
    """
    people = people_by_id(session)
    status = rnd.status
    previous = previous_round(session, rnd)
    comparison = round_compare.changed_rows(session, previous.id, rnd.id) if previous else []
    failed = _rows(session, and_(language_rows_in(rnd.id, status), Result.result.in_(("fail", "note"))), people, lang)
    blocked = _rows(session, and_(latest_result_in(rnd.id), Result.result == "blocked", takes_language(status=status)),
                    people, lang)
    shown = _with_tickets(session, failed + blocked)
    partial = [PartialRow(code=code, element=element, steps_total=total, steps_recorded=recorded)
               for code, element, total, recorded in partial_rows(session, rnd)]
    details = rounds.round_details(session, [rnd, previous] if previous else [rnd], lang)
    return RoundReport(
        round=rounds.round_shown(session, rnd, names_of(people, lang), details, None, frozenset()),
        previous=rounds.round_brief(previous, details) if previous else None,
        failed=shown[:len(failed)], blocked=shown[len(failed):], opened_tickets=_opened_tickets(session, rnd),
        fixed=[row for row in comparison if row.change == "fixed"],
        regressions=[row for row in comparison if row.change == "regression"],
        partial=partial, languages_left=_languages_left(session, rnd, [row.code for row in partial]),
        testers=_testers(session, rnd, status, people, lang))
