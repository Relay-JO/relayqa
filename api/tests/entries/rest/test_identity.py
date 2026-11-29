"""The REST entry's session proof, open routes, agent tokens and request origins."""
import pytest
from fastapi.dependencies.models import Dependant
from fastapi.testclient import TestClient

from app.projects import commands as commands_projects
from tests.build import PASSWORD, PNG, Build
from tests.entries.conftest import OWNER, served_routes
from tests.entries.mcp_door.conftest import call_tool
from app.admin import commands as commands_admin
from app.workflows import accounts as workflows_accounts
from tests.account_snapshot import accounts_admin, accounts_admin_snapshot, accounts_admin_token, database_template


def bearer(token: str) -> dict:
    """Return the headers of a request carrying the agent token alone."""
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def rest_agent(build):
    """Issue a token to the admin's agent, a developer of the test project."""
    admin = build.admin()
    me = workflows_accounts.me(admin)
    build.person(me.key, "developer")
    agent = build.agent(me.key, "developer", name="Claude")
    return admin, build.token(agent)


@pytest.fixture
def rest_admin_agent_token(accounts_admin):
    """Issue a real token to an agent owned by the admin of this test's copy."""
    build = Build("alpha")
    key = workflows_accounts.me(accounts_admin).key
    return build.token(build.agent(key, name="Claude"))
# A header that names the person, as one once did. It is spelled here alone: this file proves it is refused.

# The header that named the person once. It is spelled here alone: this file proves it is refused.
WRITTEN_NAME = "X-QA-Done-By"

# The routes a request with no identity reaches (method, path): the first run, the sign-in, Docker's health check, the
# UI's own files, and FastAPI's description of the API. A closed list: a route that needs no sign-in joins it here. The two routes of an
# invitation link, reading it and creating an account from it, are in it.
OPEN_ROUTES = {
    ("GET", "/api/first-run"), ("POST", "/api/first-run/admin"),
    ("POST", "/api/sign-in"),
    ("GET", "/api/invitations/{link}"), ("POST", "/api/invitations/{link}/account"),
    # open sign-up (refused while the setting is off), the request for a reset link, and the page a
    # reset link opens with the password it sets
    ("POST", "/api/sign-up"), ("POST", "/api/reset-requests"),
    ("GET", "/api/reset-links/{link}"), ("POST", "/api/reset-links/{link}"),
    # the admin's sign-up link, read and used by a person with no account
    ("GET", "/api/sign-up-links/{link}"), ("POST", "/api/sign-up-links/{link}"),
    # the link that confirms a new email
    ("POST", "/api/email-confirmations/{link}"),
    # the link that turns a person's notifications email off, and on again
    ("POST", "/api/email-off/{link}"), ("POST", "/api/email-off/{link}/on"),
    ("GET", "/api/health"),
    ("GET", "/{path:path}"), ("GET", "/assets"),
    ("GET", "/openapi.json"), ("GET", "/docs"), ("GET", "/docs/oauth2-redirect"), ("GET", "/redoc"),
}
ANOTHER_SITE = "https://another-site.example"
THE_TOOL = "http://testserver"  # the origin of the TestClient's own requests


def _refusal(r) -> tuple[int, str]:
    return r.status_code, r.json()["code"]


@pytest.fixture
def app_with_ui(tmp_path, monkeypatch):
    """Return the app as the image serves it: with the UI's files, from a built UI folder made for the test."""
    from app import main

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setattr(main, "WEB_DIST_DIR", tmp_path)
    return main.create_app(serve_web=True)


def test_only_the_listed_routes_are_open(app_with_ui, database):
    served = sorted(set(served_routes(app_with_ui)))
    assert len(served) > 50, "the guard found almost no routes: it read the wrong thing"
    assert not OPEN_ROUTES - set(served), f"open routes the app no longer serves: {OPEN_ROUTES - set(served)}"
    failures = []
    with TestClient(app_with_ui) as anonymous:
        for method, path in served:
            r = anonymous.request(method, _fill(path))
            if (method, path) in OPEN_ROUTES:
                if r.status_code == 401:
                    failures.append(f"{method} {path} is open and answers 401")
            elif r.status_code != 401 or r.json()["code"] != "SIGN_IN_REQUIRED":
                failures.append(f"{method} {path}: 401 SIGN_IN_REQUIRED expected, got {r.status_code}: {r.text[:200]}")
        assert anonymous.get("/api/health").json()["status"] == "ok"
    assert failures == [], "a route answers a request with no identity:\n" + "\n".join(failures)


OFFICE = "203.0.113.5"  # an office's one internet address, behind a trusted proxy


@pytest.fixture
def small_address_limit(monkeypatch):
    """Set the request limit of an address at 2 a minute, behind a trusted proxy."""
    from app.infrastructure import request_limit

    monkeypatch.setattr(request_limit, "ADDRESS_LIMIT", 2)
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")


# Every /api route counts a request that proves no one, and no UI file nor the page shell does. Mutations: drop
# `limit_by_address` from an open router, and its routes answer; count every path (an app-wide dependency), and the UI's
# answer 429; remove the trusted-proxy condition, and the twin below goes red.
def test_every_api_route_counts_a_request_that_proves_no_one_and_no_ui_file_does(app_with_ui, database,
                                                                                 small_address_limit, monkeypatch,
                                                                                 tmp_path):
    from app.infrastructure import request_limit

    monkeypatch.setattr(request_limit, "ADDRESS_LIMIT", 1)
    (tmp_path / "assets" / "app.js").write_text("", encoding="utf-8")
    served = sorted(set(served_routes(app_with_ui)) - {("GET", "/mcp"), ("POST", "/mcp"), ("DELETE", "/mcp")})
    assert len(served) > 50, "the walk found almost no routes: it read the wrong thing"
    failures = []
    with TestClient(app_with_ui, headers={"X-Forwarded-For": OFFICE}) as anonymous:
        assert anonymous.get("/api/me").status_code == 401  # the address's one request of the minute
        for method, path in served:
            counted = path.startswith("/api/")
            status = anonymous.request(method, _fill(path)).status_code
            if counted != (status == 429):
                failures.append(f"{method} {path}: {status}, {'counted' if counted else 'never counted'} expected")
        for ui in ("/assets/app.js", "/", "/p/alpha/rounds"):
            if anonymous.get(ui).status_code != 200:
                failures.append(f"GET {ui} is the UI's and is refused")
    assert failures == [], "\n".join(failures)


def test_without_a_trusted_proxy_no_address_is_counted(client, small_address_limit, monkeypatch):
    monkeypatch.delenv("RELAYQA_TRUSTED_PROXY")
    statuses = [client.get("/api/me", headers={"X-Forwarded-For": OFFICE}).status_code for _ in range(3)]
    assert statuses == [401, 401, 401]


# Mutation: count a request `_prove` accepts on its address; the person is refused, and this goes red.
def test_a_signed_in_person_is_never_counted_at_a_spent_address(client, small_address_limit):
    behind = {"X-Forwarded-For": OFFICE}
    statuses = [client.get("/api/me", headers=behind).status_code for _ in range(3)]
    assert statuses == [401, 401, 429]
    assert client.get("/api/me", headers={**dict(OWNER), **behind}).status_code == 200


# A proof that ran out of time says nothing of who the request is. Mutation: count every refusal of the proof in
# `RequestLimit.by_refused_proof`; the third answer is 429, and this goes red.
def test_a_busy_proof_stays_busy_and_counts_nothing(client, small_address_limit, monkeypatch):
    from app import deps
    from app.infrastructure.errors import DomainError

    def busy(*_args, **_kwargs):
        raise DomainError("SERVER_BUSY")

    monkeypatch.setattr(deps, "person_of_session", busy)
    statuses = [client.get("/api/me", headers={**dict(OWNER), "X-Forwarded-For": OFFICE}).status_code
                for _ in range(3)]
    assert statuses == [503, 503, 503]


def test_a_refused_cookie_counts_on_its_address_and_past_the_limit_says_when_to_try_again(client,
                                                                                         small_address_limit):
    wrong = {"X-Forwarded-For": OFFICE, "Cookie": "qa_session=wrong"}
    answers = [client.get("/api/me", headers=wrong) for _ in range(3)]
    assert [answer.status_code for answer in answers] == [401, 401, 429]
    assert answers[2].json()["code"] == "REQUEST_LIMIT_REACHED"
    assert answers[2].headers["retry-after"] == "60"
    assert answers[2].json()["message"] == "Too many requests. Try again in 60 seconds"


def _fill(path: str) -> str:
    """Return the path with a value in each of its parameters: the identity is asked before they are read."""
    parts = []
    for part in path.split("/"):
        parts.append("alpha" if part == "{slug}" else "somewhere" if part == "{path:path}" else
                     "1" if part.startswith("{") else part)
    return "/".join(parts)


@pytest.mark.parametrize("method, path, body, status", [
    ("GET", "/api/p/alpha/round", None, 200),
    ("POST", "/api/p/alpha/nodes", {"title": "Section", "code_prefix": "DOR"}, 201),
    ("GET", "/api/projects", None, 200),
])
def test_a_written_name_is_not_an_identity(project, client, method, path, body, status):
    response = client.request(method, path, json=body, headers={WRITTEN_NAME: "owner"})
    assert _refusal(response) == (401, "SIGN_IN_REQUIRED"), response.text
    assert client.request(method, path, json=body, headers=OWNER).status_code == status


def _path_params(dependant: Dependant) -> list:
    """Return the path parameters of a route's dependant and of every dependency under it (the project's slug)."""
    return [*dependant.path_params, *(p for sub in dependant.dependencies for p in _path_params(sub))]


def _api_routes(app) -> list[tuple[str, str]]:
    """Return every method and path served under /api/, with path parameters filled by their type."""
    routes = []
    for route in app.routes:
        contexts = route.effective_route_contexts() if hasattr(route, "effective_route_contexts") else [route]
        for context in contexts:
            if not isinstance(getattr(context, "dependant", None), Dependant) or not context.path.startswith("/api/"):
                continue
            filled = {param.name: 1 if param.field_info.annotation is int else "x"
                      for param in _path_params(context.dependant)}
            routes.extend((method, context.path.format(**filled)) for method in sorted(context.methods))
    return routes


def _refused_on_every_route(client, token) -> list[str]:
    """Send the token to every route under /api/, and return the routes that did not answer AGENT_USES_MCP."""
    routes = _api_routes(client.app)
    assert len(routes) >= 100, f"the guard read {len(routes)} routes: it read the wrong thing"
    assert {("POST", "/api/sign-in"), ("GET", "/api/health")} <= set(routes), "the open routes are missing"
    failures = []
    for method, path in routes:
        r = client.request(method, path, json={} if method != "GET" else None, headers=bearer(token))
        if r.status_code != 403 or r.json().get("code") != "AGENT_USES_MCP":
            failures.append(f"{method} {path}: {r.status_code} {r.text[:120]}")
    return failures


def test_rest_refuses_an_agent_token_on_every_route(client, rest_agent):
    # Mutation: drop `dependencies=[Depends(no_agent_token)]` from `create_app` and refuse the token as `_prove`'s first
    # line; an open route (/api/sign-in) then answers its own refusal, and this goes red.
    admin, token = rest_agent
    before = commands_admin.admin_security_log(admin).events
    failures = _refused_on_every_route(client, token)
    assert failures == [], "a route took an agent token:\n" + "\n".join(failures)
    # The walk must refuse every request before it processes the token or records a security event.
    assert commands_admin.admin_security_log(admin).events == before
    [agent] = commands_projects.my_agents(admin)
    assert agent.last_used_at is None
    # the twin: the same token through MCP, the agent's section, is answered
    answer = call_tool(bearer(token), "my_tasks")
    assert not answer.is_error, answer.content


def test_a_token_with_a_cookie_is_still_an_agent(client, accounts_admin_token, rest_admin_agent_token):
    # Mutation: refuse only a token with no cookie in `no_agent_token`; the owner's cookie then carries the token
    # through, and this goes red. The client holds the owner's session.
    cookie = {"Cookie": f"qa_session={accounts_admin_token}"}
    refused = client.get("/api/me", headers={**cookie, **bearer(rest_admin_agent_token)})
    assert (refused.status_code, refused.json().get("code")) == (403, "AGENT_USES_MCP"), refused.text
    assert client.get("/api/me", headers=cookie).status_code == 200  # the twin: the cookie alone


def test_a_refused_rest_call_writes_no_security_event(client, accounts_admin, rest_admin_agent_token):
    admin = accounts_admin
    token = rest_admin_agent_token
    before = commands_admin.admin_security_log(admin).events
    assert before[0].event_type == "token_issued"
    refused = client.get("/api/me", headers=bearer(token))
    assert _refusal(refused) == (403, "AGENT_USES_MCP"), refused.text
    assert commands_admin.admin_security_log(admin).events == before
    [agent] = commands_projects.my_agents(admin)
    assert agent.last_used_at is None
    # The same token through MCP is proved and its use is recorded.
    assert not call_tool(bearer(token), "my_tasks").is_error
    [agent] = commands_projects.my_agents(admin)
    assert agent.last_used_at is not None


@pytest.mark.parametrize("method, path, body, files, origin, status", [
    ("POST", "/api/p/alpha/nodes", {"title": "Section", "code_prefix": "DOR"}, None, ANOTHER_SITE, 201),
    # A plain form can post a file across sites, so the upload must check the origin too.
    ("POST", "/api/p/alpha/attachments", None, {"file": ("shot.png", PNG, "image/png")}, ANOTHER_SITE, 201),
    ("POST", "/api/p/alpha/nodes", {"title": "Section", "code_prefix": "DOR"}, None, "null", 201),
    # A link on another site must not choose the project a person's next sign-in lands on.
    ("PUT", "/api/me/last-project", {"slug": "alpha"}, None, ANOTHER_SITE, 204),
], ids=["node", "form-upload", "sandboxed-frame", "last-project"])
def test_a_cookie_write_from_another_origin_is_refused(project, client, method, path, body, files, origin, status):
    response = client.request(method, path, json=body, files=files, headers={**OWNER, "Origin": origin})
    assert _refusal(response) == (403, "ORIGIN_MISMATCH"), response.text
    twin = client.request(method, path, json=body, files=files, headers={**OWNER, "Origin": THE_TOOL})
    assert twin.status_code == status, twin.text


def test_a_cookie_password_change_from_another_origin_is_refused(client, accounts_admin_token):
    headers = {"Cookie": f"qa_session={accounts_admin_token}"}
    body = {"current_password": PASSWORD, "new_password": "a new password"}
    refused = client.put("/api/me/password", json=body, headers={**headers, "Origin": ANOTHER_SITE})
    assert _refusal(refused) == (403, "ORIGIN_MISMATCH"), refused.text
    assert client.put("/api/me/password", json=body, headers={**headers, "Origin": THE_TOOL}).status_code == 204


def test_a_cookie_read_from_another_origin_succeeds(project, client):
    response = client.get(f"/api/p/{project}/round", headers={**OWNER, "Origin": ANOTHER_SITE})
    assert response.status_code == 200, response.text


def test_a_cookie_write_from_the_tools_own_origin_succeeds(project, client):
    response = client.post(f"/api/p/{project}/nodes", json={"title": "Section", "code_prefix": "DOR"},
                           headers={**OWNER, "Origin": THE_TOOL})
    assert response.status_code == 201, response.text
