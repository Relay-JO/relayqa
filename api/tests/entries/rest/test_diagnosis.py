"""A failure names its job or its request: a job that fails logs its name, its
duration and its traceback, and the health check shows each job's last success and failure; a request that breaks,
finds the server busy or is slow logs one line with its route's template, never its raw path."""
import itertools
import logging
import threading
from time import monotonic

import anyio
import httpx2
from fastapi.testclient import TestClient

from app import main
from app.infrastructure.catalog import TOOL_VERSION
from app.tickets import commands as commands_tickets
from app.main import create_app

# How long the test waits for what must happen on its own: past it, the test fails, never passes.
DEADLINE_SECONDS = 10


def _request_lines(caplog) -> list[logging.LogRecord]:
    """Return the lines the request log wrote."""
    return [record for record in caplog.records if record.name == "app.requests"]


def _jobs_that_did_not_run_again(at_start: dict, now: dict) -> list[str]:
    """Return the jobs whose last success is the one the health check showed at the start."""
    return [name for name in now if now[name]["last_ok"] == at_start[name]["last_ok"]]


class _Clock:
    """Stand in for `main.time`: `perf_counter` reads the next of `readings`, so a request's duration is the test's."""

    def __init__(self, readings):
        self._readings = iter(readings)

    def perf_counter(self) -> float:
        """Return the next reading."""
        return next(self._readings)


def test_the_health_check_lists_every_job(client):
    assert set(client.get("/api/health").json()["jobs"]) == set(main.JOBS)


def test_the_health_check_says_which_tool_version_runs(client):
    assert client.get("/api/health").json()["version"] == TOOL_VERSION


def test_the_health_check_shows_no_failure_and_the_message_jobs_waiting_for_their_task(client):
    # the message jobs wait for their task, a minute after the start
    jobs = client.get("/api/health").json()["jobs"]
    assert {name: (job["last_ok"] is None, job["last_failure"]) for name, job in jobs.items()} == {
        name: (name in main.MESSAGE_JOBS, None) for name in main.JOBS}


def test_a_failing_job_names_itself_and_keeps_the_server_healthy(database, monkeypatch, caplog):
    def refuse():
        raise RuntimeError("the scan refused")

    monkeypatch.setattr(commands_tickets, "tell_agent_stalls", refuse)
    with TestClient(create_app(serve_web=False)) as started:
        r = started.get("/api/health")
    assert r.status_code == 200
    stall_scan = r.json()["jobs"]["stall_scan"]
    assert stall_scan["last_failure"] is not None
    assert stall_scan["last_ok"] is None
    assert "job=stall_scan failed after" in caplog.text
    assert "RuntimeError: the scan refused" in caplog.text


def test_the_repeating_tasks_keep_the_health_check_current(database, monkeypatch):
    monkeypatch.setattr(main, "RETENTION_INTERVAL_SECONDS", 0.05)  # "a day" and "15 minutes" are 50 ms here
    monkeypatch.setattr(main, "STALL_SCAN_SECONDS", 0.05)
    monkeypatch.setattr(main, "MESSAGE_SCAN_SECONDS", 0.05)
    pace, deadline = threading.Event(), monotonic() + DEADLINE_SECONDS
    with TestClient(create_app(serve_web=False)) as started:
        at_start = started.get("/api/health").json()["jobs"]
        jobs = at_start
        while monotonic() < deadline and _jobs_that_did_not_run_again(at_start, jobs):
            pace.wait(0.05)
            jobs = started.get("/api/health").json()["jobs"]
    assert _jobs_that_did_not_run_again(at_start, jobs) == [], jobs


def test_the_message_jobs_do_not_hold_the_start(build, mailbox, monkeypatch):
    # Mutation: the start runs `JOBS` again; it sends the three messages before it answers, and this test goes red by name.
    build.mail_server()
    for reader in range(3):
        build.invite(f"reader{reader}@example.com", "tester")
    sent = []
    monkeypatch.setattr(mailbox, "send", lambda _server, message: sent.append(message))
    with TestClient(create_app(serve_web=False)) as started:
        assert started.get("/api/health").json()["messages"] == {"waiting": 3, "failed": 0}
        assert sent == []


def test_a_broken_request_logs_its_route_not_its_path(database, caplog):
    app = create_app(serve_web=False)

    @app.get("/api/p/{slug}/boom")
    def boom(slug: str):
        raise RuntimeError("the route broke")

    with TestClient(app, raise_server_exceptions=False) as started:
        assert started.get("/api/p/alpha/boom").status_code == 500
    assert "request GET /api/p/{slug}/boom project=alpha status=500" in caplog.text
    assert "RuntimeError: the route broke" in caplog.text


def test_a_secret_in_a_path_never_reaches_the_log(client, monkeypatch, caplog):
    monkeypatch.setattr(main, "SLOW_REQUEST_MS", -1)  # every request is "slow": each one logs its line
    secret = "made-up-link-4f2a9c"
    client.post(f"/api/reset-links/{secret}", json={"password": "secret-1"})
    # the test client's own log of its request names the path it sent: it is the one record left out
    (line,) = [record.getMessage() for record in _request_lines(caplog)]
    assert "/api/reset-links/{link}" in line
    assert [r.name for r in caplog.records if r.name != "httpx2" and secret in r.getMessage()] == []


def test_a_busy_answer_is_logged_as_a_warning(monkeypatch, caplog):
    # The slot is held as `test_password_slots.py` holds it: a limiter of one, taken by the test, and no wait for it.
    monkeypatch.setattr("app.deps.PASSWORD_WAIT_SECONDS", 0)
    app = create_app(serve_web=False)

    async def sign_in_while_the_slot_is_held():
        app.state.password_slots = limiter = anyio.CapacityLimiter(1)
        holder = object()
        await limiter.acquire_on_behalf_of(holder)
        try:
            async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://tool") as client:
                return await client.post("/api/sign-in", json={"email": "sara@example.com", "password": "secret-1"})
        finally:
            limiter.release_on_behalf_of(holder)

    assert anyio.run(sign_in_while_the_slot_is_held).status_code == 503
    lines = _request_lines(caplog)
    assert [record.levelno for record in lines] == [logging.WARNING]
    assert "status=503" in lines[0].getMessage()


def test_a_quick_answer_logs_nothing(client, monkeypatch, caplog):
    # Proven by mutation: log every answer in `_log_failures` and this test goes red.
    monkeypatch.setattr(main, "time", _Clock(itertools.repeat(0.0)))
    assert client.get("/api/health").status_code == 200
    assert _request_lines(caplog) == []


def test_a_slow_answer_logs_one_warning(client, monkeypatch, caplog):
    # The twin: each read of the clock is 2 seconds on, so the answer lasted 2,000ms, over SLOW_REQUEST_MS.
    monkeypatch.setattr(main, "time", _Clock(itertools.count(0.0, 2.0)))
    assert client.get("/api/health").status_code == 200
    lines = _request_lines(caplog)
    assert [record.levelno for record in lines] == [logging.WARNING]
    assert "request GET /api/health project=- status=200" in lines[0].getMessage()
