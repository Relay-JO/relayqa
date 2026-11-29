"""The entry tests' fixtures: the app in one client, and the proof each request sends."""
import os
from collections.abc import Mapping

import pytest
from fastapi.testclient import TestClient
from starlette.routing import Mount

from tests.build import AGENT_KEY, add_person


def served_routes(app):
    """Return every (method, path) the app serves, inside the routers it includes, the mounted folders as a GET."""
    for route in app.routes:
        if isinstance(route, Mount):
            yield "GET", route.path
        elif hasattr(route, "effective_route_contexts"):
            for context in route.effective_route_contexts():
                yield from ((method, context.path) for method in context.methods - {"HEAD"})
        elif route.methods is None:
            # a route with no method list answers every method: the MCP section's, asked the three its transport uses
            yield from ((method, route.path) for method in ("GET", "POST", "DELETE"))
        else:
            yield from ((method, route.path) for method in route.methods - {"HEAD"})

# What proves a test's person: (database url, key) -> the headers a request sends. A proof is kept
# by the database it was made in: a session-scoped fixture builds its database before a test's own, so a proof kept by
# key alone would reach a database that never saw it.
_PROOFS: dict[tuple[str, str], dict[str, str]] = {}


class Identity(Mapping):
    """The headers a test's request proves its person with: a session's cookie for a human, an agent token for the agent.

    A test names its person (`headers=OWNER`, `who=DEV`) and never handles a cookie or a token: the proof is made the
    first time a request sends it, once per test, against that test's database. The agent is the owner's; every other
    key is a human's, unless a test made it an agent's (`build.agent`): a human with an account, added when the tool has
    no person with that key.
    """

    def __init__(self, key: str):
        self.key = key

    def _headers(self) -> dict[str, str]:
        slot = (os.environ.get("RELAYQA_DATABASE_URL", ""), self.key)
        if slot not in _PROOFS:
            _PROOFS[slot] = _agent_token(self.key) if _is_agent(self.key) else _session_cookie(self.key)
        return _PROOFS[slot]

    def sign_in_again(self) -> None:
        """Drop the proof made for this person, so their next request opens a new session: after a suspension."""
        _PROOFS.pop((os.environ.get("RELAYQA_DATABASE_URL", ""), self.key), None)

    def __getitem__(self, name: str) -> str:
        return self._headers()[name]

    def __iter__(self):
        return iter(self._headers())

    def __len__(self) -> int:
        return len(self._headers())

    def __repr__(self) -> str:
        return f"Identity({self.key!r})"


OWNER = Identity("owner")
# the project's developer, a human
DEV = Identity("dev")
# The owner's agent, proved by its agent token: the agent an MCP test names unless it makes its own (`build.agent`).
# REST refuses its token.
AGENT = Identity(AGENT_KEY)
TESTER = Identity("tester")


def _is_agent(key: str) -> bool:
    """Return whether the key is an agent's: the test people's agent, or an agent a test made."""
    from sqlalchemy import select

    from app.infrastructure.sessions import outside_projects
    from app.identity.models import Person

    if key == AGENT_KEY:
        return True
    with outside_projects() as session:
        return session.scalar(select(Person.kind).where(Person.key == key)) == "agent"


def _account_of(key: str):
    """Return the account of the human with this key, made straight in the database when they have none.

    The account's password is no password: a test signs in through its session, never through the sign-in form
    (`test_accounts.py` covers that one).
    """
    from sqlalchemy import select

    from app.infrastructure.sessions import outside_projects
    from app.infrastructure.db import utcnow
    from app.identity.models import Account

    person_id = add_person(key, key)
    with outside_projects() as session:
        account = session.scalar(select(Account).where(Account.person_id == person_id))
        if account is None:
            account = Account(person_id=person_id, email=f"{key}@example.com", password_hash="-", lang="en",
                              created_at=utcnow())
            session.add(account)
            session.flush()
        session.expunge(account)
    return account


def _session_cookie(key: str) -> dict[str, str]:
    """Open a session for the human with this key, and return the Cookie header that carries it."""
    from app.infrastructure.sessions import outside_projects
    from app.infrastructure.db import utcnow
    from app.deps import SESSION_COOKIE
    from app.identity import accounts as accounts_engine

    account = _account_of(key)
    with outside_projects() as session:
        token = accounts_engine.open_session(session, session.merge(account), utcnow())
    return {"Cookie": f"{SESSION_COOKIE}={token}"}


def _agent_token(key: str) -> dict[str, str]:
    """Issue the agent with this key an agent token, and return its Authorization header.

    Its owner gets an account first: the tool refuses the token of an agent whose owner cannot sign in.
    """
    from sqlalchemy import select

    from app.infrastructure.sessions import outside_projects
    from app.infrastructure.db import utcnow
    from app.identity.models import Person
    from app.identity import agents as agents_engine

    add_person(key, key)
    _account_of("owner")
    with outside_projects() as session:
        token, _revoked = agents_engine.create_token(session, session.scalar(select(Person).where(Person.key == key)),
                                                     utcnow())
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def fresh_proofs():
    """Drop the proofs of the databases before this test's: a proof is kept by the database it was made in."""
    _PROOFS.clear()


@pytest.fixture
def client(database, isolated_data_dir, monkeypatch):
    """Start the tool's app for this test in one client, its lifespan run, with this test's database."""
    from app import main
    from app.main import create_app

    assert str(isolated_data_dir) in os.environ["RELAYQA_DATA_DIR"]
    # The message jobs repeat every minute in a thread of the server's: a test calls them itself, and one fired by the
    # clock in a longer test sent its queue or ran its queries inside another command's count.
    monkeypatch.setattr(main, "MESSAGE_SCAN_SECONDS", 24 * 60 * 60)
    with TestClient(create_app(serve_web=False)) as c:
        yield c
