"""The members engine of a human's own agents: adding one to a project, and ending its membership.

An agent holds the tester and developer roles alone, and none its owner lacks in the project (`memberships`). Time is
passed in (`now`), never read here.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.identity.models import Person
from app.identity import agents as agents_engine
from app.projects import memberships


def add_agent(session: Session, project_id: int, owner: Person, agent_id: int, roles: list[str],
              now: datetime) -> Person:
    """Make the human's own agent a member with these roles, which must be roles the human holds; return the agent.

    The roles replace the ones the agent held in the project.
    """
    agent = agents_engine.own_agent(session, owner, agent_id)
    named = memberships.clean_roles(roles, allow_owner=True)
    memberships.require_agent_roles(session, project_id, agent, named)
    if memberships.roles_of(session, project_id, agent.id):
        memberships.set_roles(session, project_id, agent.id, named, now)
    else:
        memberships.add_member(session, project_id, agent.id, named, now)
    return agent


def remove_agent(session: Session, project_id: int, agent_id: int, may_remove_any: bool, caller: Person,
                 now: datetime) -> Person:
    """End an agent's membership: its owner's call, or any owner of the project's when `may_remove_any`."""
    agent = agents_engine.agent_of(session, caller, agent_id, any_owner=may_remove_any)
    memberships.member_person(session, project_id, agent.id)
    memberships.set_roles(session, project_id, agent.id, [], now)
    return agent
