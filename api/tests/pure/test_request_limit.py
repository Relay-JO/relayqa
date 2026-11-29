"""The request limit's count: the window, the refusal and its seconds, with the clock passed in."""
import pytest

from app.infrastructure import request_limit
from app.infrastructure.errors import DomainError
from app.infrastructure.request_limit import RequestLimit


class Clock:
    """A clock a test moves by hand."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(request_limit, "AGENT_LIMIT", 3)
    monkeypatch.setattr(request_limit, "ADDRESS_LIMIT", 2)
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    return Clock()


def _refused(call) -> dict | None:
    try:
        call()
    except DomainError as refused:
        return {"code": refused.code, **refused.params}
    return None


def test_a_call_past_the_limit_names_the_seconds_until_the_oldest_leaves(clock):
    limit = RequestLimit(clock)
    for moment in (0, 20, 48):
        clock.now = 1000 + moment
        limit.by_agent(7)
    assert _refused(lambda: limit.by_agent(7)) == {"code": "REQUEST_LIMIT_REACHED", "seconds": 12}
    assert DomainError("REQUEST_LIMIT_REACHED", seconds=12).answer(None)["headers"] == {"Retry-After": "12"}


def test_the_call_at_the_oldest_ones_minute_is_answered(clock):
    limit = RequestLimit(clock)
    for _ in range(3):
        limit.by_agent(7)
    clock.now += 60
    assert _refused(lambda: limit.by_agent(7)) is None


def test_refused_calls_do_not_count_so_the_client_is_let_back_in_on_time(clock):
    limit = RequestLimit(clock)
    for _ in range(3):
        limit.by_agent(7)
    for _ in range(5):
        clock.now += 10
        assert _refused(lambda: limit.by_agent(7))["seconds"] == 60 - (clock.now - 1000)
    clock.now = 1060
    assert _refused(lambda: limit.by_agent(7)) is None


def test_each_agent_counts_alone(clock):
    limit = RequestLimit(clock)
    for _ in range(3):
        limit.by_agent(7)
    assert _refused(lambda: limit.by_agent(8)) is None


def test_an_address_counts_behind_a_trusted_proxy(clock):
    limit = RequestLimit(clock)
    for _ in range(2):
        limit.by_address("203.0.113.5")
    assert _refused(lambda: limit.by_address("203.0.113.5"))["code"] == "REQUEST_LIMIT_REACHED"


def test_an_address_counts_nothing_without_a_trusted_proxy(clock, monkeypatch):
    monkeypatch.delenv("RELAYQA_TRUSTED_PROXY")
    limit = RequestLimit(clock)
    for _ in range(2):
        limit.by_address("203.0.113.5")
    assert _refused(lambda: limit.by_address("203.0.113.5")) is None



def test_a_busy_proof_counts_nothing_and_a_refused_one_counts(clock):
    limit = RequestLimit(clock)
    for _ in range(3):
        limit.by_refused_proof("203.0.113.5", DomainError("SERVER_BUSY"))
    limit.by_refused_proof("203.0.113.5", DomainError("TOKEN_INVALID"))
    limit.by_refused_proof("203.0.113.5", DomainError("SIGN_IN_REQUIRED"))
    assert _refused(lambda: limit.by_address("203.0.113.5"))["code"] == "REQUEST_LIMIT_REACHED"
