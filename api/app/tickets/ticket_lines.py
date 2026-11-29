"""The tickets' lines of the bell: who a ticket's conversation, its mentions and acts reach, and its followers.

Each line is written through `bell.notify` alone, its `subject_id` the ticket's id and its facts as JSON in
`detail`. No line tells a person of their own act, nor an agent's owner of their agent's.
"""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.tickets.models import Ticket, TicketFollower, TimelineEvent
from app.tickets import ball
from app.infrastructure.bell import notify
from app.tickets.work_lines import RowTaken
from app.infrastructure.bell import detail
from app.projects.team import Team
from app.projects.work import worker_id

EXCERPT = 140  # the characters of a comment a line quotes


def _told_anyway(session: Session, ticket: Ticket, person: Person) -> bool:
    """Return whether the ticket's lines reach the person without a follow.

    So for an agent (its owner is told), the ticket's opener (an agent's ticket: its owner) and its holder.
    """
    opener_id = worker_id(session.get(Person, ticket.created_by))
    return person.kind == "agent" or person.id in (opener_id, ticket.assignee_id, ticket.answer_assignee_id)


def follow(session: Session, ticket: Ticket, people: list[Person], at: datetime) -> None:
    """Make each human among these people follow the ticket, by a comment or by the ticket's bell.

    Nothing for who opens or holds it, or follows it already. An agent never follows. One query however many people.
    """
    wanted = {person.id: person for person in people if not _told_anyway(session, ticket, person)}
    if not wanted:
        return
    already = set(session.scalars(select(TicketFollower.person_id).where(
        TicketFollower.ticket_id == ticket.id, TicketFollower.person_id.in_(list(wanted)))))
    session.add_all([TicketFollower(project_id=ticket.project_id, ticket_id=ticket.id, person_id=person_id,
                                    created_at=at) for person_id in wanted if person_id not in already])


def _people(session: Session, person_ids: list[int]) -> list[Person]:
    """Return the people with these ids, each once, in the order given.

    The row that mentions them has read them already in this transaction (`lifecycle._members_mentioned`), so each is
    in the session: no query.
    """
    return [session.get(Person, person_id) for person_id in dict.fromkeys(person_ids)]


def unfollow(session: Session, ticket: Ticket, person: Person) -> None:
    """Stop the person following the ticket; nothing when they did not follow it."""
    row = session.get(TicketFollower, (ticket.id, person.id))
    if row is not None:
        session.delete(row)
        session.flush()


def following(session: Session, ticket: Ticket, person: Person) -> bool | None:
    """Return whether the person follows the ticket, or None when its lines reach them anyway (`_told_anyway`). One query."""
    if _told_anyway(session, ticket, person):
        return None
    return session.get(TicketFollower, (ticket.id, person.id)) is not None


def concerned(session: Session, ticket: Ticket, status_was: str, holder_was: int | None, team: Team) -> set[int]:
    """Return who a ticket's line reaches: its opener (an agent's: its owner), its holder, and its followers.

    The followers only while it is not closed; each a member of the project's `team`. One query: the followers. The status and the fix's holder are the ones before the row: a close still tells the followers and the developer
    whose fix it closed.
    """
    told = {worker_id(session.get(Person, ticket.created_by)), holder_was, ticket.assignee_id,
            ticket.answer_assignee_id}
    if status_was != "closed":
        told |= set(session.scalars(select(TicketFollower.person_id).where(TicketFollower.ticket_id == ticket.id)))
    return told & team.members


def _asker(session: Session, ticket: Ticket) -> int | None:
    """Return who asked the ticket's newest question: who did its newest `request_info` event, or its owner."""
    return session.scalar(
        select(func.coalesce(Person.owner_id, Person.id)).join(TimelineEvent, TimelineEvent.done_by == Person.id)
        .where(TimelineEvent.ticket_id == ticket.id, TimelineEvent.event_type == "request_info")
        .order_by(TimelineEvent.id.desc()).limit(1))


def _conversation(body: str | None, attachments: int) -> dict:
    """Return the facts a comment's or a reply's line carries: its text's start, a line break read as a space, and its images."""
    facts: dict = {"excerpt": " ".join(body.splitlines())[:EXCERPT]} if body else {}
    return facts | ({"attachments": attachments} if attachments else {})


def _tell_the_concerned(session: Session, taken: RowTaken, kind: str, also: frozenset[int] = frozenset(), *,
                        conversation: bool = False, asker_id: int | None = None) -> None:
    """Tell each member the row mentions "mentioned you", and the rest of the concerned (`concerned`) and `also` `kind`.

    The person who did it (an agent's: its owner) is never told. `conversation` quotes the row's text and images and makes the
    person who did it, when human, and the mentioned follow; `asker_id` is told "answered in" in place of `kind`.
    """
    ticket = taken.ticket
    told = (concerned(session, ticket, taken.status_was, taken.holder_was, taken.team) | also) - {worker_id(taken.done_by)}
    facts = _conversation(taken.body, taken.attachments) if conversation else {}
    for person_id in taken.mention_ids:
        notify(session, "mentioned", person_id, done_by=taken.done_by.id, project_id=ticket.project_id,
               subject_id=ticket.id, detail=detail(code=ticket.code, **facts), at=taken.at)
    for person_id in sorted(told - set(taken.mention_ids)):
        notify(session, "ticket_reply" if person_id == asker_id else kind, person_id, done_by=taken.done_by.id,
               project_id=ticket.project_id, subject_id=ticket.id, detail=detail(code=ticket.code, **facts), at=taken.at)
    if conversation:
        follow(session, ticket, [taken.done_by, *_people(session, taken.mention_ids)], taken.at)


def _commented(session: Session, taken: RowTaken) -> None:
    """Tell the concerned of a comment, quoted; the mentioned hear "mentioned you", and follow."""
    _tell_the_concerned(session, taken, "ticket_comment", conversation=True)


def _replied(session: Session, taken: RowTaken) -> None:
    """Tell the concerned of a reply to a question, quoted; its asker hears "answered in"."""
    _tell_the_concerned(session, taken, "ticket_comment", conversation=True, asker_id=_asker(session, taken.ticket))


def _ready(session: Session, taken: RowTaken) -> None:
    """Tell the concerned that the ticket is ready for retest, and the owners while the fixer-does-not-judge setting bars the fixer and it waits for them."""
    team = taken.team
    waits_for_owners = team.bars_the_fixer and ball.ball_of(session, taken.ticket, team).owners
    _tell_the_concerned(session, taken, "ticket_ready", team.owners if waits_for_owners else frozenset())


def _closed(session: Session, taken: RowTaken) -> None:
    """Tell the concerned that the ticket closed: its followers too, as `concerned` reads the status before the row."""
    _tell_the_concerned(session, taken, "ticket_closed")


def _asked_you(session: Session, taken: RowTaken) -> None:
    """Tell a question's holder and each member it mentions "asked you in", never who asked; make the mentioned follow.

    Its holder is read after the row moved the ticket to "needs info": its pool's owner, the opener (`ball.answer_holder`).
    """
    ticket = taken.ticket
    team = taken.team
    holder = ball.answer_holder(ticket, worker_id(session.get(Person, ticket.created_by)), team)
    asked = ([holder] if holder in team.members else []) + [p for p in taken.mention_ids if p != holder]
    for person_id in asked:
        if person_id != worker_id(taken.done_by):
            notify(session, "asked_you", person_id, done_by=taken.done_by.id, project_id=ticket.project_id,
                   subject_id=ticket.id, detail=detail(code=ticket.code, **_conversation(taken.body, 0)), at=taken.at)
    follow(session, ticket, _people(session, taken.mention_ids), taken.at)


# The conversation's lines a lifecycle row may owe, by the name its row gives (`transitions.Transition.line`), each written
# after the row's event.
ROW_LINES = {"asked_you": _asked_you, "commented": _commented, "replied": _replied, "ready": _ready,
             "closed": _closed}
