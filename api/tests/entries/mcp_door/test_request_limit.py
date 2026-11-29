"""The request limit at the MCP door: a proven agent counts on itself, a refused token on its address."""
import pytest

from app.infrastructure import request_limit
from tests.entries.conftest import AGENT
from tests.entries.mcp_door.conftest import INITIALIZE, _over_http

OFFICE = "203.0.113.5"
WRONG = {"Authorization": "Bearer rqa_wrong"}


@pytest.fixture
def small_limits(monkeypatch):
    monkeypatch.setattr(request_limit, "AGENT_LIMIT", 3)
    monkeypatch.setattr(request_limit, "ADDRESS_LIMIT", 2)


def _sent(requests) -> list[tuple[int, str | None, str | None]]:
    """Send each request's headers to one app's door, in order; return each answer's status, code and Retry-After."""
    async def send(http):
        answers = []
        for headers in requests:
            answer = await http.post("/mcp", json=INITIALIZE, headers={
                "Accept": "application/json, text/event-stream", **dict(headers)})
            code = answer.json().get("code") if answer.status_code >= 400 else None
            answers.append((answer.status_code, code, answer.headers.get("retry-after")))
        return answers
    return _over_http({}, send)


# Mutation: remove `limit.by_agent` from `_Door._proven_and_counted`; the fourth call is answered, and this goes red.
def test_an_agents_call_past_its_limit_is_refused_with_retry_after(build, small_limits):
    answers = _sent([AGENT] * 4)
    assert [status for status, _, _ in answers[:3]] == [200, 200, 200]
    assert answers[3] == (429, "REQUEST_LIMIT_REACHED", "60")


# Mutation: remove the trusted-proxy condition from `RequestLimit.by_address`; the twin below goes red.
def test_refused_tokens_count_on_their_address_behind_a_trusted_proxy(build, small_limits, monkeypatch):
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    behind = {"X-Forwarded-For": OFFICE}
    answers = _sent([{**WRONG, **behind}, {**behind}, {**WRONG, **behind}])
    assert [(status, code) for status, code, _ in answers] == [
        (401, "TOKEN_INVALID"), (401, "SIGN_IN_REQUIRED"), (429, "REQUEST_LIMIT_REACHED")]


def test_refused_tokens_count_on_nothing_without_a_trusted_proxy(build, small_limits):
    answers = _sent([{**WRONG, "X-Forwarded-For": OFFICE}] * 3)
    assert [(status, code) for status, code, _ in answers] == [(401, "TOKEN_INVALID")] * 3


# The twin of the address's count: an agent proven at an address its wrong tokens spent counts on itself alone.
# Mutation: refuse a spent address before the proof in `_Door._proven_and_counted`; the agent's call answers 429.
def test_an_agent_at_a_spent_address_is_answered(build, small_limits, monkeypatch):
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    behind = {"X-Forwarded-For": OFFICE}
    answers = _sent([{**WRONG, **behind}] * 3 + [{**dict(AGENT), **behind}])
    assert [status for status, _, _ in answers] == [401, 401, 429, 200]


# A stranger with wrong tokens never spends the agent's own count: the agent's three calls are answered after them.
def test_wrong_tokens_spend_no_agents_count(build, small_limits):
    answers = _sent([WRONG] * 3 + [AGENT] * 3)
    assert [status for status, _, _ in answers] == [401, 401, 401, 200, 200, 200]
