"""What the permission table lets each person do on a ticket, called in-process: the actions a ticket's page offers them.

The table's rows are proven in `tests/pure/test_permissions.py`."""
from app.tickets import commands as commands_tickets


def test_allowed_actions_are_per_person(build, world):
    # the owner holds the three roles in this project, so they are shown what each gives: the owner's, the developer's
    build.roles("owner", "owner", "tester", "developer")
    build.person("tester", "tester", name="الفاحص")
    bug = build.ticket(node=build.section().id)
    shown = {}
    for who in ("owner", "tester", "dev"):
        with world(who) as ctx:
            shown[who] = commands_tickets.ticket_page(ctx, bug).allowed_actions
    # the bug waits in its opener's pool, the owner's: they assign it; a developer takes it, and sets the severity as
    # any member with a role
    assert shown == {
        "owner": ["comment", "request_info", "assign", "take", "start_fix", "close", "set_severity", "set_priority"],
        "tester": ["comment", "request_info", "set_severity"],
        "dev": ["comment", "request_info", "take", "start_fix", "set_severity"],
    }
    # a person is shown an action the server accepts from them
    assert build.act(bug, "request_info", who="tester", body="؟").status == "needs_info"
