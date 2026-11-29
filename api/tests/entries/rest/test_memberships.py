"""What REST adds to a project's membership: a project needs a person to own it, and the project list a person to read
it."""
from tests.build import proven
from tests.entries.conftest import OWNER
from app.views import commands as commands_views


def test_a_project_needs_a_person_to_own_it(build, client):
    refused = client.post("/api/projects", json={"slug": "gamma", "name": "Gamma"})
    assert (refused.status_code, refused.json()["code"]) == (401, "SIGN_IN_REQUIRED")
    assert [p.slug for p in commands_views.project_list(proven("owner"))] == ["alpha"]
    assert client.post("/api/projects", json={"slug": "gamma", "name": "Gamma"}, headers=OWNER).status_code == 201


def test_the_project_list_asks_for_a_person(build, client):
    assert client.get("/api/projects").status_code == 401
    listed = client.get("/api/projects", headers=OWNER)  # the twin
    assert (listed.status_code, [p["slug"] for p in listed.json()]) == (200, ["alpha"])
