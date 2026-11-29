"""The ticket lifecycle's one road: every change of a ticket's status takes it, through a row of the lifecycle table.

The table itself, TRANSITIONS, lives in `tickets/transitions.py`: row by row, from which statuses, to which
status, for which kinds, and what the request must carry. `transition` is the only road: it checks the row, applies the
effects, and writes the timeline event. Who may take a row is not said here: a row names its command, and the
permissions table answers (`app.infrastructure.permissions`). The timeline is written through `add_event` alone, who holds a ticket is
written by a row's `holder` and its fields alone, and the lock and the relations are `pools`'.
"""
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure import permissions
from app.infrastructure.catalog import DEVELOPER_ROLE, TESTER_ROLE
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import DEFAULT_LANG, label, text
from app.infrastructure.models import CloseReason, Priority, Severity
from app.tickets.models import Ticket, TimelineEvent
from app.releases.models import Release
from app.identity.models import Person
from app.rounds import blocks
from app.tickets import work_lines, ball, stability_patterns, ticket_lines
from app.projects import memberships
from app.tickets.timeline import link_to_event
from app.identity.people import display_name, own_name
from app.tickets.found import get_ticket
from app.tickets.transitions import (
    PREVIOUS,
    PRIORITY_AT_OPENING,
    TICKET_EVENT_TYPES,
    TRANSITIONS,
    VERDICT_CLOSE_REASONS,
    Transition,
)
from app.identity.accounts import today_of
from app.infrastructure.errors import require_code
from app.projects.write_lock import hold_and_read
from app.projects.memberships import roles_in, roles_of
from app.tickets.work_lines import RowTaken
from app.projects.availability import away_ids, back_at_work
from app.projects.team import NO_TEAM, Team
from app.projects.work import is_free, is_mine, worker_id


@dataclass
class _Asked:
    """One transition as it was asked: the ticket, its row, the values the row carries, and what the checks learn."""
    session: Session
    ticket: Ticket
    person: Person  # who asks
    roles: frozenset[str]  # the roles the person holds in the ticket's project
    team: Team  # the ticket's project's team, read after the wait for the project's write lock
    row: Transition
    values: dict[str, Any]  # each field the row carries, by its name; None (an empty list for ids) when not sent
    body: str | None  # the text, stripped; None when it is blank or the row carries no text
    lang: str  # the language a close's reason is written in, in the timeline
    facts: dict[str, Any] = field(default_factory=dict)  # what the checks learned, by field name; `_move` writes it


def row_name(session: Session, ticket: Ticket, person: Person, action: str, team: Team) -> str:
    """Return the row an action asks for on this ticket: the comment of whoever holds the ball of a question is the "reply".

    Raises:
        DomainError: TICKET_ACTION_UNKNOWN when the action is not one of the wire's.
    """
    row = TRANSITIONS.get(action)
    if row is None or not row.wire:
        raise DomainError("TICKET_ACTION_UNKNOWN", action=action)
    if action == "comment" and ticket.status == "needs_info":
        if ball.ball_of(session, ticket, team).waits_for(person.id, team):
            return "reply"
    return action


def allowed(session: Session, ticket: Ticket, person: Person, roles: frozenset[str], team: Team) -> list[str]:
    """Return the actions this person may take now, in the ticket's current status and kind, in the wire's order.

    `team` is the ticket's project's: the locks read who holds the work and who may not judge it.

    The person is asked, not each role, with their relations to the ticket and the lock: a locked row is not offered on
    a ticket another available person holds, giving back only to its holder, taking only to another. The server still
    refuses the rest.
    """
    relations = ball.ticket_relations(session, ticket, person)
    mine = ticket.assignee_id == worker_id(person)
    answered: dict[str, DomainError | None] = {}  # each lock's answer, asked once for every row that names it
    return [name for name, row in TRANSITIONS.items()
            if row.wire and _wrong_for(row, ticket) is None and permissions.may(person, roles, row.command, relations)
            and _first_refusal(session, ticket, person, team, DEFAULT_LANG, row, answered) is None
            and (mine or "the_assignee" not in row.requires) and not (mine and "not_the_assignee" in row.requires)]


def add_event(session: Session, ticket: Ticket, person: Person, event_type: str, *, from_status=None, to_status=None,
              body=None, round_id=None, build=None, attachment_ids=(), at=None) -> TimelineEvent:
    """Append an event to the ticket's timeline — the only write path into it.

    The timeline is append-only: an event is never updated or deleted, so a correction is a new event.

    Raises:
        ValueError: when the type is not in `transitions.TICKET_EVENT_TYPES`: a bug of the caller, never a person's input.
    """
    if event_type not in TICKET_EVENT_TYPES:
        raise ValueError(f"{event_type!r} is not a ticket event type (transitions.TICKET_EVENT_TYPES)")
    event = TimelineEvent(ticket_id=ticket.id, done_by=person.id, event_type=event_type, from_status=from_status,
                          to_status=to_status, body=body, round_id=round_id, build=build, created_at=at or utcnow())
    session.add(event)
    session.flush()
    link_to_event(session, event.id, list(attachment_ids))
    return event


def transition(session: Session, ticket: Ticket, person: Person, name: str, values: Mapping[str, Any] | None = None, *,
               team: Team, lang: str = DEFAULT_LANG, at=None, round_id=None, wire: bool = False) -> TimelineEvent:
    """Take a ticket through one row of the table and return the event it wrote — the only road.

    It checks who, the kind, the status and what the row requires; a row that targets "closed" also gets the closing
    checks. Then it applies the effects, sets the status, and writes the event. A ticket being opened is added to the
    session here, with its first status. `values` are the request's fields by name; the row reads the fields it
    carries and ignores the rest. `lang` is the language a close's reason is written in, in the timeline.
    The project's write lock precedes every check and effect, including block lifting. An existing ticket is
    refreshed with a row lock after waiting, even when the caller retained it in the identity map. With `wire`,
    resolve the requested action against that current state; internal callers already name a lifecycle row.
    Opening has no row to refresh. `team` is the project's, read by the caller after the wait for the project's write
    lock; the rows that check no holder and judge nothing (opening, giving back on leaving) take `NO_TEAM`.

    Raises:
        DomainError: the first refusal of the row's locks (`_first_refusal`).
    """
    # Do not flush a caller's cached ticket before current state has been read under protection.
    with session.no_autoflush:
        hold_and_read(session, lambda: ticket if wire or not TRANSITIONS[name].opens else None, key_share=True)
        if wire:
            name = row_name(session, ticket, person, name, team)
    row = TRANSITIONS[name]
    roles = roles_in(session, person)  # under the lock: it forgot the roles read before its wait
    # a ticket being opened has no opener yet
    relations = frozenset() if row.opens else ball.ticket_relations(session, ticket, person)
    _check_may(name, row, ticket, person, roles, relations)
    refused = _first_refusal(session, ticket, person, team, lang, row, {})
    if refused is not None:
        raise refused
    asked = _asked(session, ticket, person, roles, team, row, values or {}, lang)
    for need in row.requires:
        _REQUIREMENTS[need](asked)
    _learn_the_rest(asked)
    if row.to_status == "closed":
        asked.facts["closing"] = _closing(asked)
    stamp = at or utcnow()
    if row.work:
        back_at_work(session, person, stamp)
    event_body = _EVENT_TEXTS[row.event_text](asked)
    holder_was, status_was = ticket.assignee_id, ticket.status
    fix_was = _fix_of(ticket)
    from_status, to_status = _move(asked, stamp)
    if ticket.check_id is not None and fix_was != _fix_of(ticket):
        stability_patterns.fix_moved(session, ticket.check_id)  # a fix inside a window moves its patterns
    # A closed ticket frees the checks it blocked.
    if to_status == "closed":
        blocks.lift_blocks(session, ticket.id, stamp)
    event = add_event(session, ticket, person, row.event, from_status=from_status, to_status=to_status, body=event_body,
                      round_id=round_id, build=asked.facts.get("build"),
                      attachment_ids=asked.values.get("attachment_ids") or (), at=stamp)
    if row.line is not None:
        _LINES[row.line](session, RowTaken(ticket, person, asked.body, len(asked.values.get("attachment_ids") or ()),
                                           status_was, holder_was, asked.facts.get("mention_ids", []), stamp, team))
    return event


# What a role holds in a ticket: the developer the fix, the tester the answer to a retest or a question; each by
# the ticket column that names the holder and the row that gives the ticket back.
_HELD_BY_ROLE = ((DEVELOPER_ROLE, Ticket.assignee_id, "leave_fix"), (TESTER_ROLE, Ticket.answer_assignee_id, "leave_answer"))


def give_back_held_tickets(session: Session, person: Person, lost: frozenset[str], reason: str, lang: str,
                           at) -> tuple[set[int], int]:
    """Give back each open ticket the roles in `lost` held for the person, to its ticket pool with its status.

    Return the owners of the pools the tickets came to, and how many came back. The reason is the tool's.
    """
    told, count = set(), 0
    for role, column, row in _HELD_BY_ROLE:
        if role not in lost:
            continue
        held = ball.open_tickets_held(session, person, column)
        for ticket, pool_owner_id in held:
            # giving back on leaving checks no holder and judges nothing: its rows read no team
            transition(session, ticket, person, row, {"body": reason}, team=NO_TEAM, lang=lang, at=at)
            told.add(pool_owner_id)
        count += len(held)
    return told, count


def _asked(session: Session, ticket: Ticket, person: Person, roles: frozenset[str], team: Team, row: Transition,
           values: Mapping[str, Any], lang: str) -> _Asked:
    """Return the transition as asked: each field the row carries, read from the request by its name, and its supplies."""
    carried = {spec.name: values.get(spec.name) for spec in row.carries} | dict(row.supplies)
    return _Asked(session, ticket, person, roles, team, row, carried, (carried.get("body") or "").strip() or None, lang)


def _learn_the_rest(asked: _Asked) -> None:
    """Learn each field that sets a column and that no check learned: its text as sent, stripped, when it is not blank.

    So a row may carry a field with no rule of its own, and the field still reaches the ticket.
    """
    for spec in asked.row.carries:
        if (spec.sets and not spec.many and not spec.person and not spec.release and not spec.day
                and spec.name not in asked.facts):
            given = (asked.values[spec.name] or "").strip()
            if given:
                asked.facts[spec.name] = given


def _wrong_for(row: Transition, ticket: Ticket) -> str | None:
    """Return the error code of the row's own rule the ticket breaks: its kind, its status, then its pause; or None.

    Returns:
        TICKET_ACTION_KIND, TICKET_ACTION_NOT_ALLOWED, then TICKET_ALREADY_PAUSED or TICKET_NOT_PAUSED; or None.
    """
    if row.kinds is not None and ticket.kind not in row.kinds:
        return "TICKET_ACTION_KIND"
    if row.from_statuses is not None and ticket.status not in row.from_statuses:
        return "TICKET_ACTION_NOT_ALLOWED"
    if row.paused is not None and (ticket.paused_at is not None) != row.paused:
        return "TICKET_ALREADY_PAUSED" if row.paused is False else "TICKET_NOT_PAUSED"
    return None


def _newest_taker(session: Session, ticket: Ticket) -> Person | None:
    """Return who took the newest act that put the ticket's fix in a queue (an assignment, a take or a start), or None."""
    return session.scalar(
        select(Person).join(TimelineEvent, TimelineEvent.done_by == Person.id)
        .where(TimelineEvent.ticket_id == ticket.id, TimelineEvent.event_type.in_(ball.TAKING_EVENTS))
        .order_by(TimelineEvent.id.desc()).limit(1))


def _agent_at_work(session: Session, ticket: Ticket) -> Person | None:
    """Return the agent that works on the ticket now, or None.

    It works while the ticket is in progress and not paused, and the newest act that put the fix in its holder's queue
    (an assignment, a take or a start) is an active agent's. Its owner is the holder, so the queue's lock does not
    stop them; this does, and the pause lifts it. One query, and none for another status.
    """
    if ticket.status != "in_progress" or ticket.paused_at is not None:
        return None
    taker = _newest_taker(session, ticket)
    return taker if taker is not None and taker.kind == "agent" and taker.retired_at is None else None


def agent_locking(session: Session, ticket: Ticket, person: Person) -> Person | None:
    """Return the agent whose work locks this person out of the ticket: it works on it and the person is its owner."""
    working = _agent_at_work(session, ticket)
    if working is None or person.kind == "agent" or ticket.assignee_id != worker_id(person):
        return None
    return working


def _lock_holder(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return the refusal of a person who is not the one holding the ticket's work, while that holder is available.

    Returns:
        The refusal HELD_BY_ANOTHER, naming the holder, or None.
    """
    holder_id = ball.work_holder(session, ticket, team)
    if is_free(session, holder_id, person):
        return None
    return DomainError("HELD_BY_ANOTHER", name=session.get(Person, holder_id).name)


def _lock_holder_in_progress(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return `_lock_holder`'s refusal while the ticket is in progress, and none in any other status."""
    return _lock_holder(session, ticket, person, team, lang) if ticket.status == "in_progress" else None


def _lock_agent_at_work(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return the refusal of a person while an agent works on the ticket: its owner is the holder, so only this stops them.

    Returns:
        The refusal AGENT_AT_WORK, or None.
    """
    working = _agent_at_work(session, ticket)
    if working is None or person.kind == "agent":
        return None
    return DomainError("AGENT_AT_WORK", name=own_name(working, lang))


def _lock_holder_at_work(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return the refusal of the holder of a ticket in progress that is not paused.

    Every other act that ends their work carries a reason; an assign carries none, so the pause's reason comes first.

    Returns:
        The refusal HOLDER_AT_WORK, or None.
    """
    if ticket.status != "in_progress" or ticket.paused_at is not None or not is_mine(ticket.assignee_id, person):
        return None
    return DomainError("HOLDER_AT_WORK")


def _lock_started(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return the refusal of a start on a ticket in progress, unless an agent takes over what its owner holds.

    The agent must not be the one at work on it already. A new or reopened ticket is never refused here.

    Returns:
        The refusal TICKET_ALREADY_STARTED, or None.
    """
    if ticket.status != "in_progress":
        return None
    if person.kind == "agent" and is_mine(ticket.assignee_id, person):
        taker = _newest_taker(session, ticket)
        if taker is None or taker.id != person.id:
            return None
    return DomainError("TICKET_ALREADY_STARTED")


def _lock_not_the_fixer(session: Session, ticket: Ticket, person: Person, team: Team, lang: str) -> DomainError | None:
    """Return the refusal of a verdict from who last marked the ticket ready, or that person's agent.

    Returns:
        The refusal VERDICT_BY_THE_FIXER, or None.
    """
    return DomainError("VERDICT_BY_THE_FIXER") if ball.is_barred_from_judging(ticket, person, team) else None


# What each lock of `transitions.LOCKS` answers: the refusal it gives a person on a ticket, or None.
_LOCKS = {"holder": _lock_holder, "holder_in_progress": _lock_holder_in_progress, "agent_at_work": _lock_agent_at_work,
          "holder_at_work": _lock_holder_at_work, "started": _lock_started, "not_the_fixer": _lock_not_the_fixer}


def _first_refusal(session: Session, ticket: Ticket, person: Person, team: Team, lang: str, row: Transition,
                   answered: dict[str, DomainError | None]) -> DomainError | None:
    """Return the first refusal among the locks the row names, in their order, or None; `answered` keeps each answer."""
    for name in row.locks:
        if name not in answered:
            answered[name] = _LOCKS[name](session, ticket, person, team, lang)
        if answered[name] is not None:
            return answered[name]
    return None


def _check_may(name: str, row: Transition, ticket: Ticket, person: Person, roles: frozenset[str],
               relations: frozenset[str]) -> None:
    """Refuse the row when the permissions table, the ticket's kind or its status refuses it, in that order.

    The table answers who, with the person's relations to the ticket; the kind and the status are the row's own.

    Raises:
        DomainError: the permissions table's refusal; the code `_wrong_for` returns, TICKET_ACTION_KIND naming the
            kind.
    """
    permissions.require(person, roles, row.command, relations)
    wrong = _wrong_for(row, ticket)
    if wrong is not None:
        raise DomainError(wrong, action=name, **({"kind": ticket.kind} if wrong == "TICKET_ACTION_KIND" else {"status": ticket.status}))


def _need_text(asked: _Asked) -> None:
    """Require a text or an attachment.

    Raises:
        DomainError: TICKET_BODY_REQUIRED.
    """
    if not asked.body and not asked.values["attachment_ids"]:
        raise DomainError("TICKET_BODY_REQUIRED")


def _need_body(asked: _Asked) -> None:
    """Require a text; an attachment alone does not count.

    Raises:
        DomainError: TICKET_BODY_REQUIRED.
    """
    if not asked.body:
        raise DomainError("TICKET_BODY_REQUIRED")


def _need_reached(asked: _Asked) -> None:
    """Require where the holder reached when they pause, and learn it.

    Raises:
        DomainError: TICKET_REACHED_REQUIRED.
    """
    reached = (asked.values["reached"] or "").strip()
    if not reached:
        raise DomainError("TICKET_REACHED_REQUIRED")
    asked.facts["reached"] = reached


def _an_agents_text(asked: _Asked) -> None:
    """Require an agent to write what it understood and planned at its start, and what it did at its ready.

    A person's start and ready need no text.

    Raises:
        DomainError: AGENT_TEXT_REQUIRED.
    """
    if asked.person.kind == "agent" and not asked.body:
        raise DomainError("AGENT_TEXT_REQUIRED")


def _read_since(asked: _Asked) -> None:
    """Refuse an agent's ready while the ticket holds an event by someone else that the agent has not read.

    The agent's own events need no read; a person's ready is never refused for this.

    Raises:
        DomainError: TICKET_UNREAD_EVENTS.
    """
    ticket, agent = asked.ticket, asked.person
    if agent.kind != "agent":
        return
    unread = select(func.count()).where(TimelineEvent.ticket_id == ticket.id, TimelineEvent.done_by != agent.id)
    if ticket.agent_read_at is not None:
        unread = unread.where(TimelineEvent.created_at > ticket.agent_read_at)
    new = asked.session.scalar(unread)
    if new:
        raise DomainError("TICKET_UNREAD_EVENTS", n=new)


def _started_by_you(asked: _Asked) -> None:
    """Refuse an agent's ready unless the newest act that put the fix in a queue is its own start or take.

    So an agent that never took the work over is not ready for its owner's hand; a person's ready is never refused.

    Raises:
        DomainError: AGENT_NOT_STARTED.
    """
    if asked.person.kind != "agent":
        return
    taker = _newest_taker(asked.session, asked.ticket)
    if taker is None or taker.id != asked.person.id:
        raise DomainError("AGENT_NOT_STARTED")


def _marked_by_you(asked: _Asked) -> None:
    """Learn who marks the ticket ready: the acting identity, an agent's own and not its owner's."""
    asked.facts["ready_by_id"] = asked.person.id


def _not_a_fixers_verdict(asked: _Asked) -> None:
    """Refuse a close with a retest verdict's reason from who may not judge the ticket.

    Raises:
        DomainError: VERDICT_BY_THE_FIXER.
    """
    if asked.values["close_reason"] not in VERDICT_CLOSE_REASONS:
        return
    if ball.is_barred_from_judging(asked.ticket, asked.person, asked.team):
        raise DomainError("VERDICT_BY_THE_FIXER")


def _a_return_point(asked: _Asked) -> None:
    """Learn a deferral's return point: a release of the project still open, or a date after the person's today; at most one.

    Both are learned, a null for the one not named, so a new deferral replaces the point of an earlier one.

    Raises:
        DomainError: RETURN_POINT_TWO, RETURN_RELEASE_NOT_OPEN, RETURN_DATE_PAST.
    """
    release_id, day = asked.values.get("return_release_id"), asked.values.get("return_date")
    if release_id is not None and day is not None:
        raise DomainError("RETURN_POINT_TWO")
    if release_id is not None:
        release = asked.session.get(Release, release_id)
        if release is None or release.project_id != asked.ticket.project_id or release.status != "open":
            raise DomainError("RETURN_RELEASE_NOT_OPEN")
    if day is not None and day <= today_of(asked.session, asked.person, utcnow()):
        raise DomainError("RETURN_DATE_PAST")
    asked.facts["return_release_id"], asked.facts["return_date"] = release_id, day


def _need_commit(asked: _Asked) -> None:
    """Require the commit that holds the fix.

    Raises:
        DomainError: TICKET_COMMIT_REQUIRED.
    """
    commit = (asked.values["commit_ref"] or "").strip()
    if not commit:
        raise DomainError("TICKET_COMMIT_REQUIRED")
    asked.facts["commit_ref"] = commit


def _need_build(asked: _Asked) -> None:
    """Require the build a retest verdict is given on: its proof that the fix was checked in a build that holds it.

    Raises:
        DomainError: TICKET_BUILD_REQUIRED.
    """
    build = (asked.values["build"] or "").strip()
    if not build:
        raise DomainError("TICKET_BUILD_REQUIRED")
    asked.facts["build"] = build


def _need_severity(asked: _Asked) -> None:
    """Require a severity from the list (every ticket carries one).

    Raises:
        DomainError: TICKET_SEVERITY_REQUIRED when none is given, SEVERITY_UNKNOWN for one not in the list.
    """
    if not (asked.values["severity"] or "").strip():
        raise DomainError("TICKET_SEVERITY_REQUIRED")
    require_code(asked.session, Severity, asked.values["severity"], "SEVERITY_UNKNOWN", "severity")
    asked.facts["severity"] = asked.values["severity"]


def _need_priority(asked: _Asked) -> None:
    """Require a priority from the list.

    Raises:
        DomainError: PRIORITY_UNKNOWN for one not in the list.
    """
    require_code(asked.session, Priority, asked.values["priority"] or "", "PRIORITY_UNKNOWN", "priority")
    asked.facts["priority"] = asked.values["priority"]


def _priority_from_severity(asked: _Asked) -> None:
    """Give a ticket being opened the priority its severity is born with; runs after "severity"."""
    asked.facts["priority"] = PRIORITY_AT_OPENING[asked.facts["severity"]]


def _steps_if_bug(asked: _Asked) -> None:
    """At a ticket's opening, require the steps to reproduce on a bug, and refuse them on another kind.

    Raises:
        DomainError: TICKET_STEPS_TO_REPRODUCE_REQUIRED, TICKET_STEPS_TO_REPRODUCE_BUG_ONLY.
    """
    steps = (asked.values["steps_to_reproduce"] or "").strip()
    if asked.ticket.kind == "bug" and not steps:
        raise DomainError("TICKET_STEPS_TO_REPRODUCE_REQUIRED")
    if asked.ticket.kind != "bug" and steps:
        raise DomainError("TICKET_STEPS_TO_REPRODUCE_BUG_ONLY", kind=asked.ticket.kind)
    asked.facts["steps_to_reproduce"] = steps or None


def _found_in_release(asked: _Asked) -> None:
    """At a ticket's opening, take the release a bug says it was found in; another kind names none.

    Raises:
        DomainError: TICKET_FOUND_IN_RELEASE_BUG_ONLY, RELEASE_NOT_FOUND.
    """
    release_id = asked.values.get("found_in_release_id")
    if release_id is None:
        return
    if asked.ticket.kind != "bug":
        raise DomainError("TICKET_FOUND_IN_RELEASE_BUG_ONLY", kind=asked.ticket.kind)
    # The session's project scope hides another project's release; the ticket being opened has no project_id yet
    if asked.session.get(Release, release_id) is None:
        raise DomainError("RELEASE_NOT_FOUND", release_id=release_id)
    asked.facts["found_in_release_id"] = release_id


def _an_assignee(asked: _Asked) -> None:
    """Require the member a ticket's work is assigned to: a developer for its fix, a tester for its question or retest.

    The ticket's status says what is assigned.

    Raises:
        DomainError: TICKET_ASSIGNEE_REQUIRED, ASSIGNEE_IS_AN_AGENT, ASSIGNEE_NOT_A_DEVELOPER,
            ASSIGNEE_NOT_A_TESTER, ASSIGNEE_IS_THE_FIXER.
    """
    person_id = asked.values["assignee_id"]
    if person_id is None:
        raise DomainError("TICKET_ASSIGNEE_REQUIRED")
    project_id = asked.ticket.project_id
    person = memberships.member_person(asked.session, project_id, person_id)
    if person.kind == "agent":  # its work is its owner's: assign the owner
        raise DomainError("ASSIGNEE_IS_AN_AGENT")
    fix = asked.ticket.status in ball.FIX_STATUSES
    if ("fix" if fix else "test") not in memberships.assignable_to(person, roles_of(asked.session, project_id, person.id)):
        raise DomainError("ASSIGNEE_NOT_A_DEVELOPER" if fix else "ASSIGNEE_NOT_A_TESTER")
    if person.id == ball.barred_from_judging(asked.ticket, asked.team):
        raise DomainError("ASSIGNEE_IS_THE_FIXER")
    asked.facts["assignee_id"] = person.id
    asked.facts["assignee_name"] = display_name(person, asked.lang)


def _members_mentioned(asked: _Asked) -> None:
    """Learn the members a comment or a question mentions: human members, once each, in the order sent.

    The person themself is dropped.

    Raises:
        DomainError: MENTION_IS_AN_AGENT for an agent.
    """
    people = memberships.member_people(asked.session, asked.ticket.project_id, list(asked.values.get("mention_ids") or ()))
    if any(person.kind == "agent" for person in people):  # an agent's direction comes from its owner
        raise DomainError("MENTION_IS_AN_AGENT")
    asked.facts["mention_ids"] = [person.id for person in people if person.id != asked.person.id]


def _the_assignee(asked: _Asked) -> None:
    """Require the person to hold the ticket: only its holder gives it back or marks it ready; an agent, its owner's.

    Raises:
        DomainError: TICKET_NOT_YOURS.
    """
    if asked.ticket.assignee_id != worker_id(asked.person):
        raise DomainError("TICKET_NOT_YOURS")


def _not_the_assignee(asked: _Asked) -> None:
    """Refuse to take a ticket one already holds (an agent: one its owner holds).

    Raises:
        DomainError: TICKET_ALREADY_YOURS.
    """
    if asked.ticket.assignee_id == worker_id(asked.person):
        raise DomainError("TICKET_ALREADY_YOURS")


# What a row may require: each checks the request and leaves what it learned in `asked.facts`, by field name.
_REQUIREMENTS = {
    "text": _need_text,
    "body": _need_body,
    "commit": _need_commit,
    "build": _need_build,
    "severity": _need_severity,
    "priority": _need_priority,
    "priority_from_severity": _priority_from_severity,
    "steps_if_bug": _steps_if_bug,
    "found_in_release": _found_in_release,
    "an_agents_text": _an_agents_text,
    "started_by_you": _started_by_you,
    "read_since": _read_since,
    "an_assignee": _an_assignee,
    "mentions": _members_mentioned,
    "reached": _need_reached,
    "the_assignee": _the_assignee,
    "not_the_assignee": _not_the_assignee,
    "a_return_point": _a_return_point,
    "marked_by_you": _marked_by_you,
    "not_a_fixers_verdict": _not_a_fixers_verdict,
}


@dataclass(frozen=True)
class _Closing:
    """What a close carries: the reason, the original of a duplicate, and the optional note."""
    reason: CloseReason
    original: Ticket | None
    note: str | None


def _closing(asked: _Asked) -> _Closing:
    """Check the closing invariants whatever led to "closed", and return what the close carries.

    The reason comes from the list and fits the kind, "duplicate" needs another origin, and the note is optional. A row
    that does not carry the note keeps the one the ticket has: a retest verdict leaves the owner's note as it was.

    Raises:
        DomainError: CLOSE_REASON_REQUIRED, CLOSE_REASON_UNKNOWN, CLOSE_REASON_KIND, DUPLICATE_OF_REQUIRED,
            DUPLICATE_OF_SELF.
    """
    session, ticket, values = asked.session, asked.ticket, asked.values
    if not values["close_reason"]:
        raise DomainError("CLOSE_REASON_REQUIRED")
    reason = session.get(CloseReason, values["close_reason"])
    if reason is None:
        raise DomainError("CLOSE_REASON_UNKNOWN", reason=values["close_reason"])
    if ticket.kind not in reason.kinds.split(","):
        raise DomainError("CLOSE_REASON_KIND", reason=reason.code, kind=ticket.kind)
    original = None
    if reason.code == "duplicate":
        if not (values.get("duplicate_of") or "").strip():
            raise DomainError("DUPLICATE_OF_REQUIRED")
        original = get_ticket(session, values["duplicate_of"])
        if original.id == ticket.id:
            raise DomainError("DUPLICATE_OF_SELF")
    note = ((values["resolution"] or "").strip() or None) if "resolution" in values else ticket.resolution
    return _Closing(reason, original, note)


def _text_body(asked: _Asked) -> str | None:
    """Return the request's text, stripped: what most rows show in the timeline."""
    return asked.body


def _text_as_sent(asked: _Asked) -> str | None:
    """Return the request's text exactly as it was sent: a ticket's opening keeps its text untouched."""
    return asked.values["body"]


def _text_commit_and_body(asked: _Asked) -> str | None:
    """Return a "ready" event's text: the commit, then the request's text when there is one."""
    return "\n\n".join(t for t in (asked.facts["commit_ref"], asked.body) if t)


def _text_pause(asked: _Asked) -> str | None:
    """Return a pause's text: the reason, then where the holder reached, in the holder's language."""
    return "\n\n".join((asked.body, text("pause_reached", asked.lang, text=asked.facts["reached"])))


def _text_before_after(asked: _Asked) -> str | None:
    """Return "before → after" for the one column the row sets, read before the row writes it."""
    spec = next(spec for spec in asked.row.carries if spec.sets)
    return f"{getattr(asked.ticket, spec.sets) or '—'} → {asked.facts[spec.name]}"


def _text_closing(asked: _Asked) -> str | None:
    """Return a close's text: the reason in the closer's language, then the note and the request's text.

    The reason is written in the timeline in the closer's language and stays as written.
    """
    closing = asked.facts["closing"]
    reason_text = label("close_reasons", closing.reason.code, asked.lang) + (
        f" · {closing.original.code}" if closing.original else "")
    return "\n".join(t for t in (reason_text, closing.note, asked.body) if t)


def _text_assignee(asked: _Asked) -> str | None:
    """Return an assignment's text: the developer's name, then the request's text when there is one."""
    return "\n\n".join(t for t in (asked.facts["assignee_name"], asked.body) if t)


# What a row may write as its event's text, by the name in its `event_text`.
_EVENT_TEXTS = {
    "body": _text_body,
    "as_sent": _text_as_sent,
    "commit_and_body": _text_commit_and_body,
    "before_after": _text_before_after,
    "pause": _text_pause,
    "closing": _text_closing,
    "assignee": _text_assignee,
}


# The bell's line a row may owe, by the name in its `line`: the pools' lines and the conversation's.
_LINES = work_lines.ROW_LINES | ticket_lines.ROW_LINES


def _last_ready(asked: _Asked) -> int | None:
    """Return the last developer who marked the ticket ready, while a member and available; else None, its pool.

    An agent who marked it ready worked for its owner, so the owner is the developer.
    """
    last = asked.ticket.ready_by_id
    if last is None:
        return None
    worker = worker_id(asked.session.get(Person, last))
    if not roles_of(asked.session, asked.ticket.project_id, worker) or worker in away_ids(asked.session):
        return None
    return worker


# What a row does to the ticket's holder, by the name in its `holder`.
_HOLDERS = {
    "done_by": lambda asked: worker_id(asked.person),  # an agent's act is its owner's
    "none": lambda asked: None,
    "last_ready": _last_ready,
    "named": lambda asked: asked.facts["assignee_id"],
}


# The column of a ticket each leaver's row empties, when it is the person who takes the row who holds it.
_LEAVERS = {"leaver_fix": "assignee_id", "leaver_answer": "answer_assignee_id"}


def _leave_column(ticket: Ticket, holder: str, person: Person) -> None:
    """Return to its pool what the person held, and only that: the fix's holder or the question's or retest's."""
    column = _LEAVERS[holder]
    if getattr(ticket, column) == person.id:
        setattr(ticket, column, None)


def _write_holder(asked: _Asked) -> None:
    """Write the row's effect on the ticket's holder: the fix's, the question's or the retest's, or none."""
    ticket, row = asked.ticket, asked.row
    if row.holder in _LEAVERS:
        _leave_column(ticket, row.holder, asked.person)
    elif row.holder is not None:
        held = _HOLDERS[row.holder](asked)
        if row.holder == "named" and ticket.status not in ball.FIX_STATUSES:
            ticket.answer_assignee_id = held
        else:
            ticket.assignee_id = held


def _fix_of(ticket: Ticket):
    """Return when the ticket closed "fixed", None while it is not so closed: what the checks' stability reads of it."""
    return ticket.closed_at if ticket.status == "closed" and ticket.close_reason == "fixed" else None


def _move(asked: _Asked, stamp) -> tuple[str | None, str | None]:
    """Apply a row's effects and return (from status, to status); None and None if it stays, or targets the status it has.

    Each field the row carries that sets a column writes what the checks learned. Leaving "closed" clears the close
    reason, its time and the duplicate origin (all stay in the timeline).
    """
    session, ticket, row, facts = asked.session, asked.ticket, asked.row, asked.facts
    to_status = _previous_status(session, ticket) if row.to_status == PREVIOUS else row.to_status
    holder_was = ticket.assignee_id
    for spec in row.carries:
        if spec.sets and spec.name in facts:
            setattr(ticket, spec.sets, facts[spec.name])
    _write_holder(asked)
    if row.event == "paused":
        ticket.paused_at, ticket.paused_by, ticket.pause_reason = stamp, asked.person.id, asked.body
    elif row.event == "resumed" or holder_was != ticket.assignee_id or (to_status or ticket.status) != ticket.status:
        ticket.paused_at = ticket.paused_by = ticket.pause_reason = ticket.pause_reached = None
    if "closing" in facts:
        closing = facts["closing"]
        ticket.close_reason, ticket.resolution = closing.reason.code, closing.note
        ticket.duplicate_of_id = closing.original.id if closing.original else None
        ticket.closed_at = stamp
    ticket.updated_at = stamp
    if to_status is None or (not row.opens and to_status == ticket.status):
        return None, None
    from_status = None if row.opens else ticket.status
    ticket.status = to_status
    if to_status != from_status:
        ticket.answer_assignee_id = None  # a question or a retest assigned belongs to its status
    _write_asked(ticket, from_status, to_status, facts)
    if row.opens:
        session.add(ticket)
        session.flush()
    if from_status == "closed" and to_status != "closed":
        ticket.close_reason = ticket.duplicate_of_id = ticket.closed_at = None
    return from_status, to_status


def _write_asked(ticket: Ticket, from_status: str | None, to_status: str, facts: dict[str, Any]) -> None:
    """Write the members a question asks: a question sets the ones it mentions, and they leave with it."""
    if to_status == "needs_info":
        ticket.asked_ids = facts["mention_ids"]
    elif from_status == "needs_info":
        ticket.asked_ids = []


def _previous_status(session: Session, ticket: Ticket) -> str:
    """Return the status code before "needs info from you", which the answer returns to."""
    last = session.scalar(select(TimelineEvent.from_status).where(
        TimelineEvent.ticket_id == ticket.id, TimelineEvent.to_status == "needs_info").order_by(
        TimelineEvent.id.desc()).limit(1))
    return last or "new"
