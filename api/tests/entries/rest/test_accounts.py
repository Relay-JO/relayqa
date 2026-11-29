"""The account routes' bodies, cookies, statuses and request language."""
import hashlib

import anyio
import pytest
from fastapi.testclient import TestClient

from app.infrastructure import config
from app.infrastructure.catalog import STALE_DAYS
from app.identity.proven import ProvenPerson
from app.identity.shapes import SignedIn
from app.identity import commands as commands_identity
from app.workflows import accounts as workflows_accounts
from app.main import create_app
from app.identity.shapes import MeOut
from tests.account_snapshot import accounts_admin, accounts_admin_snapshot, accounts_admin_token, database_template
from tests.build import PASSWORD
from tests.entries.conftest import OWNER

EMAIL = "omar@example.com"
NAME = "عمر الخطيب"
SIGN_IN = {"email": EMAIL, "password": PASSWORD}
WIRE_SESSION = "test-session"


def _first_run_body() -> dict[str, str]:
    """Return the first-run form with this tool's setup code."""
    return {"setup_code": config.setup_code_file().read_text(encoding="utf-8").strip(),
            "name": NAME, **SIGN_IN}


def _session_cookie(token: str) -> dict[str, str]:
    """Return the header that presents a session to the account routes."""
    return {"Cookie": f"qa_session={token}"}


@pytest.fixture
def account_wire_app():
    """Create an app and a synthetic account answer for tests of REST wiring."""
    person = MeOut(id=1, key="human-cookie", name=NAME, email=EMAIL, lang="en", is_admin=True,
                   stall_days=STALE_DAYS, time_zone="UTC", time_zone_picked=False, projects=0, agents=0)
    app = create_app(serve_web=False)
    app.state.password_slots = anyio.CapacityLimiter(1)
    return app, person


@pytest.fixture
def sign_in_cookie_app(account_wire_app, monkeypatch):
    """Serve the real sign-in route with a prepared command answer for cookie policy tests."""
    app, person = account_wire_app
    opened = SignedIn(token=WIRE_SESSION, me=person)
    monkeypatch.setattr(workflows_accounts, "sign_in", lambda *_args, **_kwargs: opened)
    return app


def test_first_run_creates_the_admin_once(client):
    assert client.get("/api/first-run").json()["state"] == "create_admin"
    body = _first_run_body()
    created = client.post("/api/first-run/admin", json=body)
    assert created.status_code == 201, created.text
    me = created.json()
    assert me == {"id": me["id"], "key": me["key"], "name": NAME, "email": EMAIL, "lang": "en", "is_admin": True,
                  "last_project": None, "stall_days": STALE_DAYS, "time_zone": "UTC", "time_zone_picked": False,
                  "projects": 0, "agents": 0, "email_on": False, "tool_address": None, "email_waiting": None,
                  "notify_every": 15}
    assert me["key"].startswith("human-")
    assert client.get("/api/me").json() == me  # the first run signs the admin in
    assert client.get("/api/first-run").json()["state"] == "done"
    again = client.post("/api/first-run/admin", json={**body, "email": "other@example.com"})
    assert (again.status_code, again.json()["code"]) == (409, "FIRST_RUN_DONE")


def test_the_old_first_run_claim_route_is_absent():
    client = TestClient(create_app(serve_web=False))
    body = {"setup_code": "unused", "name": NAME, **SIGN_IN}
    assert client.post("/api/first-run/claim", json=body).status_code == 404


def test_sign_in_failure_does_not_tell_which_part_was_wrong(client, accounts_admin):
    unknown = client.post("/api/sign-in", json={**SIGN_IN, "email": "nobody@example.com"})
    wrong = client.post("/api/sign-in", json={**SIGN_IN, "password": "not the password"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() == {"code": "SIGN_IN_FAILED", "params": {},
                                              "message": "The email or the password is wrong"}
    assert client.get("/api/me").status_code == 401
    signed_in = client.post("/api/sign-in", json=SIGN_IN)
    assert signed_in.status_code == 200 and "qa_session" in signed_in.cookies


def test_sign_out_ends_the_session(client, accounts_admin_token):
    token = accounts_admin_token
    client.cookies.set("qa_session", token, domain="testserver.local", path="/")
    assert client.get("/api/me").status_code == 200
    assert client.post("/api/sign-out").status_code == 204
    assert "qa_session" not in client.cookies
    # The session itself ended: presenting the browser's old value is refused.
    response = client.get("/api/me", headers=_session_cookie(token))
    assert (response.status_code, response.json()["code"]) == (401, "SIGN_IN_REQUIRED")


def test_the_session_hash_is_refused_as_a_cookie(client, accounts_admin_token):
    token = accounts_admin_token
    stored = hashlib.sha256(token.encode()).hexdigest()
    assert client.get("/api/me", headers=_session_cookie(stored)).status_code == 401
    assert client.get("/api/me", headers=_session_cookie(token)).status_code == 200


def test_cookie_is_http_only(sign_in_cookie_app):
    response = TestClient(sign_in_cookie_app).post("/api/sign-in", json=SIGN_IN)
    assert response.status_code == 200
    header = response.headers["set-cookie"].lower()
    assert header.startswith("qa_session=")
    assert "httponly" in header and "samesite=lax" in header and "path=/" in header
    assert "secure" not in header  # the request came over plain HTTP


def test_cookie_is_secure_over_https(sign_in_cookie_app):
    https = TestClient(sign_in_cookie_app, base_url="https://qa.example.com")
    response = https.post("/api/sign-in", json=SIGN_IN)
    assert response.status_code == 200
    assert "secure" in response.headers["set-cookie"].lower()


@pytest.mark.parametrize("trusted", ["0", "1"])
def test_cookie_is_secure_when_a_trusted_proxy_says_https(sign_in_cookie_app, monkeypatch, trusted):
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", trusted)
    client = TestClient(sign_in_cookie_app)
    forwarded = {"X-Forwarded-Proto": "https"}
    response = client.post("/api/sign-in", json=SIGN_IN, headers=forwarded)
    assert response.status_code == 200
    header = response.headers["set-cookie"].lower()
    assert ("secure" in header) == (trusted == "1")


def test_a_profile_update_requires_stall_days(client, accounts_admin_token):
    headers = _session_cookie(accounts_admin_token)
    profile = {"name": NAME, "lang": "en", "time_zone": None}
    # A form that leaves the days out must not put them back to the default unseen.
    assert client.put("/api/me/profile", json={**profile, "stall_days": 3}, headers=headers).status_code == 200
    assert client.put("/api/me/profile", json=profile, headers=headers).status_code == 422
    assert client.get("/api/me", headers=headers).json()["stall_days"] == 3


def test_the_account_starts_in_the_language_of_the_first_run(client):
    created = client.post("/api/first-run/admin", json=_first_run_body(), headers={"Accept-Language": "ar"})
    assert created.status_code == 201
    assert created.json()["lang"] == "ar"


def test_my_tasks_lists_the_persons_projects_in_slug_order_with_what_waits(build, client):
    build.section(checks=("a",))
    build.take(build.round().id)
    build.project("able", "Able", alone=True)  # made after alpha, sorts before it: id order and slug order differ
    answered = client.get("/api/me/tasks", headers=OWNER)
    assert answered.status_code == 200, answered.text
    able, alpha = answered.json()["projects"]
    assert [(able["slug"], able["checks"] + able["tickets"] + able["retests"]),
            (alpha["slug"], [(row["row"], row["lane"]) for row in alpha["checks"]])]         == [("able", []), ("alpha", [("section", "check")])]


@pytest.mark.parametrize("method, path, body, owner, command, status", [
    ("GET", "/api/me", None, workflows_accounts, "me", 200),
    ("PUT", "/api/me/profile", {"name": "x", "lang": "en", "stall_days": 7, "time_zone": None}, workflows_accounts, "update_profile", 200),
    ("PUT", "/api/me/email", {"email": "x@example.com", "current_password": PASSWORD}, workflows_accounts, "change_email", 200),
    ("PUT", "/api/me/password", {"current_password": PASSWORD, "new_password": "a new password"}, commands_identity, "change_password", 204),
])
def test_a_persons_own_routes_need_a_session(account_wire_app, monkeypatch, method, path, body, owner, command, status):
    app, person = account_wire_app
    proof = ProvenPerson(person.id, "stored-session-id", None, "en")
    called = []

    def prove(token, **_fields):
        assert token == WIRE_SESSION
        return proof

    def accept(proven, *_args):
        called.append(proven)
        return None if status == 204 else person

    monkeypatch.setattr("app.deps.person_of_session", prove)
    monkeypatch.setattr(owner, command, accept)
    client = TestClient(app)
    response = client.request(method, path, json=body)
    assert (response.status_code, response.json()["code"]) == (401, "SIGN_IN_REQUIRED")
    assert called == []
    twin = client.request(method, path, json=body, headers=_session_cookie(WIRE_SESSION))
    assert twin.status_code == status, twin.text
    assert called == [proof]
