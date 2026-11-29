"""Every public command of each package's commands.py and app/workflows runs as many SQL statements with 3 rows as with 20: a count taken on few rows alone cannot see an N+1.

The set of commands is read from each package's commands.py and app/workflows, so a new command fails here until it has a call.
"""
from datetime import date, timedelta

from sqlalchemy import select

from app.infrastructure import config
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.checks import commands as commands_checks
from app.views import commands as commands_views
from app.infrastructure.sessions import across_projects
from app.projects.world import in_project
from app.tickets import commands as commands_tickets
from app.workflows import mail as workflows_mail
from app.releases import commands as commands_releases
from app.reports import commands as commands_reports
from app.rounds import commands as commands_rounds
from app.infrastructure import commands as commands_infrastructure
from app.infrastructure.db import utcnow
from app.identity.models import Account
from app.identity.shapes import (
    BrowserZoneIn,
    EmailChange,
    FirstRunIn,
    InvitationAccountIn,
    NewPasswordIn,
    NotifyEveryIn,
    ProfileUpdate,
    SignIn,
    SignUpIn,
)
from app.checks.shapes import CheckBatch
from app.projects.shapes import (
    EnvironmentIn,
    EnvironmentMove,
    ProductLanguageIn,
    ProductLanguageMove,
    ProjectCreate,
    RolesIn,
)
from app.infrastructure.shapes import NotificationsRead
from app.admin.shapes import EmailOnIn, NameOwnerIn, OpenSignUpIn, SuspendIn
from app.tickets.shapes import TicketAction, TicketCreate, FixerDoesNotJudge
from app.rounds.shapes import (
    PartAssign,
    PartGiveBack,
    PartIn,
    ResultIn,
    RoundCreate,
    RoundLanguageIn,
    RoundReleaseIn,
    RoundScopeIn,
    RoundUpdate,
)
from app.checks.shapes import (
    CheckCreate,
    CheckUpdate,
    NodeCreate,
    NodeUpdate,
    PrerequisiteIn,
    StepIn,
    DraftIds,
)
from app.releases.shapes import ReleaseIn, VerdictIn
from app.projects.shapes import AgentDrafts, AgentName, InviteByLinkIn, InviteIn, ProjectUpdate
from app.identity.shapes import MailServerIn, PasswordChange, ResetRequestIn
from app.identity import _email_confirmations as email_confirmations
from tests.app_source import public_commands
from tests.build import AGENT_KEY, PNG, Build, new_project, person_id, proven, set_mail_server
from tests.commands.conftest import BEGUN, proved
from app.workflows import members as workflows_members
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from app.workflows import rounds as workflows_rounds
from app.workflows import settings as workflows_settings
from app.workflows import projects as workflows_projects
from app.workflows import bell as workflows_bell
from app.workflows import accounts as workflows_accounts


def _draft_statements(build, world, count_queries, n):
    """Write `n` drafts across distinct places and languages, counting the whole command."""
    build.drafts_on()
    checks = []
    for i in range(n):
        prefix = "DA" if n == 1 else f"DB{chr(65 + i // 26)}{chr(65 + i % 26)}"
        node = build.section(f"Synthetic {n} {i}", prefix)
        language = build.product_language(f"Synthetic {n} {i}")
        ticket = build.ticket(kind="enhancement", severity="minor", title=f"Synthetic {i}", node=node.id)
        checks.append(CheckCreate(node_id=node.id, element=f"Draft {i}", check_type="boundary",
                                  steps=[StepIn(action="Open", expected="Visible")], languages="some",
                                  product_language_ids=[language], related_ticket_code=ticket))
    with count_queries(build.slug) as statements, world("developer") as ctx:
        out = workflows_checks.create_checks(ctx, CheckBatch(checks=checks))
    assert [check.draft_id is None for check in out] == [False] * n  # each a draft: the path counted is the drafts'
    return len(statements)


def test_draft_query_counts_do_not_grow_with_rows(build, world, count_queries):
    one = _draft_statements(build, world, count_queries, 1)
    fifty = _draft_statements(build, world, count_queries, 50)
    assert one and one == fifty, (one, fifty)


def _delete_draft_language_statements(build, world, count_queries, n):
    """Delete a synthetic language named by `n` drafts, counting the whole command."""
    node = build.section(f"Synthetic delete {n}", "SM" if n == 1 else "LG").id
    language = build.product_language(f"Synthetic delete {n}")
    build.drafts_on()
    build.checks(node, *(f"Draft {i}" for i in range(n)), action="Open", expected="Visible", who=AGENT_KEY,
                 languages="some", product_language_ids=[language])
    with count_queries(build.slug) as statements, world() as ctx:
        workflows_settings.delete_product_language(ctx, language)
    return len(statements)


def test_deleting_a_drafts_language_costs_the_same_with_one_or_fifty_drafts(build, world, count_queries):
    one = _delete_draft_language_statements(build, world, count_queries, 1)
    fifty = _delete_draft_language_statements(build, world, count_queries, 50)
    assert one and one == fifty, (one, fifty)


def _seed(build, n):
    """Give the project a section of `n` checks, prerequisites and files, `n` tickets under BUG-001, and two rounds."""
    section = build.section("باب", "QRY")
    for i in range(n):
        build.ticket(title=f"عيب {i}", node=section.id, **({"parent_code": "BUG-001"} if i else {}))
    build.act("BUG-001", "comment", body="تعليق")
    prerequisites, attachments = [], []
    for i in range(n):
        build.check(section.id, f"فحص {i}")
        prerequisites.append(build.prerequisite(section.id, f"شرط {i}"))
        attachments.append(build.attachment(f"{i}.png"))
    first = build.round()
    for i in range(n):
        build.result(first.id, f"QRY-{i + 1:03d}")
    build.close(first.id)
    second = build.round()
    for i in range(1, n):
        build.result(second.id, f"QRY-{i + 1:03d}", "fail", severity="major")
    return section, first.id, second.id, prerequisites[0], attachments[-1]


def _seed_security_log(build, n, admin):
    """Give the project `n` member-added events, by `n` agents of the owner made its testers, and the admin `n` sign-ins."""
    for i in range(n):
        build.agent("owner", "tester", name=f"وكيل {i}")
        build.sign_in(admin.me.email, ADMIN_PASSWORD, ip="203.0.113.7")


def _seed_members(build, n, admin):
    """Add `n` members; give the admin `n` invitations from `n` projects, and a line of each of `n` tickets.

    The tool keeps one waiting invitation a person in a project (`projects/invitations.py`), so each of the
    `n` comes from a project of its own. A ticket's line shows only to a member of its project
    (`notifications.shown`): the admin's tickets are in a project of their own, so the bell's join on the ticket is
    counted too.
    """
    for i in range(n):
        build.person(f"{build.slug}-member{i}", "tester", name=f"عضو {i}")
    for i in range(n):
        build.project(f"{build.slug}-invites-{i}", alone=True).invite(admin.me.email, "tester")
    bell = build.project(f"{build.slug}-bell", alone=True)
    bell.person(admin.me.key, "tester")
    for i in range(n):
        bell.act(bell.ticket(title=f"عيب {i}", who=admin.me.key), "comment", who="owner", body="تعليق")


MAIL_SERVER = MailServerIn(tool_address="https://qa.example.com", host="smtp.example.com", port=587, security="starttls",
                           user_name="qa", password="secret", sender="qa@example.com")


# A command counted a second time, on another path of its own: these rows name no command.
SECOND_PATHS = {"ask_reset_link_by_email", "invite_by_email", "change_email_again"}


def _seed_messages(build, n: int, admin, clock) -> str:
    """Turn email on an hour back, queue `n` invitations' messages, and give `n` members two lines an hour old.

    Returns the turn-off link of the first member, whose notifications message is due with the others'.
    """
    set_mail_server(proven(admin.me.id), now=utcnow() - timedelta(hours=1, minutes=1))
    for i in range(n):
        build.invite(f"reader{i}@example.com", "tester")  # email on: an address with no account gets a message
    readers = []
    for i in range(n):
        readers.append(build.person(f"{build.slug}-reader{i}", "tester"))
        build.account(f"{build.slug}-reader{i}")
    # an hour back from now, not from the test's start: a minute after email was turned on, in each size
    with clock(at=utcnow() - timedelta(hours=1)):
        code = build.ticket()
        for start in range(0, n, 10):  # a comment mentions ten members at most (`catalog._MENTIONS`)
            build.act(code, "comment", who="owner", body="تعليق", mention_ids=readers[start:start + 10])
        build.act(code, "close", who="owner", close_reason="by_design")
    with across_projects() as session:
        return session.scalar(select(Account.email_off_token).where(Account.person_id == readers[0]))


def _composed(n: int) -> None:
    """Write the notifications messages, and prove the job wrote one to each of the `n` members of `_seed_messages`."""
    assert workflows_mail.compose_notification_messages() == n


def _seed_tool(build, n, admin) -> dict:
    """Give the tool `n` sign-up links and a reset link to each of three members, and the people the calls act on.

    Returns the ids and links the calls use: the three members with an account, a guest who owns a project of their
    own, a sign-up link to cancel.
    """
    for _ in range(n):
        build.sign_up_link(who=admin.me.key)
    members = []
    for i in range(3):
        build.account(f"{build.slug}-member{i}")  # the member of `_seed_members` gets an account
        members.append(person_id(f"{build.slug}-member{i}"))
    for member in members:
        build.reset_link(member, who=admin.me.key)
    guest_key = f"{build.slug}-guest"
    guest_id = build.person(guest_key)
    build.account(guest_key)
    # the guest owns a project alone: suspending them leaves it with no active owner, which the admin names
    orphan = build.project(f"{build.slug}-orphan", "يتيم", alone=True, who=guest_key)
    orphan.person(f"{build.slug}-member0", "tester")  # the member the admin names as its owner
    links = commands_admin.sign_up_links(proven(admin.me.id))
    # an owner grant the member answers from their own world: it is saved before the member's call reads it
    declined = build.grant_owner(members[2])
    return {"members": members, "guest": guest_id, "spare_link": links[0].id, "orphan": orphan.slug,
            "declined": declined}


# The commands an agent may not run (it proposes a ticket and a result, and runs no round): the owner runs them.
HUMAN_ONLY = {"retest_verdict", "accept_drafts", "edit_and_accept_draft", "reject_drafts", "draft_review", "create_ticket", "record_result", "tick_prerequisite", "close_round", "start_rounds", "pending_invitations",
               "assign_part", "take_part", "give_back_part",
               "invite_by_link", "add_environment", "rename_environment", "move_environment",
               "set_environment_active", "delete_environment", "add_product_language", "rename_product_language",
               "move_product_language", "set_product_language_active", "delete_product_language", "create_release",
               "update_release", "give_verdict", "mark_released", "set_round_release", "update_round", "add_round_language",
               "preview_round_language", "invite", "invite_by_email", "cancel_invitation", "change_roles", "remove_member", "grant_owner",
               "cancel_owner_grant", "add_my_agent", "remove_my_agent", "set_my_state", "set_member_away", "report_team"}

ADMIN_PASSWORD = "correct horse"


def _first_run() -> FirstRunIn:
    """Return the first run's form, with the setup code the tool wrote last."""
    code = config.setup_code_file().read_text(encoding="utf-8").strip()
    return FirstRunIn(setup_code=code, name="Omar", email="omar@example.com", password=ADMIN_PASSWORD)


def _leave(slug: str, member_id: int) -> None:
    """Leave the project as the member: a member leaves by themself."""
    with in_project(slug, proven(member_id)) as ctx:
        workflows_members.leave_project(ctx)


def _seed_stuck(build, n, section: int) -> None:
    """Give the owner's Home `n` more projects with a release each, `n` deferrals that came back and `n` agent stalls."""
    tomorrow = (utcnow().date() + timedelta(days=1)).isoformat()
    for i in range(n):
        home = build.project(f"{build.slug}-home-{i}", f"بيت {i}", alone=True)
        home.release("1.0", target_date=date(2026, 12, 1))
        code = build.ticket(kind="enhancement", severity="minor", title=f"تحسين {i}", node=section)
        build.act(code, "defer", who="owner", body="لاحقاً", return_date=tomorrow)
        code = build.ticket(severity="minor", title=f"عيب الوكيل {i}", node=section)
        build.act(code, "start_fix", who="developer", body="خطتي")


def _counts(count_queries, monkeypatch, clock, slug, n):
    """Run every public command once on a project of `n` rows; return each command's statements as `count_queries` kept them."""
    # the first run happens on a tool with no admin: counted so every command is, with what the tool holds then
    # both runs count a setup code made with no kept file: the start's file names another database's code
    config.setup_code_file().unlink(missing_ok=True)
    with count_queries(slug) as statements:
        commands_identity.first_run_state()
    out = {"first_run_state": statements}
    with count_queries(slug) as statements:
        commands_identity.make_setup_code()
    out["make_setup_code"] = statements
    with count_queries(slug) as statements:
        admin = workflows_accounts.create_admin(_first_run(), "en")
    out["create_admin"] = statements
    new_project(slug, slug)
    build = Build(slug)
    build.account("owner")  # the old requests' identities gave the owner and the developer an account
    build.account("dev")
    section, first, second, prerequisite, attachment = _seed(build, n)
    _seed_security_log(build, n, admin)
    _seed_members(build, n, admin)
    environments = [build.environment(f"بيئة {i}") for i in range(n)]
    releases = [build.release(f"إصدار {i}") for i in range(n)]
    languages = [build.product_language(f"لغة {i}") for i in range(n)]
    # one check names two of the languages, so the reads that list a check's languages have rows to list
    build.edit_check("QRY-001", languages="some", product_language_ids=languages[:2], who="owner")
    third = build.round(environments=(environments[0],), build="1.0",
                        scope=RoundScopeIn(kind="list", check_codes=["QRY-001"])).id
    # no round has it, so it can be deleted: made after the round started, and disabled so no round started later takes it
    spare = build.product_language("لغة فائضة")
    build.product_language_active(spare, False)
    late = build.product_language("متأخرة")  # the second round does not have it yet
    # a failure in one of the check's two languages: the report has a row, a partial check and a language left
    build.result(third, "QRY-001", "fail", severity="major", product_language_id=languages[0])
    owner_id, developer_id = person_id("owner"), person_id("developer")
    # The retention and keyed write see genuinely different key-table sizes in the two measurements.
    for i in range(n):
        build.repeat_key(f"synthetic-expired-{i}")
    comment = TicketAction(action="comment", body="Synthetic keyed comment")
    as_admin = proven(admin.me.id)
    seeded = _seed_tool(build, n, admin)
    off_link = _seed_messages(build, n, admin, clock)
    _seed_stuck(build, n, section.id)
    retest = build.ticket(title="عيب للفحص", node=section.id)
    build.act(retest, "start_fix", who="developer", body="خطتي")
    build.mark_ready(retest)  # it awaits its retest, in the tester's queue: the owner's
    made: dict = {}
    asked = email_confirmations.ask

    def keep_confirmation(*args):
        """Keep the token of the confirmation a change makes, for `confirm_email`."""
        made["confirm"] = asked(*args)
        return made["confirm"]

    monkeypatch.setattr(email_confirmations, "ask", keep_confirmation)
    member0, member1, member2 = seeded["members"]
    guest = seeded["guest"]
    password = PasswordChange(current_password=ADMIN_PASSWORD, new_password="correct horse 2")
    waiting = build.waiting_drafts(section.id)
    invitations = [invitation.id for invitation in commands_projects.my_invitations(as_admin)]  # newest first
    calls = {
        "draft_review": lambda ctx: commands_views.draft_review(ctx, waiting["draft_batch"]),
        "accept_drafts": lambda ctx: workflows_checks.accept_drafts(ctx, DraftIds(ids=[waiting["draft_accept"]])),
        "edit_and_accept_draft": lambda ctx: workflows_checks.edit_and_accept_draft(ctx, waiting["draft_edit"],
            CheckCreate(node_id=section.id, element="Edited draft", check_type="boundary", steps=[StepIn(action="Open", expected="Visible")])),
        "reject_drafts": lambda ctx: commands_checks.reject_drafts(ctx, DraftIds(ids=[waiting["draft_reject"]])),
        # a day and an hour on: the seed's keys have expired
        "delete_expired_repeat_keys": lambda: commands_infrastructure.delete_expired_repeat_keys(
            now=utcnow() + timedelta(hours=25)),
        "ticket_list": lambda ctx: commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(status="all")),
        "board": lambda ctx: commands_tickets.board(ctx),
        "closed_tickets": lambda ctx: commands_tickets.closed_tickets(ctx, None),
        "ticket_page": lambda ctx: commands_tickets.ticket_page(ctx, "BUG-001"),
        "follow_ticket": lambda ctx: commands_tickets.follow_ticket(ctx, "BUG-001"),
        "unfollow_ticket": lambda ctx: commands_tickets.unfollow_ticket(ctx, "BUG-001"),
        "ticket_read": lambda ctx: commands_tickets.ticket_read(ctx, "BUG-001"),
        "retest_verdict": lambda ctx: commands_tickets.retest_verdict(ctx, retest, True, "1.0"),
        "create_ticket": lambda ctx: commands_tickets.create_ticket(
            ctx, TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title="جديد", node_id=section.id, parent_code="BUG-001", severity="major")),
        "act_on_ticket": lambda ctx: commands_tickets.act_on_ticket(ctx, "BUG-001", TicketAction(action="comment", body="x")),
        "check_page": lambda ctx: commands_views.check_page(ctx, "QRY-001"),
        "check_history": lambda ctx: commands_views.check_history(ctx, "QRY-001"),
        "check_read": lambda ctx: commands_views.check_read(ctx, "QRY-001"),
        "next_check": lambda ctx: commands_rounds.next_check(ctx, second, "QRY-001"),
        "unclear_queue": lambda ctx: commands_rounds.unclear_queue(ctx),
        "search": lambda ctx: commands_views.search(ctx, "فحص"),
        "create_check": lambda ctx: workflows_checks.create_check(ctx, CheckCreate(
            node_id=section.id, check_type="boundary", element="جديد", steps=[StepIn(action="أ", expected="ب")])),
        "create_checks": lambda ctx: workflows_checks.create_checks(ctx, CheckBatch(checks=[CheckCreate(
            node_id=section.id, check_type="boundary", element=element, steps=[StepIn(action="أ", expected="ب")])
            for element in ("دفعة أولى", "دفعة ثانية")])),
        "update_check": lambda ctx: workflows_checks.update_check(ctx, "QRY-001", CheckUpdate(element="معدل", change_reason="wording")),
        "rewrite_unclear_check": lambda ctx: workflows_checks.rewrite_unclear_check(
            ctx, "QRY-001", CheckUpdate(element="أوضح", change_note="في الأعلى")),
        "set_check_active": lambda ctx: workflows_checks.set_check_active(ctx, "QRY-002", False),
        "record_result": lambda ctx: workflows_record_result.record_result(
            # the round that started after the languages: the earlier ones do not have them
            ctx, third, "QRY-001", ResultIn(result="pass", product_language_id=languages[0])),
        "tick_prerequisite": lambda ctx: commands_rounds.tick_prerequisite(ctx, second, prerequisite, True),
        "round_list": lambda ctx: commands_rounds.round_list(ctx).rounds,
        "compare": lambda ctx: commands_views.compare(ctx, first, second),
        "round_report": lambda ctx: commands_reports.round_report(ctx, third),
        "report_quality": lambda ctx: commands_reports.report_quality(ctx, None, None, 8),
        "report_flow": lambda ctx: commands_reports.report_flow(ctx, None, None, 90),
        "report_stability": lambda ctx: commands_reports.report_stability(ctx, None, None),
        "report_hot_spots": lambda ctx: commands_reports.report_hot_spots(ctx, None, None, 90),
        "report_team": lambda ctx: commands_reports.report_team(ctx, 90),
        "report_my_performance": lambda ctx: commands_reports.report_my_performance(ctx, 90),
        "report_file": lambda ctx: commands_reports.report_file(ctx, "flow", commands_reports.ReportPicks()),
        "round_sections": lambda ctx: commands_rounds.round_sections(ctx, second),
        "section_checks": lambda ctx: commands_rounds.section_checks(ctx, second, section.id, "pool"),
        "enter_round": lambda ctx: commands_rounds.enter_round(ctx, second),
        "leave_round": lambda ctx: commands_rounds.leave_round(ctx),
        "set_round_release": lambda ctx: commands_rounds.set_round_release(
            ctx, second, RoundReleaseIn(release_id=releases[1])),
        "update_round": lambda ctx: commands_rounds.update_round(
            ctx, second, RoundUpdate(release_id=releases[1], name="renamed", build="9.9")),
        "preview_round_language": lambda ctx: commands_rounds.preview_round_language(ctx, second, late),
        "add_round_language": lambda ctx: commands_rounds.add_round_language(
            ctx, second, RoundLanguageIn(product_language_id=late)),
        # the whole of the running round: assigned to its starter, given back, taken
        "assign_part": lambda ctx: commands_rounds.assign_part(ctx, second, PartAssign(person_id=owner_id)),
        "give_back_part": lambda ctx: commands_rounds.give_back_part(ctx, second, PartGiveBack(reason="x")),
        "take_part": lambda ctx: commands_rounds.take_part(ctx, second, PartIn()),
        "close_round": lambda ctx: workflows_rounds.close_round(ctx, second),
        # beside a running round in the same environment and build: the overlap check reads its scope rows too
        "start_rounds": lambda ctx: commands_rounds.start_rounds(ctx, RoundCreate(
            environment_ids=[environments[0]], build="1.0", release_id=releases[0],
            scope=RoundScopeIn(kind="list", check_codes=["QRY-002"]))),
        "upload": lambda ctx: commands_projects.upload(ctx, PNG, "image/png", "new.png"),
        "attachment_file": lambda ctx: commands_projects.attachment_file(ctx, attachment),
        "node_page": lambda ctx: commands_views.node_page(ctx, section.id),
        "place_checks": lambda ctx: commands_views.place_checks(ctx, section.id, section.id, "all", "all", 0, 104, None),
        "place_closed_tickets": lambda ctx: commands_views.place_closed_tickets(ctx, section.id, "bug", None, None, None),
        "library": lambda ctx: commands_views.library(ctx, section.id, None),
        "create_node": lambda ctx: commands_checks.create_node(ctx, NodeCreate(parent_id=section.id, title="جديد")),
        "update_node": lambda ctx: commands_checks.update_node(ctx, section.id, NodeUpdate(title="معدل")),
        "set_node_active": lambda ctx: workflows_checks.set_node_active(ctx, section.id, True),
        "add_prerequisite": lambda ctx: commands_checks.add_prerequisite(ctx, section.id, PrerequisiteIn(title="جديد")),
        "add_root_prerequisite": lambda ctx: commands_checks.add_root_prerequisite(ctx, PrerequisiteIn(title="جديد")),
        "update_prerequisite": lambda ctx: commands_checks.update_prerequisite(
            ctx, prerequisite, PrerequisiteIn(title="معدل")),
        "set_prerequisite_active": lambda ctx: commands_checks.set_prerequisite_active(ctx, prerequisite, True),
        "bootstrap": lambda ctx: commands_views.bootstrap(ctx),
        "counts": lambda ctx: commands_views.counts(ctx),
        "round_page": lambda ctx: commands_views.round_page(ctx),
        "tile_card": lambda ctx: commands_views.tile_card(ctx, "QRY-001"),
        "tile_page": lambda ctx: commands_views.tile_page(ctx, section.id, "all", 0, 104),
        "project_list": lambda: commands_views.project_list(proven(owner_id)),
        "create_project": lambda: workflows_projects.create_project(proven(owner_id), ProjectCreate(slug=f"new-{slug}", name="جديد")),
        "my_projects": lambda: commands_views.my_projects(as_admin),
        "my_tasks": lambda: commands_views.my_tasks(as_admin),
        "agent_tasks": lambda: commands_views.agent_tasks(proven("developer")),
        # the owner's Home a month on: their own stalls, their agent's and the deferrals that came back
        "home": lambda: commands_views.home(proven(owner_id), now=utcnow() + timedelta(days=30)),
        "lookups": lambda: commands_views.lookups(as_admin),
        "remember_last_project": lambda: commands_projects.remember_last_project(as_admin, slug),
        "my_sign_ins": lambda: commands_views.my_sign_ins(as_admin),
        "admin_security_log": lambda: commands_admin.admin_security_log(as_admin),
        "delete_expired_events": lambda: commands_infrastructure.delete_expired_events(),
        "remove_abandoned_attachments": lambda: commands_admin.remove_abandoned_attachments(),
        "abandoned_attachments": lambda: commands_admin.abandoned_attachments(),
        # a month on: every agent's taken ticket is a stall, and each is told
        "tell_agent_stalls": lambda: commands_tickets.tell_agent_stalls(now=utcnow() + timedelta(days=30)),
        "project_settings": lambda ctx: commands_views.project_settings(ctx),
        "add_environment": lambda ctx: workflows_settings.add_environment(ctx, EnvironmentIn(name="جديدة")),
        "rename_environment": lambda ctx: workflows_settings.rename_environment(
            ctx, environments[0], EnvironmentIn(name="معدلة")),
        # the last goes first: every other environment takes a new place, and the statements stay the same
        "move_environment": lambda ctx: workflows_settings.move_environment(
            ctx, environments[-1], EnvironmentMove(before_id=environments[0])),
        "set_environment_active": lambda ctx: workflows_settings.set_environment_active(
            ctx, environments[1], False),
        "delete_environment": lambda ctx: commands_projects.delete_environment(ctx, environments[2]),
        "add_product_language": lambda ctx: workflows_settings.add_product_language(
            ctx, ProductLanguageIn(name="جديدة")),
        "rename_product_language": lambda ctx: workflows_settings.rename_product_language(
            ctx, languages[0], ProductLanguageIn(name="معدلة")),
        "move_product_language": lambda ctx: workflows_settings.move_product_language(
            ctx, languages[-1], ProductLanguageMove(before_id=languages[0])),
        "set_product_language_active": lambda ctx: workflows_settings.set_product_language_active(
            ctx, languages[1], False),
        "delete_product_language": lambda ctx: workflows_settings.delete_product_language(ctx, spare),
        "release_list": lambda ctx: commands_views.release_list(ctx),
        "release_page": lambda ctx: commands_views.release_page(ctx, releases[0]),
        "release_names": lambda ctx: commands_releases.release_names(ctx),
        "release_rounds": lambda ctx: commands_views.release_rounds(ctx),
        "create_release": lambda ctx: workflows_releases.create_release(ctx, ReleaseIn(name="إصدار جديد")),
        "update_release": lambda ctx: workflows_releases.update_release(
            ctx, releases[0], ReleaseIn(name="إصدار معدل", target_date=date(2026, 12, 1))),
        # the last release has no round: it is given "ready", and then released
        "give_verdict": lambda ctx: workflows_releases.give_verdict(ctx, releases[-1], VerdictIn(verdict="ready")),
        "mark_released": lambda ctx: workflows_releases.mark_released(ctx, releases[-1]),
        "member_list": lambda ctx: commands_views.member_list(ctx),
        "set_my_state": lambda ctx: commands_projects.set_my_state(ctx, True),
        "set_member_away": lambda ctx: workflows_members.set_member_away(ctx, member1),
        "pending_invitations": lambda ctx: commands_projects.pending_invitations(ctx),
        "invite_by_link": lambda ctx: made.update(link=commands_projects.invite_by_link(
            ctx, InviteByLinkIn(roles=["tester"]))),
        "my_invitations": lambda: commands_projects.my_invitations(as_admin),
        "my_notifications": lambda: commands_views.my_notifications(as_admin),
        # the admin's reads: the overview is one query for the list, whatever the projects hold
        "admin_accounts": lambda: commands_admin.admin_accounts(as_admin),
        "projects_overview": lambda: commands_admin.projects_overview(as_admin),
        "memberships_of": lambda: commands_admin.memberships_of(as_admin, owner_id),
        "owner_candidates": lambda: commands_admin.owner_candidates(as_admin, slug),
        # a session of the admin's own, so the account's commands have one to keep and one to end
        "sign_in": lambda: made.update(signed=workflows_accounts.sign_in(
            SignIn(email="omar@example.com", password=ADMIN_PASSWORD))),
        "me": lambda: workflows_accounts.me(as_admin),
        "update_profile": lambda: workflows_accounts.update_profile(as_admin, ProfileUpdate(name="Omar", lang="en", stall_days=7, time_zone=None)),
        "set_browser_zone": lambda: workflows_accounts.set_browser_zone(as_admin, BrowserZoneIn(time_zone="Asia/Amman")),
        # with email on a new email waits for its link: asked, cancelled, asked again and confirmed
        "change_email": lambda: workflows_accounts.change_email(
            proved(made["signed"].token), EmailChange(email="omar.k@example.com", current_password=ADMIN_PASSWORD)),
        "cancel_email_change": lambda: workflows_accounts.cancel_email_change(proved(made["signed"].token)),
        "change_email_again": lambda: workflows_accounts.change_email(
            proved(made["signed"].token), EmailChange(email="omar.k@example.com", current_password=ADMIN_PASSWORD)),
        "confirm_email": lambda: commands_identity.confirm_email(made["confirm"]),
        "change_password": lambda: commands_identity.change_password(proved(made["signed"].token), password),
        "sign_out": lambda: commands_identity.sign_out(proved(made["signed"].token)),
        # a reset link: asked for, given by the admin, read and used
        "ask_reset_link_by_email": lambda: commands_identity.ask_reset_link(ResetRequestIn(email="omar.k@example.com")),
        # with email on an invitation goes to any address by its own message
        "invite_by_email": lambda ctx: commands_projects.invite(ctx, InviteIn(email="zaid@example.com", roles=["tester"])),
        "give_reset_link": lambda: made.update(reset=commands_admin.give_reset_link(as_admin, member0)),
        "read_reset_link": lambda: commands_identity.read_reset_link(made["reset"].token),
        "use_reset_link": lambda: workflows_accounts.use_reset_link(made["reset"].token,
                                                                       NewPasswordIn(password=ADMIN_PASSWORD)),
        # open sign-up, and a sign-up link
        "tool_settings": lambda: commands_admin.tool_settings(as_admin),
        "set_open_sign_up": lambda: commands_admin.set_open_sign_up(as_admin, OpenSignUpIn(open_sign_up=True)),
        "save_mail_server": lambda: commands_admin.save_mail_server(as_admin, MAIL_SERVER),
        "send_test_message": lambda: commands_admin.send_test_message(as_admin),
        # the notifications messages of the `n` members with lines: written, then sent with the rest
        "compose_notification_messages": lambda: _composed(n),
        "send_messages": lambda: workflows_mail.send_messages(),
        "set_notify_every": lambda: workflows_accounts.set_notify_every(as_admin, NotifyEveryIn(every=60)),
        "turn_notifications_email": lambda: commands_identity.turn_notifications_email(off_link, False),
        "set_email_on": lambda: commands_admin.set_email_on(as_admin, EmailOnIn(on=False)),
        # with email off the request waits for the admin
        "ask_reset_link": lambda: commands_identity.ask_reset_link(ResetRequestIn(email="omar.k@example.com")),
        "delete_old_failures": lambda: commands_identity.delete_old_failures(),
        "delete_ended_sessions": lambda: commands_identity.delete_ended_sessions(),
        "message_health": lambda: commands_identity.message_health(),
        "sign_up": lambda: workflows_accounts.sign_up(
            SignUpIn(name="Lina", email="lina@example.com", password=ADMIN_PASSWORD), "en"),
        "make_sign_up_link": lambda: made.update(sign_up=commands_admin.make_sign_up_link(as_admin)),
        "sign_up_links": lambda: commands_admin.sign_up_links(as_admin),
        "read_sign_up_link": lambda: commands_identity.read_sign_up_link(made["sign_up"].token, "en"),
        "sign_up_by_link": lambda: workflows_accounts.sign_up_by_link(
            made["sign_up"].token, SignUpIn(name="Huda", email="huda@example.com", password=ADMIN_PASSWORD), "en"),
        "cancel_sign_up_link": lambda: commands_admin.cancel_sign_up_link(as_admin, seeded["spare_link"]),
        # the guest's account: suspended (their project is left with no active owner, and the admin names one), taken
        # out of every project, and reactivated
        "suspend_account": lambda: commands_admin.suspend_account(as_admin, guest, SuspendIn()),
        "name_owner": lambda: commands_admin.name_owner(as_admin, seeded["orphan"], NameOwnerIn(person_id=member0)),
        "remove_from_all_projects": lambda: commands_admin.remove_from_all_projects(as_admin, guest),
        "reactivate_account": lambda: commands_admin.reactivate_account(as_admin, guest),
        # the owner's agents
        "my_agents": lambda: commands_projects.my_agents(proven(owner_id)),
        "create_agent": lambda: made.update(agent=commands_projects.create_agent(
            proven(owner_id), AgentName(name="Scout"))),
        "rename_agent": lambda: commands_projects.rename_agent(
            proven(owner_id), made["agent"].id, AgentName(name="Scout 2")),
        "set_agent_drafts": lambda: commands_projects.set_agent_drafts(
            proven(owner_id), made["agent"].id, AgentDrafts(on=True)),
        "create_token": lambda: commands_projects.create_token(proven(owner_id), made["agent"].id),
        "revoke_token": lambda: commands_projects.revoke_token(proven(owner_id), made["agent"].id),
        "add_my_agent": lambda ctx: commands_projects.add_my_agent(ctx, made["agent"].id, ["tester"]),
        "remove_my_agent": lambda ctx: commands_projects.remove_my_agent(ctx, made["agent"].id),
        "retire_agent": lambda: commands_projects.retire_agent(proven(owner_id), made["agent"].id),
        # an invitation by email and by link, and the admin's answers to the invitations of `_seed_members`
        "invite": lambda ctx: made.update(invitation=commands_projects.invite(
            ctx, InviteIn(email="lina@example.com", roles=["tester"]))),
        "cancel_invitation": lambda ctx: commands_projects.cancel_invitation(ctx, made["invitation"].id),
        "read_invitation": lambda: commands_projects.read_invitation(made["link"].token, "en"),
        "accept_invitation_with_account": lambda: workflows_accounts.accept_invitation_with_account(
            made["link"].token, InvitationAccountIn(name="Rana", email="rana@example.com", password=ADMIN_PASSWORD),
            "en"),
        # declined first, then accepted: the newest two of the seed's invitations, each from a project of its own, read
        # before the calls (`cancel_owner_grant`, which makes a grant, runs the same number of statements in both sizes)
        "decline_invitation": lambda: commands_projects.decline_invitation(as_admin, invitations[0]),
        "accept_invitation": lambda: commands_projects.accept_invitation(as_admin, invitation_id=invitations[1]),
        "read_notifications": lambda: workflows_bell.read_notifications(
            as_admin, NotificationsRead(ids=None)),
        # owner grants: one accepted, one cancelled, one declined (made by the seed); then a member's roles, a removal and a member who
        # leaves
        "grant_owner": lambda ctx: made.update(grant=commands_projects.grant_owner(ctx, member0)),
        "accept_owner_grant": lambda: commands_projects.accept_owner_grant(proven(member0), made["grant"].id),
        "cancel_owner_grant": lambda ctx: commands_projects.cancel_owner_grant(
            ctx, commands_projects.grant_owner(ctx, member1).id),
        "decline_owner_grant": lambda: commands_projects.decline_owner_grant(
            proven(member2), seeded["declined"]),
        "change_roles": lambda ctx: workflows_members.change_roles(ctx, member1, RolesIn(roles=["tester", "developer"])),
        "remove_member": lambda ctx: workflows_members.remove_member(ctx, member2),
        "leave_project": lambda: _leave(slug, member1),
        # last: the server's own command gives the admin a reset link (whoever holds the server holds the tool)
        "recover_admin": lambda: commands_identity.recover_admin("omar.k@example.com"),
    }
    for name, call in calls.items():
        if call.__code__.co_argcount:  # a command in a project runs in its world, as its entry opens it
            with count_queries(slug) as statements, in_project(
                    slug, proven(owner_id if name in HUMAN_ONLY else developer_id)) as ctx:
                call(ctx)
        else:  # a command outside a project opens its own session: counted with no world around it
            with count_queries(slug) as statements:
                call()
        out[name] = statements
    # the project's security log is the owner's alone; the calls above wrote events of their own, so it holds more than `n`
    with count_queries(slug) as statements, in_project(slug, proven(owner_id)) as ctx:
        assert len(commands_views.project_security_log(ctx).events) >= n
    out["project_security_log"] = statements
    with count_queries(slug) as statements, in_project(slug, proven(owner_id)) as ctx:
        commands_projects.update_project(ctx, ProjectUpdate(repo_url="https://example.com/repo"))
    out["update_project"] = statements
    with count_queries(slug) as statements, in_project(slug, proven(owner_id)) as ctx:
        commands_tickets.set_fixer_does_not_judge(ctx, FixerDoesNotJudge(on=True))
    out["set_fixer_does_not_judge"] = statements
    return out


def test_command_query_counts_do_not_grow_with_rows(database, make_database, count_queries, monkeypatch, clock):
    # each size in a tool of its own: the first run, and the admin's claim, happen once per tool
    small = {name: len(sent) for name, sent in _counts(count_queries, monkeypatch, clock, "small", 3).items()}
    monkeypatch.setenv("RELAYQA_DATABASE_URL", make_database())
    large = {name: len(sent) for name, sent in _counts(count_queries, monkeypatch, clock, "large", 20).items()}
    commands = {name for _, name in public_commands()}
    assert len(commands) > 100, "the guard read too few commands"
    counted = set(small) - SECOND_PATHS
    assert counted == commands, (
        f"a command is not counted; add a call for it in _counts: {sorted(commands - counted)}; "
        f"or a call names no command: {sorted(counted - commands)}")
    assert [name for name, count in small.items() if count == 0] == []
    assert [f"{name}: {small[name]} with 3 rows, {large[name]} with 20" for name in small
            if small[name] != large[name]] == []


# What starts the count of repeats again: a write, a transaction's start, the wait for the project's write lock.
_BOUNDARIES = ("INSERT", "UPDATE", "DELETE", BEGUN)
_LOCK_WAIT = "pg_advisory_xact_lock"


def _repeats(command: str, sent: list) -> list[str]:
    """Name each statement `command` sent again with the same values and no boundary between the two.

    A read after a write, in a new transaction or after the wait for the project's write lock may see another answer,
    so each starts the count again.
    """
    first: dict = {}
    repeats = []
    for statement in sent:
        if statement.statement.lstrip().upper().startswith(_BOUNDARIES) or _LOCK_WAIT in statement.statement:
            first.clear()
            continue
        key = (statement.statement, statement.values)
        if key in first:
            text = " ".join(statement.statement.split())[:160]
            repeats.append(f"{command}: {text} {statement.values[:80]}\n    first: {_where(first[key])}"
                           f"\n    again: {_where(statement)}")
        else:
            first[key] = statement
    return repeats


def _where(statement) -> str:
    """Return the app's places that sent a statement, the innermost four, innermost first."""
    return " < ".join(statement.places[:4])


def test_no_command_sends_a_read_twice(database, trace_statements, monkeypatch, clock):
    # a fact a command reads is read once and handed down: the caller passes the value, no cache.
    # Mutation: in `views/my_tasks.py`, a function under `_found` reads the team again; the test names the commands.
    # A read after a write stays: `act_on_ticket` reads the team for its checks, and again after the act's writes for
    # its answer's ball. Mutation: a write no longer starts the count again; the test names `act_on_ticket`.
    sent = _counts(trace_statements, monkeypatch, clock, "small", 3)
    repeats = [repeat for name, statements in sent.items() for repeat in _repeats(name, statements)]
    assert repeats == [], f"{len(repeats)} repeats:\n" + "\n".join(repeats)


def _frame_and_ticket_statements(build, count_queries, slug, running):
    """Return the statements the frame and a ticket's page take in a project with `running` rounds running."""
    made = build.project(slug)
    section = made.section("باب", "QRY")
    made.check(section.id, "فحص")
    for i in range(running):
        rnd = made.round(build=f"{i + 1}.0")
        made.result(rnd.id, "QRY-001", "fail", severity="major", note="x")
    made.enter(rnd.id)
    out = {}
    for name, call in {"bootstrap": lambda ctx: commands_views.bootstrap(ctx),
                       "counts": lambda ctx: commands_views.counts(ctx),
                       "ticket_page": lambda ctx: commands_tickets.ticket_page(ctx, "BUG-001")}.items():
        with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
            call(ctx)
        out[name] = len(statements)
    return out


def test_the_frame_costs_the_same_with_one_running_round_or_four(build, count_queries):
    # the frame lists every running round for the top bar's switcher, and a ticket names the round that opened it
    one = _frame_and_ticket_statements(build, count_queries, "one-running", 1)
    four = _frame_and_ticket_statements(build, count_queries, "four-running", 4)
    assert [name for name, count in one.items() if count == 0] == []
    assert one == four, {c: (one[c], four[c]) for c in one if one[c] != four[c]}


def _history_statements(build, count_queries, slug, earlier):
    """Return the statements a save and the check page take when the check already has `earlier` saves in the round."""
    made = build.project(slug)
    section = made.section("باب", "QRY")
    made.check(section.id, "فحص")
    attachment = made.attachment("a.png")
    rnd = made.round()
    for _ in range(earlier):
        made.result(rnd.id, "QRY-001", attachment_ids=[attachment])
    made.enter(rnd.id)
    out = {}
    with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
        workflows_record_result.record_result(ctx, rnd.id, "QRY-001", ResultIn(result="pass"))
    out["record_result"] = len(statements)
    with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
        assert len(commands_views.check_page(ctx, "QRY-001").earlier_results) == earlier
    out["check_page"] = len(statements)
    return out


def test_a_save_and_the_check_page_cost_the_same_with_one_earlier_result_or_five(build, count_queries):
    # the history of the round is read with the latest row, in the same queries
    one = _history_statements(build, count_queries, "one-earlier", 1)
    five = _history_statements(build, count_queries, "five-earlier", 5)
    assert [name for name, count in one.items() if count == 0] == []
    assert one == five, {c: (one[c], five[c]) for c in one if one[c] != five[c]}


# A save of a check with one earlier result and one attachment, the project's frame included: 4 for the frame, the lock
# (2), the roles under it, the round, the check, its place, its languages, its scope, who holds it, its text and steps,
# the result value, its latest row and steps, the away list, the row written with its steps and attachments (5: a new row has no link to
# read before its attachments are linked), the state and the balances (10: the balance's last acts one of them), and
# the answer's attachments. Each fact is read once and handed down.
SAVE_STATEMENTS = 34


def test_a_save_sends_no_more_statements_than_its_ceiling(build, count_queries):
    # Mutation: `hold_write_lock` sends the lock again when the transaction holds it already; the test fails (41).
    # Mutation: `link_to_result` reads the new row's links before linking them; the test fails (35)
    assert _history_statements(build, count_queries, "save-ceiling", 1)["record_result"] <= SAVE_STATEMENTS


def _lift_statements(build, count_queries, slug, blocked):
    """Return the statements closing a ticket takes when `blocked` checks of a running round wait for it."""
    made = build.project(slug)
    section = made.section("باب", "QRY")
    for i in range(blocked):
        made.check(section.id, f"فحص {i}")
    rnd = made.round()
    bug = made.ticket(title="عيب", node=section.id)
    for i in range(blocked):
        made.result(rnd.id, f"QRY-{i + 1:03d}", "blocked", blocked_by=bug)
    with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
        commands_tickets.act_on_ticket(ctx, bug, TicketAction(action="close", close_reason="by_design"))
    return {"act_on_ticket": len(statements)}


def test_closing_an_ticket_costs_the_same_with_one_blocked_check_or_five(build, count_queries):
    # the lift is one UPDATE however many checks wait for the ticket
    one = _lift_statements(build, count_queries, "one-blocked", 1)
    five = _lift_statements(build, count_queries, "five-blocked", 5)
    assert [name for name, count in one.items() if count == 0] == []
    assert one == five, {c: (one[c], five[c]) for c in one if one[c] != five[c]}


def _me_statements(build, count_queries, held: int) -> int:
    """Give the owner projects and agents until they hold `held` of each, and return the statements `me` takes."""
    for i in range(1, held):
        build.project(f"held-{i}", "مشروع", alone=True)
        build.agent("owner", name=f"وكيل {i}")
    with count_queries(build.slug) as statements:
        shown = workflows_accounts.me(proven("owner"))
    assert (shown.projects, shown.agents) == (held, held)
    return len(statements)


def test_me_costs_the_same_with_one_project_or_four(build, count_queries):
    # the card at the top of "My account" counts the person's projects and agents in the session's one read
    build.account("owner")
    one = _me_statements(build, count_queries, 1)
    assert one and one == _me_statements(build, count_queries, 4)


def _report_queries(build, count_queries, round_id) -> int:
    """Return the queries a round's report runs, less the session's own and the command's lookup of the round."""
    with count_queries(build.slug) as statements, in_project(build.slug, proven("owner")):
        pass
    none = len(statements)
    with count_queries(build.slug) as statements, in_project(build.slug, proven("owner")) as ctx:
        commands_reports.round_report(ctx, round_id)
    return len(statements) - none - 1


def _failed_round(build) -> int:
    """Start a round of one check and record it failed; answer the round's id."""
    section = build.section("باب", "QRY")
    build.check(section.id, "فحص")
    rnd = build.round()
    build.result(rnd.id, "QRY-001", "fail", severity="major")
    return rnd.id


def test_a_running_rounds_report_keeps_the_queries_its_docstring_names(build, count_queries):
    # `reports.round_report` names its queries, sixteen at most: 16 for a running round. The session's own
    # statements and the command's lookup of the round are not the report's. Mutation: in `reports.round_report`, call
    # `previous_round` twice; the test fails.
    assert _report_queries(build, count_queries, _failed_round(build)) == 16


def test_a_closed_rounds_report_keeps_the_queries_its_docstring_names(build, count_queries):
    # The same report of a closed round runs 14: its rows read the states as the close kept them.
    round_id = _failed_round(build)
    build.close(round_id)
    assert _report_queries(build, count_queries, round_id) == 14


def _picked_statements(build, count_queries, slug, per_branch, branches):
    """Return the statements that assigning, giving back and taking `per_branch` picked checks in each of `branches` branches take."""
    made = build.project(slug)
    section = made.section("باب", "QRY")
    codes = []
    for i in range(branches):
        branch = made.branch(section.id, f"فرع {i}")
        codes += [made.check(branch.id, f"فحص {i} {j}").code for j in range(per_branch)]
    rnd = made.round()
    owner_id = person_id("owner")
    calls = {"assign_part": lambda ctx: commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_codes=codes, person_id=owner_id)),
             "give_back_part": lambda ctx: commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_codes=codes, reason="x")),
             "take_part": lambda ctx: commands_rounds.take_part(ctx, rnd.id, PartIn(check_codes=codes))}
    out = {}
    for name, call in calls.items():
        with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
            call(ctx)
        out[name] = len(statements)
    return out


def test_picked_checks_cost_the_same_queries_for_two_or_for_many(build, count_queries):
    # a part writes the whole pick at once: the checks are read in one query, their holders
    # once, the part rows together and the touched places' balances once. Two is the fewest that share a class.
    # Mutation: in `parts._act`, rebalance each check's place alone; the three commands grow with the pick.
    two = _picked_statements(build, count_queries, "two-picked", 1, 2)
    many = _picked_statements(build, count_queries, "many-picked", 4, 2)
    assert [name for name, count in two.items() if count == 0] == []
    assert two == many, {c: (two[c], many[c]) for c in two if two[c] != many[c]}
    in_one = _picked_statements(build, count_queries, "two-in-one", 2, 1)
    many_in_one = _picked_statements(build, count_queries, "many-in-one", 8, 1)
    assert in_one == many_in_one, {c: (in_one[c], many_in_one[c]) for c in in_one if in_one[c] != many_in_one[c]}
