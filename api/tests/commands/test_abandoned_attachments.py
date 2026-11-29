"""The removal of abandoned attachments.

An upload no result and no event links 7 days on is removed, row and file, by the server's daily run. The age is the
`now` given to the removal, never a row updated. The owner's command is in `tests/cli/test_abandoned_attachments.py`,
the server's start and daily run in `tests/entries/rest/test_abandoned_attachments.py`.
"""
from datetime import timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.infrastructure.db import utcnow
from app.infrastructure import attachments as engine
from tests.build import attachment_answer, attachment_files
from tests.commands.conftest import logged_details, twice_at_once
from app.admin import admin as admin_engine
from app.admin import commands as commands_admin


def test_an_attachment_no_one_links_is_removed_7_days_on(build):
    admin = build.admin()
    build.section(checks=("أ",))
    left, in_result, in_event = build.attachment("left.png"), build.attachment("result.png"), build.attachment("event.png")
    started = build.round()
    build.result(started.id, "USR-001", "fail", severity="major", attachment_ids=[in_result])
    build.act("BUG-001", "comment", body="انظر", attachment_ids=[in_event])
    uploaded = utcnow()
    # the twin: at 6 days none is abandoned yet
    assert commands_admin.remove_abandoned_attachments(now=uploaded + timedelta(days=6)) == 0
    assert len(attachment_files(build.slug)) == 3
    assert commands_admin.remove_abandoned_attachments(now=uploaded + timedelta(days=8)) == 1
    assert [attachment_answer(build.slug, a) for a in (left, in_result, in_event)] == ["ATTACHMENT_NOT_FOUND", "served", "served"]
    assert len(attachment_files(build.slug)) == 2
    assert logged_details(admin, "attachments_removed") == [str(left)]


def test_a_failed_removal_commit_keeps_the_row_file_and_security_log_together(build):
    admin = build.admin()
    old = build.attachment("old.png")
    files = attachment_files(build.slug)
    assert len(files) == 1
    later = utcnow() + timedelta(days=8)

    def refuse_commit(_session):
        raise RuntimeError("commit failed")

    event.listen(Session, "before_commit", refuse_commit)
    try:
        with pytest.raises(RuntimeError, match="commit failed"):
            commands_admin.remove_abandoned_attachments(now=later)
    finally:
        event.remove(Session, "before_commit", refuse_commit)
    assert (attachment_answer(build.slug, old), attachment_files(build.slug), logged_details(admin, "attachments_removed")) == (
        "served", files, [])
    assert commands_admin.remove_abandoned_attachments(now=later) == 1
    assert (attachment_answer(build.slug, old), attachment_files(build.slug)) == ("ATTACHMENT_NOT_FOUND", [])


# Mutation: `hold_removal` not called in `remove_abandoned_attachments`; the second logs a second event.
def test_two_removals_at_once_log_one_event(build, monkeypatch):
    admin = build.admin()
    old = build.attachment("old.png")
    later = utcnow() + timedelta(days=8)
    find = admin_engine.abandoned

    def hold(pause):
        # the first removal pauses once it has read what is abandoned
        def paused(*args, **kwargs):
            found = find(*args, **kwargs)
            pause()
            return found
        monkeypatch.setattr(admin_engine, "abandoned", paused)

    removed = twice_at_once(lambda: commands_admin.remove_abandoned_attachments(now=later), hold,
                            engine.REMOVAL_LOCK)
    assert logged_details(admin, "attachments_removed") == [str(old)]
    assert (attachment_answer(build.slug, old), attachment_files(build.slug)) == ("ATTACHMENT_NOT_FOUND", [])
    assert sum(removed) == 1
