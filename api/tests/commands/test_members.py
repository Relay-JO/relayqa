"""The members' commands, called in-process: an owner brings
people in, into their account, by a link or by email, grants and changes roles, and removes members; the owner role is
granted on acceptance; a project never loses its last owner; what another person did reaches a person in their bell.

What REST adds (the cookie of an account made from a link, the bell that renews no session, the bell's identity) is in
`tests/entries/rest/test_members.py`; the link's stored hash in `tests/database/test_members.py`; two owners acting at
once in `tests/commands/test_membership_serialization.py`.
"""
import re
from datetime import timedelta

import pytest

from app.admin import commands as commands_admin
from app.identity import commands as commands_identity
from app.admin.shapes import SuspendIn
from app.projects.world import in_project
from app.views import commands as commands_views
from app.projects import commands as commands_projects
from app.workflows import mail as workflows_mail
from app.workflows.accounts import sign_in
from app.infrastructure.db import utcnow
from app.identity.shapes import InvitationAccountIn, SignIn
from app.infrastructure.shapes import NotificationsRead
from app.projects.shapes import InviteByLinkIn, InviteIn, RolesIn
from tests.build import AGENT_KEY, PASSWORD, person_id, proven, set_mail_server
from tests.commands.conftest import logged_details, proved, read_bell, read_ticket, refused
from app.workflows import members as workflows_members
from app.workflows import bell as workflows_bell
from app.workflows import accounts as workflows_accounts

OWNER_NAME = "ليث"  # the name of the test project's owner (tests/build.py, PEOPLE)
ACCOUNT = InvitationAccountIn(name="Newcomer", email="newcomer@example.com", password=PASSWORD)
HOUR = timedelta(hours=1)


def _human(build, key: str, *roles: str) -> int:
    """Add a human with an account whose email is `<key>@example.com`, a member with these roles when any; answer the id."""
    person = build.person(key, *roles)
    build.account(key)
    return person


def _my_roles(world, who) -> list[str]:
    """Return the roles the person holds in the project, as the frame names them."""
    with world(who) as ctx:
        return commands_views.bootstrap(ctx).my_roles


def _members_by_name(world, who="owner") -> dict:
    """Return the project's members by name, as the person reads them."""
    with world(who) as ctx:
        return {m.name: m for m in commands_views.member_list(ctx).members}


def _logged(world, who="owner") -> list:
    """Return the project's security log, newest first, as the person reads it."""
    with world(who) as ctx:
        return commands_views.project_security_log(ctx).events


def _invite(world, email: str, *roles: str, who="owner", now=None, lang="en"):
    """Invite the address with these roles (tester when none) as the person; answer the invitation."""
    with world(who, lang=lang) as ctx:
        return commands_projects.invite(ctx, InviteIn(email=email, roles=list(roles or ["tester"])), now=now)


def _make_owner(world, key: str) -> None:
    """Grant the owner role to the member with this key as the owner, and let them accept it."""
    with world("owner") as ctx:
        grant = commands_projects.grant_owner(ctx, person_id(key))
    commands_projects.accept_owner_grant(proven(key), grant.id)


def _guess(world, n: int, now, *, who="owner") -> None:
    """Ask about `n` emails with no account, each answered NO_SUCH_ACCOUNT, at this time."""
    codes = [refused(_invite, world, f"nobody{i}@example.com", who=who, now=now).code for i in range(n)]
    assert codes == ["NO_SUCH_ACCOUNT"] * n


def _email_on(build, *, on=True):
    """Run the first run, save a mail server as its admin and turn email on unless told not to; answer the admin."""
    admin = build.admin()
    set_mail_server(admin, on=on)
    return admin


# ── invitations by link ──


def test_invitation_carries_its_roles(world, build):
    link = build.invite_link("tester", "developer")
    assert (link.invitation.kind, link.invitation.roles) == ("link", ["tester", "developer"])
    newcomer = workflows_accounts.accept_invitation_with_account(link.token, ACCOUNT, "en")
    assert _my_roles(world, newcomer.me.id) == ["tester", "developer"]
    # the twin: the roles chosen are the ones given, so another link gives another set
    second = build.newcomer("developer", email="second@example.com")
    assert _my_roles(world, second.me.id) == ["developer"]


def test_an_invitation_with_an_account_logs_the_join_and_the_sign_in_at_the_address(world, build):
    # Mutations: drop the `member_added` record in `invitations.join`, or open the session with `open_session` in place
    # of `accounts.start_session` (no `sign_in` row); each line below goes red.
    address = "203.0.113.7"
    link = build.invite_link("tester")
    newcomer = workflows_accounts.accept_invitation_with_account(link.token, ACCOUNT, "en", ip=address)
    joined = _logged(world)[0]
    assert (joined.event_type, joined.done_by_name, joined.subject_name, joined.detail, joined.ip) == (
        "member_added", OWNER_NAME, "Newcomer", "tester", address)
    signed = commands_views.my_sign_ins(proven(newcomer.me.id, ip=address)).events[0]
    assert (signed.event_type, signed.done_by_name, signed.ip) == ("sign_in", "Newcomer", address)


@pytest.mark.parametrize("roles, code", [
    pytest.param(["tester", "owner"], "OWNER_ROLE_BY_GRANT", id="the-owner-role"),
    pytest.param([], "ROLES_REQUIRED", id="no-role"),
    pytest.param(["viewer"], "ROLE_UNKNOWN", id="an-unknown-role"),
])
def test_an_invitation_link_takes_known_roles_and_never_the_owner_role(world, build, roles, code):
    with world("owner") as ctx:
        assert refused(commands_projects.invite_by_link, ctx, InviteByLinkIn(roles=roles)).code == code
    assert build.invite_link("tester").token  # the twin


def test_an_invitation_into_an_account_never_carries_the_owner_role(world, build):
    _human(build, "sara")
    assert refused(_invite, world, "sara@example.com", "owner").code == "OWNER_ROLE_BY_GRANT"
    assert _invite(world, "sara@example.com", "tester").kind == "account"  # the twin


def test_invitation_is_used_once(world, build):
    link = build.invite_link()
    workflows_accounts.accept_invitation_with_account(link.token, ACCOUNT, "en")
    late = ACCOUNT.model_copy(update={"email": "late@example.com"})
    assert refused(workflows_accounts.accept_invitation_with_account, link.token, late, "en").code == \
        "INVITATION_INVALID"
    # a person signed in meets the same answer, and the link shows nothing
    _human(build, "sara")
    assert refused(commands_projects.accept_invitation, proven("sara"), link=link.token).code == "INVITATION_INVALID"
    assert refused(commands_projects.read_invitation, link.token, "en").code == "INVITATION_INVALID"


def test_the_link_shows_what_it_brings_a_person_to(world, build):
    link = build.invite_link("tester")
    page = commands_projects.read_invitation(link.token, "en")
    assert (page.project_slug, page.roles, page.invited_by_name) == ("alpha", ["tester"], OWNER_NAME)
    # the twin of the unknown link
    assert refused(commands_projects.read_invitation, "not-a-token", "en").code == "INVITATION_INVALID"


def test_a_signed_in_person_joins_with_a_link(world, build):
    _human(build, "sara")
    link = build.invite_link("developer")
    assert commands_projects.accept_invitation(proven("sara"), link=link.token).project_slug == "alpha"
    assert _my_roles(world, "sara") == ["developer"]
    assert refused(commands_projects.accept_invitation, proven("sara"), link=link.token).code == "INVITATION_INVALID"


def test_cancelled_invitation_is_refused(world, build):
    link = build.invite_link()
    assert commands_projects.read_invitation(link.token, "en").project_slug == "alpha"  # the twin: before the cancel
    with world("owner") as ctx:
        commands_projects.cancel_invitation(ctx, link.invitation.id)
    assert refused(workflows_accounts.accept_invitation_with_account, link.token, ACCOUNT, "en").code == \
        "INVITATION_INVALID"
    with world("owner") as ctx:
        assert commands_projects.pending_invitations(ctx) == []
        # cancelling it again is refused, and so is the id of no invitation
        assert refused(commands_projects.cancel_invitation, ctx, link.invitation.id).code == "INVITATION_INVALID"
        assert refused(commands_projects.cancel_invitation, ctx, 99999).code == "INVITATION_NOT_FOUND"


def test_a_person_without_account_joins_from_the_link_while_sign_up_is_closed(world, build):
    # there is no sign-up for them: the link is the one way in for a new person
    credentials = SignIn(email=ACCOUNT.email, password=PASSWORD)
    assert refused(sign_in, credentials).code == "SIGN_IN_FAILED"
    joined = build.newcomer()
    assert (joined.me.email, joined.me.is_admin) == (ACCOUNT.email, False)
    assert _my_roles(world, joined.me.id) == ["tester"]
    # the account works on its own after: the person signs in with the password they chose
    assert sign_in(credentials).me.id == joined.me.id


def test_an_invitation_is_accepted_by_its_link_or_its_id_alone(build):
    # a person asks for exactly one of the link and the id: neither is a bug of the caller
    _human(build, "sara")
    with pytest.raises(ValueError):
        commands_projects.accept_invitation(proven("sara"))


# ── what the members page shows ──


def test_members_carry_their_email_and_when_they_were_last_active(world, build):
    joined = build.newcomer()  # a session was opened for them as they joined
    build.agent("owner", "tester", name="Helper")
    listed = _members_by_name(world)
    assert (listed["Newcomer"].email, listed["Newcomer"].last_active_at is not None) == (ACCOUNT.email, True)
    helper = listed[f"Helper ({OWNER_NAME}'s agent)"]
    assert (helper.email, helper.owner_id, helper.last_active_at) == (None, listed[OWNER_NAME].id, None)
    assert listed["Newcomer"].id == joined.me.id


def test_an_invitation_names_the_email_it_was_sent_to(world, build):
    _human(build, "omar")
    assert _invite(world, "omar@example.com").invited_email == "omar@example.com"
    assert build.invite_link().invitation.invited_email is None  # the twin: a link names no email


def test_the_members_read_carries_the_invitations_for_an_owner_alone(world, build):
    _human(build, "sara")
    _human(build, "tester", "tester")
    sent = _invite(world, "sara@example.com")
    with world("owner") as ctx:
        assert commands_views.member_list(ctx).invitations == commands_projects.pending_invitations(ctx)
        assert [i.id for i in commands_views.member_list(ctx).invitations] == [sent.id]
    with world("tester") as ctx:
        assert commands_views.member_list(ctx).invitations == []


# The project's people: the owner, then the developer, a human added after them, then the owner's agent, added last.
# Mutation: in `members_page.member_rows`, sort by `(member.kind != "human", member.id)`; the agent falls after the developer.
def test_members_list_an_agent_after_its_owner(world):
    with world("owner") as ctx:
        listed = commands_views.member_list(ctx).members
    assert [(m.id, m.kind) for m in listed] == [(person_id("owner"), "human"), (person_id(AGENT_KEY), "agent"),
                                                (person_id("dev"), "human")]
    assert listed[1].owner_id == listed[0].id


def test_the_account_of_a_new_member_is_a_human_without_admin_mark(world, build):
    build.newcomer()
    got = _members_by_name(world)["Newcomer"]
    assert (got.kind, got.roles) == ("human", ["tester"])


# ── invitations into an account ──


def test_an_account_is_invited_into_its_account(world, build):
    _human(build, "sara")
    sent = _invite(world, "sara@example.com", "tester", "developer")
    assert (sent.kind, sent.invited_name) == ("account", "sara")
    # it shows in the invited person's list, and in their bell with its roles and a question
    mine = commands_projects.my_invitations(proven("sara"))
    assert [(i.id, i.project_slug, i.roles) for i in mine] == [(sent.id, "alpha", ["tester", "developer"])]
    bell = read_bell("sara")
    line = bell.notifications[0]
    assert (bell.unread, line.kind, line.project_slug, line.subject_id, line.needs_answer, line.done_by_name) == (
        1, "invitation", "alpha", sent.id, True, OWNER_NAME)
    # accepting makes them a member with its roles; the invitation and the question are gone
    assert commands_projects.accept_invitation(proven("sara"), invitation_id=sent.id).project_slug == "alpha"
    assert _my_roles(world, "sara") == ["tester", "developer"]
    assert commands_projects.my_invitations(proven("sara")) == []
    assert read_bell("sara").notifications[0].needs_answer is False
    with world("owner") as ctx:
        assert commands_projects.pending_invitations(ctx) == []


def test_a_declined_invitation_adds_no_member(world, build):
    _human(build, "sara")
    sent = _invite(world, "sara@example.com")
    commands_projects.decline_invitation(proven("sara"), sent.id)
    assert refused(_my_roles, world, "sara").code == "PROJECT_NOT_FOUND"  # not a member
    assert commands_projects.my_invitations(proven("sara")) == []
    assert refused(commands_projects.accept_invitation, proven("sara"), invitation_id=sent.id).code == \
        "INVITATION_INVALID"
    # the twin: the one who sent it was told, and may invite again
    assert [n.kind for n in read_bell("owner").notifications] == ["invitation_declined"]
    assert _invite(world, "sara@example.com").kind == "account"


def test_an_invitation_into_an_account_is_for_that_person_alone(world, build):
    _human(build, "sara")
    _human(build, "omar")
    sent = _invite(world, "sara@example.com")
    assert refused(commands_projects.accept_invitation, proven("omar"), invitation_id=sent.id).code == \
        "INVITATION_INVALID"
    assert refused(_my_roles, world, "omar").code == "PROJECT_NOT_FOUND"
    assert commands_projects.accept_invitation(proven("sara"), invitation_id=sent.id).project_slug  # the twin


def test_one_invitation_waits_at_a_time(world, build):
    _human(build, "sara")
    assert _invite(world, "sara@example.com").state == "waiting"
    assert refused(_invite, world, "sara@example.com").code == "INVITATION_PENDING"


def test_a_member_is_not_invited_again(world, build):
    _human(build, "omar", "tester")
    assert refused(_invite, world, "omar@example.com").code == "MEMBER_EXISTS"
    _human(build, "sara")
    assert _invite(world, "sara@example.com").state == "waiting"  # the twin: a person who is no member


def test_an_invitation_to_no_account_is_recorded(world, build):
    refusal = refused(_invite, world, "Nobody@Example.com")
    assert (refusal.code, refusal.params) == ("NO_SUCH_ACCOUNT", {"email": "nobody@example.com"})
    [event] = [e for e in _logged(world) if e.event_type == "invitation_no_account"]
    assert (event.done_by_name, event.project_slug, event.detail) == (OWNER_NAME, "alpha", "nobody@example.com")
    # the twin: an email with an account records nothing, and a malformed one is no guess
    _human(build, "sara")
    assert _invite(world, "sara@example.com")
    assert refused(_invite, world, "nonsense").code == "EMAIL_INVALID"
    assert [e.event_type for e in _logged(world)].count("invitation_no_account") == 1


# ── the days an invitation and an owner grant live ──


def test_invitation_expires_after_7_days(world, build):
    now = utcnow()
    link = build.invite_link(now=now)
    # the twin: a day short of the seven, the link still shows its project and brings a person in
    page = commands_projects.read_invitation(link.token, "en", now=now + timedelta(days=6, hours=23))
    assert page.project_slug == "alpha"
    assert refused(commands_projects.read_invitation, link.token, "en", now=now + timedelta(days=7)).code == \
        "INVITATION_INVALID"
    late = refused(workflows_accounts.accept_invitation_with_account, link.token, ACCOUNT, "en",
                   now=now + timedelta(days=7, minutes=1))
    assert late.code == "INVITATION_INVALID"
    joined = workflows_accounts.accept_invitation_with_account(link.token, ACCOUNT, "en", now=now + timedelta(days=6))
    assert (joined.me.email, joined.me.projects) == ("newcomer@example.com", 1)  # the card counts the project joined


def test_an_owner_lists_an_expired_invitation_until_it_is_cancelled(world, build):
    _human(build, "sara")
    now = utcnow()
    sent = _invite(world, "sara@example.com", now=now)
    with world("owner") as ctx:
        later = commands_projects.pending_invitations(ctx, now=now + timedelta(days=8))
        assert [(i.id, i.state) for i in later] == [(sent.id, "expired")]
        assert [i.state for i in commands_projects.pending_invitations(ctx, now=now)] == ["waiting"]
    assert commands_projects.my_invitations(proven("sara"), now=now + timedelta(days=8)) == []
    assert len(commands_projects.my_invitations(proven("sara"), now=now + timedelta(days=6))) == 1
    # the expired one is cancelled off the owners' list, as its button says
    with world("owner") as ctx:
        commands_projects.cancel_invitation(ctx, sent.id, now=now + timedelta(days=8))
        assert commands_projects.pending_invitations(ctx, now=now + timedelta(days=8)) == []


def test_an_owner_grant_lapses_after_3_days(world, build):
    _human(build, "tester", "tester")
    _human(build, "omar", "tester")
    now = utcnow()
    with world("owner") as ctx:
        lapses = commands_projects.grant_owner(ctx, person_id("tester"), now=now)
        kept = commands_projects.grant_owner(ctx, person_id("omar"), now=now)
    late = refused(commands_projects.accept_owner_grant, proven("tester"), lapses.id, now=now + timedelta(days=3))
    assert late.code == "OWNER_GRANT_INVALID"
    # the twin, at 2 days: the grant of the same age is still the member's to answer
    assert commands_projects.accept_owner_grant(proven("omar"), kept.id, now=now + timedelta(days=2)).project_slug \
        == "alpha"
    with world("owner") as ctx:
        assert commands_views.member_list(ctx, now=now + timedelta(days=3)).owner_grants == []
        # a lapsed grant waits no more: a new one to the same member is made
        again = commands_projects.grant_owner(ctx, person_id("tester"), now=now + timedelta(days=4))
    assert commands_projects.accept_owner_grant(proven("tester"), again.id, now=now + timedelta(days=5)).project_slug


# ── the hour of unknown emails ──


def test_the_eleventh_unknown_email_in_an_hour_is_refused(world, build):
    now = utcnow()
    _guess(world, 10, now)
    error = refused(_invite, world, "another@example.com", now=now + timedelta(minutes=10))
    assert (error.code, error.params) == ("INVITATION_LIMIT_REACHED", {"limit": 10, "minutes": 50})
    # whatever the email: one that has an account is refused too, and nothing is invited
    _human(build, "sara")
    assert refused(_invite, world, "sara@example.com", now=now + timedelta(minutes=10)).code == \
        "INVITATION_LIMIT_REACHED"
    with world("owner") as ctx:
        assert commands_projects.pending_invitations(ctx, now=now) == []


def test_the_tenth_unknown_email_in_an_hour_passes(world):
    now = utcnow()
    _guess(world, 9, now)
    _guess(world, 1, now + timedelta(minutes=1))  # the tenth: answered as the first nine were, not refused


def test_an_invitation_that_reaches_an_account_is_not_counted(world, build):
    now = utcnow()
    _guess(world, 9, now)
    for i in range(4):
        _human(build, f"friend{i}")
        _invite(world, f"friend{i}@example.com", now=now)
    _guess(world, 1, now)  # the tenth unknown still passes: four invitations that reached an account counted for nothing
    assert refused(_invite, world, "x@example.com", now=now).code == "INVITATION_LIMIT_REACHED"


def test_the_limit_is_the_persons_across_two_projects(world, build):
    # Mutation: count the unknown emails per project instead of per person; this goes red.
    build.project("beta", "Beta")
    now = utcnow()
    _guess(world, 5, now)
    with in_project("beta", proven("owner")) as ctx:
        codes = [refused(commands_projects.invite, ctx, InviteIn(email=f"elsewhere{i}@example.com", roles=["tester"]),
                         now=now).code for i in range(5)]
    assert codes == ["NO_SUCH_ACCOUNT"] * 5
    with in_project("beta", proven("owner")) as ctx:
        assert refused(commands_projects.invite, ctx, InviteIn(email="one-more@example.com", roles=["tester"]),
                       now=now).code == "INVITATION_LIMIT_REACHED"
    assert refused(_invite, world, "one-more@example.com", now=now).code == "INVITATION_LIMIT_REACHED"


def test_after_the_hour_the_person_asks_again(world):
    now = utcnow()
    _guess(world, 10, now)
    assert refused(_invite, world, "a@example.com", now=now + HOUR - timedelta(seconds=1)).code == \
        "INVITATION_LIMIT_REACHED"
    _guess(world, 1, now + HOUR + timedelta(seconds=1))


def test_the_limit_is_each_persons_own(world, build):
    # a second owner has their own hour: the first person's answers are none of theirs
    _human(build, "tester", "owner", "tester")
    now = utcnow()
    _guess(world, 10, now)
    _guess(world, 1, now, who="tester")


# ── the log's address ──


def test_a_members_command_logs_the_address_its_proven_person_carries(build):
    # Mutation: record with `ip=None` in `workflows.members.remove_member`; this goes red.
    sara = _human(build, "sara", "tester")
    with in_project("alpha", proven("owner", ip="203.0.113.7")) as ctx:
        workflows_members.remove_member(ctx, sara)
        newest = commands_views.project_security_log(ctx).events[0]
    assert (newest.event_type, newest.ip) == ("member_removed", "203.0.113.7")


def test_every_members_command_that_records_logs_the_address_of_its_proven_person(world, build):
    # Mutation: record with `ip=None` in any one of these commands of `projects.commands`; its event goes red below.
    address = "203.0.113.7"
    sara = _human(build, "sara", "tester")
    agent = person_id(build.agent("owner", name="Helper"))
    with in_project("alpha", proven("owner", ip=address)) as ctx:
        assert refused(commands_projects.invite, ctx, InviteIn(email="nobody@example.com", roles=["tester"])).code \
            == "NO_SUCH_ACCOUNT"
        workflows_members.change_roles(ctx, sara, RolesIn(roles=["tester", "developer"]))
        commands_projects.cancel_owner_grant(ctx, commands_projects.grant_owner(ctx, sara).id)
        commands_projects.add_my_agent(ctx, agent, ["tester"])
        commands_projects.remove_my_agent(ctx, agent)
    with in_project("alpha", proven(sara, ip=address)) as ctx:
        workflows_members.leave_project(ctx)
    # the twin: every kind of event is there, so an address that is missing cannot hide behind a missing event; the
    # newest of each kind is this test's (alpha's making logged the owner's roles, with no address)
    assert {e.event_type: e.ip for e in reversed(_logged(world))} == dict.fromkeys(
        ["invitation_no_account", "roles_changed", "owner_granted", "owner_grant_cancelled", "member_added",
         "member_removed", "member_left"], address)


# ── owner grants ──


def test_owner_grant_waits_for_acceptance(world, build):
    tester = _human(build, "tester", "tester")
    with world("owner") as ctx:
        grant = commands_projects.grant_owner(ctx, tester)
    assert (grant.person_name, grant.granted_by_name, grant.drop_mine) == ("tester", OWNER_NAME, False)
    assert _my_roles(world, "tester") == ["tester"]  # offered, not given
    with world("owner") as ctx:
        assert [g.id for g in commands_views.member_list(ctx).owner_grants] == [grant.id]
    line = read_bell("tester").notifications[0]
    assert (line.kind, line.needs_answer, line.subject_id) == ("owner_grant", True, grant.id)
    # a second offer to the same member waits for the first
    with world("owner") as ctx:
        assert refused(commands_projects.grant_owner, ctx, tester).code == "OWNER_GRANT_PENDING"
    assert commands_projects.accept_owner_grant(proven("tester"), grant.id).project_slug == "alpha"
    assert _my_roles(world, "tester") == ["owner", "tester"]
    with world("owner") as ctx:
        assert commands_views.member_list(ctx).owner_grants == []
    assert refused(commands_projects.accept_owner_grant, proven("tester"), grant.id).code == "OWNER_GRANT_INVALID"
    # the granter was told, and the log has both lines
    assert read_bell("owner").notifications[0].kind == "owner_grant_accepted"
    kinds = {e.event_type for e in _logged(world)}
    assert ({"owner_granted", "owner_accepted"} <= kinds, "owner_transferred" in kinds) == (True, False)


@pytest.mark.parametrize("member, code", [
    pytest.param("owner", "MEMBER_ALREADY_OWNER", id="an-owner"),
    pytest.param(AGENT_KEY, "AGENT_CANNOT_BE_OWNER", id="an-agent"),
    pytest.param(None, "MEMBER_NOT_FOUND", id="no-member"),
])
def test_an_owner_grant_is_made_to_a_member_who_is_not_an_owner_nor_an_agent(world, build, member, code):
    with world("owner") as ctx:
        assert refused(commands_projects.grant_owner, ctx, person_id(member) if member else 99999).code == code
    assert build.grant_owner(build.person("tester", "tester"))  # the twin: a member who is neither


def test_a_declined_owner_grant_makes_no_owner(world, build):
    tester = _human(build, "tester", "tester")
    grant = build.grant_owner(tester)
    commands_projects.decline_owner_grant(proven("tester"), grant)
    assert _my_roles(world, "tester") == ["tester"]
    assert refused(commands_projects.accept_owner_grant, proven("tester"), grant).code == "OWNER_GRANT_INVALID"
    assert read_bell("owner").notifications[0].kind == "owner_grant_declined"
    assert "owner_declined" in [e.event_type for e in _logged(world)]


def test_a_cancelled_owner_grant_is_refused(world, build):
    tester = _human(build, "tester", "tester")
    grant = build.grant_owner(tester)
    with world("owner") as ctx:
        commands_projects.cancel_owner_grant(ctx, grant)
    assert refused(commands_projects.accept_owner_grant, proven("tester"), grant).code == "OWNER_GRANT_INVALID"
    assert _my_roles(world, "tester") == ["tester"]
    with world("owner") as ctx:
        assert refused(commands_projects.cancel_owner_grant, ctx, grant).code == "OWNER_GRANT_INVALID"
        assert refused(commands_projects.cancel_owner_grant, ctx, 99999).code == "OWNER_GRANT_NOT_FOUND"
    # the twin: a new offer is made, and accepted
    assert commands_projects.accept_owner_grant(proven("tester"), build.grant_owner(tester)).project_slug == "alpha"


def test_an_owner_grant_is_the_members_to_answer(world, build):
    tester = _human(build, "tester", "tester")
    _human(build, "omar", "tester")
    grant = build.grant_owner(tester)
    assert refused(commands_projects.accept_owner_grant, proven("omar"), grant).code == "OWNER_GRANT_INVALID"
    assert _my_roles(world, "omar") == ["tester"]
    assert commands_projects.accept_owner_grant(proven("tester"), grant).project_slug == "alpha"  # the twin


def test_an_owner_grant_ends_when_its_granter_stops_being_an_owner(world, build):
    tester = _human(build, "tester", "tester")
    _human(build, "omar", "tester")
    _make_owner(world, "omar")
    with world("omar") as ctx:
        grant = commands_projects.grant_owner(ctx, tester)
        # the owner gives up the role: allowed, another owner (owner) remains
        workflows_members.change_roles(ctx, person_id("omar"), RolesIn(roles=["tester"]))
    assert refused(commands_projects.accept_owner_grant, proven("tester"), grant.id).code == "OWNER_GRANT_INVALID"
    assert _my_roles(world, "tester") == ["tester"]
    # it ended at once: the bell asks no answer, the project lists no offer, and a new one to the member is made
    assert read_bell("tester").notifications[0].needs_answer is False
    with world("owner") as ctx:
        assert commands_views.member_list(ctx).owner_grants == []
    assert build.grant_owner(tester)


def test_transfer_drops_the_granters_owner_role_on_acceptance(world, build):
    tester = _human(build, "tester", "tester")
    with world("owner") as ctx:
        grant = commands_projects.grant_owner(ctx, tester, True)
    assert _my_roles(world, "owner") == ["owner", "tester"]  # still an owner while the offer waits
    commands_projects.accept_owner_grant(proven("tester"), grant.id)
    assert _my_roles(world, "tester") == ["owner", "tester"]
    # the granter lost the owner role at once and kept the tester role
    assert _my_roles(world, "owner") == ["tester"]
    assert "owner_transferred" in [e.event_type for e in _logged(world, "tester")]


# The bell's line says a transfer as a field of its own. Mutation: in `_read_detail`, answer
# `transfer` False always; the first assert fails.
def test_an_owner_grant_line_says_whether_it_is_a_transfer(world, build):
    tester = _human(build, "tester", "tester")
    omar = _human(build, "omar", "tester")
    with world("owner") as ctx:
        commands_projects.grant_owner(ctx, tester, True)
        commands_projects.grant_owner(ctx, omar, False)
    [transfer] = [n for n in read_bell("tester").notifications if n.kind == "owner_grant"]
    assert (transfer.transfer, transfer.roles, transfer.facts) == (True, [], None)
    [offer] = [n for n in read_bell("omar").notifications if n.kind == "owner_grant"]
    assert offer.transfer is False  # the twin: an owner grant that is no transfer


# ── owners' roles are their own ──


def test_an_owner_cannot_change_or_remove_another_owner(world, build):
    other = _human(build, "tester", "tester")
    _make_owner(world, "tester")
    with world("owner") as ctx:
        assert refused(workflows_members.change_roles, ctx, other, RolesIn(roles=["developer"])).code == \
            "OWNER_CHANGES_OWN_ROLES"
        assert refused(workflows_members.remove_member, ctx, other).code == "OWNER_CHANGES_OWN_ROLES"
    assert _my_roles(world, "tester") == ["owner", "tester"]
    # the twin: they change their own roles, and an owner changes a member who is no owner
    with world("tester") as ctx:
        workflows_members.change_roles(ctx, other, RolesIn(roles=["owner", "developer"]))
    assert _my_roles(world, "tester") == ["owner", "developer"]
    _human(build, "omar", "tester")
    build.roles("omar", "developer")
    assert _my_roles(world, "omar") == ["developer"]


@pytest.mark.parametrize("roles, code", [
    pytest.param(["owner"], "OWNER_ROLE_BY_GRANT", id="the-owner-role"),
    pytest.param([], "ROLES_REQUIRED", id="no-role"),
])
def test_the_owner_role_is_never_set_with_the_roles(world, build, roles, code):
    tester = _human(build, "tester", "tester")
    with world("owner") as ctx:
        assert refused(workflows_members.change_roles, ctx, tester, RolesIn(roles=roles)).code == code
    assert _my_roles(world, "tester") == ["tester"]


def test_a_member_who_gets_new_roles_is_told(world, build):
    _human(build, "tester", "tester")
    build.roles("tester", "tester", "developer")
    line = read_bell("tester").notifications[0]
    assert (line.kind, line.done_by_name, line.roles, line.project_slug) == (
        "roles_changed", OWNER_NAME, ["tester", "developer"], "alpha")
    newest = [e.detail for e in _logged(world) if e.event_type == "roles_changed"][0]
    assert newest == "tester -> tester,developer"


def test_an_owner_who_changes_their_own_roles_tells_no_one(build):
    build.account("owner")
    build.roles("owner", "owner")
    assert read_bell("owner").notifications == []


# ── leaving, removing, and the last owner ──


def test_a_member_leaves_by_themself(world, build):
    _human(build, "tester", "tester")
    with world("tester") as ctx:
        workflows_members.leave_project(ctx)
    assert refused(_my_roles, world, "tester").code == "PROJECT_NOT_FOUND"
    assert "tester" not in _members_by_name(world)
    assert "member_left" in [e.event_type for e in _logged(world)]


@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx: workflows_members.leave_project(ctx), id="leave"),
    pytest.param(lambda ctx: workflows_members.remove_member(ctx, person_id("owner")), id="remove"),
    pytest.param(lambda ctx: workflows_members.change_roles(ctx, person_id("owner"), RolesIn(roles=["tester"])),
                 id="drop-the-role"),
])
def test_last_owner_cannot_leave_or_be_removed(world, act):
    with world("owner") as ctx:
        assert refused(act, ctx).code == "LAST_OWNER"
    assert _my_roles(world, "owner") == ["owner", "tester"]


def test_after_a_second_owner_accepted_the_first_leaves_and_the_second_is_the_last(world, build):
    _human(build, "tester", "tester")
    _make_owner(world, "tester")
    with world("owner") as ctx:
        workflows_members.leave_project(ctx)
    with world("tester") as ctx:
        assert refused(workflows_members.leave_project, ctx).code == "LAST_OWNER"


def test_removed_member_sees_nothing_at_once(world, build):
    tester = _human(build, "tester", "tester")
    bug = build.ticket(node=build.section().id)
    build.act(bug, "comment", who="tester", body="by the tester")
    assert read_ticket(world, bug, who="tester").code == bug  # the twin: a member sees the project
    with world("owner") as ctx:
        workflows_members.remove_member(ctx, tester)
    assert refused(read_ticket, world, bug, who="tester").code == "PROJECT_NOT_FOUND"
    # what they did stays theirs, named, on the timeline
    assert [e.done_by_key for e in read_ticket(world, bug).events if e.body == "by the tester"] == ["tester"]
    assert "member_removed" in [e.event_type for e in _logged(world)]
    with world("owner") as ctx:
        assert refused(workflows_members.remove_member, ctx, tester).code == "MEMBER_NOT_FOUND"


# ── agents ──


def test_a_human_adds_and_removes_their_own_agent(world, build):
    agent = person_id(build.agent("owner", name="Helper"))
    with world("owner") as ctx:
        commands_projects.add_my_agent(ctx, agent, ["tester"])
        commands_projects.remove_my_agent(ctx, agent)
        assert refused(commands_projects.remove_my_agent, ctx, agent).code == "MEMBER_NOT_FOUND"


def test_an_agent_never_holds_the_owner_role(world, build):
    helper = f"Helper ({OWNER_NAME}'s agent)"
    key = build.agent("owner", name="Helper")
    agent = person_id(key)
    with world("owner") as ctx:
        # the owner holds it, and still may not give it
        assert refused(commands_projects.add_my_agent, ctx, agent, ["owner"]).code == "AGENT_CANNOT_BE_OWNER"
    assert helper not in _members_by_name(world)
    build.add_agent(key, "tester")  # the twin
    assert _members_by_name(world)[helper].roles == ["tester"]
    # nor does an owner grant reach it, nor a change of its roles
    with world("owner") as ctx:
        assert refused(commands_projects.grant_owner, ctx, agent).code == "AGENT_CANNOT_BE_OWNER"
        assert refused(workflows_members.change_roles, ctx, agent, RolesIn(roles=["owner"])).code == \
            "AGENT_CANNOT_BE_OWNER"


def test_agent_roles_never_exceed_its_owners(world, build):
    _human(build, "sara", "tester")
    agent = person_id(build.agent("sara", name="Helper"))
    with world("sara") as ctx:
        error = refused(commands_projects.add_my_agent, ctx, agent, ["tester", "developer"])
        assert (error.code, error.params["roles"]) == ("AGENT_ROLE_ABOVE_OWNER", ["developer"])
        commands_projects.add_my_agent(ctx, agent, ["tester"])  # the twin
    # another human's agent is not theirs to add
    other = person_id(build.agent("owner", name="Other"))
    with world("sara") as ctx:
        assert refused(commands_projects.add_my_agent, ctx, other, ["tester"]).code == "AGENT_NOT_YOURS"


def test_agent_leaves_with_its_owner(world, build):
    _human(build, "sara", "tester", "developer")
    build.agent("sara", "tester", "developer", name="Helper")
    assert "Helper (sara's agent)" in _members_by_name(world)
    with world("sara") as ctx:
        workflows_members.leave_project(ctx)
    listed = _members_by_name(world)
    assert ("Helper (sara's agent)" in listed, "sara" in listed) == (False, False)


def test_agent_loses_the_role_its_owner_loses(world, build):
    _human(build, "sara", "tester", "developer")
    build.agent("sara", "tester", "developer", name="Helper")
    build.roles("sara", "developer")
    assert _members_by_name(world)["Helper (sara's agent)"].roles == ["developer"]
    # the twin: a role the owner keeps is kept, and the agent whose only role is lost leaves
    build.roles("sara", "tester")
    assert "Helper (sara's agent)" not in _members_by_name(world)


# Mutation: in `agents.held_agent`, drop the `AGENT_NOT_FOUND` refusal; a human's id is then taken for an agent's.
@pytest.mark.parametrize("shift", [pytest.param(0, id="a-human"), pytest.param(1000, id="an-id-nobody-has")])
def test_removing_an_agent_names_no_human_and_no_id_nobody_has(world, build, shift):
    _human(build, "sara", "tester")
    with world("owner") as ctx:
        assert refused(commands_projects.remove_my_agent, ctx, person_id("sara") + shift).code == "AGENT_NOT_FOUND"


def test_an_agent_is_removed_by_its_owner_or_by_an_owner_of_the_project(world, build):
    _human(build, "sara", "tester")
    agent = person_id(build.agent("sara", "tester", name="Helper"))
    _human(build, "omar", "tester")
    # another member who is no owner may not; its owner may; so may an owner of the project
    with world("omar") as ctx:
        assert refused(commands_projects.remove_my_agent, ctx, agent).code == "AGENT_NOT_YOURS"
    with world("sara") as ctx:
        commands_projects.remove_my_agent(ctx, agent)
    assert "Helper (sara's agent)" not in _members_by_name(world)
    with world("sara") as ctx:
        commands_projects.add_my_agent(ctx, agent, ["tester"])
    with world("owner") as ctx:
        commands_projects.remove_my_agent(ctx, agent)
        assert refused(commands_projects.remove_my_agent, ctx, agent).code == "MEMBER_NOT_FOUND"


# ── notifications ──


def test_the_sender_is_notified_when_an_invitation_is_accepted(world, build):
    _human(build, "tester", "tester")
    _human(build, "sara")
    build.account("owner")
    _make_owner(world, "tester")
    sent = _invite(world, "sara@example.com")  # sent by the first owner: only they hear of its acceptance
    commands_projects.accept_invitation(proven("sara"), invitation_id=sent.id)
    [line] = [n for n in read_bell("owner").notifications if n.kind == "invitation_accepted"]
    assert (line.done_by_name, line.project_slug, line.roles) == ("sara", "alpha", ["tester"])
    assert "invitation_accepted" not in [n.kind for n in read_bell("tester").notifications]


def test_notifications_span_the_persons_projects(world, build):
    beta = build.project("beta", "Beta")
    _human(build, "sara")
    _human(build, "omar")
    first = build.invite("sara@example.com", "tester")
    second = beta.invite("sara@example.com", "tester")
    lines = {n.project_slug: n for n in read_bell("sara").notifications}
    assert {slug: (n.subject_id, n.project_name) for slug, n in lines.items()} == {
        "alpha": (first, "مشروع ألفا"), "beta": (second, "Beta")}
    # only their own lines: the other person has none
    assert read_bell("omar").notifications == []


def test_notifications_are_marked_read(world, build):
    _human(build, "sara")
    _human(build, "omar")
    build.invite("sara@example.com", "tester")
    assert read_bell("sara").unread == 1
    read = workflows_bell.read_notifications(proven("sara"), NotificationsRead(ids=None))
    line = read.notifications[0]
    assert (read.unread, line.read_at is not None, line.needs_answer) == (0, True, True)  # read is not answered
    # the twin: ids of another person's lines change nothing
    build.invite("omar@example.com", "tester")
    ids = [n.id for n in read_bell("omar").notifications]
    workflows_bell.read_notifications(proven("sara"), NotificationsRead(ids=ids))
    assert read_bell("omar").unread == 1


def test_reading_no_line_named_marks_none(build):
    _human(build, "sara")
    build.invite("sara@example.com", "tester")
    assert workflows_bell.read_notifications(proven("sara"), NotificationsRead(ids=[])).unread == 1


def test_the_bell_counts_the_waiting_invitations(build):
    _human(build, "sara")
    first = build.invite("sara@example.com", "tester")
    assert read_bell("sara").invitations_waiting == 1
    commands_projects.decline_invitation(proven("sara"), first)
    assert read_bell("sara").invitations_waiting == 0


def test_a_member_is_last_active_when_their_deleted_sessions_last_were(world, build):
    # Mutation: in `members_page.member_rows`, leave out the account's `last_active_at`;
    # the second assert goes red.
    opened = utcnow() - timedelta(days=40)
    build.newcomer(now=opened)
    assert _members_by_name(world)["Newcomer"].last_active_at == opened
    assert commands_identity.delete_ended_sessions() >= 1  # its session ran out 10 days ago
    assert _members_by_name(world)["Newcomer"].last_active_at == opened


def test_a_quiet_proof_does_not_renew_the_session(world, build):
    # The session's last use is the member's `last_active_at` on the members' list (members_page.member_rows).
    # Mutation: in `accounts.account_of`, renew whatever `renew` says; the first assert goes red.
    now = utcnow() - timedelta(minutes=10)
    joined = build.newcomer(now=now)

    def last_active():
        return _members_by_name(world)["Newcomer"].last_active_at

    before = last_active()
    proved(joined.token, renew=False)
    assert last_active() == before
    # the twin: any other proof renews it when its last renewal is old
    proved(joined.token)
    assert last_active() > before


# ── the invitation by email ──


def test_with_email_an_address_with_no_account_is_invited_by_a_message_with_its_link(world, build, mailbox):
    _email_on(build)
    now = utcnow()
    sent = _invite(world, "new.person@example.com", now=now)
    assert (sent.kind, sent.invited_email, sent.invited_name) == ("email", "new.person@example.com", None)
    workflows_mail.send_messages(now=now)
    [message] = mailbox.to("new.person@example.com")
    assert message["Subject"] == "ليث invites you to “مشروع ألفا”"
    token = re.search(r"https://qa\.example\.com/invite/([\w-]+)", message.get_body(("html",)).get_content()).group(1)
    assert commands_projects.read_invitation(token, "en", now=now).project_slug == "alpha"


def test_with_email_an_account_is_invited_into_it_by_a_message_and_a_line(world, build, mailbox):
    _email_on(build)
    build.person("sara")
    build.profile("sara", name="sara", lang="ar", stall_days=7, time_zone=None)
    now = utcnow()
    sent = _invite(world, "sara@example.com", now=now)
    assert (sent.kind, sent.invited_email, sent.invited_name) == ("email", "sara@example.com", None)
    lines = commands_views.my_notifications(proven("sara"), now=now).notifications
    assert [line.kind for line in lines] == ["invitation"]
    workflows_mail.send_messages(now=now)
    [message] = mailbox.to("sara@example.com")
    assert "https://qa.example.com/account/invitations" in message.get_body(("html",)).get_content()
    assert message["Subject"] == "ليث يدعوك إلى «مشروع ألفا»"  # the account's language, not the inviter's


# Mutation: in `invitations._out`, answer `invited_name` for an account invitation sent by email; this goes red.
def test_with_email_the_answer_and_the_list_tell_no_account(world, build, mailbox):
    admin = _email_on(build)
    _human(build, "sara")
    now = utcnow()
    _invite(world, "sara@example.com", now=now)
    _invite(world, "nobody@example.com", now=now)
    with world("owner") as ctx:
        listed = commands_projects.pending_invitations(ctx, now=now)
    assert [(i.kind, i.invited_email, i.invited_name) for i in listed] == [
        ("email", "nobody@example.com", None), ("email", "sara@example.com", None)]
    assert logged_details(admin, "invitation_no_account") == []


def test_with_email_the_no_account_limit_does_not_apply(world, build, mailbox):
    _email_on(build)
    now = utcnow()
    kinds = [_invite(world, f"nobody{i}@example.com", now=now).kind for i in range(11)]
    assert kinds == ["email"] * 11


# Mutation: drop the `waiting_to` check in `_invite_by_email`; the address with no account is invited twice, red.
@pytest.mark.parametrize("email", ["sara@example.com", "nobody@example.com"])
def test_a_second_invitation_to_a_waiting_address_is_refused_alike(world, build, mailbox, email):
    _email_on(build)
    _human(build, "sara")
    now = utcnow()
    first = _invite(world, email, now=now)
    assert refused(_invite, world, email, now=now).code == "INVITATION_PENDING"
    workflows_mail.send_messages(now=now)
    assert len(mailbox.to(email)) == 1
    # the twin: once the first is cancelled, a new one to the same address is made
    with world("owner") as ctx:
        commands_projects.cancel_invitation(ctx, first.id, now=now)
    assert _invite(world, email, now=now).kind == "email"


# Mutation: drop `require_room_to_email` in `_invite_by_email`; the 31st is made, red.
def test_with_email_a_person_sends_30_invitations_an_hour(world, build, mailbox):
    admin = _email_on(build)
    now = utcnow()
    for i in range(1, 30, 2):
        _human(build, f"friend{i}")
    for i in range(30):
        _invite(world, f"friend{i}@example.com", now=now)
    assert len(logged_details(admin, "invitation_emailed")) == 30
    error = refused(_invite, world, "late@example.com", now=now + timedelta(minutes=10))
    assert (error.code, error.params) == ("INVITATION_EMAIL_LIMIT_REACHED", {"limit": 30, "minutes": 50})
    assert build.invite_link(now=now).token  # a link is no email
    assert _invite(world, "late@example.com", now=now + timedelta(minutes=61)).kind == "email"


def test_with_email_off_the_dialog_keeps_todays_answers(world, build, mailbox):
    _email_on(build, on=False)
    assert refused(_invite, world, "nobody@example.com").code == "NO_SUCH_ACCOUNT"
    workflows_mail.send_messages()
    assert mailbox.sent == []


def test_an_invitation_with_two_roles_is_worded_in_the_dual(world, build, mailbox):
    _email_on(build)
    now = utcnow()
    _invite(world, "new.person@example.com", "tester", "developer", now=now, lang="ar")
    workflows_mail.send_messages(now=now)
    [message] = mailbox.to("new.person@example.com")
    assert "بدورَي" in message.get_body(("html",)).get_content()


# What a member's row offers the person who asks: the table's rows, with the two refusals the
# commands make: another owner is out of reach, and the last owner stays.
def _offers(world, who="owner") -> dict[int, list[str]]:
    """Return what each member's row offers the person, by member id."""
    with world(who) as ctx:
        return {m.id: m.allowed_actions for m in commands_views.member_list(ctx).members}


def test_an_owner_is_offered_the_acts_on_a_member_and_leaving(world, build):
    # Mutation: in `memberships.member_actions`, drop `in_reach` from "change_roles"; the second owner's row offers it.
    build.person("lead", "owner")
    offers = _offers(world)
    assert offers[person_id("dev")] == ["change_roles", "remove_member", "set_member_away"]
    assert offers[person_id(AGENT_KEY)] == ["change_roles", "remove_member", "remove_my_agent"]
    assert offers[person_id("owner")] == ["change_roles", "leave_project"]
    assert offers[person_id("lead")] == []  # another owner is out of reach


def test_the_last_owner_is_offered_no_leaving(world):
    # Mutation: in `memberships.member_actions`, drop `owners == 1`; the only owner is offered "leave_project".
    assert _offers(world)[person_id("owner")] == ["change_roles"]


def test_an_owner_is_the_last_one_when_the_other_owner_is_suspended(world, build):
    # `require_another_owner` counts the active owners. Mutation: in `members_page.member_rows`, count every holder of the
    # owner role; the only active owner is offered "leave_project" and the server refuses it with LAST_OWNER.
    admin = build.admin()
    build.person("lead", "owner")
    build.account("lead")
    assert "leave_project" in _offers(world)[person_id("owner")]
    commands_admin.suspend_account(admin, person_id("lead"), SuspendIn())
    assert "leave_project" not in _offers(world)[person_id("owner")]


def test_a_member_of_another_project_is_in_no_list_of_this_one(world, build):
    outsider = build.project("beta", "Synthetic beta", alone=True).person("outsider", "developer")
    with world() as ctx:
        listed = [m.id for m in commands_views.member_list(ctx).members]
        framed = [p.id for p in commands_views.bootstrap(ctx).people]
    assert outsider not in listed and outsider not in framed
    assert person_id("dev") in listed and person_id("dev") in framed  # the twin


def test_a_member_who_is_no_owner_is_offered_leaving_and_the_removal_of_their_own_agent(world, build):
    agent = build.agent("dev", "developer", name="Mine")
    offers = _offers(world, "dev")
    assert offers[person_id("dev")] == ["leave_project"]
    assert offers[person_id(agent)] == ["remove_my_agent"]
    assert offers[person_id("owner")] == [] and offers[person_id(AGENT_KEY)] == []


def test_a_member_who_is_away_is_not_offered_to_be_set_away(world):
    with world("dev") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert "set_member_away" not in _offers(world)[person_id("dev")]


def test_a_suspended_person_and_an_agent_are_assigned_no_work(world, build):
    # Mutation: in `members_page.member_rows`, leave the suspended mark out of `assignable_to`; the suspended developer keeps "fix".
    admin = build.admin()  # the first run comes before any other account
    build.account("dev")
    def assignable() -> dict[int, list[str]]:
        with world() as ctx:
            return {m.id: m.assignable_to for m in commands_views.member_list(ctx).members}

    assert assignable()[person_id("dev")] == ["fix"]
    commands_admin.suspend_account(admin, person_id("dev"), SuspendIn())
    assert assignable()[person_id("dev")] == [] and assignable()[person_id(AGENT_KEY)] == []
