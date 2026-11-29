"""The admin's routes: refused to everyone but the admin, and what REST adds to the admin's commands: the cookies."""
import pytest

from app.admin import commands as commands_admin
from app.deps import SESSION_COOKIE
from app.admin.shapes import NameOwnerIn, SuspendIn
from app.workflows import accounts as workflows_accounts
from tests.build import PASSWORD, person_id
from tests.entries.conftest import Identity, served_routes
from tests.entries.mcp_door.conftest import handshake

OMAR = Identity("omar")
NEWCOMER = {"name": "Newcomer", "email": "newcomer@example.com", "password": PASSWORD}

# Every route under /api/admin with a request that is valid in `orphan_world`, in an order each can follow the one
# before: Sara is suspended, an owner is named for her project, she is removed from it, reactivated, and given a link;
# then a sign-up link is made and cancelled.
ADMIN_ROUTES = [
    ("GET", "/api/admin/security-log", None),
    ("GET", "/api/admin/accounts", None),
    ("GET", "/api/admin/accounts/{person_id}/memberships", None),
    ("GET", "/api/admin/projects", None),
    ("GET", "/api/admin/projects/{slug}/owner-candidates", None),
    ("GET", "/api/admin/settings", None),
    ("PUT", "/api/admin/settings", {"open_sign_up": True}),
    ("PUT", "/api/admin/settings/mail-server", {"tool_address": "https://qa.example.com", "host": "smtp.example.com",
                                                "port": 587, "security": "starttls", "sender": "qa@example.com"}),
    ("PUT", "/api/admin/settings/email", {"on": True}),
    ("POST", "/api/admin/settings/test-message", None),
    ("POST", "/api/admin/accounts/{person_id}/suspend", {}),
    ("POST", "/api/admin/projects/{slug}/owner", {"email": "omar@example.com"}),
    ("POST", "/api/admin/accounts/{person_id}/remove-from-projects", None),
    ("POST", "/api/admin/accounts/{person_id}/reactivate", None),
    ("POST", "/api/admin/accounts/{person_id}/reset-link", None),
    ("GET", "/api/admin/sign-up-links", None),
    ("POST", "/api/admin/sign-up-links", None),
    ("POST", "/api/admin/sign-up-links/{link_id}/cancel", None),
]


@pytest.fixture
def first_admin(build):
    """Run the tool's first run: Root, the admin, is the first account."""
    return build.admin()


@pytest.fixture
def admin_proof(first_admin, build) -> dict[str, str]:
    """Return the headers that prove the admin: a session of their own."""
    token = build.sign_in("root@example.com", PASSWORD).token
    return {"Cookie": f"{SESSION_COOKIE}={token}"}


@pytest.fixture
def orphan_world(first_admin, build):
    """Make a project Sara owns alone, with Omar as its tester, signed in: the world the admin's routes are valid in."""
    build.person("sara")
    build.account("sara")
    build.project("orphan", alone=True, who="sara").person("omar", "tester")
    build.account("omar")
    dict(OMAR)  # Omar signs in now: a session opened during the walk would change his last sign-in


@pytest.fixture
def sara_with_an_agent(build, first_admin):
    """Make Sara, a tester and developer of the test project, with an agent of her own in it.

    Return Sara's id and the header the agent's token proves it with. Sara signs in with the test password.
    """
    sara = build.person("sara", "tester", "developer")
    build.account("sara", PASSWORD)
    agent = build.agent("sara", "tester")
    return sara, {"Authorization": f"Bearer {build.token(agent)}"}


def _fill(path: str) -> str:
    """Return the path with the ids of `orphan_world` in place of its parameters."""
    return path.replace("{person_id}", str(person_id("sara"))).replace("{slug}", "orphan").replace("{link_id}", "1")


def _sign_in(client, key: str, password: str = PASSWORD):
    """Sign in through the form, and leave the client with no cookie of its own."""
    answer = client.post("/api/sign-in", json={"email": f"{key}@example.com", "password": password})
    client.cookies.clear()
    return answer


def _refusal(answer) -> tuple[int, str]:
    """Return the status and the error code of a refused answer."""
    return answer.status_code, answer.json()["code"]


def _account(client, headers, key: str) -> dict:
    """Return the account of the person with this key as the admin's accounts page lists it."""
    listed = client.get("/api/admin/accounts", headers=headers).json()["accounts"]
    return next(a for a in listed if a["email"] == f"{key}@example.com")


def _admin_reads(client, headers) -> list:
    """Return what the admin's accounts, projects and settings pages answer."""
    return [client.get(f"/api/admin/{page}", headers=headers).json() for page in ("accounts", "projects", "settings")]


# ── the routes are the admin's alone ──


def test_the_admin_route_table_covers_every_admin_route(client):
    served = {(method, path) for method, path in served_routes(client.app) if path.startswith("/api/admin/")}
    assert len(served) >= 12, "the guard found almost no admin routes: it read the wrong thing"
    assert served == {(method, path) for method, path, _body in ADMIN_ROUTES}


def test_admin_routes_refuse_a_non_admin(client, orphan_world, admin_proof):
    # Omar is signed in and a member: only the admin mark is missing. Mutation: let `permissions.refusal` admit any
    # human on an ADMIN row; every row goes red by its name.
    before = _admin_reads(client, admin_proof)
    failures = []
    for method, path, body in ADMIN_ROUTES:
        answer = client.request(method, _fill(path), json=body, headers=OMAR)
        if not (answer.status_code == 403 and answer.json().get("code") == "ADMIN_ONLY"):
            failures.append(f"{method} {path}: 403 ADMIN_ONLY expected, got {answer.status_code}: {answer.text[:200]}")
    assert failures == []
    assert _admin_reads(client, admin_proof) == before, "a refused request changed something"


def test_admin_routes_admit_the_admin(client, orphan_world, admin_proof):
    # the twin: the same requests, in the same order, by the admin
    failures = []
    for method, path, body in ADMIN_ROUTES:
        answer = client.request(method, _fill(path), json=body, headers=admin_proof)
        if answer.status_code >= 300:
            failures.append(f"{method} {path}: an answer expected, got {answer.status_code}: {answer.text[:200]}")
    assert failures == []


# ── suspension ──


def test_suspension_ends_sessions_and_stops_agents_at_once(client, admin_proof, sara_with_an_agent):
    sara, agent = sara_with_an_agent
    sara_proof = Identity("sara")
    # the twins: before the suspension her session, her agent's token and her password all work
    assert client.get("/api/me", headers=sara_proof).status_code == 200
    assert handshake(agent)[0] == 200
    assert _sign_in(client, "sara").status_code == 200
    assert client.post(f"/api/admin/accounts/{sara}/suspend", json={}, headers=admin_proof).status_code == 204
    assert _refusal(client.get("/api/me", headers=sara_proof)) == (401, "SIGN_IN_REQUIRED")
    assert handshake(agent)[:2] == (401, "TOKEN_INVALID")
    assert _refusal(_sign_in(client, "sara")) == (403, "ACCOUNT_SUSPENDED")
    # a wrong password learns nothing of the suspension
    assert _refusal(_sign_in(client, "sara", "a wrong password")) == (401, "SIGN_IN_FAILED")
    listed = _account(client, admin_proof, "sara")
    assert listed["suspended_at"] and listed["agent_count"] == 1 and listed["membership_count"] == 1
    again = client.post(f"/api/admin/accounts/{sara}/suspend", json={}, headers=admin_proof)
    assert _refusal(again) == (409, "ACCOUNT_ALREADY_SUSPENDED")


def test_reactivation_restores_the_agents(client, admin_proof, sara_with_an_agent):
    sara, agent = sara_with_an_agent
    assert _refusal(client.post(f"/api/admin/accounts/{sara}/reactivate", headers=admin_proof)) == (
        409, "ACCOUNT_IS_ACTIVE")
    assert client.post(f"/api/admin/accounts/{sara}/suspend", json={}, headers=admin_proof).status_code == 204
    assert handshake(agent)[:2] == (401, "TOKEN_INVALID")
    assert client.post(f"/api/admin/accounts/{sara}/reactivate", headers=admin_proof).status_code == 204
    assert handshake(agent)[0] == 200
    assert _sign_in(client, "sara").status_code == 200
    assert _account(client, admin_proof, "sara")["suspended_at"] is None


# ── naming an owner ──


def test_naming_an_owner_takes_one_of_an_id_or_an_email(client, orphan_world, admin_proof):
    url = "/api/admin/projects/orphan/owner"
    neither = client.post(url, json={}, headers=admin_proof)
    both = client.post(url, json={"person_id": person_id("omar"), "email": "omar@example.com"}, headers=admin_proof)
    assert (neither.status_code, both.status_code) == (422, 422)


def test_a_named_owner_accepts_through_the_route_and_is_an_owner(client, first_admin, orphan_world):
    commands_admin.suspend_account(first_admin, person_id("sara"), SuspendIn())
    grant = commands_admin.name_owner(first_admin, "orphan", NameOwnerIn(person_id=person_id("omar")))
    accepted = client.post(f"/api/me/owner-grants/{grant.id}/accept", headers=OMAR)
    assert (accepted.status_code, accepted.json()) == (200, {"project_slug": "orphan"})
    roles = {p["slug"]: p["roles"] for p in client.get("/api/me/projects", headers=OMAR).json()["projects"]}
    assert roles["orphan"] == ["owner", "tester"]


# ── the reset request and the cookies a reset link and a sign-up set ──


def test_a_reset_request_answers_the_same_for_every_email(client, build, first_admin):
    build.person("sara")
    build.account("sara")
    emails = ("sara@example.com", "nobody@example.com", "not an email")
    answers = [client.post("/api/reset-requests", json={"email": email}) for email in emails]
    assert {(a.status_code, a.content) for a in answers} == {(204, b"")}


def test_using_a_reset_link_signs_the_person_in_with_the_cookie_it_sets(client, build, first_admin):
    sara = build.person("sara")
    build.account("sara")
    link = build.reset_link(sara, who=workflows_accounts.me(first_admin).key)
    url = f"/api/reset-links/{link.token}"
    assert client.get(url).json()["email"] == "sara@example.com"
    used = client.post(url, json={"password": PASSWORD})
    assert used.status_code == 200 and used.json()["email"] == "sara@example.com"
    fresh = {"Cookie": f"{SESSION_COOKIE}={used.cookies[SESSION_COOKIE]}"}
    client.cookies.clear()
    assert client.get("/api/me", headers=fresh).status_code == 200


def test_sign_up_sets_the_cookie_of_the_new_account(client, admin_proof):
    assert client.put("/api/admin/settings", json={"open_sign_up": True}, headers=admin_proof).json()[
        "open_sign_up"] is True
    assert client.get("/api/first-run").json()["open_sign_up"] is True
    created = client.post("/api/sign-up", json=NEWCOMER)
    assert created.status_code == 201 and created.json()["is_admin"] is False
    newcomer = {"Cookie": f"{SESSION_COOKIE}={created.cookies[SESSION_COOKIE]}"}
    client.cookies.clear()
    assert client.get("/api/me/projects", headers=newcomer).json() == {
        "projects": [], "last_project": None, "invitations": []}
    # any account creates a project of its own
    assert client.post("/api/projects", json={"slug": "mine", "name": "Mine"}, headers=newcomer).status_code == 201


def test_a_sign_up_link_sets_the_cookie_of_the_new_account(client, build, first_admin):
    made = build.sign_up_link(who=workflows_accounts.me(first_admin).key)
    url = f"/api/sign-up-links/{made.token}"
    assert client.get(url).json()["created_by_name"] == "Root"
    created = client.post(url, json=NEWCOMER)
    assert created.status_code == 201 and created.json()["is_admin"] is False
    newcomer = {"Cookie": f"{SESSION_COOKIE}={created.cookies[SESSION_COOKIE]}"}
    client.cookies.clear()
    assert client.get("/api/me/projects", headers=newcomer).json() == {
        "projects": [], "last_project": None, "invitations": []}
