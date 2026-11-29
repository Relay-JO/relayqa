"""What REST adds to the projects: a write needs a proven person, the health check answers, opening a project's frame
keeps nothing, and its own write keeps the person's last project."""
from app.workflows import accounts as workflows_accounts
from tests.build import proven
from tests.entries.conftest import DEV, OWNER


def test_writes_require_an_identity(build, client):
    url = f"/api/p/{build.slug}/nodes"
    nobody = client.post(url, json={"title": "باب", "code_prefix": "DOR"})
    assert (nobody.status_code, nobody.json()["code"]) == (401, "SIGN_IN_REQUIRED")
    # the twin, by the developer's cookie
    made = client.post(url, json={"title": "باب", "code_prefix": "DOR"}, headers=DEV)
    assert (made.status_code, made.json()["created"]["by"]) == (201, "المبرمج")


def test_health_answers_ok(client):
    answer = client.get("/api/health")
    assert (answer.status_code, answer.json()["status"]) == (200, "ok")


def test_opening_the_frame_keeps_no_last_project(build, client):
    # A `GET` a link on another site can send: it reads alone. Its twin: the write below keeps the project.
    assert client.get(f"/api/p/{build.slug}/bootstrap", headers=OWNER).status_code == 200
    assert workflows_accounts.me(proven("owner")).last_project is None


def test_keeping_the_last_project_keeps_it(build, client):
    # The route calls `remember_last_project`: the command's rules are in tests/commands/test_projects.py, the wiring here.
    answer = client.put("/api/me/last-project", json={"slug": build.slug}, headers=OWNER)
    assert answer.status_code == 204, answer.text
    assert workflows_accounts.me(proven("owner")).last_project == build.slug


def test_a_last_project_longer_than_a_slug_is_refused(build, client):
    answer = client.put("/api/me/last-project", json={"slug": "a" * 41}, headers=OWNER)
    assert (answer.status_code, answer.json()["code"], answer.json()["params"]) == (
        422, "INPUT_INVALID", {"fields": ["slug"]})
