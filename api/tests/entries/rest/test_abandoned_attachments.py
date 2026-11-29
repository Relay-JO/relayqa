"""The server's run of the removal of abandoned attachments: at its start and once a day.

The removal itself is in `tests/commands/test_abandoned_attachments.py`.
"""
import threading
from datetime import timedelta

from fastapi.testclient import TestClient

from app import main
from app.infrastructure.db import utcnow
from tests.build import attachment_answer, attachment_files
from app.admin import commands as commands_admin


def _eight_days_on(monkeypatch):
    """Make the removal's clock read 8 days on, as the server's jobs give it no `now`; the upload's stamp stays real."""
    later = utcnow() + timedelta(days=8)
    monkeypatch.setattr(commands_admin, "utcnow", lambda: later)


def test_the_server_removes_abandoned_attachments_at_start(build, monkeypatch):
    # Mutation: drop `abandoned_attachments` from `main.DAILY_JOBS`; this goes red.
    old = build.attachment("old.png")
    _eight_days_on(monkeypatch)
    with TestClient(main.create_app(serve_web=False)):
        assert (attachment_answer(build.slug, old), attachment_files(build.slug)) == ("ATTACHMENT_NOT_FOUND", [])


def test_the_server_repeats_the_removal_daily(build, monkeypatch):
    _eight_days_on(monkeypatch)
    removed = threading.Event()
    original = commands_admin.remove_abandoned_attachments

    def remove_and_signal():
        count = original()
        if count:
            removed.set()
        return count

    monkeypatch.setattr(commands_admin, "remove_abandoned_attachments", remove_and_signal)
    monkeypatch.setattr(main, "RETENTION_INTERVAL_SECONDS", 0)  # "a day" is no wait here
    with TestClient(main.create_app(serve_web=False)):
        old = build.attachment("old.png")
        assert removed.wait(10), "the server did not remove the abandoned attachment after startup"
        assert (attachment_answer(build.slug, old), attachment_files(build.slug)) == ("ATTACHMENT_NOT_FOUND", [])
