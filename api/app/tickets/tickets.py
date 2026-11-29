"""The ticket engine (bug · enhancement · feature).

Creation, the tickets a round's result opens, the origin chain, and the ticket's pages and tables. Every change of a ticket's
status goes through the lifecycle (tickets/lifecycle.py), which takes the ticket through a row of the table in app.catalog
(what moves it, from where to where) and writes the timeline. The server computes each role's allowed actions from that table and sends them to the UI, so the UI
holds no state logic.
"""
from collections.abc import Collection, Mapping, Sequence
from datetime import date, datetime, timedelta
from types import MappingProxyType
from typing import Any, Literal

from sqlalchemy import ColumnElement, Integer, and_, case, func, literal, literal_column, or_, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import (
    MONITOR_WINDOW_DAYS,
    OPEN_STATUSES,
    REOPEN_EVENTS,
    STALE_DAYS,
    TICKET_KINDS,
)
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import DEFAULT_LANG, text
from app.rounds.models import Result, Round
from app.tickets.models import Ticket, TimelineEvent
from app.checks.models import Step, Node, Check
from app.releases.models import Release
from app.projects.models import ProductLanguage
from app.identity.models import Person
from app.infrastructure.models import TicketKind, TicketStatus, Priority
from app.infrastructure.shapes import AttachmentOut
from app.tickets.shapes import (
    Board, BoardCard, ClosedCount, ClosedTickets, TimelineEventOut, TicketAction, TicketDetail, CodeCount, HeldBy,
    KindMonitor, PauseOut, PlaceClosedTickets, Lane, LaneTicket, ScopeCounts, TicketList, TicketRow, KindCount,
    NewTicketAt, ReleaseChoice, TicketBrief, TicketOfCheck, ALL_KINDS,
)
from app.releases.shapes import Stamp
from app.projects.shapes import Ref
from app.infrastructure import counters
from app.tickets import lifecycle, work_lines, ball, ticket_lines
from app.tickets.timeline import attachments_for_events
from app.rounds.result_attachments import attachments_since_result
from app.tickets.found import found_round, found_rounds, get_ticket
from app.tickets.transitions import VERDICT_CLOSE_REASONS, WORK_EVENTS
from app.checks.tree import crumbs_for_paths, places_under
from app.checks.shapes import Crumb
from app.identity.people import display_name, names_by_id, own_name, people_by_id
from app.projects.write_lock import hold_write_lock
from app.projects.memberships import roles_in
from app.rounds.results import Opening, SaveAnswer
from app.rounds.rounds import round_brief, round_details
from app.projects.team import ball_out
from app.rounds.stats import to_utc
from app.projects.availability import away_ids
from app.projects.team import NO_TEAM, Team, only_team, team_of, teams
from app.projects.work import is_mine, same_work, worker_id

KIND_CODES = tuple(code for code, *_ in TICKET_KINDS)


TICKET_SEARCH_LIMIT = 3  # the bar's search panel shows 3 tickets

CLOSED_WINDOW_DAYS = 30  # the board's closed lane holds the tickets closed in the last 30 days (design-system.md § 9.1)

CLOSED_PAGE_SIZE = 100  # "All closed" reads this many tickets at a time

# The board's lanes, left to right (design-system.md § 9.1). A lane of a status that is not always drawn waits for a ticket in it.
_LANE_ORDER = ("new", "needs_info", "in_progress", "reopened", "awaiting_retest", "closed", "deferred")
_LANES_ALWAYS = ("new", "needs_info", "in_progress", "awaiting_retest", "closed")


def search_tickets(session: Session, q: str) -> list[Ticket]:
    """Return up to TICKET_SEARCH_LIMIT tickets whose code or title holds the text, matching codes first."""
    q = q.strip()
    if not q:
        return []
    like = f"%{q}%"
    return list(session.scalars(select(Ticket).where(or_(Ticket.code.ilike(like), Ticket.title.ilike(like)))
                                .order_by(Ticket.code.ilike(f"{q.upper()}%").desc(), Ticket.id.desc())
                                .limit(TICKET_SEARCH_LIMIT)))


def next_ticket_code(session: Session, kind: str) -> str:
    """Return the next code with the kind's prefix, such as ENH-006.

    Each kind has its own numbering, and the number is spent: it comes back only if the transaction rolls back.
    """
    prefix = session.get(TicketKind, kind).prefix
    return counters.code(prefix, counters.take(session, counters.ticket_scope(prefix)))


def create_ticket(session: Session, done_by: Person, values: Mapping[str, Any], *, node_id: int | None = None,
                check: Check | None = None,
                parent: Ticket | None = None, result: Result | None = None, step_no: int | None = None,
                joined_steps: Sequence[int] = (), at=None) -> Ticket:
    """Open a ticket, by hand or from a check result, at a section the caller has already resolved.

    `values` are the fields the lifecycle's "open" row carries, by name: the kind and the title are read here, and the
    row checks and writes the rest (the severity, the priority it gives, the text, the attachments). The caller resolves the
    check, the parent and the section (`tickets/commands.py` does it for a request), so this engine imports neither the checks
    nor the tree. A ticket from a check takes the check's section, and `node_id` is the section of a ticket opened by hand. The
    parent may be of any kind and is set here only, so no cycle can form. `step_no` is the scenario step that opened
    the ticket, `joined_steps` the later steps of the same save that joined it, and a ticket from a result keeps the
    result's product language.
    """
    # Result saves already hold this lock; manual opening must take it before the counter, too.
    hold_write_lock(session)
    now = at or utcnow()
    ticket = Ticket(code=next_ticket_code(session, values["kind"]), kind=values["kind"], title=values["title"].strip(),
                node_id=check.node_id if check else node_id, check_id=check.id if check else None, opened_by_result_id=result.id if result else None,
                found_round_id=result.round_id if result else None,
                parent_ticket_id=parent.id if parent else None, step_no=step_no, joined_steps=list(joined_steps),
                product_language_id=result.product_language_id if result else None, created_by=done_by.id,
                created_at=now)
    # an opening checks no holder and judges nothing: it reads no team
    lifecycle.transition(session, ticket, done_by, "open", values, team=NO_TEAM, at=now,
                         round_id=result.round_id if result else None)
    if parent:
        lifecycle.add_event(session, parent, done_by, "child_opened", body=f"{ticket.code}: {ticket.title}", at=now)
    work_lines.ticket_in_your_pool(session, ticket, worker_id(done_by), done_by, now)
    return ticket


def apply_action(session: Session, done_by: Person, ticket: Ticket, data: TicketAction, at=None, # type: ignore
                 lang: str = DEFAULT_LANG) -> Ticket:
    """Run an action on a ticket through the lifecycle, after the lifecycle checks the role, the kind and the status.

    The project's team is read once, after the wait for the project's write lock, for every check of the act: a member
    removed or away while it waited is seen. `lang` is the language in which the close reason is written in the
    timeline.
    """
    hold_write_lock(session)
    lifecycle.transition(session, ticket, done_by, data.action, data.model_dump(exclude={"action"}),
                         team=team_of(session), lang=lang, at=at, wire=True)
    session.flush()
    return ticket


def ids_by_code(session: Session, codes: Collection[str]) -> dict[str, int]:
    """Return {code: ticket id} for the codes that name a ticket of the project, in one query; a code with no ticket is absent.

    `codes` are trimmed and upper-case. No query for no code.
    """
    if not codes:
        return {}
    return dict(session.execute(select(Ticket.code, Ticket.id).where(Ticket.code.in_(codes))).all())


def open_tickets_for_check(session: Session, check_id: int) -> list[Ticket]:
    """Return the open tickets on a check."""
    return list(session.scalars(select(Ticket).where(Ticket.check_id == check_id, Ticket.status.in_(OPEN_STATUSES))))


def _in_language(ticket: Ticket, product_language_id: int | None) -> bool:
    """Return whether a ticket speaks for a result in this product language.

    It does with the same language, or with none: a ticket from before the languages covers every language.
    """
    return ticket.product_language_id is None or ticket.product_language_id == product_language_id


def _covers(ticket: Ticket, step_no: int | None, product_language_id: int | None) -> bool:
    """Return whether an open ticket covers this step in this product language.

    It covers it with the same step or one of its joined steps, or with no step (a field check, or a ticket older than
    step_no, covers everything as before), and in its language (_in_language).
    """
    return (ticket.step_no is None or step_no == ticket.step_no or step_no in ticket.joined_steps) and _in_language(
        ticket, product_language_id)


def opens_new_ticket(open_tickets: list[Ticket], result: str, step_no: int | None = None,
                     product_language_id: int | None = None) -> bool:
    """Return whether this result opens a new ticket: "fail" or "note" with no open ticket covering its worst step.

    `open_tickets` are the check's (`open_tickets_for_check`). So a bug in step 7 does not melt into the bug of step 5,
    and a bug in English not into the bug in Arabic. The rule lives here alone: the save asks it, step by step through
    `steps_that_open`, before it writes (`save_answer`), and `new_ticket_at` gives the check page the same answer as a
    table.
    """
    return result in ("fail", "note") and not any(_covers(i, step_no, product_language_id) for i in open_tickets)


def steps_that_open(open_tickets: list[Ticket], results: dict[int, str], product_language_id: int | None) -> list[int]:
    """Return the steps whose bad result opens a ticket of its own, in step order.

    Each step that failed or got a note and that no open ticket covers in this product language (`_covers`).
    `open_tickets` are the check's (`open_tickets_for_check`).
    """
    return [n for n, value in sorted(results.items())
            if value in ("fail", "note") and not any(_covers(ticket, n, product_language_id) for ticket in open_tickets)]


def save_answer(session: Session, check_id: int, result: str, product_language_id: int | None,
                by_step: dict[int, str] | None, blocked_by: str | None) -> SaveAnswer:
    """Return what a save opens and which ticket it waits for, before rounds writes it.

    `by_step` are the final results of each step for a save judged step by step, None for a save judged whole. One
    query for the check's open tickets, and only for a "fail" or a "note": the steps that open, whether the whole check
    opens, and the severities a "fail" with none given falls back to. `blocked_by` is the code a "blocked" result names.

    Raises:
        DomainError: RESULT_BLOCKED_TICKET_CLOSED for a ticket that is no longer open.
    """
    blocker = get_ticket(session, blocked_by) if blocked_by else None
    if blocker is not None and blocker.status not in OPEN_STATUSES:
        raise DomainError("RESULT_BLOCKED_TICKET_CLOSED", code=blocker.code)
    open_tickets = open_tickets_for_check(session, check_id) if result in ("fail", "note") else []
    return SaveAnswer(
        opening_steps=steps_that_open(open_tickets, by_step, product_language_id) if by_step is not None else [],
        opens_whole=by_step is None and opens_new_ticket(open_tickets, result, None, product_language_id),
        open_severities=[ticket.severity for ticket in open_tickets if ticket.severity],
        blocking_ticket_id=blocker.id if blocker else None)


def new_ticket_at(tickets: list[Ticket], languages: list[int | None], step_count: int) -> list[NewTicketAt]:
    """Return, for each product language, where a "note" opens a new ticket: `opens_new_ticket` as a table, with no query.

    `tickets` are the check's open tickets (`open_tickets_for_check`), `languages` the ids the check takes in the round (None
    for no language), `step_count` the steps of its current text. One rule, `_covers`, answers both this and the save.
    """
    def opens(step_no: int | None, language: int | None) -> bool:
        return not any(_covers(ticket, step_no, language) for ticket in tickets)

    return [NewTicketAt(product_language_id=language, without_step=opens(None, language),
                      steps=[n for n in range(1, step_count + 1) if opens(n, language)]) for language in languages]


def step_list(steps: Sequence[int], lang: str) -> str:
    """Return the step numbers as a reader says them: "3", "3 and 5", "3, 5 and 7", in `lang`.

    Arabic joins every number with its "and", so its two joiners are one word (`STEP_LIST_JOIN`, `STEP_LIST_LAST`).
    """
    names = [str(n) for n in steps]
    if len(names) < 2:
        return "".join(names)
    return f"{text('STEP_LIST_JOIN', lang).join(names[:-1])}{text('STEP_LIST_LAST', lang)}{names[-1]}"


def _seen_at(result_note: str | None, step_notes: dict[int, str], steps: Sequence[int], lang: str) -> str | None:
    """Return the text a ticket takes from a result, or None.

    One step: its own note, else the overall note. Several steps: each as "Step N: its note", a step with no note
    left out, then the overall note only when none of them has one. No step: the overall note.
    """
    if len(steps) == 1 and step_notes.get(steps[0]):
        return step_notes[steps[0]]
    parts = [text("TICKET_SEEN_AT_STEP", lang, step_no=n, note=step_notes[n]) for n in steps if step_notes.get(n)]
    if len(steps) > 1 and parts:
        return "\n\n".join(parts)
    return result_note or None


def _steps_to_reproduce(steps: Sequence[Step], last_step: int | None, seen: str | None, lang: str) -> str:
    """Return a bug's steps to reproduce from its check: its steps up to its last one, then what was seen.

    A scenario gives its steps from the first to `last_step`, the ticket's highest step, each with its expected outcome,
    or all of them when the bug names no step; a field check gives its one step. Written once, in `lang`, and kept as
    written.
    """
    taken = [s for s in steps if last_step is None or s.step_no <= last_step]
    lines = []
    for s in taken:
        lines += [f"{s.step_no}. {s.action}", f"   {text('TICKET_REPRODUCE_EXPECTED', lang, expected=s.expected)}"]
    if seen:
        lines.append(text("TICKET_REPRODUCE_SEEN", lang, seen=seen))
    return "\n".join(lines)


def open_tickets_from_result(session: Session, done_by: Person, check: Check, result: Result, element: str,
                             openings: list[Opening], at=None, step_notes: dict[int, str] | None = None,
                             version_steps: Sequence[Step] = (), lang: str = DEFAULT_LANG) -> list[tuple[str, str]]:
    """Open one ticket for each opening the caller found (`Opening`), in its order, and return a list of (code, "opened").

    A round's result judges no ticket: the retest is explicit, by the person whose queue holds it.
    `lang` is the language in which "step N", what was seen at each step and the steps to reproduce are written.
    """
    # A blocked check was not checked: it opens no ticket, though the steps recorded before it stay.
    if result.result == "blocked":
        return []
    notes = step_notes or {}
    changes: list[tuple[str, str]] = []
    for opening in openings:
        steps = [opening.step_no, *opening.joined] if opening.step_no else []
        title = f"{check.code} · {element}"
        # A step's ticket names its steps, so the developer knows where to look.
        if len(steps) == 1:
            title = f"{title} — {text('TICKET_TITLE_STEP', lang, step_no=steps[0])}"
        elif steps:
            title = f"{title} — {text('TICKET_TITLE_STEPS', lang, steps=step_list(steps, lang))}"
        body = _seen_at(result.note, notes, steps, lang)
        # The title quotes the first of its steps with a note, not "Step N: …", so a joined ticket reads as one cause.
        headline = next((notes[n] for n in steps if notes.get(n)), body)
        if headline:
            title = f"{title}: {headline.strip().splitlines()[0]}"
        ticket = create_ticket(session, done_by, {
            "kind": opening.kind, "title": title[:200], "body": body[:8000] if body else None,
            "severity": opening.severity,
            "steps_to_reproduce": _steps_to_reproduce(version_steps, max(steps, default=None), body, lang)[:8000]
            if opening.kind == "bug" else None}, check=check, result=result, step_no=opening.step_no,
            joined_steps=opening.joined, at=at)
        changes.append((ticket.code, "opened"))
    return changes


def _ancestors(session: Session, ticket: Ticket) -> list[Ticket]:
    """Return the ticket's origin chain, from the top ancestor down to the direct parent.

    One recursive query however long.
    """
    if ticket.parent_ticket_id is None:
        return []
    chain = select(Ticket.id, Ticket.parent_ticket_id, literal(0, Integer).label("lvl")).where(
        Ticket.id == ticket.parent_ticket_id).cte("chain", recursive=True)
    up = aliased(Ticket)
    chain = chain.union_all(
        select(up.id, up.parent_ticket_id, chain.c.lvl + 1).join(chain, up.id == chain.c.parent_ticket_id))
    return list(session.scalars(select(Ticket).join(chain, Ticket.id == chain.c.id).order_by(chain.c.lvl.desc())))


def _tickets_of_its_check(session: Session, ticket: Ticket, found_in: Round | None) -> list[tuple[Ticket, int]]:
    """Return the other tickets of the ticket's check found in rounds of the same environment and release.

    "No release" and "no environment" each count as one value, so a round with neither groups with the rounds with
    neither. Each ticket comes with the number of its round, oldest first. Empty for a ticket no round opened. One query.
    """
    if found_in is None or ticket.check_id is None:
        return []
    return [tuple(row) for row in session.execute(
        select(Ticket, Round.number).join(Round, Round.id == found_round())
        .where(Ticket.check_id == ticket.check_id, Ticket.id != ticket.id,
               Round.environment_id.is_not_distinct_from(found_in.environment_id),
               Round.release_id.is_not_distinct_from(found_in.release_id))
        .order_by(Ticket.id)).all()]


def retest_build(session: Session, found_in: Round | None) -> str | None:
    """Return the build a retest verdict's form is filled in with; None with no round.

    The latest round's build in the environment the ticket was found in; for a ticket found in no environment, or opened
    by hand, the latest round's in the project, whatever its environment. The tester changes it to the build they
    checked on. One query.
    """
    stmt = select(Round.build).order_by(Round.number.desc()).limit(1)
    if found_in is not None and found_in.environment_id is not None:
        stmt = stmt.where(Round.environment_id == found_in.environment_id)
    return session.scalar(stmt)


def _pause_out(ticket: Ticket, people: dict[int, Person], lang: str) -> PauseOut | None:
    """Return the holder's pause of the ticket, named by who paused it (an agent by its own name), or None."""
    if ticket.paused_at is None:
        return None
    by = people[ticket.paused_by]
    return PauseOut(at=ticket.paused_at, by=own_name(by, lang) if by.kind == "agent" else by.name, by_kind=by.kind,
                    reason=ticket.pause_reason, reached=ticket.pause_reached)


def _agent_at_work_name(session: Session, ticket: Ticket, person: Person, lang: str) -> str | None:
    """Return the own name of the agent whose work locks the person out of the ticket, or None."""
    agent = lifecycle.agent_locking(session, ticket, person)
    return own_name(agent, lang) if agent else None


def _return_point(session: Session, ticket: Ticket,
                  allowed: list[str]) -> tuple[str | None, date | None, list[ReleaseChoice]]:
    """Return a deferred ticket's return point, its release's name or its date, and the open releases a deferral may name.

    The point is read only while the status is "deferred"; the releases only when "defer" is allowed, so the
    page reads one query more only when it may defer.
    """
    name = when = None
    if ticket.status == "deferred":
        when = ticket.return_date
        if ticket.return_release_id is not None:
            name = session.get(Release, ticket.return_release_id).name
    choices = []
    if "defer" in allowed:
        choices = [ReleaseChoice(id=r.id, name=r.name) for r in
                   session.scalars(select(Release).where(Release.status == "open").order_by(Release.id.desc()))]
    return name, when, choices


def note_agent_read(ticket: Ticket, person: Person) -> None:
    """Note the moment an agent reads the ticket its owner holds: `ready_for_retest` is refused on what is newer.

    A person's read, and an agent's read of a ticket it does not hold, write nothing.
    """
    if person.kind == "agent" and ticket.assignee_id == worker_id(person):
        ticket.agent_read_at = utcnow()


def ticket_detail(session: Session, ticket: Ticket, person: Person, team: Team, lang: str = DEFAULT_LANG) -> TicketDetail:
    """Return the full ticket, each person by their display name in the language; `team` is its project's.

    It carries the actions this person may take now (`lifecycle.allowed`). The board's lanes are the page's strip,
    added by the page's command (`tickets/commands.py`), not by this read: an agent's read has none.
    """
    roles = roles_in(session, person)
    people = people_by_id(session)
    ancestors = _ancestors(session, ticket)
    children = list(session.scalars(select(Ticket).where(Ticket.parent_ticket_id == ticket.id).order_by(Ticket.id)))
    duplicates = list(session.scalars(select(Ticket).where(Ticket.duplicate_of_id == ticket.id).order_by(Ticket.id)))
    original = session.get(Ticket, ticket.duplicate_of_id) if ticket.duplicate_of_id else None
    check_code = session.scalar(select(Check.code).where(Check.id == ticket.check_id)) if ticket.check_id else None
    crumbs = []
    if ticket.node_id:
        path = session.scalar(select(Node.path).where(Node.id == ticket.node_id))
        crumbs = crumbs_for_paths(session, [path])[path]
    events = list(session.scalars(select(TimelineEvent).where(TimelineEvent.ticket_id == ticket.id).order_by(TimelineEvent.id)))
    rounds = dict(session.execute(select(Round.id, Round.number)).all())
    images = attachments_for_events(session, [e.id for e in events])
    _with_result_images(session, ticket, events, images)
    opened_round = None
    opener = found_rounds(session, [ticket]).get(ticket.id)
    if opener is not None:
        opened_round = round_brief(opener, round_details(session, [opener], lang))
    found_in = session.get(ProductLanguage, ticket.product_language_id) if ticket.product_language_id else None
    named = session.get(Release, ticket.found_in_release_id) if ticket.found_in_release_id else None
    holders = ball.holders_of_tickets(session, [ticket], team) if ticket.status in OPEN_STATUSES else {}
    held_by = _held_by(session, person, holders).get(ticket.id)
    at_work = ball.agent_at_work(ticket, events, people) if held_by and held_by.name else None
    allowed = lifecycle.allowed(session, ticket, person, roles, team)
    return_release, return_date, return_releases = _return_point(session, ticket, allowed)
    return TicketDetail(
        id=ticket.id, code=ticket.code, kind=ticket.kind, title=ticket.title,
        steps_to_reproduce=ticket.steps_to_reproduce, status=ticket.status, priority=ticket.priority, severity=ticket.severity, commit_ref=ticket.commit_ref,
        close_reason=ticket.close_reason, resolution=ticket.resolution,
        duplicate_of=ticket_brief(original, None) if original else None,
        duplicates=[ticket_brief(d, None) for d in duplicates],
        ball=ball_out(ball.ball_of(session, ticket, team)), assignee_id=ticket.assignee_id,
        answer_assignee_id=ticket.answer_assignee_id, held_by=held_by,
        barred_from_judging=ball.barred_from_judging(ticket, team),
        close_reasons_refused=list(VERDICT_CLOSE_REASONS) if ball.is_barred_from_judging(ticket, person, team) else [],
        taken_by=at_work.agent.name if at_work else None, taken_by_acted_at=at_work.acted_at if at_work else None,
        pause=_pause_out(ticket, people, lang),
        agent_at_work=_agent_at_work_name(session, ticket, person, lang),
        step_no=ticket.step_no, joined_steps=ticket.joined_steps,
        return_release=return_release, return_date=return_date, return_releases=return_releases,
        check_code=check_code,
        node_id=ticket.node_id,
        crumbs=crumbs,
        ancestors=[ticket_brief(a, ancestors[n - 1].code if n else None) for n, a in enumerate(ancestors)],
        children=[ticket_brief(c, ticket.code) for c in children],
        check_tickets=[ticket_of_check(i, n) for i, n in _tickets_of_its_check(session, ticket, opener)],
        created=Stamp(at=ticket.created_at, by=display_name(people[ticket.created_by], lang)),
        opened_round=opened_round,
        found_in_release=named.name if named else None,
        events=[TimelineEventOut(id=e.id, event_type=e.event_type, done_by_name=display_name(people[e.done_by], lang),
                         done_by_key=people[e.done_by].key, done_by_kind=people[e.done_by].kind,
                         from_status=e.from_status, to_status=e.to_status,
                         body=e.body, round_number=rounds.get(e.round_id), build=e.build, created_at=e.created_at,
                         attachments=images.get(e.id, [])) for e in events],
        allowed_actions=allowed,
        retest_build=retest_build(session, opener) if ticket.status == "awaiting_retest" else None,
        product_language=Ref(id=found_in.id, name=found_in.name) if found_in else None,
        following=ticket_lines.following(session, ticket, person),
    )


def _with_result_images(session: Session, ticket: Ticket, events: list[TimelineEvent],
                        images: dict[int, list[AttachmentOut]]) -> None:
    """Add the images of the result that opened the ticket to its "opened" event, in place.

    A result keeps its images in `result_attachments`, never on the event, so the ticket would show none of them. The
    later saves of that result count too: a tester who adds an image on a second save adds it to the ticket.
    """
    if ticket.opened_by_result_id is None:
        return
    opened = next((e for e in events if e.event_type == "opened"), None)
    found = attachments_since_result(session, ticket.opened_by_result_id)
    if opened is not None and found:
        images[opened.id] = found + images.get(opened.id, [])


def ticket_order(stmt):
    """Sort a tickets query in the order every table uses.

    Open first, then priority (no priority after "later"), then oldest. One source for the tickets page and the section page.
    """
    return (stmt.join(TicketStatus, TicketStatus.code == Ticket.status)
            .outerjoin(Priority, Priority.code == Ticket.priority)
            .order_by(TicketStatus.is_open.desc(), Priority.sort_order.is_(None), Priority.sort_order, Ticket.id))


def board_set(now: datetime) -> ColumnElement[bool]:
    """Return the condition of the tickets the board holds.

    Every open one, the closed ones of the last 30 days, and every deferred one of any age. One source for the board's
    lanes and the open ticket's strip: both draw the same set.
    """
    window = now - timedelta(days=CLOSED_WINDOW_DAYS)
    return or_(Ticket.status.in_(OPEN_STATUSES), Ticket.status == "deferred",
               and_(Ticket.status == "closed", Ticket.closed_at >= window))


def lanes(session: Session, person: Person, now: datetime | None = None, mine: Collection[int] = ()) -> list[Lane]:
    """Return the board's lanes as the strip draws them: a status and its tickets in the board's order.

    The four statuses of the normal path and the closed lane are always there; a reopened lane and a deferred lane only
    when a ticket is in them. Each lane holds the board's set (`board_set`), in the board's order (`ticket_order`).
    `mine` holds the ids of the person's open tickets (their "My tasks"); a chip of one says so, and so does a
    closed or deferred one the person worked on (`_worked_on`). Two queries.
    """
    rows = session.execute(ticket_order(select(Ticket.id, Ticket.status, Ticket.code, Ticket.title)
                                        .where(board_set(now or utcnow())))).all()
    own = set(mine) | _worked_on(session, person, [i for i, status, *_ in rows if status not in OPEN_STATUSES])
    by_status: dict[str, list[LaneTicket]] = {status: [] for status in _LANE_ORDER}
    for ticket_id, status, code, title in rows:
        by_status[status].append(LaneTicket(code=code, title=title, mine=ticket_id in own))
    return [Lane(status=status, tickets=tickets) for status, tickets in by_status.items()
            if tickets or status in _LANES_ALWAYS]


def count_by_kind(tickets: list[Ticket]) -> dict[str, KindCount]:
    """Return each kind's counter from tickets already loaded for display, with no query.

    The counter is the open tickets, and the urgent ones among them. All three kinds are present.
    """
    out = {code: KindCount() for code in KIND_CODES}
    for ticket in tickets:
        if ticket.status in OPEN_STATUSES:
            out[ticket.kind].open += 1
            out[ticket.kind].urgent += ticket.priority == "urgent"
    return out


def node_tickets(session: Session, node: Node, person: Person, names: dict[int, str],
                 crumbs: dict[str, list[Crumb]]) -> tuple[list[TicketRow], dict[str, KindCount], list[ClosedCount]]:
    """Return the rows of the open and deferred tickets on the node and the nodes under it, each counter, and the closed.

    The rows hold the tickets from a check and the tickets opened by hand on a section, in the tickets page's order. The
    closed ones are counted by kind, priority and severity, not sent: `node_closed_tickets` reads them. The
    nodes under it are a subquery on the node's path, so the tickets cost one query however deep the tree is. Each open
    one says who holds it: the node page's kind tabs show it as the tickets page does.
    """
    subtree = places_under(node)
    tickets = list(session.scalars(ticket_order(select(Ticket).where(Ticket.node_id.in_(subtree),
                                                                     Ticket.status != "closed"))))
    open_tickets = [t for t in tickets if t.status in OPEN_STATUSES]
    holders = ball.holders_of_tickets(session, open_tickets, team_of(session) if open_tickets else NO_TEAM)
    closed = [ClosedCount(kind=kind, priority=priority, severity=severity, n=n)
              for kind, priority, severity, n in session.execute(
                  select(Ticket.kind, Ticket.priority, Ticket.severity, func.count())
                  .where(Ticket.node_id.in_(subtree), Ticket.status == "closed")
                  .group_by(Ticket.kind, Ticket.priority, Ticket.severity)
                  .order_by(Ticket.kind, Ticket.priority, Ticket.severity))]
    return (ticket_rows(session, tickets, names, held_by=_held_by(session, person, holders), crumbs=crumbs),
            count_by_kind(tickets),
            closed)


def node_closed_tickets(session: Session, node: Node, kind: str, priority: str | None, severity: str | None,
                        before_id: int | None, limit: int | None = None, *,
                        names: dict[int, str]) -> PlaceClosedTickets:
    """Return a page of the closed tickets of one kind on the node and the nodes under it, newest closed first.

    `priority` and `severity` narrow it as a kind's tab's filters do; `before_id` is the last ticket of the page before
    (`_closed_page`). A closed ticket has no holder, so no row names one.
    """
    subtree = places_under(node)
    stmt = select(Ticket).where(Ticket.node_id.in_(subtree), Ticket.status == "closed", Ticket.kind == kind)
    if priority is not None:
        stmt = stmt.where(Ticket.priority == priority)
    if severity is not None:
        stmt = stmt.where(Ticket.severity == severity)
    shown, next_before_id = _closed_page(session, stmt, before_id, CLOSED_PAGE_SIZE if limit is None else limit)
    # The shared row builder groups children under parents; this read keeps the cursor's chronological order.
    rows = {row.id: row for row in ticket_rows(session, shown, names)}
    return PlaceClosedTickets(rows=[rows[ticket.id] for ticket in shown], next_before_id=next_before_id)


TicketScope = Literal["all", "mine", "pool"]


def _scope_ids(session: Session, person: Person, by_project: dict[int, Team]) -> tuple[set[int], set[int]]:
    """Return the ids of the person's own open tickets and of the pool in the session's project. Two queries.

    The first is "My tasks" (`ball.tickets_waiting_for`); the second is the triage queue: the fix's statuses with no
    holder, or a holder who is away or no member (the same holder "Held by" reads). `by_project` is `teams(session)`.
    """
    mine = {t.id for t, _, _ in ball.tickets_waiting_for(session, person, by_project)}
    team = only_team(by_project)
    here = list(team.members - team.away)
    pool = set(session.scalars(select(Ticket.id).where(
        Ticket.status.in_(ball.FIX_STATUSES), or_(Ticket.assignee_id.is_(None), Ticket.assignee_id.not_in(here)))))
    return mine, pool


def _worked_on(session: Session, person: Person, ids: Collection[int]) -> set[int]:
    """Return those of the tickets `ids` the person worked on: opened, marked ready, gave the verdict, closed or deferred.

    It makes a closed or deferred card Mine on the board (`CONTEXT.md`, Mine). An act is the person's when it is
    their work (`work.worker_id`): a human's own and their agents', an agent's own, its owner's and its owner's other
    agents'. One query, none for no ids.
    """
    if not ids:
        return set()
    own_work = same_work(person)
    acted = select(TimelineEvent.ticket_id).where(
        TimelineEvent.done_by.in_(own_work), TimelineEvent.event_type.in_(WORK_EVENTS))
    return set(session.scalars(select(Ticket.id).where(
        Ticket.id.in_(ids), or_(Ticket.created_by.in_(own_work), Ticket.id.in_(acted)))))


def _held_by(session: Session, person: Person, holders: dict[int, tuple[int | None, int]]) -> dict[int, HeldBy | None]:
    """Return {ticket id: who holds it as "Held by" shows it}: a person, or the pool it waits in. One query."""
    ids = {i for holder, owner in holders.values() for i in (holder, owner) if i is not None}
    names = dict(session.execute(select(Person.id, Person.name).where(Person.id.in_(ids))).all()) if ids else {}
    away = away_ids(session)
    out: dict[int, HeldBy | None] = {}
    for ticket_id, (holder, owner) in holders.items():
        if holder is not None:
            out[ticket_id] = HeldBy(name=names[holder], you=is_mine(holder, person), away=holder in away)
        else:
            out[ticket_id] = HeldBy(pool_of=names.get(owner))
    return out


def kind_counts(session: Session, only: set[int] | None = None) -> dict[str, KindCount]:
    """Return each tab's counter (open, and urgent among the open, per kind) in one query.

    All three kinds are present, even at zero, counting these tickets alone when `only` is given (a scope).
    """
    out = {code: KindCount() for code in KIND_CODES}
    urgent = func.sum(case((Ticket.priority == "urgent", 1), else_=0))
    stmt = select(Ticket.kind, func.count(), urgent).where(Ticket.status.in_(OPEN_STATUSES))
    if only is not None:
        stmt = stmt.where(Ticket.id.in_(only))
    for kind, n, n_urgent in session.execute(stmt.group_by(Ticket.kind)):
        out[kind] = KindCount(open=n, urgent=n_urgent or 0)
    return out


def ticket_monitor(session: Session, kinds: dict[str, KindCount], now=None) -> dict[str, KindMonitor]:
    """Return the tickets monitor, one row per kind, as {kind: KindMonitor}, from each kind's counter (`kind_counts`).

    Every number is aggregated in SQL in four fixed queries however long the history.
    """
    now = now or utcnow()
    window = now - timedelta(days=MONITOR_WINDOW_DAYS)
    out = {kind: KindMonitor(open=c.open, urgent=c.urgent) for kind, c in kinds.items()}

    # No activity: open tickets whose last event is older than STALE_DAYS, oldest first, so each kind's first row is its
    # oldest.
    last = func.max(TimelineEvent.created_at)
    idle = session.execute(
        select(Ticket.kind, Ticket.code, last).join(TimelineEvent, TimelineEvent.ticket_id == Ticket.id)
        .where(Ticket.status.in_(OPEN_STATUSES)).group_by(Ticket.id)
        .having(last < now - timedelta(days=STALE_DAYS)).order_by(last, Ticket.id)).all()
    for kind, code, at in idle:
        row = out[kind]
        row.stale += 1
        if row.stale_oldest is None:
            row.stale_oldest = CodeCount(code=code, n=(now - to_utc(at)).days)

    # Reopened: open tickets with at least one reopen in their timeline, most first.
    times = func.count(TimelineEvent.id)
    reopened = session.execute(
        select(Ticket.kind, Ticket.code, times).join(TimelineEvent, TimelineEvent.ticket_id == Ticket.id)
        .where(Ticket.status.in_(OPEN_STATUSES), TimelineEvent.event_type.in_(REOPEN_EVENTS))
        .group_by(Ticket.id).order_by(times.desc(), Ticket.id)).all()
    for kind, code, n in reopened:
        row = out[kind]
        row.reopened += 1
        if row.reopened_top is None:
            row.reopened_top = CodeCount(code=code, n=n)

    # Mean days open until "fixed" or "done", and how closes split across reasons, in a window of the last 30 days.
    in_window = Ticket.closed_at >= window
    days = func.avg(func.extract("epoch", Ticket.closed_at - Ticket.created_at) / 86400.0)
    for kind, avg in session.execute(select(Ticket.kind, days).where(
            in_window, Ticket.close_reason.in_(("fixed", "done"))).group_by(Ticket.kind)):
        out[kind].fix_days = round(float(avg), 1) if avg is not None else None
    reason = func.coalesce(Ticket.close_reason, literal_column("'unclassified'"))
    for kind, code, n in session.execute(select(Ticket.kind, reason, func.count()).where(
            in_window, Ticket.status == "closed").group_by(Ticket.kind, reason)):
        out[kind].closed[code] = n
    return out


def list_tickets(session: Session, kind: str = "bug", status: str = "open", root_node_id: int | None = None,
                priority: str | None = None, severity: str | None = None, opened_by: str | None = None,
                *, person: Person, scope: TicketScope = "all", lang: str = DEFAULT_LANG) -> TicketList:
    """Return one kind's tab with its filters, each status's counter in it, and the tab counters in the same response.

    The kind `ALL_KINDS` keeps no kind: the one read of every kind a picker of tickets makes.

    The order: open first, then priority (no priority after "later"), then oldest. The status filter is "open", "all" or
    a status code. The scope is "all", "mine" (the person's "My tasks" tickets) or "pool" (the triage queue: the fix no
    one holds, or whose holder is away).
    """
    stmt = select(Ticket)
    if kind != ALL_KINDS:
        stmt = stmt.where(Ticket.kind == kind)
    if root_node_id is not None:
        stmt = stmt.join(Node, Node.id == Ticket.node_id).where(Node.path.like(f"/{root_node_id}/%"))
    if priority:
        stmt = stmt.where(Ticket.priority == priority)
    if severity:
        stmt = stmt.where(Ticket.severity == severity)
    if opened_by:
        creator = aliased(Person)
        stmt = stmt.join(creator, creator.id == Ticket.created_by).where(creator.key == opened_by)
    by_project = teams(session)
    mine, pool = _scope_ids(session, person, by_project)
    only = {"all": None, "mine": mine, "pool": pool}[scope]
    if only is not None:
        stmt = stmt.where(Ticket.id.in_(only))
    base = stmt.subquery()
    status_counts = dict(session.execute(select(base.c.status, func.count()).group_by(base.c.status)).all())
    if status == "open":
        stmt = stmt.where(Ticket.status.in_(OPEN_STATUSES))
    elif status != "all":
        stmt = stmt.where(Ticket.status == status)
    tickets = list(session.scalars(ticket_order(stmt)))
    holders = ball.holders_of_tickets(session, [t for t in tickets if t.status in OPEN_STATUSES], only_team(by_project))
    in_scope = kind_counts(session, only)
    every = in_scope if only is None else kind_counts(session)  # the scope "all" counts every ticket already
    return TicketList(rows=ticket_rows(session, tickets, names_by_id(session, lang), held_by=_held_by(session, person, holders)),
                     kind_counts=in_scope,
                     scope_counts=ScopeCounts(all=sum(c.open for c in every.values()), mine=len(mine),
                                              pool=len(pool)),
                     status_counts=status_counts,
                     open_count=sum(n for s, n in status_counts.items() if s in OPEN_STATUSES),
                     total=sum(status_counts.values()))


def _cards(session: Session, person: Person, tickets: list[Ticket], lang: str,
           mine: set[int], pool: set[int], team: Team) -> list[BoardCard]:
    """Return the tickets as the board's cards, in the order given, each marked with the scopes it falls in.

    The rows come from `ticket_rows` (places, reopenings, parents, holders, by the project's `team`); the cards keep
    the order of `tickets`, not the rows' tree order, since a lane is a flat column.
    """
    holders = ball.holders_of_tickets(session, [t for t in tickets if t.status in OPEN_STATUSES], team)
    rows = {row.code: row for row in ticket_rows(session, tickets, names_by_id(session, lang),
                                                 held_by=_held_by(session, person, holders))}
    cards = []
    for ticket in tickets:
        row = rows[ticket.code]
        cards.append(BoardCard(
            code=row.code, kind=row.kind, title=row.title, status=row.status, priority=row.priority,
            severity=row.severity, close_reason=row.close_reason, crumbs=row.crumbs, check_code=row.check_code,
            parent_code=row.parent_code, reopen_count=row.reopen_count, held_by=row.held_by, created_by=row.created_by,
            created_at=row.created_at, closed_at=ticket.closed_at, paused_at=ticket.paused_at, mine=ticket.id in mine, pool=ticket.id in pool))
    return cards


def board(session: Session, person: Person, now: datetime | None = None, lang: str = DEFAULT_LANG) -> Board:
    """Return the tickets' board in one read.

    Every open ticket, the closed ones of the last CLOSED_WINDOW_DAYS and the deferred, in the board's order
    (`ticket_order`), with each kind's counts, the scopes' counts and the monitor.

    A fixed number of queries however many tickets: the tickets, their places, their reopenings, the holders (as
    `list_tickets` reads them), the scopes' ids, the closed tickets the person worked on, the kinds' counts, and the
    monitor's five. A closed or deferred card is `mine` when the person worked on it (`_worked_on`).
    """
    now = now or utcnow()
    tickets = list(session.scalars(ticket_order(select(Ticket).where(board_set(now)))))
    by_project = teams(session)
    mine, pool = _scope_ids(session, person, by_project)
    shut = [t.id for t in tickets if t.status not in OPEN_STATUSES]
    own = mine | _worked_on(session, person, shut)
    kinds = kind_counts(session)
    return Board(cards=_cards(session, person, tickets, lang, own, pool, only_team(by_project)), kind_counts=kinds,
                 scope_counts=ScopeCounts(all=sum(c.open for c in kinds.values()), mine=len(mine), pool=len(pool)),
                 monitor=ticket_monitor(session, kinds, now))


def _closed_page(session: Session, stmt, before_id: int | None, limit: int) -> tuple[list[Ticket], int | None]:
    """Return a page of the closed tickets `stmt` selects, newest closed first, and the id that asks for the next page.

    `before_id` is the last ticket of the page before: the page holds the tickets closed before it (a tie on the moment
    of closing breaks by id). None for the next page when this one is the last.
    """
    # a ticket from version 1 may carry no closing moment: it stands where it was opened, so the order is total
    moment = func.coalesce(Ticket.closed_at, Ticket.created_at)
    if before_id is not None:
        at = select(func.coalesce(Ticket.closed_at, Ticket.created_at)).where(Ticket.id == before_id).scalar_subquery()
        stmt = stmt.where(or_(moment < at, and_(moment == at, Ticket.id < before_id)))
    page = list(session.scalars(stmt.order_by(moment.desc(), Ticket.id.desc()).limit(limit + 1)))
    shown = page[:limit]
    return shown, shown[-1].id if len(page) > limit else None


def closed_tickets(session: Session, person: Person, before_id: int | None, limit: int | None = None,
                   lang: str = DEFAULT_LANG) -> ClosedTickets:
    """Return a page of the closed tickets, newest closed first, as the board's cards.

    `before_id` is the last ticket of the page before: the page holds the tickets closed before it (a tie on the moment
    of closing breaks by id; one with no closing moment counts from its opening). A closed ticket is in no scope, so no card is marked `mine` or `pool`.
    """
    shown, next_before_id = _closed_page(session, select(Ticket).where(Ticket.status == "closed"), before_id,
                                         CLOSED_PAGE_SIZE if limit is None else limit)
    # a closed ticket has no holder, so its cards read no team
    return ClosedTickets(cards=_cards(session, person, shown, lang, set(), set(), NO_TEAM), next_before_id=next_before_id)


def ticket_brief(ticket: Ticket, parent_code: str | None) -> TicketBrief:
    """Build a short ticket, the only way to build it."""
    return TicketBrief(code=ticket.code, kind=ticket.kind, title=ticket.title, status=ticket.status,
                      priority=ticket.priority, severity=ticket.severity, close_reason=ticket.close_reason,
                      parent_code=parent_code, step_no=ticket.step_no, joined_steps=ticket.joined_steps)


def ticket_of_check(ticket: Ticket, round_number: int) -> TicketOfCheck:
    """Build another ticket of the same check with the number of the round it was found in, the only way to build it."""
    return TicketOfCheck(**ticket_brief(ticket, None).model_dump(), round_number=round_number)


def ticket_briefs_for_checks(session: Session, check_ids: list[int]) -> dict[int, list[TicketBrief]]:
    """Return the tickets linked to each check in one query, as {check_id: [TicketBrief]} sorted by code.

    Each check's id is sent once, however many rows name it.
    """
    if not check_ids:
        return {}
    parent = aliased(Ticket)
    stmt = (
        select(Ticket, parent.code)
        .outerjoin(parent, Ticket.parent_ticket_id == parent.id)
        .where(Ticket.check_id.in_(sorted(set(check_ids))))
        .order_by(Ticket.id)
    )
    out: dict[int, list[TicketBrief]] = {}
    for ticket, parent_code in session.execute(stmt):
        out.setdefault(ticket.check_id, []).append(ticket_brief(ticket, parent_code))
    return out


def ticket_rows(session: Session, tickets: list[Ticket], names: dict[int, str],
                held_by: dict[int, HeldBy | None] | None = None,
                crumbs: Mapping[str, list[Crumb]] = MappingProxyType({})) -> list[TicketRow]:
    """Return ticket rows in tree order (the parent, then its children under it), siblings in the order given.

    So whoever sorts by priority sees that order kept. `names` are the people's (`names_by_id`). A fixed number of
    queries however many rows: check code and section path, path names, and parents outside the list. `held_by` is who
    holds each ticket, from the caller (the tickets page); the other pages show no holder. `crumbs` are the paths the
    caller read already (a place's page, its own), which are not read again.
    """
    # The check code and section path of every ticket, in one query.
    extra = {iid: (check_code, path) for iid, check_code, path in session.execute(
        select(Ticket.id, Check.code, Node.path).outerjoin(Check, Check.id == Ticket.check_id)
        .outerjoin(Node, Node.id == Ticket.node_id).where(Ticket.id.in_([i.id for i in tickets])))} if tickets else {}
    crumbs = dict(crumbs) | crumbs_for_paths(session, list({path for _, path in extra.values()
                                                             if path and path not in crumbs}))
    # Reopen counts and last-event time for every ticket, in one aggregated query: the ↻ and ⏳ marks on the row.
    reopened = func.sum(case((TimelineEvent.event_type.in_(REOPEN_EVENTS), 1), else_=0))
    activity = {iid: (n or 0, to_utc(last)) for iid, n, last in session.execute(
        select(TimelineEvent.ticket_id, reopened, func.max(TimelineEvent.created_at))
        .where(TimelineEvent.ticket_id.in_([i.id for i in tickets])).group_by(TimelineEvent.ticket_id))} if tickets else {}
    now = utcnow()
    by_id = {i.id: i for i in tickets}
    parents = {i.id: (i.code, i.kind) for i in tickets}
    missing_parents = {i.parent_ticket_id for i in tickets if i.parent_ticket_id and i.parent_ticket_id not in parents}
    if missing_parents:
        parents.update({pid: (code, kind) for pid, code, kind in session.execute(
            select(Ticket.id, Ticket.code, Ticket.kind).where(Ticket.id.in_(missing_parents)))})

    children: dict[int | None, list[Ticket]] = {}
    for ticket in tickets:
        # A child nests under its parent if the parent is in the list and of its kind. A parent outside the list, or of
        # another kind, makes it top level and "came from" points to it. So a list of mixed kinds (the section page) splits
        # by kind and no ticket stays nested under an absent parent.
        parent = by_id.get(ticket.parent_ticket_id)
        key = parent.id if parent is not None and parent.kind == ticket.kind else None
        children.setdefault(key, []).append(ticket)
    ordered: list[tuple[Ticket, int]] = []

    def walk(parent_id: int | None, depth: int) -> None:
        for child in children.get(parent_id, []):
            ordered.append((child, depth))
            walk(child.id, depth + 1)

    walk(None, 0)
    out = []
    for ticket, depth in ordered:
        parent_code, parent_kind = parents.get(ticket.parent_ticket_id, (None, None))
        check_code, path = extra.get(ticket.id, (None, None))
        reopen_count, last = activity.get(ticket.id, (0, None))
        idle = (now - last).days if last else 0
        out.append(TicketRow(
            id=ticket.id, code=ticket.code, kind=ticket.kind, title=ticket.title, parent_code=parent_code,
            parent_kind=parent_kind, depth=depth, check_code=check_code,
            crumbs=crumbs.get(path, []) if path else [], priority=ticket.priority, severity=ticket.severity,
            status=ticket.status, held_by=(held_by or {}).get(ticket.id), close_reason=ticket.close_reason,
            resolution=ticket.resolution, reopen_count=reopen_count,
            stale_days=idle if ticket.status in OPEN_STATUSES and idle >= STALE_DAYS else None,
            created_at=ticket.created_at, created_by=names[ticket.created_by],
        ))
    return out
