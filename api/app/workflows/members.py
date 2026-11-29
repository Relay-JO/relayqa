"""The workflows of a member act that gives work back, or whose permission reads rounds and tickets.

Change roles, remove a member and leave the project give back what a lost role held: projects refuses, rounds gives
back the parts, tickets gives back the held tickets, projects tells the owners and writes the roles, which
publishes `MembershipChanged`. Set a member away asks the policy with the relation rounds and tickets answer.
Time is passed in (`now`) so a test moves it; an entry leaves it out.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.infrastructure import permissions
from app.infrastructure.catalog import ROLE_CODES
from app.projects.world import InProject
from app.infrastructure.db import utcnow
from app.identity.models import Person
from app.projects.shapes import RolesIn
from app.tickets import lifecycle, ball
from app.rounds import parts
from app.projects import memberships
from app.projects.availability import set_away


def _give_back_queue(ctx: InProject, person: Person, lost: frozenset[str], left: bool, at: datetime) -> None:
    """Give back what the roles in `lost` held, as the person leaves the project or loses those roles.

    Rounds gives back the checks, tickets the held tickets, each with the tool's reason. Their own pools stay as they
    are: the ball gives the owners what waits on a person who is not here. Projects then decides whom the line of what
    came back tells.
    """
    reason = memberships.give_back_reason(left, ctx.lang)
    starters = parts.give_back_all_parts(ctx.session, person, lost, left, reason, at)
    told, tickets = lifecycle.give_back_held_tickets(ctx.session, person, lost, reason, ctx.lang, at)
    memberships.work_returned(ctx.session, ctx.project_id, person, left, told | set(starters), sum(starters.values()),
                              tickets, at)


def _before_leaving(ctx: InProject, person: Person, now: datetime) -> None:
    """Check that the project keeps an owner, then give back what the person holds, before their membership ends.

    What the person holds goes back to its pool first. An agent holds nothing: what it takes is its owner's.
    """
    memberships.require_another_owner(ctx.session, ctx.project_id, person.id)
    # leaving, the person loses every role, so every role that holds work gives back
    _give_back_queue(ctx, person, memberships.roles_that_hold_work(ROLE_CODES), left=True, at=now)


def change_roles(ctx: InProject, member_id: int, data: RolesIn, *, now: datetime | None = None) -> None:
    """Set the roles a member holds, and tell them. An owner's roles are that owner's alone to change.

    The agents of a human who loses a role lose it too, in the same transaction. What the role held goes back to its
    pool, with the reason "lost the role".
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "change_roles")
    now = now or utcnow()
    change = memberships.check_role_change(ctx.session, ctx.project_id, ctx.person, member_id, data.roles)
    lost = memberships.roles_that_hold_work(change.before - frozenset(change.after))
    if lost:  # what the lost role held goes back to its pool, while the person still holds the role
        _give_back_queue(ctx, change.member, lost, left=False, at=now)
    memberships.write_role_change(ctx.session, ctx.project_id, change, ctx.person, ctx.ip, now)


def remove_member(ctx: InProject, member_id: int, *, now: datetime | None = None) -> None:
    """End a member's access at once, with their agents'; what they did stays theirs on every timeline.

    What they held goes back to its pool.
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "remove_member")
    now = now or utcnow()
    member = memberships.member_to_remove(ctx.session, ctx.project_id, ctx.person, member_id)
    _before_leaving(ctx, member, now)
    memberships.write_removal(ctx.session, ctx.project_id, member, ctx.person, ctx.ip, now)


def leave_project(ctx: InProject, *, now: datetime | None = None) -> None:
    """Leave the project by oneself, with one's agents. What they held goes back to its pool."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "leave_project")
    now = now or utcnow()
    _before_leaving(ctx, ctx.person, now)
    memberships.write_leaving(ctx.session, ctx.project_id, ctx.person, ctx.ip, now)


def _their_pool_owner(session: Session, person: Person, member: Person) -> frozenset[str]:
    """Return a person's relation to another member: the owner of a pool with an item in their queue.

    Rounds says whether a running round the person started has a check the member holds; tickets, whether a ticket their
    pool holds is the member's.
    """
    if parts.starter_has_check_held_by(session, person, member) or ball.pool_has_ticket_held_by(session, person, member):
        return frozenset({permissions.THEIR_POOL_OWNER})
    return frozenset()


def set_member_away(ctx: InProject, member_id: int, *, now: datetime | None = None) -> None:
    """Set away a member who left with no warning: their queue opens."""
    roles = ctx.roles_under_lock()
    member = memberships.member_person(ctx.session, ctx.project_id, member_id)
    permissions.require(ctx.person, roles, "set_member_away", _their_pool_owner(ctx.session, ctx.person, member))
    set_away(ctx.session, ctx.project_id, member, ctx.person, now or utcnow())
