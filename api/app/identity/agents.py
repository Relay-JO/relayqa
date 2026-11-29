"""The agents engine: a human's agents, and the agent token each one talks to the tool with.

An agent is a person of the kind "agent", tied for good to the human who created it. It holds one agent token at a
time: issuing a new one revokes the active one first, and only the token's SHA-256 is stored, so the token is known
when it is issued and never again. Time is passed in (`now`), never read here, so a test moves it without waiting.
"""
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.identity.models import Account, AgentToken, Person
from app.identity.people import clean_name
from app.infrastructure.catalog import AGENT_TOKEN_START
from app.infrastructure.credentials import token_hash

# What every agent token starts with, so a token found in a file or a log is known for what it is.
TOKEN_PREFIX = AGENT_TOKEN_START
# A use writes `last_used_at` only when the last write is this old: one write a minute, not one a request.
TOKEN_USE_WRITTEN_AFTER = timedelta(minutes=1)


def _free_name(session: Session, owner_id: int, name: str, agent_id: int | None) -> str:
    """Return the name trimmed, once no other agent of the owner carries it, whatever its letter case and spaces.

    The names are compared lowered, each run of spaces read as one. Another owner's agents never count: the tool
    names an agent with its owner. A retired one never counts either: a retired agent's mark tells it apart.

    Raises:
        DomainError: AGENT_NAME_TAKEN by an agent other than `agent_id`.
    """
    cleaned = clean_name(name)
    spaced = func.lower(func.regexp_replace(Person.name, r"\s+", " ", "g"))
    taken = select(Person.id).where(Person.owner_id == owner_id, Person.retired_at.is_(None),
                                    spaced == " ".join(cleaned.split()).lower())
    if agent_id is not None:
        taken = taken.where(Person.id != agent_id)
    if session.scalar(taken.limit(1)) is not None:
        raise DomainError("AGENT_NAME_TAKEN", name=cleaned)
    return cleaned


def create_agent(session: Session, owner: Person, name: str, now: datetime) -> Person:
    """Create an agent owned by a human, with no token yet.

    Raises:
        DomainError: AGENT_CANNOT_CREATE_AGENT when the one who asks is an agent.
    """
    if owner.kind != "human":
        raise DomainError("AGENT_CANNOT_CREATE_AGENT")
    agent = Person(key=f"agent-{secrets.token_hex(4)}", name=_free_name(session, owner.id, name, None), kind="agent",
                   owner_id=owner.id, created_at=now)
    session.add(agent)
    session.flush()
    return agent


def held_agent(session: Session, agent_id: int) -> Person:
    """Return the agent, held for this transaction.

    The row is locked, so two tokens issued at the same moment follow each other instead of both becoming the active
    one. Every path that names an agent by its id takes it here.

    Raises:
        DomainError: AGENT_NOT_FOUND for an id that is no agent's.
    """
    # Serialize agent changes without blocking timeline foreign keys while retirement waits for project locks.
    agent = session.get(Person, agent_id, with_for_update={"key_share": True})
    if agent is None or agent.kind != "agent":
        raise DomainError("AGENT_NOT_FOUND", agent_id=agent_id)
    return agent


def agent_of(session: Session, caller: Person, agent_id: int, *, any_owner: bool = False) -> Person:
    """Return the agent, held, for its owner, or for anyone when `any_owner` (the caller's right, passed as a value).

    Raises:
        DomainError: AGENT_NOT_YOURS for another human's agent, when `any_owner` is false.
    """
    agent = held_agent(session, agent_id)
    if agent.owner_id != caller.id and not any_owner:
        raise DomainError("AGENT_NOT_YOURS")
    return agent


def own_agent(session: Session, owner: Person, agent_id: int) -> Person:
    """Return the agent, for its owner alone, held for this transaction.

    Raises:
        DomainError: AGENT_RETIRED for a retired agent.
    """
    agent = agent_of(session, owner, agent_id)
    if agent.retired_at is not None:
        raise DomainError("AGENT_RETIRED", name=agent.name)
    return agent


def rename_agent(session: Session, agent: Person, name: str) -> None:
    """Change the agent's name, the whole of its profile."""
    agent.name = _free_name(session, agent.owner_id, name, agent.id)


def create_token(session: Session, agent: Person, now: datetime) -> tuple[str, bool]:
    """Issue the agent a new token, revoking the active one first, and return it with whether one was revoked.

    The token is 32 random bytes after the prefix. The row keeps its hash and its last 4 characters, so the token is
    known here and never again.
    """
    revoked = revoke_token(session, agent, now)
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    session.add(AgentToken(agent_id=agent.id, token_hash=token_hash(token), ending=token[-4:], created_at=now))
    session.flush()
    return token, revoked


def revoke_token(session: Session, agent: Person, now: datetime) -> bool:
    """Revoke the agent's active token, at once, and return whether it held one."""
    revoked = session.execute(update(AgentToken)
                              .where(AgentToken.agent_id == agent.id, AgentToken.revoked_at.is_(None))
                              .values(revoked_at=now))
    return bool(revoked.rowcount)


def mark_retired(session: Session, agent: Person, now: datetime) -> None:
    """Mark the agent retired at `now`, keeping its place among the agents of the same name its owner retired that day.

    The place (`retired_seq`) is the count of those already retired the same UTC day, so their marks differ.
    """
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    spaced = func.lower(func.regexp_replace(Person.name, r"\s+", " ", "g"))
    agent.retired_seq = session.scalar(select(func.count()).where(
        Person.owner_id == agent.owner_id, Person.retired_at >= day, Person.retired_at < day + timedelta(days=1),
        spaced == " ".join(agent.name.split()).lower()))
    agent.retired_at = now


def agent_of_token(session: Session, token: str, now: datetime) -> tuple[Person, str] | None:
    """Return the agent a token belongs to with its owner's UI language, or None for a token the tool refuses.

    The token is found by its hash, through the index, and never compared as text. It is refused when it is unknown or
    revoked, and when the account of the agent's owner is suspended: a suspended human's agents stop with them. A use
    is written at most once a minute. The owner's language is read in the same query: the agent speaks it when its
    client names none.
    """
    found = session.execute(
        select(AgentToken, Person, Account.lang).join(Person, Person.id == AgentToken.agent_id)
        .join(Account, Account.person_id == Person.owner_id)
        .where(AgentToken.token_hash == token_hash(token), AgentToken.revoked_at.is_(None),
               Account.suspended_at.is_(None))).first()
    if found is None:
        return None
    used, agent, owner_lang = found
    if used.last_used_at is None or now - used.last_used_at >= TOKEN_USE_WRITTEN_AFTER:
        used.last_used_at = now
    return agent, owner_lang


def refused_token(session: Session, token: str) -> tuple[int | None, str]:
    """Return what the security log says of a refused token: the agent it belonged to, if any, and why it was refused.

    The reason is for the log alone: the one who sent the token gets one answer for every reason. A token that is
    known and not revoked was refused for its agent's owner: their account is suspended, or they have none.
    """
    found = session.execute(select(AgentToken.agent_id, AgentToken.revoked_at)
                            .where(AgentToken.token_hash == token_hash(token))).first()
    if found is None:
        return None, "unknown"
    return found.agent_id, "revoked" if found.revoked_at is not None else "owner_not_active"


def set_drafts(session: Session, agent: Person, on: bool) -> None:
    """Set whether this agent's new checks wait as drafts, without changing drafts already waiting."""
    agent.drafts_on = on
    session.flush()
