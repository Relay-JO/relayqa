"""`build`, the one way to build test data: each method's answer is what the product then reads."""
from datetime import date, timedelta

import pytest

from app.identity import commands as commands_identity
from app.identity.proven import agent_of_token
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.views import commands as commands_views
from app.projects.world import in_project
from app.infrastructure import commands as commands_infrastructure
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.rounds.shapes import ResultIn
from tests.build import (AGENT_KEY, AGENT_TEXT, BRANCH_TITLE, PASSWORD, PNG, PREREQUISITE_TITLE, PRODUCT_LANGUAGE,
                         TICKET_STEPS, TICKET_TITLE, person_id, proven)
from tests.commands.conftest import proved, read_check, refused
from app.rounds import commands as commands_rounds
from app.workflows import record_result as workflows_record_result
from app.workflows import accounts as workflows_accounts


def _roles(slug: str) -> dict[int, list[str]]:
    """Return each member's roles in the project, by person id, as the members page lists them."""
    with in_project(slug, proven("owner")) as ctx:
        return {member.id: sorted(member.roles) for member in commands_views.member_list(ctx).members}


def test_a_section_is_a_place_at_the_top_with_its_checks(build, world):
    made = build.section(checks=("Name", "Email"))
    with world() as ctx:
        page = commands_views.node_page(ctx, made.id)
    assert (page.title, page.code_prefix, page.parent_id, page.own.checks) == (made.title, "USR", None, 2)


def test_a_branch_sits_under_its_parent_with_its_checks(build, world):
    section = build.section()
    made = build.branch(section.id, checks=("Save",))
    with world() as ctx:
        page = commands_views.node_page(ctx, made.id)
    assert (page.title, page.parent_id, page.own.checks) == (BRANCH_TITLE, section.id, 1)


def test_a_branch_carries_the_fields_asked(build, world):
    section = build.section()
    made = build.branch(section.id, description="شاشة الدخول")
    with world() as ctx:
        assert commands_views.node_page(ctx, made.id).description == "شاشة الدخول"


def test_a_check_is_read_at_its_node_by_its_code(build, world):
    section = build.section()
    made = build.check(section.id)
    with world() as ctx:
        page = commands_views.check_page(ctx, made.code)
    assert (made.code, page.code, page.node_id) == ("USR-001", made.code, section.id)


def test_checks_in_one_batch_are_written_in_its_order(build):
    section = build.section()
    assert [made.code for made in build.checks(section.id, "Name", "Email")] == ["USR-001", "USR-002"]


def test_a_batch_writes_a_check_a_pair_in_the_nodes_of_two_places(build):
    users, sales = build.section(), build.section("المبيعات", "SAL")
    made = build.batch((users.id, "Name"), (sales.id, "Total"), (users.id, "Email"))
    assert [(check.code, check.node_id) for check in made] == [("USR-001", users.id), ("SAL-001", sales.id),
                                                                ("USR-002", users.id)]


def test_checks_in_one_batch_carry_the_fields_asked(build, world):
    language = build.product_language()
    (made,) = build.checks(build.section().id, "Field", languages="some", product_language_ids=[language])
    assert read_check(world, made.code).product_language_ids == [language]


def test_a_checks_text_edited_is_its_next_version(build):
    build.section(checks=("Name",))
    assert build.edit_check("USR-001", element="Email", change_reason="wording").current_version == 2


def test_a_check_turned_off_is_inactive(build):
    build.section(checks=("Name",))
    assert build.check_active("USR-001", False).is_active is False


def test_a_node_turned_off_is_inactive(build):
    section = build.section()
    assert build.node_active(section.id, False).is_active is False


def test_a_prerequisite_ticked_in_a_round_is_ticked_there(build, world):
    section = build.section(checks=("Name",))
    prerequisite = build.prerequisite(section.id)
    rnd = build.round()
    build.tick(rnd.id, prerequisite)
    with world("owner") as ctx:
        (group,) = commands_views.check_page(ctx, "USR-001").prerequisites
    assert [p.ticked for p in group.prerequisites] == [True]


def test_a_section_is_written_by_the_person_named(build):
    # beta's only member is its owner: written as the developer, the section is refused
    beta = build.project("beta", "Beta", alone=True)
    assert beta.section("Beta", "BET", who="owner").code_prefix == "BET"


def test_a_check_is_written_by_the_person_named(build, world):
    writer = build.person("writer", "developer")
    section = build.section()
    code = build.check(section.id, who="writer").code
    rnd = build.round()
    build.result(rnd.id, code, "unclear", note="?")
    with world() as ctx:  # an unclear check waits for its round's starter and its writer by name
        (row,) = commands_rounds.unclear_queue(ctx)
    assert (row.code, row.ball.people) == (code, sorted([person_id("owner"), writer]))


def test_a_person_holds_the_roles_built(build, project):
    sara = build.person("sara", "tester")
    assert _roles(project)[sara] == ["tester"]


def test_a_person_given_an_account_reads_their_own_projects(build, project):
    build.account("owner")
    assert [p.slug for p in commands_views.my_projects(proven("owner")).projects] == [project]


def test_an_agent_is_its_owners_with_the_roles_built(build, project):
    key = build.agent("owner", "tester")
    agent = person_id(key)
    assert _roles(project)[agent] == ["tester"]
    assert [a.id for a in commands_projects.my_agents(proven("owner"))].count(agent) == 1


def test_an_agent_added_joins_another_project_with_the_roles_given(build):
    key = build.agent("owner")
    beta = build.project("beta")
    beta.add_agent(key, "tester")
    with in_project("beta", proven("owner")) as ctx:
        roles = {member.id: sorted(member.roles) for member in commands_views.member_list(ctx).members}
    assert roles[person_id(key)] == ["tester"]
    assert person_id(key) not in _roles(build.slug)


def test_a_token_proves_its_agent_and_the_next_one_replaces_it(build):
    build.account("owner")
    first = build.token()
    assert agent_of_token(first, ip=None, lang="en").person_id == person_id(AGENT_KEY)
    second = build.token()
    assert second != first
    assert agent_of_token(second, ip=None, lang="en").person_id == person_id(AGENT_KEY)
    with pytest.raises(DomainError) as refused:
        agent_of_token(first, ip=None, lang="en")
    assert refused.value.code == "TOKEN_INVALID"


def test_a_revoked_token_proves_nobody(build):
    build.account("owner")
    token = build.token()
    assert build.revoke_token().token_issued_at is None
    with pytest.raises(DomainError) as refused:
        agent_of_token(token, ip=None, lang="en")
    assert refused.value.code == "TOKEN_INVALID"


def test_the_admin_is_the_tools_admin_signed_in(build):
    admin = build.admin()
    me = workflows_accounts.me(admin)
    assert (me.is_admin, me.email) == (True, "root@example.com")


def test_a_second_project_holds_the_people_alpha_holds(build, project):
    beta = build.project("beta")
    assert beta.slug == "beta"
    assert _roles("beta") == _roles(project)


def test_a_project_made_alone_has_its_owner_alone(build):
    beta = build.project("beta", "Beta", alone=True)
    with in_project(beta.slug, proven("owner")) as ctx:
        assert [m.id for m in commands_views.member_list(ctx).members] == [person_id("owner")]


def test_a_project_made_alone_by_a_person_is_theirs_alone(build):
    build.person("founder")
    solo = build.project("solo", alone=True, who="founder")
    with in_project(solo.slug, proven("founder")) as ctx:
        assert [m.id for m in commands_views.member_list(ctx).members] == [person_id("founder")]


def test_a_members_roles_are_set_by_the_owner(build, world):
    build.roles(AGENT_KEY, "tester")
    with world(AGENT_KEY) as ctx:
        assert ctx.roles == frozenset({"tester"})


def test_an_invitation_waits_for_its_person(build, world):
    build.person("invitee")
    build.account("invitee")
    invitation = build.invite("invitee@example.com", "tester")
    with world("owner") as ctx:
        assert [i.id for i in commands_projects.pending_invitations(ctx)] == [invitation]


def test_an_invitation_link_waits_for_a_person(build, world):
    link = build.invite_link("developer")
    with world("owner") as ctx:
        assert [(i.id, i.kind, i.roles) for i in commands_projects.pending_invitations(ctx)] == [
            (link.invitation.id, "link", ["developer"])]


def test_a_newcomer_joins_by_a_link_and_signs_in_with_the_password(build, world):
    joined = build.newcomer("tester")
    with world(joined.me.id) as ctx:
        assert ctx.roles == frozenset({"tester"})
    assert build.sign_in("newcomer@example.com", PASSWORD).me.id == joined.me.id


def test_an_owner_grant_waits_for_its_member(build, world):
    grant = build.grant_owner(build.person("candidate", "tester"))
    with world("owner") as ctx:
        assert [g.id for g in commands_views.member_list(ctx).owner_grants] == [grant]


def test_a_repeat_key_is_kept_a_day(build):
    build.repeat_key("synthetic")
    assert commands_infrastructure.delete_expired_repeat_keys(now=utcnow() + timedelta(hours=25)) == 1


def test_a_sign_in_opens_a_session_of_the_emails_account(build):
    build.admin()
    at = utcnow() - timedelta(days=40)
    signed = build.sign_in("root@example.com", PASSWORD, ip="203.0.113.7", now=at)
    assert proved(signed.token, now=at, renew=False).person_id == signed.me.id
    assert refused(proved, signed.token, now=at + timedelta(days=30), renew=False).code == "SIGN_IN_REQUIRED"


def test_a_sign_up_link_is_listed_by_the_admin(build):
    key = workflows_accounts.me(build.admin()).key
    made = build.sign_up_link(who=key)
    assert [link.id for link in commands_admin.sign_up_links(proven(key))] == [made.link.id]


def test_an_account_with_a_password_signs_in_with_it(build):
    person = build.person("sara")
    build.account("sara", "the old password")
    assert build.sign_in("sara@example.com", "the old password").me.id == person
    assert refused(build.sign_in, "sara@example.com", PASSWORD).code == "SIGN_IN_FAILED"


def test_a_reset_link_reads_its_accounts_email(build):
    key = workflows_accounts.me(build.admin()).key
    build.person("forgetful")
    build.account("forgetful")
    assert commands_identity.read_reset_link(build.reset_link(person_id("forgetful"), who=key).token).email == (
        "forgetful@example.com")


def test_a_persons_profile_is_changed_as_asked(build):
    assert build.profile("owner", name="Owner", lang="ar", stall_days=7, time_zone=None).lang == "ar"


def test_a_repo_linked_is_the_projects(build):
    build.link_repo("https://github.com/example/shop")
    linked = {p.slug: p.repo_url for p in commands_views.project_list(proven("owner"))}
    assert linked[build.slug] == "https://github.com/example/shop"


def test_an_environment_is_listed_in_the_settings(build, world):
    made = build.environment()
    with world() as ctx:
        listed = commands_views.project_settings(ctx).environments
    assert [(e.id, e.name) for e in listed] == [(made, "Chrome")]


def test_an_environment_turned_off_is_inactive(build):
    environment = build.environment()
    assert build.environment_active(environment, False).is_active is False


def test_a_product_language_is_listed_in_the_settings(build, world):
    made = build.product_language()
    with world() as ctx:
        listed = commands_views.project_settings(ctx).product_languages
    assert [(language.id, language.name) for language in listed] == [(made, PRODUCT_LANGUAGE)]


def test_a_product_language_turned_off_is_inactive(build):
    assert build.product_language_active(build.product_language(), False).is_active is False


def test_a_release_is_listed_with_the_releases(build, world):
    made = build.release()
    with world() as ctx:
        listed = commands_views.release_list(ctx).releases
    assert [(release.id, release.name) for release in listed] == [(made, "2.4")]


def test_a_release_is_created_with_its_target_date(build, world):
    release = build.release("1.0", target_date=date(2026, 12, 1))
    with world("owner") as ctx:
        dates = {made.id: made.target_date for made in commands_views.release_list(ctx).releases}
    assert dates[release] == date(2026, 12, 1)


def test_a_release_given_ready_is_released(build):
    release = build.release()
    build.verdict(release)
    assert build.mark_released(release).release.status == "released"


def test_a_prerequisite_is_read_on_its_node(build, world):
    section = build.section()
    made = build.prerequisite(section.id)
    with world() as ctx:
        own = next(group for group in commands_views.node_page(ctx, section.id).prerequisites if group.own)
    assert [(p.id, p.title) for p in own.prerequisites] == [(made, PREREQUISITE_TITLE)]


def test_a_root_prerequisite_reaches_the_sections_page_with_no_place(build, world):
    section = build.section()
    made = build.root_prerequisite(location="staging")
    with world() as ctx:
        group = next(group for group in commands_views.node_page(ctx, section.id).prerequisites if group.place is None)
    assert [(p.id, p.title, p.location) for p in group.prerequisites] == [(made, PREREQUISITE_TITLE, "staging")]


def test_a_prerequisite_turned_off_is_inactive(build, world):
    section = build.section()
    made = build.prerequisite(section.id)
    build.prerequisite_active(made, False)
    with world() as ctx:
        own = next(group for group in commands_views.node_page(ctx, section.id).prerequisites if group.own)
    assert [p.is_active for p in own.prerequisites] == [False]


def test_a_prerequisites_location_is_read_on_its_node(build, world):
    section = build.section()
    build.prerequisite(section.id, location="الإعدادات")
    with world() as ctx:
        own = next(group for group in commands_views.node_page(ctx, section.id).prerequisites if group.own)
    assert [p.location for p in own.prerequisites] == ["الإعدادات"]


def test_rounds_start_one_an_environment(build, world):
    chrome, safari = build.environment("Chrome"), build.environment("Safari")
    build.section(checks=("Name",))
    started = build.rounds(environments=[chrome, safari])
    with world() as ctx:
        counts = [e.round_count for e in commands_views.project_settings(ctx).environments]
    assert (len(started), counts) == (2, [1, 1])


def test_one_round_is_started_and_running(build):
    build.section(checks=("Name",))
    assert build.round().status == "running"


def test_a_round_is_started_with_its_name(build):
    build.section(checks=("Name",))
    assert build.round(name="Before the demo").name == "Before the demo"


def test_a_round_started_with_a_note_carries_it(build):
    assert build.round(note="Smoke").note == "Smoke"


def test_a_round_is_started_by_the_person_named(build):
    build.person("sara", "tester")
    build.section(checks=("Name",))
    assert build.round(who="sara").started_by == "sara"


def test_a_taken_check_is_recorded_on_with_no_take(build, world):
    code = build.check(build.section().id).code
    rnd = build.round()
    build.take(rnd.id, code)
    with world() as ctx:
        recorded = workflows_record_result.record_result(ctx, rnd.id, code, ResultIn(result="pass"))
    assert recorded.result.result == "pass"


def test_a_place_taken_is_the_persons_and_given_back_is_the_pools(build, world):
    section = build.section(checks=("Name",))
    rnd = build.round()
    build.take(rnd.id, node=section.id)
    with world("owner") as ctx:
        assert commands_views.round_page(ctx).mine == 1
    build.give_back(rnd.id, node=section.id)
    with world("owner") as ctx:
        assert commands_views.round_page(ctx).pool == 1


def test_a_place_assigned_is_the_persons(build, world):
    tester = build.person("tester", "tester")
    build.section(checks=("Name",))
    rnd = build.round()
    build.assign(rnd.id, tester, "USR-001")
    with world("tester") as ctx:
        assert commands_views.round_page(ctx).mine == 1


def test_a_round_entered_is_in_the_persons_view(build, world):
    build.section(checks=("Name",))
    first = build.round(build="1")
    build.round(build="2")
    build.enter(first.id)
    with world("owner") as ctx:
        assert commands_views.counts(ctx).round_in_view.id == first.id


def test_a_result_is_counted_on_its_place(build, world):
    section = build.section()
    code = build.check(section.id).code
    recorded = build.result(build.round().id, code)
    with world() as ctx:
        passed = commands_views.node_page(ctx, section.id).own.counts.passed
    assert (recorded.result.result, passed) == ("pass", 1)


def test_a_closed_round_reads_closed(build):
    build.section(checks=("Name",))
    assert build.close(build.round().id).status == "closed"


def test_a_ticket_reads_as_it_was_opened(build, world):
    code = build.ticket(node=build.section().id)
    with world() as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.kind, page.title, page.severity, page.steps_to_reproduce) == ("bug", TICKET_TITLE, "major",
                                                                              TICKET_STEPS)


def test_an_action_moves_the_ticket_as_its_page_reads(build, world):
    code = build.ticket(node=build.section().id)
    acted = build.act(code, "take")
    with world() as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (acted.assignee_id, page.status) == (person_id("dev"), acted.status)


def test_an_agent_marks_ready_a_ticket_once_it_read_it(build):
    code = build.ticket()
    build.act(code, "start_fix", who=AGENT_KEY, body=AGENT_TEXT)
    build.act(code, "comment", who="owner", body="x")  # an event the agent has not read
    assert build.mark_ready(code).status == "awaiting_retest"


def test_drafts_on_turns_the_agents_setting_on(build):
    build.drafts_on()
    agents = {agent.id: agent.drafts_on for agent in commands_projects.my_agents(proven("owner"))}
    assert agents[person_id("developer")] is True


def test_drafts_off_turns_the_agents_setting_off(build):
    build.drafts_on()
    build.drafts_off()
    agents = {agent.id: agent.drafts_on for agent in commands_projects.my_agents(proven("owner"))}
    assert agents[person_id("developer")] is False


def test_waiting_drafts_leave_a_batch_to_review_and_the_agents_drafts_off(build, world):
    drafts = build.waiting_drafts(build.section().id)
    with world("owner") as ctx:
        assert commands_views.draft_review(ctx, drafts["draft_batch"]).batch.id == drafts["draft_batch"]
    agents = {agent.id: agent.drafts_on for agent in commands_projects.my_agents(proven("owner"))}
    assert agents[person_id("developer")] is False


def test_an_attachment_is_stored_as_it_was_sent(build, world):
    made = build.attachment()
    with world() as ctx:
        path, mime = commands_projects.attachment_file(ctx, made)
    assert (path.read_bytes(), mime) == (PNG, "image/png")


def test_a_mail_server_is_saved_and_email_is_on(build):
    email = build.mail_server().email
    assert (email.state, email.host, email.sender, email.has_password) == ("on", "smtp.example.com", "qa@example.com", True)


def test_a_mail_server_saved_with_email_off_leaves_it_off(build):
    assert build.mail_server(on=False).email.state == "off"
