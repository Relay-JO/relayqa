"""The admin's commands: accounts, suspension and removal, naming an owner, reset links, sign-up and its links."""
from datetime import timedelta

import pytest

from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.admin.shapes import EmailOnIn, NameOwnerIn, OpenSignUpIn, SuspendIn
from app.projects.shapes import AgentName, ProjectCreate
from app.identity.shapes import MailServerIn, NewPasswordIn, ResetRequestIn, SignUpIn
from tests.build import PASSWORD, Build, person_id, proven
from tests.commands.conftest import proved, read_bell, read_ticket, refused
from app.views import commands as commands_views
from app.workflows import projects as workflows_projects
from app.workflows import accounts as workflows_accounts

DAY = timedelta(hours=24)
WEEK = timedelta(days=7)
OWNER_NAME = "ليث"  # the name of the test project's owner (tests/build.py, PEOPLE)
NEWCOMER = SignUpIn(name="Lina", email="lina@example.com", password=PASSWORD)


def _member(build, key: str, *roles: str) -> int:
    """Add the human with this key, a member of the test project with these roles when any, with an account."""
    person = build.person(key, *roles)
    build.account(key)
    return person


def _roles_of(key: str) -> dict[str, list[str]]:
    """Return the roles the person holds in each project, as their "My projects" lists them."""
    return {project.slug: project.roles for project in commands_views.my_projects(proven(key)).projects}


def _overview(admin, slug: str, now=None):
    """Return one project as the admin's overview lists it."""
    return next(p for p in commands_admin.projects_overview(admin, now=now) if p.slug == slug)


def _account(admin, key: str, now=None):
    """Return the account of the person with this key as the admin's accounts page lists it."""
    return next(a for a in commands_admin.admin_accounts(admin, now=now).accounts if a.email == f"{key}@example.com")


def _waiting(admin, key: str, now) -> bool:
    """Return whether the admin's accounts page marks the account as waiting for a reset link."""
    return _account(admin, key, now).reset_asked_at is not None


def _logged(admin, *types: str) -> list[tuple[str, int | None]]:
    """Return the (type, subject id) of the security events of these types, oldest first, as the admin reads the log."""
    return [(e.event_type, e.subject_id) for e in reversed(commands_admin.admin_security_log(admin).events)
            if e.event_type in types]


# ── every admin command is the admin's alone ──


def _admin_calls(sara: int) -> dict:
    """Return one call of each of the admin's commands, by its name; each takes the proven person."""
    return {
        "admin_accounts": lambda who: commands_admin.admin_accounts(who),
        "memberships_of": lambda who: commands_admin.memberships_of(who, sara),
        "projects_overview": lambda who: commands_admin.projects_overview(who),
        "owner_candidates": lambda who: commands_admin.owner_candidates(who, "orphan"),
        "tool_settings": lambda who: commands_admin.tool_settings(who),
        "set_open_sign_up": lambda who: commands_admin.set_open_sign_up(who, OpenSignUpIn(open_sign_up=True)),
        "save_mail_server": lambda who: commands_admin.save_mail_server(who, MailServerIn(
            tool_address="https://qa.example.com", host="smtp.example.com", port=587, security="starttls",
            sender="qa@example.com")),
        "set_email_on": lambda who: commands_admin.set_email_on(who, EmailOnIn(on=True)),
        "send_test_message": lambda who: commands_admin.send_test_message(who),
        "suspend_account": lambda who: commands_admin.suspend_account(who, sara, SuspendIn()),
        "name_owner": lambda who: commands_admin.name_owner(who, "orphan", NameOwnerIn(email="omar@example.com")),
        "remove_from_all_projects": lambda who: commands_admin.remove_from_all_projects(who, sara),
        "reactivate_account": lambda who: commands_admin.reactivate_account(who, sara),
        "give_reset_link": lambda who: commands_admin.give_reset_link(who, sara),
        "make_sign_up_link": lambda who: commands_admin.make_sign_up_link(who),
        "sign_up_links": lambda who: commands_admin.sign_up_links(who),
        "cancel_sign_up_link": lambda who: commands_admin.cancel_sign_up_link(who, 1),
    }


def test_every_admin_command_refuses_a_person_who_is_not_the_admin(build):
    admin = build.admin()
    sara = _member(build, "sara")
    build.project("orphan", alone=True, who="sara")
    _member(build, "omar")
    calls = _admin_calls(sara)
    assert {name: refused(call, proven(None)).code for name, call in calls.items()} == dict.fromkeys(
        calls, "SIGN_IN_REQUIRED")
    assert {name: refused(call, proven("omar")).code for name, call in calls.items()} == dict.fromkeys(
        calls, "ADMIN_ONLY")
    # the twin: the admin runs each of them, in an order each can follow the one before
    for call in calls.values():
        call(admin)
    assert commands_admin.tool_settings(admin).open_sign_up is True
    assert _overview(admin, "orphan").owners == []


# ── suspension and removal ──


def test_a_suspended_account_keeps_its_name_in_the_timeline(build, world):
    admin = build.admin()
    sara = _member(build, "sara", "tester", "developer")
    bug = build.ticket(node=build.section().id, who="sara")
    build.act(bug, "comment", who="sara", body="from Sara")
    commands_admin.suspend_account(admin, sara, SuspendIn(remove_from_projects=True))
    assert [e.done_by_name for e in read_ticket(world, bug).events] == ["sara", "sara"]
    # the account is never deleted: it stays on the admin's list
    assert _account(admin, "sara").name == "sara"


def test_the_admin_cannot_suspend_themself(build):
    admin = build.admin()
    sara = _member(build, "sara")
    assert refused(commands_admin.suspend_account, admin, admin.person_id, SuspendIn()).code == (
        "ADMIN_CANNOT_SUSPEND_SELF")
    assert workflows_accounts.me(admin).is_admin  # the session is kept
    commands_admin.suspend_account(admin, sara, SuspendIn())  # the twin: another account


def test_suspending_only_keeps_the_memberships(build, world):
    admin = build.admin()
    sara = _member(build, "sara", "tester")
    build.project("orphan", alone=True, who="sara")
    before = _roles_of("sara")
    assert before == {"orphan": ["owner", "tester", "developer"], "alpha": ["tester"]}
    held = commands_admin.memberships_of(admin, sara)
    commands_admin.suspend_account(admin, sara, SuspendIn())
    assert commands_admin.memberships_of(admin, sara) == held
    assert [(m.project_slug, m.roles, m.other_owners) for m in held.memberships] == [
        ("orphan", ["owner", "tester", "developer"], []), ("alpha", ["tester"], [OWNER_NAME])]  # by project name
    # her project's members still list her, marked suspended
    with world("owner") as ctx:
        listed = {m.name: m.suspended for m in commands_views.member_list(ctx).members}
    assert listed["sara"] is True and listed[OWNER_NAME] is False
    commands_admin.reactivate_account(admin, sara)
    assert _roles_of("sara") == before


def test_suspending_and_removing_ends_every_membership(build, world):
    admin = build.admin()
    sara = _member(build, "sara", "tester", "developer")
    agent = build.agent("sara", "tester")
    build.project("orphan", alone=True, who="sara")
    commands_admin.suspend_account(admin, sara, SuspendIn(remove_from_projects=True))
    assert commands_admin.memberships_of(admin, sara).memberships == []
    # the owner role went with the rest: her own project has no owner at all, and her agent left with her
    left = _overview(admin, "orphan")
    assert left.owners == [] and not left.has_active_owner and left.member_count == 0
    with world("owner") as ctx:
        assert {m.name for m in commands_views.member_list(ctx).members} == {
            OWNER_NAME, "المبرمج", f"المطوّر ({OWNER_NAME}'s agent)"}
    # reactivation restores none of it: a return is by a new invitation
    commands_admin.reactivate_account(admin, sara)
    assert _roles_of("sara") == {}
    with pytest.raises(DomainError) as refusal:  # opening the project's world is what the removed agent is refused
        with world(agent):
            pass
    assert refusal.value.code == "PROJECT_NOT_FOUND"


def test_the_admin_removes_from_projects_only_a_suspended_account(build):
    admin = build.admin()
    sara = _member(build, "sara", "tester")
    assert refused(commands_admin.remove_from_all_projects, admin, sara).code == "ACCOUNT_IS_ACTIVE"
    assert _roles_of("sara") == {"alpha": ["tester"]}


def test_the_admin_removes_a_suspended_account_from_all_projects_later(build, world):
    admin = build.admin()
    sara = _member(build, "sara", "tester")
    commands_admin.suspend_account(admin, sara, SuspendIn())
    assert _account(admin, "sara").membership_count == 1
    commands_admin.remove_from_all_projects(admin, sara)
    assert (_account(admin, "sara").membership_count, _account(admin, "sara").suspended_at is not None) == (0, True)
    with world("owner") as ctx:
        assert "sara" not in {m.name for m in commands_views.member_list(ctx).members}


def test_the_accounts_page_shows_the_last_sign_in_after_the_daily_job_deleted_the_sessions(build):
    # Mutation: in `admin.accounts`, read the newest `AccountSession.created_at` again
    # in place of the account's `last_sign_in_at`; the second assert goes red.
    admin = build.admin()
    signed_in = utcnow() - timedelta(days=40)
    build.newcomer(now=signed_in)
    assert _account(admin, "newcomer").last_sign_in_at == signed_in
    assert commands_identity.delete_ended_sessions() >= 1  # its session ran out 10 days ago
    assert _account(admin, "newcomer").last_sign_in_at == signed_in


def _suspensions_in_alpha(build):
    """Make the admin an owner of the test project beside its owner and Omar, then run three acts on Sara and Lina.

    Sara is suspended, Lina is suspended and removed, and Sara is removed later. Sara's own project has no other owner
    to tell. The admin is an owner of the test project too, and gets no line about their own act.
    """
    admin = build.admin()
    sara, lina = _member(build, "sara", "tester"), _member(build, "lina", "tester", "developer")
    build.project("orphan", alone=True, who="sara")
    _member(build, "omar", "owner")
    build.person(workflows_accounts.me(admin).key, "owner")
    commands_admin.suspend_account(admin, sara, SuspendIn())
    commands_admin.suspend_account(admin, lina, SuspendIn(remove_from_projects=True))
    commands_admin.remove_from_all_projects(admin, sara)
    return admin


def test_owners_are_notified_of_a_suspension(build):
    admin = _suspensions_in_alpha(build)
    expected = [("account_removed", "alpha", "sara", ["tester"]),
                ("account_suspended_removed", "alpha", "lina", ["tester", "developer"]),
                ("account_suspended", "alpha", "sara", ["tester"])]

    def told(who):
        return [(n.kind, n.project_slug, n.subject_name, n.roles) for n in read_bell(who).notifications]

    # one per project and owner, and the same for each owner
    assert {"owner": told("owner"), "omar": told("omar")} == {"owner": expected, "omar": expected}
    assert {n.done_by_name for who in ("owner", "omar") for n in read_bell(who).notifications} == {"Root"}
    assert read_bell(admin.person_id).notifications == []


def test_each_suspension_and_removal_is_logged_for_the_tool_and_each_project(build):
    admin = _suspensions_in_alpha(build)
    events = reversed(commands_admin.admin_security_log(admin).events)
    logged = [(e.event_type, e.project_slug is not None, e.detail) for e in events
              if e.event_type in ("account_suspended", "removed_from_all_projects", "member_removed")]
    assert logged == [
        # Sara, suspended only: the tool's line, then one for each of her two projects, by the project's name
        ("account_suspended", False, None), ("account_suspended", True, "owner,tester,developer"),
        ("account_suspended", True, "tester"),
        # Lina, suspended and removed from her one project
        ("account_suspended", False, None), ("removed_from_all_projects", False, "alpha"),
        ("member_removed", True, "tester,developer"),
        # Sara, removed later
        ("removed_from_all_projects", False, "orphan, alpha"), ("member_removed", True, "owner,tester,developer"),
        ("member_removed", True, "tester")]


# ── naming an owner ──


@pytest.fixture
def ownerless(build):
    """Make a project Sara owns alone, with Omar as its tester, and suspend Sara's account: it has no active owner.

    Lina has an account and belongs to no project. Return the admin.
    """
    admin = build.admin()
    sara = _member(build, "sara")
    build.project("orphan", alone=True, who="sara").person("omar", "tester")
    build.account("omar")
    _member(build, "lina")
    commands_admin.suspend_account(admin, sara, SuspendIn())
    return admin


def test_the_admin_names_an_owner_only_when_none_is_active(ownerless):
    omar = person_id("omar")
    listed = _overview(ownerless, "orphan")
    assert [(o.name, o.suspended) for o in listed.owners] == [("sara", True)] and not listed.has_active_owner
    assert [(c.person_id, c.name, c.email, c.roles) for c in commands_admin.owner_candidates(ownerless, "orphan")] == [
        (omar, "omar", "omar@example.com", ["tester"])]
    grant = commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(person_id=omar))
    assert grant.person_name == "omar" and _overview(ownerless, "orphan").named_owner == "omar"
    # the named person is no owner until they accept
    assert _roles_of("omar")["orphan"] == ["tester"]
    asked = read_bell("omar").notifications[0]
    assert (asked.kind, asked.project_slug, asked.needs_answer) == ("owner_grant", "orphan", True)
    commands_projects.accept_owner_grant(proven("omar"), grant.id)
    assert _roles_of("omar")["orphan"] == ["owner", "tester"]
    after = _overview(ownerless, "orphan")
    assert after.has_active_owner and after.named_owner is None
    assert ("owner_named", omar) in _logged(ownerless, "owner_named")


# Mutation: in `owner_grants.waiting_grant`, drop `cancelled_at`; the overview still names Omar, whose naming was cancelled.
def test_a_second_naming_replaces_the_first_in_the_overview(ownerless):
    commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(person_id=person_id("omar")))
    commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(email="lina@example.com"))
    assert _overview(ownerless, "orphan").named_owner == "lina"


def test_the_admin_cannot_change_an_active_owner(build, world, ownerless):
    # the test project's owner is active: the same request there is refused, and nothing is offered
    tester = build.person("omar", "tester")
    refusal = refused(commands_admin.name_owner, ownerless, "alpha", NameOwnerIn(person_id=tester))
    assert refusal.code == "PROJECT_HAS_ACTIVE_OWNER"
    with world("owner") as ctx:
        assert commands_views.member_list(ctx).owner_grants == []
    assert read_bell("omar").notifications == []
    # and a naming stands only while the project has none: once its owner is back, it can no longer be accepted
    grant = commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(person_id=tester))
    commands_admin.reactivate_account(ownerless, person_id("sara"))
    assert refused(commands_projects.accept_owner_grant, proven("omar"), grant.id).code == "OWNER_GRANT_INVALID"
    assert _roles_of("omar")["orphan"] == ["tester"]


def test_the_admin_names_an_owner_from_outside_the_project(ownerless):
    refusal = refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(email="nobody@example.com"))
    assert refusal.code == "NO_SUCH_ACCOUNT"
    grant = commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(email="Lina@Example.com"))
    assert grant.person_name == "lina"
    assert "orphan" not in _roles_of("lina")  # a member and an owner only after accepting
    assert commands_projects.accept_owner_grant(proven("lina"), grant.id).project_slug == "orphan"
    assert _roles_of("lina")["orphan"] == ["owner"]


def test_naming_again_replaces_the_naming_that_waits(ownerless):
    first = commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(person_id=person_id("omar")))
    second = commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(email="lina@example.com"))
    assert refused(commands_projects.accept_owner_grant, proven("omar"), first.id).code == "OWNER_GRANT_INVALID"
    commands_projects.accept_owner_grant(proven("lina"), second.id)
    assert (_roles_of("omar")["orphan"], _roles_of("lina")["orphan"]) == (["tester"], ["owner"])


def test_the_admin_cannot_name_themself(build, ownerless):
    key = workflows_accounts.me(ownerless).key
    refusal = refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(email="root@example.com"))
    assert refusal.code == "ADMIN_CANNOT_NAME_SELF"
    Build("orphan").person(key, "tester")  # a member too: the admin does not enter by naming, whatever they are
    refusal = refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(person_id=ownerless.person_id))
    assert refusal.code == "ADMIN_CANNOT_NAME_SELF"
    assert ownerless.person_id not in {c.person_id for c in commands_admin.owner_candidates(ownerless, "orphan")}
    assert _roles_of(key)["orphan"] == ["tester"]
    assert commands_admin.name_owner(ownerless, "orphan", NameOwnerIn(person_id=person_id("omar")))  # the twin


def test_the_named_owner_has_an_active_account(ownerless):
    lina = person_id("lina")
    commands_admin.suspend_account(ownerless, lina, SuspendIn())
    assert refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(email="lina@example.com")).code == (
        "ACCOUNT_SUSPENDED")
    assert _overview(ownerless, "orphan").named_owner is None
    # an agent is never an owner, and a member is named by an id of this project alone
    helper = person_id(Build("orphan").agent("omar", "tester"))
    assert refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(person_id=helper)).code == (
        "AGENT_CANNOT_BE_OWNER")
    assert refused(commands_admin.name_owner, ownerless, "orphan", NameOwnerIn(person_id=lina)).code == (
        "MEMBER_NOT_FOUND")


def test_a_project_with_no_other_member_gets_an_owner(build):
    admin = build.admin()
    sara = _member(build, "sara")
    _member(build, "lina")
    build.project("solo", alone=True, who="sara")
    commands_admin.suspend_account(admin, sara, SuspendIn(remove_from_projects=True))
    left = _overview(admin, "solo")
    assert (left.owners, left.member_count, left.has_active_owner) == ([], 0, False)
    assert commands_admin.owner_candidates(admin, "solo") == []
    grant = commands_admin.name_owner(admin, "solo", NameOwnerIn(email="lina@example.com"))
    commands_projects.accept_owner_grant(proven("lina"), grant.id)
    assert _roles_of("lina")["solo"] == ["owner"] and _overview(admin, "solo").has_active_owner


def test_the_admins_naming_lapses_after_3_days_and_the_admin_names_again(build):
    admin = build.admin()
    sara, omar, now = _member(build, "sara"), _member(build, "omar"), utcnow()
    build.project("orphan", alone=True, who="sara").person("omar", "tester")
    commands_admin.suspend_account(admin, sara, SuspendIn(), now=now)
    grant = commands_admin.name_owner(admin, "orphan", NameOwnerIn(person_id=omar), now=now)
    assert grant.expires_at == now + timedelta(days=3)
    late = now + timedelta(days=3)
    assert refused(commands_projects.accept_owner_grant, proven("omar"), grant.id, now=late).code == (
        "OWNER_GRANT_INVALID")
    assert _overview(admin, "orphan", late).named_owner is None
    assert _overview(admin, "orphan", now + timedelta(days=2)).named_owner == "omar"  # the twin
    again = commands_admin.name_owner(admin, "orphan", NameOwnerIn(person_id=omar), now=late)
    assert commands_projects.accept_owner_grant(proven("omar"), again.id, now=late).project_slug == "orphan"
    overview = _overview(admin, "orphan", late)
    assert overview.has_active_owner and [(o.name, o.suspended) for o in overview.owners] == [
        ("sara", True), ("omar", False)]


# ── reset links and their requests ──


def test_a_reset_request_answers_the_same_for_every_email(build):
    admin = build.admin()
    sara = _member(build, "sara")
    emails = ("sara@example.com", "nobody@example.com", "sara@example.com", "not an email")
    assert [commands_identity.ask_reset_link(ResetRequestIn(email=email)) for email in emails] == [None] * 4
    # behind the one answer: the account's request reached the admin once, and the others reached no one
    assert [(n.kind, n.done_by_name) for n in read_bell(admin.person_id).notifications] == [("reset_link_asked", "sara")]
    asked = [(e.event_type, e.done_by, e.detail) for e in commands_admin.admin_security_log(admin).events
             if e.event_type == "reset_link_asked"]
    assert asked == [("reset_link_asked", sara, "sara@example.com")]
    waiting = {a.email: a.reset_asked_at is not None for a in commands_admin.admin_accounts(admin).accounts}
    assert waiting == {"sara@example.com": True, "root@example.com": False}


def test_giving_the_link_closes_the_request(build):
    admin = build.admin()
    sara = _member(build, "sara")
    commands_identity.ask_reset_link(ResetRequestIn(email="sara@example.com"))
    assert _account(admin, "sara").reset_asked_at
    assert commands_admin.give_reset_link(admin, sara).token
    assert _account(admin, "sara").reset_asked_at is None
    commands_identity.ask_reset_link(ResetRequestIn(email="sara@example.com"))  # a new request shows to the admin again
    assert _account(admin, "sara").reset_asked_at and len(read_bell(admin.person_id).notifications) == 2


def test_a_reset_link_expires_after_24_hours(build):
    admin = build.admin()
    sara, now = _member(build, "sara"), utcnow()
    link = commands_admin.give_reset_link(admin, sara, now=now)
    assert link.expires_at == now + DAY
    # the twin: a minute short of the 24 hours, the link still shows its account
    almost = now + DAY - timedelta(minutes=1)
    assert commands_identity.read_reset_link(link.token, now=almost).email == "sara@example.com"
    assert refused(commands_identity.read_reset_link, link.token, now=now + DAY).code == "RESET_LINK_INVALID"
    late = NewPasswordIn(password=PASSWORD)
    assert refused(workflows_accounts.use_reset_link, link.token, late, now=now + DAY).code == "RESET_LINK_INVALID"
    assert workflows_accounts.use_reset_link(link.token, late, now=almost).me.email == "sara@example.com"


def test_a_reset_link_is_used_once(build):
    admin = build.admin()
    sara = _member(build, "sara")
    link = commands_admin.give_reset_link(admin, sara)
    used = workflows_accounts.use_reset_link(link.token, NewPasswordIn(password=PASSWORD))
    assert build.sign_in("sara@example.com", PASSWORD).me.id == sara
    again = refused(workflows_accounts.use_reset_link, link.token, NewPasswordIn(password="another password"))
    assert again.code == "RESET_LINK_INVALID" and again.params == {"hours": 24, "by_email": False}
    assert refused(commands_identity.read_reset_link, link.token).code == "RESET_LINK_INVALID"
    assert refused(commands_identity.read_reset_link, "not-a-token").code == "RESET_LINK_INVALID"
    assert workflows_accounts.me(proved(used.token)).id == sara


def test_a_reset_link_sets_a_password_and_ends_every_session(build):
    admin = build.admin()
    sara = build.person("sara")
    build.account("sara", "the old password")
    before = build.sign_in("sara@example.com", "the old password").token
    link = commands_admin.give_reset_link(admin, sara)
    assert "password" not in str(link) and set(link.model_dump()) == {"token", "expires_at"}
    short = refused(workflows_accounts.use_reset_link, link.token, NewPasswordIn(password="short"))
    assert short.code == "PASSWORD_TOO_SHORT"
    assert workflows_accounts.me(proved(before)).id == sara  # the twin: a refused use ends nothing
    used = workflows_accounts.use_reset_link(link.token, NewPasswordIn(password=PASSWORD))
    assert used.me.email == "sara@example.com"
    assert workflows_accounts.me(proved(used.token)).id == sara
    assert refused(proved, before).code == "SIGN_IN_REQUIRED"  # the session of before
    assert build.sign_in("sara@example.com", PASSWORD).me.id == sara
    assert refused(build.sign_in, "sara@example.com", "the old password").code == "SIGN_IN_FAILED"
    assert ("reset_link_given", sara) in _logged(admin, "reset_link_given")


def test_a_new_link_ends_the_one_before(build):
    admin = build.admin()
    sara = _member(build, "sara")
    first = commands_admin.give_reset_link(admin, sara).token
    second = commands_admin.give_reset_link(admin, sara).token
    assert refused(commands_identity.read_reset_link, first).code == "RESET_LINK_INVALID"
    assert commands_identity.read_reset_link(second).email == "sara@example.com"


def test_a_suspended_account_sets_no_password(build):
    admin = build.admin()
    sara = _member(build, "sara")
    link = commands_admin.give_reset_link(admin, sara).token
    commands_admin.suspend_account(admin, sara, SuspendIn())
    assert refused(workflows_accounts.use_reset_link, link, NewPasswordIn(password=PASSWORD)).code == (
        "ACCOUNT_SUSPENDED")
    commands_admin.reactivate_account(admin, sara)
    assert workflows_accounts.use_reset_link(link, NewPasswordIn(password=PASSWORD)).me.id == sara  # the twin


def test_one_reset_request_waits_per_email(build):
    admin = build.admin()
    _member(build, "sara")
    _member(build, "omar")
    now = utcnow()
    for minutes in (0, 5, 60):  # three requests while the first waits make one
        commands_identity.ask_reset_link(ResetRequestIn(email="Sara@Example.com"), now=now + timedelta(minutes=minutes))
    commands_identity.ask_reset_link(ResetRequestIn(email="nobody@example.com"), now=now)
    bell = commands_views.my_notifications(admin, now=now + timedelta(hours=2))
    assert [(n.kind, n.done_by_name) for n in bell.notifications] == [("reset_link_asked", "sara")]
    # the twin: another account's request is its own
    commands_identity.ask_reset_link(ResetRequestIn(email="omar@example.com"), now=now)
    bell = commands_views.my_notifications(admin, now=now + timedelta(hours=2))
    assert [n.done_by_name for n in bell.notifications] == ["omar", "sara"]


def test_a_reset_request_lapses_after_24_hours(build):
    admin = build.admin()
    _member(build, "sara")
    now = utcnow()
    commands_identity.ask_reset_link(ResetRequestIn(email="sara@example.com"), now=now)
    almost = now + DAY - timedelta(minutes=1)
    assert _waiting(admin, "sara", almost)
    commands_identity.ask_reset_link(ResetRequestIn(email="sara@example.com"), now=almost)  # still one
    assert len(commands_views.my_notifications(admin, now=almost).notifications) == 1
    # after 24 hours with no answer it waits no more, and a new request shows to the admin again
    assert not _waiting(admin, "sara", now + DAY)
    commands_identity.ask_reset_link(ResetRequestIn(email="sara@example.com"), now=now + DAY)
    assert _waiting(admin, "sara", now + DAY)
    assert len(commands_views.my_notifications(admin, now=now + DAY).notifications) == 2


# ── the sign-up setting ──


def test_sign_up_is_closed_by_default(build):
    admin = build.admin()
    newcomer = SignUpIn(name="Newcomer", email="newcomer@example.com", password=PASSWORD)
    assert commands_admin.tool_settings(admin).open_sign_up is False
    assert commands_identity.first_run_state().open_sign_up is False
    assert refused(workflows_accounts.sign_up, newcomer, "en").code == "SIGN_UP_CLOSED"
    assert "newcomer@example.com" not in {a.email for a in commands_admin.admin_accounts(admin).accounts}


def test_sign_up_follows_the_setting(build):
    admin = build.admin()
    newcomer = SignUpIn(name="Newcomer", email="newcomer@example.com", password=PASSWORD)
    assert commands_identity.first_run_state().open_sign_up is False
    assert refused(workflows_accounts.sign_up, newcomer, "ar").code == "SIGN_UP_CLOSED"
    commands_admin.set_open_sign_up(admin, OpenSignUpIn(open_sign_up=True))
    assert commands_identity.first_run_state().open_sign_up is True
    signed_in = workflows_accounts.sign_up(newcomer, "ar")
    assert (signed_in.me.email, signed_in.me.lang, signed_in.me.is_admin) == ("newcomer@example.com", "ar", False)
    assert commands_views.my_projects(proven(signed_in.me.id)).projects == []
    assert refused(workflows_accounts.sign_up, SignUpIn(name="x", email="x@example.com", password="short"),
                   "en").code == "PASSWORD_TOO_SHORT"


def test_sign_up_creates_an_account_with_no_project_when_opened(build):
    # the twin of the closed default: the same request once the admin opened sign-up
    admin = build.admin()
    newcomer = SignUpIn(name="Newcomer", email="newcomer@example.com", password=PASSWORD)
    assert commands_admin.set_open_sign_up(admin, OpenSignUpIn(open_sign_up=True)).open_sign_up is True
    created = workflows_accounts.sign_up(newcomer, "en")
    assert created.me.is_admin is False
    assert commands_views.my_projects(proven(created.me.id)).projects == []
    assert refused(workflows_accounts.sign_up, newcomer, "en").code == "EMAIL_TAKEN"
    # any account creates a project of its own
    workflows_projects.create_project(proven(created.me.id), ProjectCreate(slug="mine", name="Mine"))
    commands_admin.set_open_sign_up(admin, OpenSignUpIn(open_sign_up=False))
    other = newcomer.model_copy(update={"email": "late@example.com"})
    assert refused(workflows_accounts.sign_up, other, "en").code == "SIGN_UP_CLOSED"


# ── the sign-up link: one person into the tool, with no project ──


def test_a_sign_up_link_creates_one_account_with_no_project_while_sign_up_is_closed(build):
    admin = build.admin()
    now = utcnow()
    made = commands_admin.make_sign_up_link(admin, now=now)
    assert made.link.expires_at == now + WEEK and made.link.created_by_name == "Root"
    assert commands_identity.read_sign_up_link(made.token, "en", now=now).expires_at == now + WEEK
    signed_in = workflows_accounts.sign_up_by_link(made.token, NEWCOMER, "ar", now=now)
    assert (signed_in.me.email, signed_in.me.lang, signed_in.me.is_admin) == ("lina@example.com", "ar", False)
    assert commands_views.my_projects(proven(signed_in.me.id)).projects == []
    # used once: the second person who follows the same link is refused, and the page says so too
    again = SignUpIn(name="Other", email="other@example.com", password=PASSWORD)
    assert refused(workflows_accounts.sign_up_by_link, made.token, again, "en", now=now).code == "SIGN_UP_LINK_INVALID"
    assert refused(commands_identity.read_sign_up_link, made.token, "en", now=now).code == "SIGN_UP_LINK_INVALID"
    assert commands_admin.sign_up_links(admin, now=now) == []
    # sign-up stays closed for everyone else
    assert refused(workflows_accounts.sign_up, again, "en").code == "SIGN_UP_CLOSED"
    # the person owns the project they create
    workflows_projects.create_project(proven(signed_in.me.id), ProjectCreate(slug="lina", name="Lina"))
    assert [p.roles for p in commands_views.my_projects(proven(signed_in.me.id)).projects] == [
        ["owner", "tester", "developer"]]


def test_a_sign_up_link_is_refused_a_short_password(build):
    admin = build.admin()
    made = commands_admin.make_sign_up_link(admin)
    short = NEWCOMER.model_copy(update={"password": "short"})
    assert refused(workflows_accounts.sign_up_by_link, made.token, short, "en").code == "PASSWORD_TOO_SHORT"
    assert workflows_accounts.sign_up_by_link(made.token, NEWCOMER, "en").me.email == "lina@example.com"  # still unused


def test_a_sign_up_link_expires_after_7_days(build):
    admin = build.admin()
    now = utcnow()
    made = commands_admin.make_sign_up_link(admin, now=now)
    late = now + WEEK
    assert refused(commands_identity.read_sign_up_link, made.token, "en", now=late).code == "SIGN_UP_LINK_INVALID"
    assert refused(workflows_accounts.sign_up_by_link, made.token, NEWCOMER, "en", now=late).code == (
        "SIGN_UP_LINK_INVALID")
    # listed as expired until the admin cancels it
    assert [link.state for link in commands_admin.sign_up_links(admin, now=late)] == ["expired"]
    # the twin: a minute short of the 7 days it still works
    almost = late - timedelta(minutes=1)
    assert workflows_accounts.sign_up_by_link(made.token, NEWCOMER, "en", now=almost).me.email == "lina@example.com"


def test_a_cancelled_sign_up_link_creates_nothing(build):
    admin = build.admin()
    now = utcnow()
    kept, cancelled = (commands_admin.make_sign_up_link(admin, now=now) for _ in range(2))
    commands_admin.cancel_sign_up_link(admin, cancelled.link.id, now=now)
    assert [link.id for link in commands_admin.sign_up_links(admin, now=now)] == [kept.link.id]
    assert refused(workflows_accounts.sign_up_by_link, cancelled.token, NEWCOMER, "en", now=now).code == (
        "SIGN_UP_LINK_INVALID")
    assert refused(commands_admin.cancel_sign_up_link, admin, cancelled.link.id, now=now).code == (
        "SIGN_UP_LINK_INVALID")
    assert refused(commands_admin.cancel_sign_up_link, admin, 999, now=now).code == "SIGN_UP_LINK_NOT_FOUND"
    assert refused(commands_identity.read_sign_up_link, cancelled.token, "en", now=now).code == "SIGN_UP_LINK_INVALID"
    assert [a.email for a in commands_admin.admin_accounts(admin).accounts] == ["root@example.com"]
    # the twin: the link not cancelled still works
    assert workflows_accounts.sign_up_by_link(kept.token, NEWCOMER, "en", now=now).me.email == "lina@example.com"


def test_a_sign_up_link_refuses_a_taken_email_and_stays_unused(build):
    admin = build.admin()
    made = commands_admin.make_sign_up_link(admin)
    taken = SignUpIn(name="Root again", email="root@example.com", password=PASSWORD)
    assert refused(workflows_accounts.sign_up_by_link, made.token, taken, "en").code == "EMAIL_TAKEN"
    assert workflows_accounts.sign_up_by_link(made.token, NEWCOMER, "en").me.email == "lina@example.com"


def test_the_sign_up_link_goes_to_the_security_log(build):
    admin = build.admin()
    made = commands_admin.make_sign_up_link(admin)
    other = commands_admin.make_sign_up_link(admin)
    commands_admin.cancel_sign_up_link(admin, other.link.id)
    workflows_accounts.sign_up_by_link(made.token, NEWCOMER, "en")
    log = commands_admin.admin_security_log(admin)
    lines = [(e.event_type, e.done_by_name, e.subject_name, e.detail) for e in log.events
             if e.event_type.startswith("sign_up")]
    # each line names its link, so two links that wait are told apart
    first, second = str(made.link.id), str(other.link.id)
    assert lines == [("sign_up_link_used", "Lina", "Root", first), ("sign_up_link_cancelled", "Root", None, second),
                     ("sign_up_link_made", "Root", None, second), ("sign_up_link_made", "Root", None, first)]


def test_moving_the_admin_mark_ends_the_old_admins_sign_up_links(build):
    admin = build.admin()
    _member(build, "sara")
    kept = commands_admin.make_sign_up_link(admin)
    # the twin: the admin's own email only makes a reset link, and the admin's link still works
    commands_identity.recover_admin("root@example.com")
    assert commands_identity.read_sign_up_link(kept.token, "en").created_by_name == "Root"
    commands_identity.recover_admin("sara@example.com")
    assert refused(commands_identity.read_sign_up_link, kept.token, "en").code == "SIGN_UP_LINK_INVALID"
    assert refused(workflows_accounts.sign_up_by_link, kept.token, NEWCOMER, "en").code == "SIGN_UP_LINK_INVALID"
    # nothing waits on the new admin's page: the ended link is gone from the list
    assert commands_admin.sign_up_links(proven("sara")) == []


# ── the admin's way back: the command on the server ──


def test_the_server_command_moves_the_admin_mark(build):
    admin = build.admin()
    sara = _member(build, "sara")
    own = commands_identity.recover_admin("root@example.com")
    assert own.email == "root@example.com" and commands_identity.read_reset_link(own.token).email == own.email
    handed = commands_identity.recover_admin(" Sara@example.com ")
    assert handed.email == "sara@example.com"
    assert [a.person_id for a in commands_admin.admin_accounts(proven("sara")).accounts if a.is_admin] == [sara]
    assert refused(commands_admin.admin_accounts, admin).code == "ADMIN_ONLY"
    assert refused(commands_identity.recover_admin, "nobody@example.com").code == "NO_SUCH_ACCOUNT"
    commands_admin.suspend_account(proven("sara"), admin.person_id, SuspendIn())
    assert refused(commands_identity.recover_admin, "root@example.com").code == "ACCOUNT_SUSPENDED"


# ── what an admin's act reads and costs ──


def test_the_removal_takes_the_same_statements_for_one_project_as_for_four(build, count_queries):
    # the admin's writes are outside the guard of test_query_counts.py, whose rows are one project's: this one grows
    # the number of projects the person belongs to. The loop builds and measures; the comparison comes after it.
    admin = build.admin()
    counts, left = [], []
    for key, projects in (("sara", 1), ("omar", 4)):
        person = _member(build, key)
        for i in range(projects):
            build.project(f"{key}-{i}", alone=True, who=key)
        commands_admin.suspend_account(admin, person, SuspendIn())
        with count_queries(None) as statements:
            commands_admin.remove_from_all_projects(admin, person)
        counts.append(len(statements))
        left.append(commands_admin.memberships_of(admin, person).memberships)
    assert (counts[0] == counts[1], counts[0] > 0, left) == (True, True, [[], []]), counts
    assert [p.has_active_owner for p in commands_admin.projects_overview(admin) if p.slug != "alpha"] == [False] * 5


def test_an_admins_act_is_logged_with_the_address_its_proven_person_carries(build):
    # Mutation: record with `ip=None` in `admin.commands.make_sign_up_link`; this goes red.
    admin = build.admin()
    commands_admin.make_sign_up_link(proven(admin.person_id, ip="203.0.113.7"))
    newest = commands_admin.admin_security_log(admin).events[0]
    assert (newest.event_type, newest.ip) == ("sign_up_link_made", "203.0.113.7")


def test_the_admins_accounts_read_carries_the_sign_up_links(build):
    admin = build.admin()
    made = commands_admin.make_sign_up_link(admin)
    read = commands_admin.admin_accounts(admin)
    assert [link.id for link in read.sign_up_links] == [made.link.id]
    assert read.sign_up_links == commands_admin.sign_up_links(admin)
    assert [a.email for a in read.accounts] == ["root@example.com"]


def test_the_admins_first_log_page_names_the_projects(build):
    admin = build.admin()
    _member(build, "sara")
    build.project("gamma", "Gamma", alone=True, who="sara")
    build.sign_in("root@example.com", PASSWORD)  # a second event: a second page
    first = commands_admin.admin_security_log(admin, limit=1)
    assert [(p.slug, p.name) for p in first.projects] == [("gamma", "Gamma"), ("alpha", "مشروع ألفا")]  # by name
    assert first.total > 1, "the log holds one event: the second page below proves nothing"
    second = commands_admin.admin_security_log(admin, offset=1, limit=1)
    assert second.events and second.projects == []


# Mutation: in `admin.admin_accounts` or `admin.memberships_of`, drop `Person.retired_at.is_(None)`; its assert fails.
def test_the_admin_counts_and_names_active_agents_alone(build):
    admin = build.admin()
    claude = commands_projects.create_agent(admin, AgentName(name="Claude"))
    scout = commands_projects.create_agent(admin, AgentName(name="Scout"))
    commands_projects.retire_agent(admin, claude.id)
    mine = next(a for a in commands_admin.admin_accounts(admin).accounts if a.person_id == admin.person_id)
    assert mine.agent_count == 1
    assert commands_admin.memberships_of(admin, admin.person_id).agents == [scout.display_name]
