"""Adapt FastAPI to the commands: who a request is, and the dependencies that open a project's world for it.

Every route outside the closed list of open ones (`OPEN_ROUTES` in `tests/entries/rest/test_identity.py`) asks `who`: the person of
the session's cookie, a human, never a name the request writes. A request with an agent token is refused on every
route, since an agent's door is MCP (`app/mcp_entry.py`). A project's world goes through `ProjectCtx`; its rules (the
scoped session, the membership, the commit) are `app.projects.world.in_project`'s, and this module only reads the url and the
headers. The two functions at the end write and clear the session's cookie; it is read in one place, `_prove`.

**A write proved by the cookie is checked for its origin (CSRF, another site's page making the browser send a request
that carries the person's cookie).** The cookie is `SameSite=Lax`, so a browser leaves it off a cross-site `POST`; behind
that, `who` refuses a cookie write whose `Origin` header names another host than the request's own `Host`
(`ORIGIN_MISMATCH`). The rule is `sessions.from_the_tool`, one for this entry and the MCP door. A `Content-Type` check
would not be enough: a plain HTML form can send `multipart/form-data` across sites, and the upload route takes it. A
write without an `Origin` passes: browsers send one on every cross-site write, and a script outside a browser carries no
person's cookie unless it was given one. In development the UI's server (port 5180) passes `/api` through without
rewriting the `Host` header, so the page's `Origin` and the request's `Host` still name the same `localhost:5180`; a
proxy in front of the tool must keep the `Host` header too.
"""
from collections.abc import Callable, Iterator
from typing import Annotated, TypeVar

import anyio
from fastapi import Depends, Header, Path, Query, Request, Response

from app.infrastructure import config
from app.infrastructure.catalog import TILES_PAGE_MAX
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import parse_lang
from app.infrastructure.sessions import client_address, from_the_tool
from app.projects.world import InProject, in_project
from app.identity.proven import ProvenPerson, bearer_token, person_of_session
from app.infrastructure.shapes import REPEAT_KEY_PATTERN

Slug = Annotated[str, Path(min_length=config.SLUG_MIN, max_length=config.SLUG_MAX)]
# The project the admin narrows the whole log to, by its slug.
ProjectFilter = Annotated[str | None, Query(min_length=config.SLUG_MIN, max_length=config.SLUG_MAX)]


def lang(accept_language: Annotated[str | None, Header(max_length=200)] = None) -> str:
    """Return the request's language, "en" or "ar", from the Accept-Language header.

    The server writes its few texts into project data in this language.
    """
    return parse_lang(accept_language)


Lang = Annotated[str, Depends(lang)]


def no_agent_token(request: Request) -> None:
    """Refuse a REST request that carries an agent token, on every route: an agent's door is MCP.

    A dependency of the whole app (`main.create_app`), so it runs before any route proves a person, the open routes
    included, and no agent token is proved through REST. The Authorization header is read here for REST, and never
    logged.

    Raises:
        DomainError: AGENT_USES_MCP.
    """
    if bearer_token(request.headers.get("authorization")) is not None:
        raise DomainError("AGENT_USES_MCP")


def client_ip(request: Request) -> str | None:
    """Return the address the request came from, for the security log; `sessions.client_address` reads it."""
    return client_address(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)


ClientIp = Annotated[str | None, Depends(client_ip)]


def limit_by_address(request: Request) -> None:
    """Count a request of an open route on its address: it proves no one (the request limit).

    A dependency of each open router and of the health check; a route that proves a person counts in `_prove`.

    Raises:
        DomainError: REQUEST_LIMIT_REACHED, from `RequestLimit.by_address`.
    """
    request.app.state.request_limit.by_address(client_ip(request))

# How many passwords the server checks or hashes at once, and how long a request waits for its turn.
# scrypt takes about 50ms and 16MB a password: 4 hold at most 64MB and 4 of AnyIO's 40 threads. A
# request waiting for a slot holds no thread and no connection, so the other pages answer during a flood.
PASSWORD_SLOTS = 4
PASSWORD_WAIT_SECONDS = 5

T = TypeVar("T")


async def in_password_slot(request: Request, command: Callable[[], T]) -> T:
    """Run a command that checks or hashes a password in one of the server's slots, in a thread of its own.

    The routes that do are `PASSWORD_ROUTES` in `tests/guards/test_architecture.py`.

    Raises:
        DomainError: SERVER_BUSY when no slot frees within PASSWORD_WAIT_SECONDS; whatever `command` raises.
    """
    slots = request.app.state.password_slots
    acquired = False
    with anyio.move_on_after(PASSWORD_WAIT_SECONDS):
        await slots.acquire()
        acquired = True
    if not acquired:
        raise DomainError("SERVER_BUSY")
    try:
        return await anyio.to_thread.run_sync(command)
    finally:
        slots.release()


async def in_a_thread(command: Callable[[], T]) -> T:
    """Call a command in a worker thread from an async route, never on the server's loop.

    An async route is on the server's one loop, which every other request waits for. The routes that need
    no password slot and read their body asynchronously (the upload) call their command here.
    """
    return await anyio.to_thread.run_sync(command)

# Only the closed list of creating writes reads this header.
RepeatKeyHeader = Annotated[str | None, Header(alias="Repeat-Key", pattern=REPEAT_KEY_PATTERN)]

# A page's size, and how many of the newest events come before a page of a log or a report's list (the pager,
# docs/design-system.md § 9.1). The views, the reports and the admin share them.
PageSize = Annotated[int | None, Query(ge=1, le=500)]
Offset = Annotated[int | None, Query(ge=0, le=10**9)]
# The most tiles or checks one request of a place's tiles or checks takes.
TilesLimit = Annotated[int, Query(ge=1, le=TILES_PAGE_MAX)]

SESSION_COOKIE = "qa_session"
# The longest a browser keeps a cookie. The server ends the session (30 days from its last use), not the cookie.
SESSION_COOKIE_MAX_AGE = 400 * 24 * 60 * 60


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    """Give the browser the session's token.

    The cookie is hidden from scripts, sent on same-site requests, and kept to HTTPS when the request came over it. Behind
    a proxy of ours (RELAYQA_TRUSTED_PROXY) the proxy's X-Forwarded-Proto says so, as the proxy ends the HTTPS itself.
    """
    https = request.url.scheme == "https" or (
        config.trusted_proxy() and request.headers.get("x-forwarded-proto", "").split(",")[-1].strip() == "https")
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_COOKIE_MAX_AGE, path="/", httponly=True, samesite="lax",
                        secure=https)


def clear_session_cookie(response: Response) -> None:
    """Tell the browser to forget the session's token."""
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")


# The methods that change nothing: a request of another one is a write, and a write proved by the cookie has its origin
# checked.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def who(request: Request) -> ProvenPerson:
    """Return the proven person a request is: the human of its session's cookie."""
    return _prove(request, renew=True)


def who_quiet(request: Request) -> ProvenPerson:
    """Return the proven person a request is, as `who` does, and leave their session as it is.

    The bell asks every 30 seconds: a request that renewed the session would keep a forgotten tab signed in for ever.
    It raises what `who` raises.
    """
    return _prove(request, renew=False)


def _prove(request: Request, *, renew: bool) -> ProvenPerson:
    """Return who the request is, by the session's cookie; `renew` says whether the session is renewed when due.

    An agent token never gets here: `no_agent_token` refused it first.

    A request with no cookie, or one whose cookie the proof refuses, proves no one and counts on its address; past the
    request limit its answer is the limit's. A proven session counts on nothing.

    Raises:
        DomainError: SIGN_IN_REQUIRED for no cookie, or a session that is unknown, ended or expired; ORIGIN_MISMATCH
            for a write that another site sent.
    """
    ip, limit = client_ip(request), request.app.state.request_limit
    session_token = request.cookies.get(SESSION_COOKIE)
    if not session_token:
        limit.by_address(ip)
        raise DomainError("SIGN_IN_REQUIRED")
    if request.method not in SAFE_METHODS and not from_the_tool(request.headers.get("origin"),
                                                                request.headers.get("host")):
        raise DomainError("ORIGIN_MISMATCH")
    try:
        return person_of_session(session_token, ip=ip, lang=parse_lang(request.headers.get("accept-language")),
                                 renew=renew)
    except DomainError as refused:
        limit.by_refused_proof(ip, refused)
        raise


# The proven person the request is; a route that names it gets it, and a router that lists `who` refuses the rest.
Proven = Annotated[ProvenPerson, Depends(who)]
# The same, for the one route that must not renew the session: the bell's poll.
ProvenQuiet = Annotated[ProvenPerson, Depends(who_quiet)]


def project_world(slug: Slug, proven: Proven) -> Iterator[InProject]:
    """Yield the project's world for a read or a command, as the proven person the request is."""
    with in_project(slug, proven) as ctx:
        yield ctx


# scope="function": the commit happens when the function returns, **before** the response is sent. FastAPI's default
# delays the generator's exit until after sending, so a "done" response arrives before the data is written, and a
# request straight after reads the old state (the commit hook: "start fix" then "ready for retest"
# back to back). Guarded by entries/rest/test_commit_before_response.py.
ProjectCtx = Annotated[InProject, Depends(project_world, scope="function")]
