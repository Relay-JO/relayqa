"""What REST adds to the security log: the address a request carries, the sign-out's 401, and the server's daily run.

What each act writes, and who reads which part, is in `tests/commands/test_security_log.py`.
"""
import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import main
from app.infrastructure import commands as commands_infrastructure
from app.main import create_app
from tests.build import PASSWORD
from app.admin import commands as commands_admin

ADDRESS = "203.0.113.7"
ADMIN_EMAIL = "root@example.com"  # the email of the admin `build.admin()` makes


@pytest.mark.parametrize("trusted, forwarded, address", [
    ("", "6.6.6.6", "testclient"),  # no proxy is trusted: the header is the requester's own words
    ("true", f"6.6.6.6, {ADDRESS}", ADDRESS),  # the proxy's own entry is the last; what stands before it is the client's
    ("true", "not an address", "testclient"),
    ("true", "2001:db8::1", "2001:db8::1")])
def test_the_forwarded_address_is_read_only_behind_a_trusted_proxy(client, build, monkeypatch, trusted, forwarded,
                                                                   address):
    # Mutation: read X-Forwarded-For in `sessions.client_address` without asking `config.trusted_proxy()`; the first case goes red.
    admin = build.admin()
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", trusted)
    client.post("/api/sign-in", json={"email": "nobody@example.com", "password": PASSWORD},
                headers={"X-Forwarded-For": forwarded})
    assert commands_admin.admin_security_log(admin).events[0].ip == address


def test_a_second_sign_out_has_no_session_left(client, build):
    build.admin()
    cookie = {"Cookie": f"qa_session={build.sign_in(ADMIN_EMAIL, PASSWORD).token}"}
    assert client.post("/api/sign-out", headers=cookie).status_code == 204
    second = client.post("/api/sign-out", headers=cookie)
    assert (second.status_code, second.json()["code"]) == (401, "SIGN_IN_REQUIRED")


def test_the_sign_ins_need_a_session(client):
    refused = client.get("/api/me/security-log")
    assert (refused.status_code, refused.json()["code"]) == (401, "SIGN_IN_REQUIRED")


def test_a_person_reads_their_sign_ins_over_rest(client, build):
    # the twin of the 401 above; the route's own wiring, which no other test reaches
    build.admin()
    cookie = {"Cookie": f"qa_session={build.sign_in(ADMIN_EMAIL, PASSWORD).token}"}
    read = client.get("/api/me/security-log", params={"limit": 1}, headers=cookie)
    assert read.status_code == 200, read.text
    assert [e["event_type"] for e in read.json()["events"]] == ["sign_in"]
    assert read.json()["total"] == 2


# ── the server's daily run ──


@pytest.fixture
def retention(database, monkeypatch):
    """Stand in for the retention: count its calls, and set `second` on the second.

    The tests that use it start the app in their own `TestClient` block: the `client` fixture starts it before the
    test's body runs, and the stand-in must be set first.
    """
    calls, second = [], threading.Event()

    def count() -> int:
        calls.append(1)
        if len(calls) == 2:
            second.set()
        return 0

    monkeypatch.setattr(commands_infrastructure, "delete_expired_events", count)
    return SimpleNamespace(calls=calls, second=second)


def test_the_retention_happens_at_server_start(retention):
    # Mutation: drop `security_log_retention` from `main.DAILY_JOBS`; this goes red.
    with TestClient(create_app(serve_web=False)):
        pass
    assert len(retention.calls) == 1


def test_a_failing_retention_does_not_stop_the_server(database, monkeypatch, caplog):
    def refuse(*_args, **_kwargs):
        raise RuntimeError("the database refused")

    monkeypatch.setattr(commands_infrastructure, "delete_expired_events", refuse)
    with TestClient(create_app(serve_web=False)) as started:
        health = started.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["jobs"]["security_log_retention"]["last_failure"] is not None
    assert "job=security_log_retention failed" in caplog.text
    assert "RuntimeError: the database refused" in caplog.text


def test_the_retention_repeats_every_day(retention, monkeypatch):
    monkeypatch.setattr(main, "RETENTION_INTERVAL_SECONDS", 0)  # "a day" is no wait here
    with TestClient(create_app(serve_web=False)):
        assert retention.second.wait(10), "the retention did not repeat"
