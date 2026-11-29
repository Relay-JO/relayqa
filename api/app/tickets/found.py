"""Find a ticket by its code and read where it was found."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.rounds.models import Round
from app.tickets.models import Ticket


def found_round():
    """Return the SQL value "the round whose result opened this ticket", on `Ticket`: its id, NULL when opened by hand.

    A ticket opened by hand was found in no round. The one composition of where a ticket was found: its page,
    a round's report, a release's page, the tickets of its check and "My tasks" read it.
    It is the ticket's own column, held equal to its result's round by the database: as the result's round looked up
    for each ticket, a filter on it read every ticket of the project.
    """
    return Ticket.found_round_id


def found_release():
    """Return the SQL value "the release this ticket was found in", on `Ticket`; NULL when it says none.

    The release a bug named when it opened, else the release of the round whose result opened it. The one composition of
    which release a ticket was found in: a release's page and the reports read it.
    """
    return func.coalesce(Ticket.found_in_release_id,
                         # Correlated by name, so the subquery reads the outer ticket wherever it is nested
                         select(Round.release_id).where(Round.id == found_round()).correlate(Ticket).scalar_subquery())


def found_rounds(session: Session, tickets: list[Ticket]) -> dict[int, Round]:
    """Return {ticket id: the round it was found in}, for the tickets a round's result opened. One query, none for none."""
    if not tickets:
        return {}
    return {ticket_id: rnd for ticket_id, rnd in session.execute(
        select(Ticket.id, Round).join(Round, Round.id == found_round()).where(Ticket.id.in_([t.id for t in tickets])))}


def get_ticket(session: Session, code: str) -> Ticket:
    """Return the ticket with this code.

    Raises:
        DomainError: TICKET_NOT_FOUND when no ticket has that code.
    """
    ticket = session.scalar(select(Ticket).where(Ticket.code == code.strip().upper()))
    if ticket is None:
        raise DomainError("TICKET_NOT_FOUND", code=code)
    return ticket


