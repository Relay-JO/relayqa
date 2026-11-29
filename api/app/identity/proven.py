"""Who a request is: the proven person an entry hands to a command, and how a session or an agent token proves one.

A command that needs to know who asks takes the proven person, and takes no cookie and no token itself. The session
and the token are read here, once.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.identity import accounts as accounts_engine
from app.identity import agents as agents_engine
from app.identity.models import Person
from app.infrastructure import permissions, security_log
from app.infrastructure.credentials import token_hash
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.sessions import across_projects, outside_projects


@dataclass(frozen=True)
class ProvenPerson:
    """Who a request is, as its entry proved it; only `person_of_session` and `agent_of_token` make one for an entry.

    A command that needs to know who asks takes it, and takes no cookie and no token itself.
    """
    person_id: int
    session_id: str | None  # the id of the session that proved a human, never its cookie's value; None for an agent
    ip: str | None  # the address the request came from, for the security log
    lang: str  # the language to answer in, "en" or "ar": the request's, or an agent's owner's when it names none


def person_of_session(token: str | None, *, ip: str | None, lang: str, now: datetime | None = None,
                      renew: bool = True) -> ProvenPerson:
    """Return the proven person a session's token belongs to, and renew the session when it is due.

    `ip` and `lang` are what the entry read from the request; they have no default, so an entry cannot forget them.
    `renew=False` is for the request that polls (the bell): it proves the person and leaves the session as it is.
    """
    with outside_projects() as session:
        account = accounts_engine.account_of(session, token, now or utcnow(), renew=renew)
        return ProvenPerson(account.person_id, token_hash(token), ip, lang)


def agent_of_token(token: str, *, ip: str | None, lang: str | None, now: datetime | None = None) -> ProvenPerson:
    """Return the proven person an agent token belongs to, and note the token's use.

    `lang` is the language the client asked for; None when it asked none, and the agent then speaks its owner's.
    A refused token is recorded in the security log before it is answered, in a transaction of its own, with the agent
    it belonged to when the tool knows the token. The token itself is never written anywhere.

    Raises:
        DomainError: TOKEN_INVALID, one answer for an unknown token, a revoked one, a malformed one, and one whose
            agent's owner is suspended.
    """
    now = now or utcnow()
    with outside_projects() as session:
        found = agents_engine.agent_of_token(session, token, now)
        if found is not None:
            agent, owner_lang = found
            return ProvenPerson(agent.id, None, ip, lang or owner_lang)
        agent_id, reason = agents_engine.refused_token(session, token)
        security_log.record(session, "token_refused", done_by=agent_id, ip=ip, detail=reason, at=now)
    raise DomainError("TOKEN_INVALID")


def bearer_token(header: str | None) -> str | None:
    """Return the agent token a request's credentials header carries as `Bearer <token>`, or None when it carries none.

    Each entry reads the header and hands its value here, so REST refuses and MCP proves a token from the same reading.
    A header of another scheme is not an agent token: a proxy in front of the tool may add its own (Basic). A Bearer
    header with nothing after it gives the empty text, a token the tool refuses.
    """
    scheme, _, token = (header or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else None


@contextmanager
def signed_in(proven: ProvenPerson, command: str, *, across: bool = False,
              snapshot: bool = False) -> Iterator[tuple[Session, Person]]:
    """Open a command's own session outside a project for a proven person, and ask whether they may run the command.

    `across` opens the session that sees every project, for a command that reads or writes project tables on behalf of
    the person (their invitations, an owner grant they answer, their agents, their projects). The person is read again
    here: a proven person whose row is gone or inactive is answered as no person. Whether the session that proved them
    is renewed is the entry's, never this function's. `snapshot` is `across_projects`'.

    Raises:
        DomainError: SIGN_IN_REQUIRED.
    """
    with (across_projects(snapshot=snapshot) if across else outside_projects()) as session:
        person = session.get(Person, proven.person_id)
        if person is None or not person.is_active:
            raise DomainError("SIGN_IN_REQUIRED")
        permissions.require(person, permissions.NO_ROLES, command)
        yield session, person
