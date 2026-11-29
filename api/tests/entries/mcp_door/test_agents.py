"""What the MCP door adds to an agent's token: a revoked or reissued token stops at once, a refused one gets one answer
and one line in the security log, and a token acts as its agent. The token's life as a command is in
`tests/commands/test_agents.py`."""
import pytest

from app.admin import commands as commands_admin
from app.identity import agents
from app.admin.shapes import SuspendIn
from tests.build import AGENT_KEY, person_id
from tests.entries.conftest import OWNER
from tests.entries.mcp_door.conftest import call_tool, handshake

REFUSED = (401, "TOKEN_INVALID", "The agent token is not valid")
NOBODY_ISSUED = "rqa_nobody-issued-this"


def bearer(token: str) -> dict:
    """Return the headers of a request with the agent token alone, as the plugin sends it."""
    return {"Authorization": f"Bearer {token}"}


def _roles(token: str) -> list[tuple]:
    """Return (project, roles) of each project the token's agent works in, as its `my_tasks` through MCP answers."""
    answer = call_tool(bearer(token), "my_tasks")
    assert not answer.is_error, answer.content
    return [(p["slug"], p["roles"]) for p in answer.structured_content["projects"]]


def _log(admin) -> list:
    """Return the security log's events as the admin reads them, oldest first."""
    return list(reversed(commands_admin.admin_security_log(admin).events))


def _refusals(admin) -> list[tuple]:
    """Return (`done_by`, subject, detail, address) of each refused token in the security log, oldest first."""
    return [(e.done_by, e.subject_id, e.detail, e.ip) for e in _log(admin) if e.event_type == "token_refused"]


def test_issuing_a_new_token_revokes_the_old_one(build):
    admin = build.admin()
    build.account("owner")
    first = build.token()
    assert _roles(first) == [("alpha", ["developer"])]
    second = build.token()
    assert second != first
    assert handshake(bearer(first))[:2] == (401, "TOKEN_INVALID")
    assert _roles(second) == [("alpha", ["developer"])]
    agent = person_id(AGENT_KEY)
    assert [(e.event_type, e.subject_id) for e in _log(admin) if e.event_type.startswith("token_")] == [
        ("token_issued", agent), ("token_revoked", agent), ("token_issued", agent), ("token_refused", None)]


def test_a_token_is_found_by_its_hash_whatever_it_starts_with(build, monkeypatch):
    # Mutation: refuse a token that does not start with `agents.TOKEN_PREFIX` in `agents.agent_of_token`; the token
    # issued under the old start must then be refused, and this test go red.
    build.account("owner")
    with monkeypatch.context() as earlier:
        earlier.setattr(agents, "TOKEN_PREFIX", "old_")
        old = build.token()
    assert not old.startswith(agents.TOKEN_PREFIX)
    assert _roles(old) == [("alpha", ["developer"])]


def test_revoked_token_stops_at_once(build):
    # Mutation: drop `revoked_at IS NULL` from the lookup of `agents.agent_of_token`; the request after the
    # revocation must then answer 200, and this test go red.
    build.account("owner")
    token = build.token()
    assert _roles(token)  # the positive twin: the same request before the revocation
    build.revoke_token()
    assert handshake(bearer(token)) == REFUSED


@pytest.mark.parametrize("header, reason, knows_the_agent", [
    pytest.param(lambda revoked: bearer(revoked), "revoked", True, id="a-revoked-token"),
    pytest.param(lambda revoked: bearer(NOBODY_ISSUED), "unknown", False, id="a-token-nobody-issued"),
    pytest.param(lambda revoked: bearer("not a token"), "unknown", False, id="not-a-token"),
    pytest.param(lambda revoked: {"Authorization": "Bearer"}, "unknown", False, id="no-token-after-the-scheme"),
])
def test_a_refused_token_gets_one_answer_and_one_line_in_the_security_log(build, header, reason, knows_the_agent):
    admin = build.admin()
    build.account("owner")
    revoked = build.token()
    build.revoke_token()
    assert handshake(header(revoked)) == REFUSED
    # the address is the one the MCP tests' HTTP client sends from
    assert _refusals(admin) == [(person_id(AGENT_KEY) if knows_the_agent else None, None, reason, "127.0.0.1")]
    log = commands_admin.admin_security_log(admin).model_dump_json()
    assert (revoked in log, NOBODY_ISSUED in log, "not a token" in log) == (False, False, False)


def test_a_refused_token_logs_the_connections_address_when_no_proxy_is_trusted(build):
    admin = build.admin()
    forwarded = {**bearer(NOBODY_ISSUED), "X-Forwarded-For": "6.6.6.6, 203.0.113.7"}
    assert handshake(forwarded)[:2] == (401, "TOKEN_INVALID")
    # the header is the requester's own words, and the connection's address is written
    assert [ip for *_, ip in _refusals(admin)] == ["127.0.0.1"]


def test_a_refused_token_logs_the_address_behind_a_trusted_proxy(build, monkeypatch):
    # Mutation: read the connection's address in `mcp_entry._proven` (`request.client.host`); the line then names the
    # proxy, and this goes red.
    admin = build.admin()
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    forwarded = {**bearer(NOBODY_ISSUED), "X-Forwarded-For": "6.6.6.6, 203.0.113.7"}
    assert handshake(forwarded)[:2] == (401, "TOKEN_INVALID")
    assert [ip for *_, ip in _refusals(admin)] == ["203.0.113.7"]


def test_the_token_acts_as_the_agent(build, client):
    build.account("owner")
    bug = build.ticket(node=build.section().id)
    # the agent's token makes the call the agent's, a developer: it takes the bug, and its owner holds it. Mutation:
    # prove the token as its owner in `mcp_entry._proven`; the take is then the owner's, and this goes red.
    taken = call_tool(bearer(build.token()), "take_ticket", {"project": build.slug, "code": bug})
    assert not taken.is_error, taken.content
    page = client.get(f"/api/p/{build.slug}/tickets/{bug}", headers=OWNER).json()
    assert page["assignee_id"] == person_id("owner")
    assert (page["events"][-1]["done_by_name"], page["events"][-1]["done_by_kind"]) == ("المطوّر (ليث's agent)", "agent")


def test_agent_of_a_suspended_owner_is_refused(build):
    admin = build.admin()
    build.account("owner")
    token = build.token()
    assert _roles(token)  # the positive twin: the same token while the account is active
    commands_admin.suspend_account(admin, person_id("owner"), SuspendIn(remove_from_projects=False))
    assert handshake(bearer(token)) == REFUSED
    assert _refusals(admin) == [(person_id(AGENT_KEY), None, "owner_not_active", "127.0.0.1")]


def test_agent_of_a_reactivated_owner_is_served_again(build):
    admin = build.admin()
    build.account("owner")
    token = build.token()
    commands_admin.suspend_account(admin, person_id("owner"), SuspendIn(remove_from_projects=False))
    commands_admin.reactivate_account(admin, person_id("owner"))
    assert _roles(token) == [("alpha", ["developer"])]
