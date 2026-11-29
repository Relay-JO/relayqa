"""Tickets’ REST entry, with project scope and repeat keys."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.deps import Lang, ProjectCtx, RepeatKeyHeader, who
from app.projects.world import answer_once
from app.tickets import commands as commands_tickets
from app.tickets.shapes import (
    Board, ClosedTickets, FixerDoesNotJudge, FixerDoesNotJudgeOut, TicketAction, TicketCreate, TicketDetail, TicketKindFilter,
    TicketList, TicketOut,
)

router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


@router.patch("/fixer-does-not-judge", response_model=FixerDoesNotJudgeOut)
def set_fixer_does_not_judge(ctx: ProjectCtx, data: FixerDoesNotJudge):
    """Turn the fixer-does-not-judge setting on or off. For the project's owners."""
    return commands_tickets.set_fixer_does_not_judge(ctx, data)


@router.get("/tickets", response_model=TicketList)
def list_tickets(ctx: ProjectCtx, kind: Annotated[TicketKindFilter, Query()] = "bug",
                status: Annotated[str, Query(max_length=20)] = "open",
                root_node_id: Annotated[int | None, Query(ge=1, le=10**9)] = None,
                priority: Annotated[str | None, Query(max_length=20)] = None,
                severity: Annotated[str | None, Query(max_length=20)] = None,
                opened_by: Annotated[str | None, Query(max_length=30)] = None,
                scope: Annotated[Literal["all", "mine", "pool"], Query()] = "all"):
    """Return one kind's tab in the tickets table, with its filters, its scope and its counters; `all` keeps every kind."""
    return commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(kind, status, root_node_id, priority, severity,
                                                                    opened_by, scope))


@router.get("/board", response_model=Board)
def get_board(ctx: ProjectCtx):
    """Return the tickets' board: the open tickets, the closed of 30 days and the deferred, with the monitor."""
    return commands_tickets.board(ctx)


@router.get("/tickets/closed", response_model=ClosedTickets)
def list_closed_tickets(ctx: ProjectCtx, before_id: Annotated[int | None, Query(ge=1, le=10**9)] = None):
    """Return a page of the closed tickets, newest first; `before_id` asks for the page after the one given."""
    return commands_tickets.closed_tickets(ctx, before_id)


@router.get("/tickets/{code}", response_model=TicketDetail)
def get_ticket(ctx: ProjectCtx, code: str):
    """Return the ticket page."""
    return commands_tickets.ticket_page(ctx, code)


@router.post("/tickets", response_model=TicketDetail, status_code=201)
def create_ticket(ctx: ProjectCtx, data: TicketCreate, key: RepeatKeyHeader = None):
    """Open a ticket by hand. A repeat key sent again gets the first answer."""
    ticket = answer_once(ctx, key, TicketOut, commands_tickets.create_ticket, data)
    return commands_tickets.ticket_page(ctx, ticket.code)


@router.post("/tickets/{code}/actions", response_model=TicketDetail)
def act_on_ticket(ctx: ProjectCtx, code: str, data: TicketAction, _lang: Lang, key: RepeatKeyHeader = None):
    """Apply an action to a ticket: comment, request info, start fix, close and the rest. A repeat key sent again gets the first answer."""
    # The context already carries the language; `_lang` only keeps the Accept-Language header in the route's schema,
    # which the generated types show.
    ticket = answer_once(ctx, key, TicketOut, commands_tickets.act_on_ticket, code, data)
    return commands_tickets.ticket_page(ctx, ticket.code)


@router.post("/tickets/{code}/follow", response_model=TicketDetail)
def follow_ticket(ctx: ProjectCtx, code: str):
    """Follow a ticket with no comment."""
    return commands_tickets.follow_ticket(ctx, code)


@router.post("/tickets/{code}/unfollow", response_model=TicketDetail)
def unfollow_ticket(ctx: ProjectCtx, code: str):
    """Stop following a ticket."""
    return commands_tickets.unfollow_ticket(ctx, code)
