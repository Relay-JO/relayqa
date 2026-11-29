"""What REST adds to an agent and its token: the route that creates an agent answers it and refuses a name outside the
schema's bounds, the token is in the answer that issues it and in no other, and a header of another scheme is no agent
token."""
import pytest

from tests.build import AGENT_KEY, person_id
from tests.entries.conftest import OWNER
from app.admin import commands as commands_admin


def test_an_agent_is_created_and_listed(build, client):
    created = client.post("/api/me/agents", json={"name": "Claude 2"}, headers=OWNER)
    assert created.status_code == 201, created.text
    agent = created.json()
    assert (agent["name"], agent["projects"], agent["token_issued_at"], agent["token_ending"]) \
        == ("Claude 2", [], None, None)
    listed = client.get("/api/me/agents", headers=OWNER)
    assert agent["id"] in [each["id"] for each in listed.json()]


@pytest.mark.parametrize("name", ["", "x" * 81])
def test_the_schema_refuses_an_agent_name_outside_1_to_80_characters(build, client, name):
    # The wire's code names the schema: the empty name is also refused by the command, with its own code, so the status
    # alone would stay green with the lower bound gone.
    refused = client.post("/api/me/agents", json={"name": name}, headers=OWNER)
    assert (refused.status_code, refused.json()["code"], refused.json()["params"]) == (
        422, "INPUT_INVALID", {"fields": ["name"]})


@pytest.mark.parametrize("name", ["x", "x" * 80])
def test_the_schema_takes_an_agent_name_of_1_and_of_80_characters(build, client, name):
    assert client.post("/api/me/agents", json={"name": name}, headers=OWNER).status_code == 201


def test_token_is_shown_once(build, client):
    agent = person_id(AGENT_KEY)
    issued = client.post(f"/api/me/agents/{agent}/token", headers=OWNER)
    assert issued.status_code == 201, issued.text
    token = issued.json()["token"]
    # no later answer carries it: the list, a rename and a revocation answer the agent, never the token
    later = [client.get("/api/me/agents", headers=OWNER),
             client.patch(f"/api/me/agents/{agent}", json={"name": "Claude 2"}, headers=OWNER),
             client.post(f"/api/me/agents/{agent}/token/revoke", headers=OWNER)]
    assert [(answer.status_code, token in answer.text, '"token":' in answer.text) for answer in later] \
        == [(200, False, False)] * 3


def test_a_header_of_another_scheme_is_no_agent_token(build, client):
    # A proxy in front of the tool may add its own Authorization header: the request goes on as it would without one.
    admin = build.admin()
    url = f"/api/p/{build.slug}/round"
    assert client.get(url, headers={**OWNER, "Authorization": "Basic b21hcjpvbWFy"}).status_code == 200
    assert [e for e in commands_admin.admin_security_log(admin).events if e.event_type.startswith("token_")] == []


def test_a_header_of_the_bearer_scheme_is_an_agent_token_which_rest_refuses(build, client):
    # the twin: the same request with the Bearer scheme is an agent token, which REST refuses as a whole
    refused = client.get(f"/api/p/{build.slug}/round", headers={"Authorization": "Bearer b21hcjpvbWFy"})
    assert (refused.status_code, refused.json()["code"]) == (403, "AGENT_USES_MCP")
