"""The tickets' lines of the bell, a ticket's followers and its mentions,
called in-process.

Sara opens the tickets, Ahmad (dev_a) holds the fix, Omar comments on a ticket that is not his, Bilal (dev_b) too.
"""
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.infrastructure.sessions import outside_projects
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.tickets.models import TicketFollower
from app.admin.shapes import NameOwnerIn, SuspendIn
from app.infrastructure.shapes import NotificationsRead
from app.projects.shapes import RolesIn
from app.identity.shapes import ResetRequestIn
from tests.build import AGENT_KEY, person_id, proven
from tests.commands.conftest import read_ticket
from app.views import commands as commands_views
from app.workflows import members as workflows_members
from app.workflows import bell as workflows_bell


@pytest.fixture
def lines_section(build):
    """Return the section the lines' tickets are opened in."""
    return build.section()


@pytest.fixture
def lines_team(build):
    """Add Sara and Omar, testers, and Ahmad and Bilal, developers, to the project."""
    for key, name, role in (("sara", "سارة", "tester"), ("omar", "عمر", "tester"), ("dev_a", "أحمد", "developer"),
                            ("dev_b", "بلال", "developer")):
        build.person(key, role, name=name)


def _bug(build, node, who="sara"):
    """Open a bug titled "x" on the section as the person; return its code."""
    return build.ticket(title="x", node=node, who=who)


def _held(build, node):
    """Open a bug as Sara and start its fix as Ahmad; return its code."""
    code = _bug(build, node)
    build.act(code, "start_fix", who="dev_a")
    return code


def _bell(key):
    """Return the lines of the person's bell."""
    return commands_views.my_notifications(proven(key)).notifications


def _lines(key, kind):
    """Return the lines of one kind of the person's bell."""
    return [line for line in _bell(key) if line.kind == kind]


def _read(key, kind):
    """Mark the person's lines of one kind read, now."""
    ids = [line.id for line in _lines(key, kind)]
    workflows_bell.read_notifications(proven(key), NotificationsRead(ids=ids))


def _ticket_lines(key):
    """Return the tickets' lines of the person's bell, the pool's assignment left out."""
    return [line for line in _bell(key) if line.kind.startswith("ticket_") and line.kind != "ticket_assigned"]


@pytest.mark.parametrize("key", ["sara", "dev_a"])
def test_a_comment_tells_the_opener_and_the_holder_never_who_did_it(build, world, lines_section, lines_team, key):
    code = _held(build, lines_section.id)
    ticket_id = read_ticket(world, code, "sara").id
    build.act(code, "comment", who="omar", body="ما زالت تظهر")
    (line,) = _lines(key, "ticket_comment")
    assert line.subject_id == ticket_id and line.done_by_name == "عمر"
    assert line.facts.model_dump(exclude_none=True) == {"code": code, "excerpt": "ما زالت تظهر"}
    assert _ticket_lines("omar") == []


# Mutation: in `ticket_lines.concerned`, drop the followers; this test goes red.
def test_a_comment_makes_its_writer_a_follower_who_hears_the_next_comment(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.act(code, "comment", who="dev_b", body="ثان")
    assert [line.facts.excerpt for line in _lines("omar", "ticket_comment")] == ["ثان"]
    assert read_ticket(world, code, "omar").following is True


def test_unfollow_stops_the_lines(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    with world("omar") as ctx:
        assert commands_tickets.unfollow_ticket(ctx, code).following is False
    build.act(code, "comment", who="dev_b", body="ثان")
    assert _ticket_lines("omar") == []
    assert len(_lines("sara", "ticket_comment")) == 2  # the twin: the opener still hears it


def test_a_reply_tells_the_asker_answered_and_the_rest_commented(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟")
    build.act(code, "comment", who="sara", body="كروم")  # Sara holds the question's ball: her comment is the reply
    assert [line.facts.excerpt for line in _lines("dev_a", "ticket_reply")] == ["كروم"]
    assert [line.facts.excerpt for line in _lines("omar", "ticket_comment")] == ["كروم"]
    assert _lines("omar", "ticket_reply") == [] and _lines("sara", "ticket_reply") == []


def test_ready_tells_the_opener_and_the_followers(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    assert [line.facts.code for line in _lines("sara", "ticket_ready")] == [code]
    assert [line.facts.code for line in _lines("omar", "ticket_ready")] == [code]
    assert _lines("dev_a", "ticket_ready") == []


def test_a_close_tells_the_followers_and_whose_fix_it_closed(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    build.act(code, "fixed", who="sara", build="2.4.1")
    assert [line.facts.code for line in _lines("omar", "ticket_closed")] == [code]
    assert [line.facts.code for line in _lines("dev_a", "ticket_closed")] == [code]  # whose fix it closed
    assert _lines("sara", "ticket_closed") == []


def test_a_reopened_tickets_comment_reaches_its_follower_again(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    build.act(code, "fixed", who="sara", build="2.4.1")
    build.act(code, "reopen", who="owner", body="عاد")
    build.act(code, "comment", who="dev_b", body="بعد الإعادة")
    assert [line.facts.excerpt for line in _lines("omar", "ticket_comment")] == ["بعد الإعادة"]


def test_an_agents_comment_makes_no_follower_and_tells_not_its_owner(build, lines_section, lines_team):
    code = _bug(build, lines_section.id, who="owner")
    build.act(code, "comment", who=AGENT_KEY, body="من الوكيل")
    with outside_projects() as session:
        assert session.scalar(select(func.count()).select_from(TicketFollower)) == 0
    assert _ticket_lines("owner") == []
    build.act(code, "comment", who="omar", body="من عمر")  # the twin: a human's comment tells the agent's owner
    assert [line.facts.excerpt for line in _lines("owner", "ticket_comment")] == ["من عمر"]


def test_a_follower_who_left_the_project_is_not_told(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    with world("omar") as ctx:
        workflows_members.leave_project(ctx)
    build.act(code, "comment", who="dev_b", body="ثان")
    assert _ticket_lines("omar") == []
    assert len(_lines("sara", "ticket_comment")) == 2  # the twin: a member still hears it


def _remove(world, key):
    """Remove the person with this key from the project, as the owner."""
    with world("owner") as ctx:
        workflows_members.remove_member(ctx, person_id(key))


def test_a_removed_member_sees_no_line_of_the_project(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    build.roles("sara", "tester")
    with world("owner") as ctx:
        workflows_members.set_member_away(ctx, person_id("sara"))
    _remove(world, "sara")
    build.act(code, "set_priority", who="owner", priority="urgent")
    bell = commands_views.my_notifications(proven("sara"))
    assert [line.kind for line in bell.notifications if line.project_slug == build.slug] == []
    assert bell.unread == sum(1 for line in bell.notifications if line.read_at is None)
    (line,) = _lines("dev_a", "ticket_comment")  # the twin: a member still sees it, live
    assert line.urgent is True


def _suspend_the_owner(build, admin):
    """Suspend alpha's owner as the admin: alpha has no active owner then, so the admin may name one."""
    build.account("owner")
    commands_admin.suspend_account(admin, person_id("owner"), SuspendIn())


def test_a_non_members_invitation_and_owner_grant_show(build, world, lines_team):
    admin = build.admin()  # the first run comes before any account
    build.account("sara")
    _remove(world, "sara")
    build.invite("sara@example.com", "tester")
    _suspend_the_owner(build, admin)
    commands_admin.name_owner(admin, build.slug, NameOwnerIn(email="sara@example.com"))
    assert sorted(line.kind for line in _bell("sara")) == ["invitation", "owner_grant"]


def test_a_granters_answers_and_a_line_with_no_project_show_to_a_non_member(build, lines_team):
    # The admin is a member of no project: a grant's answer reaches its granter, and a reset link asked with email
    # off reaches every admin with no project.
    admin = build.admin()
    build.account("sara")
    build.account("dev")
    _suspend_the_owner(build, admin)
    named = NameOwnerIn(email="sara@example.com")
    commands_projects.decline_owner_grant(proven("sara"), commands_admin.name_owner(admin, build.slug, named).id)
    commands_projects.accept_owner_grant(proven("sara"), commands_admin.name_owner(admin, build.slug, named).id)
    commands_identity.ask_reset_link(ResetRequestIn(email="dev@example.com"))
    assert sorted(line.kind for line in commands_views.my_notifications(admin).notifications) == [
        "owner_grant_accepted", "owner_grant_declined", "reset_link_asked"]


def test_a_member_who_joins_again_sees_the_projects_lines_again(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    _remove(world, "sara")
    build.person("sara", "tester", name="سارة")
    (line,) = _lines("sara", "ticket_comment")
    assert line.read_at is None


def test_reading_every_line_leaves_a_hidden_line_unread(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    _remove(world, "sara")
    workflows_bell.read_notifications(proven("sara"), NotificationsRead())
    build.person("sara", "tester", name="سارة")
    (line,) = _lines("sara", "ticket_comment")
    assert line.read_at is None


# Mutation: in `notifications.shown`, drop `Membership.removed_at.is_(None)`; the first test above goes red.


def test_a_long_comment_is_quoted_in_140_characters(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول سطر\n" + "س" * 200)
    (line,) = _lines("sara", "ticket_comment")
    assert len(line.facts.excerpt) == 140 and line.facts.excerpt.startswith("أول سطر س")


def test_an_excerpt_of_escaped_characters_is_cut_to_fit(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body='"' * 200)  # each quote is two characters in JSON: 280 and more
    (line,) = _lines("sara", "ticket_comment")
    assert line.facts.excerpt.endswith("…") and line.facts.code == code


def test_the_bell_follows_a_ticket_with_no_comment(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    with world("omar") as ctx:
        assert commands_tickets.ticket_page(ctx, code).following is False
        assert commands_tickets.follow_ticket(ctx, code).following is True
    build.act(code, "comment", who="dev_b", body="ثان")
    assert [line.facts.excerpt for line in _lines("omar", "ticket_comment")] == ["ثان"]


@pytest.mark.parametrize("key", ["sara", "dev_a"])
def test_the_opener_and_the_holder_have_no_bell_and_no_follow(build, world, lines_section, lines_team, key):
    code = _held(build, lines_section.id)
    with world(key) as ctx:
        assert commands_tickets.follow_ticket(ctx, code).following is None
    with outside_projects() as session:
        assert session.scalar(select(func.count()).select_from(TicketFollower)) == 0
    # the twin: a reader who neither opens nor holds it has the bell
    assert read_ticket(world, code, "omar").following is False


def _waits_for_reply(key, code):
    """Return the ticket's code when it waits for the person's answer in their My tasks."""
    return [row.code for p in commands_views.my_tasks(proven(key)).projects for row in p.tickets
            if row.code == code and row.lane == "answer"]


def test_a_mention_in_a_comment_tells_and_makes_a_follower(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="@بلال انظر", mention_ids=[person_id("dev_b")])
    assert [line.facts.excerpt for line in _lines("dev_b", "mentioned")] == ["@بلال انظر"]
    assert _lines("dev_b", "ticket_comment") == []
    assert _lines("sara", "mentioned") == [] and len(_lines("sara", "ticket_comment")) == 1
    page = read_ticket(world, code, "dev_b")
    assert page.following is True and page.status == "in_progress"
    assert _waits_for_reply("dev_b", code) == []


# Mutation: in `ticket_lines._tell_the_concerned`, tell all of `told`, the mentioned included; this test goes red.
def test_a_mentioned_member_the_comment_tells_anyway_hears_mentioned_alone(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="@سارة انظري", mention_ids=[person_id("sara")])
    assert len(_lines("sara", "mentioned")) == 1 and _lines("sara", "ticket_comment") == []
    assert len(_lines("dev_a", "ticket_comment")) == 1  # the twin: the holder, not mentioned, hears the comment


# Mutation: in `ticket_lines._asked_you`, leave out the follow; this test goes red.
def test_a_question_makes_its_mentioned_follow(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    assert read_ticket(world, code, "omar").following is True
    # the twin: a member the question did not mention follows nothing
    assert read_ticket(world, code, "dev_b").following is False


def test_a_mention_of_an_agent_is_refused(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    with pytest.raises(DomainError) as refused:
        build.act(code, "comment", who="omar", body="x", mention_ids=[person_id(AGENT_KEY)])
    assert refused.value.code == "MENTION_IS_AN_AGENT"


def test_a_mention_of_a_non_member_is_refused(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    with pytest.raises(DomainError) as refused:
        build.act(code, "comment", who="omar", body="x", mention_ids=[build.person("stranger", name="غريب")])
    assert refused.value.code == "MEMBER_NOT_FOUND"


def test_mentioning_oneself_is_dropped(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="x",
              mention_ids=[person_id("omar"), person_id("dev_b"), person_id("dev_b")])
    assert _lines("omar", "mentioned") == [] and len(_lines("dev_b", "mentioned")) == 1


# Mutation: in `ball.ticket_ball`, leave out `ticket.asked_ids`; the My tasks assert goes red.
@pytest.mark.parametrize("key", ["sara", "omar"])
def test_a_question_asks_the_opener_and_the_mentioned(build, world, lines_section, lines_team, key):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    assert [line.facts.code for line in _lines(key, "asked_you")] == [code]
    assert _waits_for_reply(key, code) == [code]
    assert _lines("dev_a", "asked_you") == []
    assert read_ticket(world, code).status == "needs_info"


def test_the_first_reply_of_the_mentioned_returns_the_ticket(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    build.act(code, "comment", who="omar", body="كروم")
    assert read_ticket(world, code).status == "in_progress"
    assert [line.facts.excerpt for line in _lines("dev_a", "ticket_reply")] == ["كروم"]
    assert _waits_for_reply("sara", code) == [] and _waits_for_reply("omar", code) == []


def test_a_next_question_asks_none_of_the_firsts_mentioned(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    build.act(code, "comment", who="omar", body="كروم")
    build.act(code, "request_info", who="dev_a", body="أي إصدار؟")  # a next question asks none of the first's mentioned
    assert _waits_for_reply("omar", code) == [] and _waits_for_reply("sara", code) == [code]


def test_the_openers_reply_still_returns_the_ticket(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    build.act(code, "comment", who="sara", body="فايرفوكس")
    assert read_ticket(world, code).status == "in_progress"
    assert _waits_for_reply("omar", code) == []


def test_a_mentioned_member_away_holds_no_question(build, world, lines_section, lines_team):
    code = _held(build, lines_section.id)
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    assert _waits_for_reply("omar", code) == []
    assert _waits_for_reply("sara", code) == [code]  # the twin: the opener, here, holds it


# Mutation: in `bell.page`, drop the `read_at IS NULL` half of the where; the unread line of 30 days goes red.
def test_the_bell_holds_every_unread_line_and_the_read_ones_of_a_week(build, lines_section, lines_team, clock):
    with clock(30 * 24):  # Sara's and Ahmad's comment lines, 30 days old
        code = _held(build, lines_section.id)
        build.act(code, "comment", who="omar", body="أول")
    with clock(8 * 24):  # Sara is asked, 8 days ago
        build.act(code, "request_info", who="dev_a", body="سؤال", mention_ids=[person_id("omar")])
    with clock(6 * 24):  # Omar answers: Sara's second comment line, Ahmad's reply, 6 days old
        build.act(code, "comment", who="omar", body="جواب")
    _read("sara", "asked_you")
    _read("dev_a", "ticket_reply")
    assert len(_lines("sara", "ticket_comment")) == 2  # unread, the oldest 30 days old
    assert _lines("sara", "asked_you") == []  # read, 8 days old
    assert len(_lines("dev_a", "ticket_reply")) == 1  # read, 6 days old


def test_a_tickets_line_carries_its_title_and_urgency(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "comment", who="omar", body="أول")
    (line,) = _lines("sara", "ticket_comment")
    assert (line.ticket_title, line.urgent) == ("x", False)
    build.act(code, "set_priority", who="owner", priority="urgent")
    (line,) = _lines("sara", "ticket_comment")
    assert line.urgent is True


def test_a_question_waits_for_a_reply_until_answered(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟")
    (line,) = _lines("sara", "asked_you")
    assert line.waits_for_reply is True and line.needs_answer is False
    build.act(code, "comment", who="sara", body="كروم")
    (line,) = _lines("sara", "asked_you")
    assert line.waits_for_reply is False and line.needs_answer is False


def test_a_pools_ticket_line_opens_its_ticket(build, world, lines_section, lines_team):
    code = _bug(build, lines_section.id)
    build.act(code, "assign", who="owner", assignee_id=person_id("dev_a"))
    (line,) = _lines("dev_a", "ticket_assigned")
    assert line.subject_id == read_ticket(world, code).id and line.ticket_title == "x" and line.facts.code == code


# Mutation: in `notifications._asks`, return True once the ticket needs info; Omar's first line goes red.
def test_an_older_questions_line_waits_no_more_while_a_later_question_asks_others(build, lines_section, lines_team):
    code = _held(build, lines_section.id)
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟", mention_ids=[person_id("omar")])
    build.act(code, "comment", who="omar", body="كروم")
    build.act(code, "request_info", who="dev_a", body="أي إصدار؟")
    assert [line.waits_for_reply for line in _lines("omar", "asked_you")] == [False]
    assert [line.waits_for_reply for line in _lines("sara", "asked_you")] == [True, True]  # the twin: the opener, asked again


def test_an_old_read_line_is_not_in_the_bell(build, world, lines_team):
    # The bell holds every unread line and those made in the last 7 days, by `created_at`:
    # a line made 30 days ago and read yesterday shows nowhere. Its twins: made 6 days ago and read, and made 30 days
    # ago and unread, both show.
    now = utcnow()
    made = {"old read": (8, 1), "recent read": (6, 1), "old unread": (30, None), "read yesterday": (30, 1)}
    ids = {}
    for name, (days, read) in made.items():
        with world("owner") as ctx:
            workflows_members.change_roles(ctx, person_id("sara"), RolesIn(roles=["tester"]),
                                          now=now - timedelta(days=days))
        ids[name] = max(line.id for line in _bell("sara"))
        if read:
            workflows_bell.read_notifications(proven("sara"), NotificationsRead(ids=[ids[name]]),
                                                      now=now - timedelta(days=read))
    bell = commands_views.my_notifications(proven("sara"))
    shown = {line.id for line in bell.notifications}
    assert {name for name, line_id in ids.items() if line_id in shown} == {"recent read", "old unread"}
    assert bell.unread == 1
