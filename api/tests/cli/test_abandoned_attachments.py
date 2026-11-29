"""The owner's command: `abandoned-attachments` lists what no one links 7 days on, and removes it only with `--remove`."""
from datetime import timedelta

from app.admin import commands as commands_admin
from app.infrastructure.db import utcnow
from tests.build import attachment_answer


def test_the_owners_command_lists_and_removes_only_with_remove(build, run_cli, monkeypatch):
    old = build.attachment("old.png")
    # the command gives no `now`: the stand-in clock is 8 days on, as the upload's own stamp stays real
    later = utcnow() + timedelta(days=8)
    monkeypatch.setattr(commands_admin, "utcnow", lambda: later)
    listed = run_cli("abandoned-attachments")
    assert listed[0] == 0 and "1 abandoned" in listed[1], listed
    assert attachment_answer(build.slug, old) == "served"
    removed = run_cli("abandoned-attachments", "--remove")
    assert removed[0] == 0 and "removed: 1" in removed[1], removed
    assert attachment_answer(build.slug, old) == "ATTACHMENT_NOT_FOUND"
