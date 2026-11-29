"""The server's admin command, as a person types it: `admin <email>` gives the admin mark and a reset link."""
import pytest

from app.admin import commands as commands_admin
from app.identity.shapes import NewPasswordIn
from app.admin.shapes import SuspendIn
from app.workflows import accounts as workflows_accounts

NEW_PASSWORD = "another password"


def test_the_server_command_gives_the_admin_a_reset_link(build, run_cli):
    admin = build.admin()
    code, printed = run_cli("admin", "Root@example.com")
    assert code == 0 and "the admin is root@example.com" in printed
    token = printed.split("/reset/")[1].split()[0]
    used = workflows_accounts.use_reset_link(token, NewPasswordIn(password=NEW_PASSWORD))
    assert used.me.is_admin is True
    assert build.sign_in("root@example.com", NEW_PASSWORD).me.id == admin.person_id
    assert [a.email for a in commands_admin.admin_accounts(admin).accounts if a.is_admin] == ["root@example.com"]
    recovered = [(e.event_type, e.subject_id) for e in commands_admin.admin_security_log(admin).events
                 if e.event_type == "admin_recovered"]
    assert recovered == [("admin_recovered", admin.person_id)]


@pytest.mark.parametrize(("email", "reason"), [("nobody@example.com", "No account has the email"),
                                                ("lina@example.com", "suspended")])
def test_the_server_command_prints_why_it_refuses_an_email(build, run_cli, email, reason):
    admin = build.admin()
    lina = build.person("lina")
    build.account("lina")
    commands_admin.suspend_account(admin, lina, SuspendIn())
    code, printed = run_cli("admin", email)
    assert code == 1 and reason in printed, printed
    assert [a.email for a in commands_admin.admin_accounts(admin).accounts if a.is_admin] == ["root@example.com"]
