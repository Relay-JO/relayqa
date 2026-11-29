"""A human's agents as the projects see them: the agents with their tokens and projects, and retiring one."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.identity.models import AgentToken, Person
from app.projects.models import Membership, Project
from app.projects.shapes import AgentOut
from app.projects import memberships
from app.identity.agents import mark_retired, revoke_token
from app.identity.people import display_name


def retire_agent(session: Session, agent: Person, now: datetime) -> tuple[bool, list[str]]:
    """Retire the agent for good: revoke its token, end its memberships, and mark it; return what it left.

    Return whether a token was revoked, and the slugs of the projects it was a member of. Its place among the agents
    of the same name its owner retired the same UTC day is kept, so their marks differ. Nothing is given back: what
    the agent took is its owner's already (`work.worker_id`). The session must see every project.
    """
    revoked = revoke_token(session, agent, now)
    left = [project.slug for project, _ in memberships.end_all_memberships(session, agent, now)]
    mark_retired(session, agent, now)
    return revoked, left


def agents_of(session: Session, owner: Person, lang: str, agent_id: int | None = None) -> list[AgentOut]:
    """Return the owner's active agents, oldest first, each with the state of its token and the projects it is a member of.

    Two queries however many agents and tokens: the tokens are summed up in SQL. The session must see every project,
    since an agent's memberships span them.

    Args:
        agent_id: narrows the answer to this one agent.
    """
    active = AgentToken.revoked_at.is_(None)
    query = (select(Person, func.max(AgentToken.created_at).filter(active), func.max(AgentToken.ending).filter(active),
                    func.max(AgentToken.revoked_at), func.max(AgentToken.last_used_at))
             .outerjoin(AgentToken, AgentToken.agent_id == Person.id)
             .where(Person.owner_id == owner.id, Person.retired_at.is_(None)).group_by(Person.id).order_by(Person.id))
    if agent_id is not None:
        query = query.where(Person.id == agent_id)
    rows = session.execute(query).all()
    projects: dict[int, list[str]] = {}
    for person_id, name in session.execute(
            select(Membership.person_id, Project.name).join(Project, Project.id == Membership.project_id)
            .where(Membership.person_id.in_([agent.id for agent, *_ in rows]), Membership.removed_at.is_(None),
                   Project.is_active.is_(True)).order_by(Project.name, Project.id)):
        projects.setdefault(person_id, []).append(name)
    return [AgentOut(id=agent.id, name=agent.name, drafts_on=agent.drafts_on, display_name=display_name(agent, lang), token_issued_at=issued_at,
                     token_ending=ending, token_revoked_at=revoked_at, last_used_at=last_used_at,
                     projects=projects.get(agent.id, []))
            for agent, issued_at, ending, revoked_at, last_used_at in rows]
