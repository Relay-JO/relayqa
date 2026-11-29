"""The members' page: each member with their roles and what they hold."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.identity.models import Account, AccountSession, AgentToken, Person
from app.infrastructure.catalog import OWNER_ROLE
from app.rounds.models import Round, RoundProgress
from app.checks.models import Node
from app.views.shapes import MemberHolds, MemberOut
from app.projects import memberships
from app.identity.people import display_name
from app.tickets.ball import tickets_held_by
from app.rounds.progress import round_counts_place


def held_by_members(session: Session, person_ids: list[int]) -> dict[int, MemberHolds]:
    """Return {person id: what they hold} in the session's project.

    The open tickets they hold (`ball.tickets_held_by`: a fix, a question, a retest), and the checks of the running
    rounds in their queue that wait for a result. Four queries, none for no one, three when no round runs.
    """
    if not person_ids:
        return {}
    out: dict[int, MemberHolds] = {
        person_id: MemberHolds(tickets=codes) for person_id, codes in tickets_held_by(session, person_ids).items()}
    rounds = list(session.scalars(select(Round.id).where(Round.status == "running")))
    if not rounds:
        return out
    for holder, waiting in session.execute(
            select(RoundProgress.holder_id, func.sum(RoundProgress.waiting)).join(Node, Node.id == RoundProgress.node_id)
            .where(RoundProgress.round_id.in_(rounds), RoundProgress.holder_id.in_(person_ids), round_counts_place("running", Node))
            .group_by(RoundProgress.holder_id)):
        if waiting:
            out.setdefault(holder, MemberHolds()).checks += waiting
    return out


def member_rows(session: Session, caller: Person, roles: frozenset[str], lang: str) -> list[MemberOut]:
    """Return the session's project's members with their roles: each human by person id, then their agents.

    Each row carries what the caller (with these roles) may do about the member, and the work the member can be assigned.

    Seven to eight queries however many members: `memberships.members` reads them, then their emails, the last use of each human's
    sessions and the last use of each agent's tokens, then what they hold (`held_by_members`: three to four).
    """
    people = memberships.members(session)
    ids = [person.id for person, _, _ in people]
    rows = session.execute(select(Account.person_id, Account.email, Account.suspended_at, Account.last_active_at)
                           .where(Account.person_id.in_(ids))).all()
    accounts = {person_id: (email, suspended_at) for person_id, email, suspended_at, _ in rows}
    # the account keeps the last use of the sessions the daily job deleted; the sessions that remain may be newer
    seen = {person_id: used for person_id, _, _, used in rows if used is not None}
    for person_id, used in session.execute(
            select(Account.person_id, func.max(AccountSession.last_used_at))
            .join(AccountSession, AccountSession.account_id == Account.id).where(Account.person_id.in_(ids))
            .group_by(Account.person_id)):
        seen[person_id] = max(seen.get(person_id, used), used)
    seen |= dict(session.execute(select(AgentToken.agent_id, func.max(AgentToken.last_used_at))
                                 .where(AgentToken.agent_id.in_(ids)).group_by(AgentToken.agent_id)).all())
    held = held_by_members(session, ids)
    # the owners the project keeps: `require_another_owner` counts the active ones, so a suspended owner is none
    owners = sum(OWNER_ROLE in member_roles and accounts.get(person.id, (None, None))[1] is None for person, member_roles, _ in people)
    members = []
    for person, member_roles, away_since in people:
        email, suspended_at = accounts.get(person.id, (None, None))
        members.append(MemberOut(
            id=person.id, name=display_name(person, lang), email=email, kind=person.kind, owner_id=person.owner_id,
            roles=member_roles, last_active_at=seen.get(person.id), suspended=suspended_at is not None,
            away_since=away_since, holds=held.get(person.id, MemberHolds()),
            allowed_actions=memberships.member_actions(caller, roles, person, member_roles, away_since is not None, owners),
            assignable_to=[] if suspended_at is not None else memberships.assignable_to(person, member_roles)))
    return sorted(members, key=lambda member: (member.owner_id or member.id, member.kind != "human", member.id))
