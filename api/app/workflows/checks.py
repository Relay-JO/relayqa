"""The workflows of a check write: one that names a related ticket, or tells the holders which rounds a check joined.

Tickets turns each related ticket code into an id, checks validates and writes, and rounds tells the holders (`joins`).
The answer is the check, or the batch, with the rounds it joined.
"""
from collections.abc import Iterable
from datetime import datetime

from app.projects.world import InProject
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.checks.shapes import CheckBatch, CheckCreate, CheckOut, CheckUpdate, DraftIds, DraftsAccepted, NodeOut
from app.rounds import joins
from app.tickets import tickets
from app.checks import checks, drafts, tree


def _related_ticket_ids(ctx: InProject, writes: Iterable[CheckCreate | CheckUpdate]) -> dict[str, int]:
    """Return the ids tickets gives the related ticket codes the writes name, for checks to write."""
    return tickets.ids_by_code(ctx.session, checks.related_ticket_codes(writes))


def create_check(ctx: InProject, data: CheckCreate) -> CheckOut:
    """Create a check, with an automatic code from the section's prefix, and answer the check as it is now."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "create_check")
    ticket_ids = _related_ticket_ids(ctx, [data])
    check = checks.create_check(ctx.session, ctx.person, data, ticket_ids=ticket_ids)
    return checks.check_out(check, joins.tell_new(ctx.session, ctx.person, [check.id], utcnow()))


def create_checks(ctx: InProject, data: CheckBatch) -> list[CheckOut]:
    """Create many checks in one transaction, whole or not at all, and answer them in the batch's order.

    The first check refused rolls back the ones before it: `in_project` commits only a clean exit.
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "create_checks")
    ticket_ids = _related_ticket_ids(ctx, data.checks)
    if drafts.keeps_as_drafts(ctx.person):
        return drafts.write(ctx.session, ctx.person, data.checks, utcnow(), ctx.lang, ticket_ids)
    made, now = checks.create_batch(ctx.session, ctx.person, data.checks, ctx.lang, ticket_ids)
    joined = joins.tell_new(ctx.session, ctx.person, [check.id for check in made], now)
    return checks.batch_out(made, joined)


def update_check(ctx: InProject, code: str, data: CheckUpdate) -> CheckOut:
    """Edit a check, a changed text becoming a new version, and answer the check as it is after it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_check")
    held = checks.held_check(ctx.session, code)
    ticket_ids = _related_ticket_ids(ctx, [data])
    check, joined = joins.tell_after(ctx.session, ctx.person, [held.id],
                                     lambda: checks.update_check(ctx.session, ctx.person, held, data, ticket_ids))
    return checks.check_out(check, joined)


def rewrite_unclear_check(ctx: InProject, code: str, data: CheckUpdate) -> CheckOut:
    """Rewrite a check a tester found unclear: a new version whose reason is "unclear", its note the answer."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "rewrite_unclear_check")
    held = checks.held_check(ctx.session, code)  # read under the lock the rewrite holds
    ticket_ids = _related_ticket_ids(ctx, [data])
    check, joined = joins.tell_after(ctx.session, ctx.person, [held.id],
                                     lambda: checks.rewrite_unclear_check(ctx.session, ctx.person, held, data, ticket_ids))
    return checks.check_out(check, joined)


def set_check_active(ctx: InProject, code: str, active: bool) -> CheckOut:
    """Deactivate the check or reactivate it, and answer the check as it is after it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_check_active")
    held = checks.held_check(ctx.session, code)
    check, joined = joins.tell_after(ctx.session, ctx.person, [held.id],
                                     lambda: checks.set_check_active(ctx.session, ctx.person, held, active))
    return checks.check_out(check, joined)


def set_node_active(ctx: InProject, node_id: int, active: bool) -> NodeOut:
    """Deactivate the node or reactivate it, and answer the node as it is after it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_node_active")
    held = tree.held_node(ctx.session, node_id)
    node, joined = joins.tell_after(ctx.session, ctx.person, held,
                                    lambda: tree.set_node_active(ctx.session, ctx.person, held, active))
    return tree.node_out(ctx.session, node).model_copy(update={"joined": joined})


def _accept(ctx: InProject, ids: list[int], now: datetime | None, texts: dict[int, CheckCreate] | None = None) -> DraftsAccepted:
    """Accept the person's drafts and tell each holder once for the whole act."""
    at = now or utcnow()
    waiting = drafts.own_drafts(ctx.session, ctx.person, ids)
    ticket_ids = _related_ticket_ids(ctx, (texts or {}).values())
    made = drafts.accept(ctx.session, ctx.person, waiting, at, texts, ticket_ids)
    joined = joins.tell_new(ctx.session, ctx.person, [check.id for check in made], at)
    return DraftsAccepted(checks=[checks.check_out(check) for check in made], joined=joined)


def accept_drafts(ctx: InProject, data: DraftIds, *, now: datetime | None = None) -> DraftsAccepted:
    """Accept the person's waiting drafts, whole or not at all."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "accept_drafts")
    return _accept(ctx, data.ids, now)


def edit_and_accept_draft(ctx: InProject, draft_id: int, data: CheckCreate, *, now: datetime | None = None) -> DraftsAccepted:
    """Accept one waiting draft with this text, which may move it to another place."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "edit_and_accept_draft")
    return _accept(ctx, [draft_id], now, {draft_id: data})
