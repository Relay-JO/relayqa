"""The security log through the commands: what each act writes to it, and who reads which part of it.

What REST adds (the address a request carries, the second sign-out's 401) is in `tests/entries/rest/test_security_log.py`,
the server's daily run too; what the database refuses and what the retention deletes is in
`tests/database/test_security_log.py`; the event types' names in `tests/pure/test_security_log.py`.
"""
import dataclasses

import pytest

from app.infrastructure.catalog import SIGN_IN_EVENT_TYPES
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects.world import in_project
from app.infrastructure.sessions import outside_projects
from app.identity.shapes import EmailChange, PasswordChange
from app.infrastructure import security_log
from tests.build import PASSWORD, proven
from tests.commands.conftest import refused
from app.views import commands as commands_views
from app.workflows import accounts as workflows_accounts

ADDRESS = "203.0.113.7"
ADMIN_EMAIL = "root@example.com"  # the email of the admin `build.admin()` makes
SARA_EMAIL = "sara@example.com"
NEW_PASSWORD = "a new password"
# What the roles of the test project's developer read when `build.roles` gives them the tester role.
TESTER_ADDED = "developer -> tester,developer"
# What the roles of the test project's owner read when `build.project` takes the developer role from them.
PROJECT_MADE = "owner,tester,developer -> owner,tester"


def _sara(build) -> int:
    """Add a member with an account who signs in with PASSWORD, and answer their id."""
    person = build.person("sara", "tester", name="سارة")
    build.account("sara", PASSWORD)
    return person


def _logged(admin) -> list:
    """Return the whole log, oldest first, as the admin reads it."""
    return list(reversed(commands_admin.admin_security_log(admin).events))


# ── what is recorded ──


def test_every_sign_in_attempt_is_recorded(build):
    admin = build.admin()
    sara = _sara(build)
    start = len(_logged(admin))  # the first run's own sign-in is one row of the log

    build.sign_in(SARA_EMAIL, PASSWORD, ip=ADDRESS)
    refused(build.sign_in, SARA_EMAIL, "wrong password", ip=ADDRESS)
    refused(build.sign_in, "nobody@example.com", PASSWORD, ip=ADDRESS)
    for _ in range(5):
        refused(build.sign_in, ADMIN_EMAIL, "wrong password", ip=ADDRESS)  # the admin's account locks at the fifth
    refused(build.sign_in, ADMIN_EMAIL, PASSWORD, ip=ADDRESS)  # locked: the right password too

    root = admin.person_id
    assert [(e.event_type, e.done_by, e.ip, e.detail) for e in _logged(admin)[start:]] == [
        ("sign_in", sara, ADDRESS, None),
        ("sign_in_failed", sara, ADDRESS, SARA_EMAIL),
        ("sign_in_failed", None, ADDRESS, "nobody@example.com"),
        ("sign_in_failed", root, ADDRESS, ADMIN_EMAIL), ("sign_in_failed", root, ADDRESS, ADMIN_EMAIL),
        ("sign_in_failed", root, ADDRESS, ADMIN_EMAIL), ("sign_in_failed", root, ADDRESS, ADMIN_EMAIL),
        ("sign_in_locked", root, ADDRESS, ADMIN_EMAIL),
        ("sign_in_locked", root, ADDRESS, ADMIN_EMAIL),
    ]


def test_a_password_typed_in_the_email_field_is_not_kept(build):
    # Mutation: log `detail=data.email` in `commands.accounts.sign_in`, in place of `engine.email_tried(...)`; this goes red.
    admin = build.admin()
    start = len(_logged(admin))
    refused(build.sign_in, "correct horse battery", "whatever")
    refused(build.sign_in, "someone@example.com", "whatever")  # the twin: an email is kept
    assert [(e.event_type, e.detail) for e in _logged(admin)[start:]] == [
        ("sign_in_failed", None), ("sign_in_failed", "someone@example.com")]


def test_the_first_run_records_the_admins_sign_in(build):
    admin = build.admin()
    assert [(e.event_type, e.done_by) for e in commands_views.my_sign_ins(admin).events] == [
        ("sign_in", admin.person_id)]


def test_password_change_is_recorded(build):
    admin = build.admin()
    at_address = dataclasses.replace(admin, ip=ADDRESS)
    refused(commands_identity.change_password, at_address,
            PasswordChange(current_password="not it", new_password=NEW_PASSWORD))
    assert "password_changed" not in [e.event_type for e in _logged(admin)]  # the twin: a refusal records nothing
    commands_identity.change_password(at_address, PasswordChange(current_password=PASSWORD, new_password=NEW_PASSWORD))
    newest = _logged(admin)[-1]
    assert (newest.event_type, newest.done_by, newest.ip) == ("password_changed", admin.person_id, ADDRESS)


def test_email_change_and_sign_out_are_recorded(build):
    admin = build.admin()
    start = len(_logged(admin))
    workflows_accounts.change_email(admin, EmailChange(email="new@example.com", current_password=PASSWORD))
    commands_identity.sign_out(admin)
    commands_identity.sign_out(admin)  # a second sign-out has no session left, and records nothing
    assert [(e.event_type, e.done_by, e.detail) for e in _logged(admin)[start:]] == [
        ("email_changed", admin.person_id, f"{ADMIN_EMAIL} -> new@example.com"),
        ("sign_out", admin.person_id, None)]


def test_an_event_of_an_unknown_type_is_refused(build):
    admin = build.admin()
    before = _logged(admin)
    with pytest.raises(ValueError, match="nonsense"), outside_projects() as session:
        security_log.record(session, "nonsense")
    assert _logged(admin) == before


# ── what a person reads of their own ──


def test_a_person_reads_their_own_sign_ins(build):
    admin = build.admin()
    build.sign_in(ADMIN_EMAIL, PASSWORD, ip="198.51.100.4")
    refused(build.sign_in, ADMIN_EMAIL, "wrong password", ip="198.51.100.9")
    read = commands_views.my_sign_ins(admin)
    assert [(e.event_type, e.ip) for e in read.events] == [("sign_in_failed", "198.51.100.9"),
                                                           ("sign_in", "198.51.100.4"), ("sign_in", None)]
    assert read.total == 3


def test_a_page_of_the_sign_ins_is_cut_by_its_limit(build):
    admin = build.admin()
    refused(build.sign_in, ADMIN_EMAIL, "wrong password")
    assert [e.event_type for e in commands_views.my_sign_ins(admin, limit=1).events] == ["sign_in_failed"]


def test_my_sign_ins_need_a_person_signed_in(build):
    assert refused(commands_views.my_sign_ins, proven(None)).code == "SIGN_IN_REQUIRED"


def test_the_total_counts_the_log_under_its_filters_not_the_page(build):
    admin = build.admin()
    for _ in range(3):
        refused(build.sign_in, ADMIN_EMAIL, "wrong password")
    commands_admin.make_sign_up_link(admin)  # an event of the admin's the filters leave out
    read = commands_views.my_sign_ins(admin, offset=1, limit=2)
    assert [e.event_type for e in read.events] == ["sign_in_failed", "sign_in_failed"]
    assert read.total == 4  # three failed and the admin's own sign-in, not the two lines shown


def test_a_person_reads_only_their_own_sign_ins(build):
    admin = build.admin()
    sara = _sara(build)
    build.sign_in(SARA_EMAIL, PASSWORD)
    refused(build.sign_in, SARA_EMAIL, "wrong password")  # someone else tried the member's account
    refused(build.sign_in, "nobody@example.com", PASSWORD)  # an attempt on no account: nobody's
    commands_identity.change_password(admin, PasswordChange(current_password=PASSWORD, new_password=NEW_PASSWORD))
    mine = commands_views.my_sign_ins(proven("sara")).events
    assert [(e.event_type, e.done_by) for e in mine] == [("sign_in_failed", sara), ("sign_in", sara)]  # newest first
    assert {e.event_type for e in mine} <= set(SIGN_IN_EVENT_TYPES)


def test_the_admin_reads_their_own_sign_ins_and_none_of_the_members(build):
    admin = build.admin()
    _sara(build)
    build.sign_in(SARA_EMAIL, PASSWORD)
    theirs = commands_views.my_sign_ins(admin).events
    assert [(e.event_type, e.done_by) for e in theirs] == [("sign_in", admin.person_id)]


# ── what the admin reads of the whole ──


def test_the_admin_reads_the_whole_log(build):
    admin = build.admin()
    _sara(build)
    build.sign_in(SARA_EMAIL, PASSWORD)
    assert [(e.event_type, e.done_by_name) for e in commands_admin.admin_security_log(admin).events] == [
        ("sign_in", "سارة"), ("sign_in", "Root"), ("roles_changed", "ليث")]


def test_the_whole_log_names_each_event_in_both_languages(build):
    admin = build.admin()
    newest = commands_admin.admin_security_log(admin).events[0]
    assert (newest.event_type, newest.name_en, newest.name_ar) == ("sign_in", "Signed in", "تسجيل دخول")


def test_only_the_admin_reads_the_whole_log(build):
    admin = build.admin()
    _sara(build)
    assert refused(commands_admin.admin_security_log, proven("sara")).code == "ADMIN_ONLY"
    # the twin: the admin reads it
    assert commands_admin.admin_security_log(admin).total == 2


def test_the_whole_log_needs_a_person_signed_in(build):
    assert refused(commands_admin.admin_security_log, proven(None)).code == "SIGN_IN_REQUIRED"


def test_a_member_cannot_narrow_the_whole_log_either(build):
    _sara(build)
    refusal = refused(commands_admin.admin_security_log, proven("sara"), project_slug="alpha")
    assert refusal.code == "ADMIN_ONLY"


def test_the_admin_reads_every_project_at_once(build):
    admin = build.admin()
    beta = build.project("beta", "Beta")
    build.roles("dev", "developer", "tester")
    beta.roles("dev", "developer", "tester")
    assert [(e.event_type, e.project_slug, e.detail) for e in commands_admin.admin_security_log(admin).events] == [
        ("roles_changed", "beta", TESTER_ADDED), ("roles_changed", "alpha", TESTER_ADDED),
        ("roles_changed", "beta", PROJECT_MADE), ("sign_in", None, None), ("roles_changed", "alpha", PROJECT_MADE)]


def test_the_admin_narrows_the_log_to_one_project(build):
    admin = build.admin()
    beta = build.project("beta", "Beta")
    build.roles("dev", "developer", "tester")
    beta.roles("dev", "developer", "tester")
    narrowed = commands_admin.admin_security_log(admin, project_slug="alpha")
    assert [(e.event_type, e.project_slug, e.detail) for e in narrowed.events] == [
        ("roles_changed", "alpha", TESTER_ADDED), ("roles_changed", "alpha", PROJECT_MADE)]


def test_narrowing_the_log_to_a_project_that_does_not_exist_is_refused(build):
    admin = build.admin()
    assert refused(commands_admin.admin_security_log, admin, project_slug="nowhere").code == "PROJECT_NOT_FOUND"


@pytest.mark.parametrize("offset, expected", [(0, ["n4@example.com", "n3@example.com"]),
                                              (2, ["n2@example.com", "n1@example.com"]),
                                              (4, ["n0@example.com", None])])
def test_the_log_pages_newest_first(build, offset, expected):
    admin = build.admin()
    for n in range(5):
        refused(build.sign_in, f"n{n}@example.com", PASSWORD)
    page = commands_admin.admin_security_log(admin, offset=offset, limit=2)
    assert page.total == 7  # the five attempts, the admin's first sign-in and the test project's own first event
    assert [e.detail for e in page.events] == expected


# ── what a project's owners read ──


def test_a_project_reads_the_events_that_name_it(build):
    build.admin()  # a tool-wide event: the first run's sign-in
    build.roles("dev", "developer", "tester")
    with in_project("alpha", proven("owner")) as ctx:
        read = commands_views.project_security_log(ctx)
    assert [(e.event_type, e.project_slug, e.detail) for e in read.events] == [
        ("roles_changed", "alpha", TESTER_ADDED), ("roles_changed", "alpha", PROJECT_MADE)]


def test_project_log_holds_only_its_project(build):
    build.project("beta", "Beta")
    build.roles("dev", "developer", "tester")
    with in_project("alpha", proven("owner")) as ctx:
        in_alpha = commands_views.project_security_log(ctx).events
    with in_project("beta", proven("owner")) as ctx:
        in_beta = commands_views.project_security_log(ctx).events
    assert [(e.project_slug, e.detail) for e in in_alpha] == [("alpha", TESTER_ADDED), ("alpha", PROJECT_MADE)]
    assert [(e.project_slug, e.detail) for e in in_beta] == [("beta", PROJECT_MADE)]
