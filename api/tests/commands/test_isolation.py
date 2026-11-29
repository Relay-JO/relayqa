"""Project isolation over commands: every command that takes a project, run in beta's world with alpha's ids, sees nothing and changes nothing.

A command added later and missing from COMMANDS fails by its name, so a new entry, such as the MCP door, is covered the day it calls a command.

The world and the snapshot are the route guard's (tests/isolation.py and tests/entries/rest/test_isolation.py). The
refusal comes from the project scope (app/infrastructure/scope.py): each row has a positive twin on alpha with its own ids, and
switching off the scope's condition turns the rows red.
"""
import inspect
from io import BytesIO
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from openpyxl import load_workbook
from pydantic_core import to_json

from app.projects.world import InProject, in_project
from app.reports import commands as reports
from app.tickets import commands as tickets
from app.rounds import commands as rounds
from app.checks import commands as commands_checks
from app.projects import commands as commands_projects
from app.releases import commands as commands_releases
from app.infrastructure.errors import ERROR_CATALOG, DomainError
from app.reports.shapes import ReportFile
from app.checks.shapes import CheckBatch
from app.projects.shapes import EnvironmentIn, EnvironmentMove, ProductLanguageIn, ProductLanguageMove, RolesIn
from app.tickets.shapes import TicketAction, TicketCreate, FixerDoesNotJudge
from app.rounds.shapes import (
    PartAssign,
    PartGiveBack,
    PartIn,
    ResultIn,
    RoundCreate,
    RoundLanguageIn,
    RoundReleaseIn,
    RoundUpdate,
)
from app.checks.shapes import (
    CheckCreate,
    CheckUpdate,
    DraftIds,
    NodeCreate,
    NodeUpdate,
    PrerequisiteIn,
    StepIn,
)
from app.releases.shapes import ReleaseIn, VerdictIn
from app.projects.shapes import InviteByLinkIn, InviteIn, ProjectUpdate
from tests.app_source import command_function, public_commands
from tests.build import PNG, proven
from tests.commands.conftest import refused
from tests.isolation import MARK, MISSING_CODE, build_world, snapshot
from app.views import commands as commands_views
from app.workflows import checks as workflows_checks
from app.workflows import members as workflows_members
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from app.workflows import rounds as workflows_rounds
from app.workflows import settings as workflows_settings

MISSING = "missing"  # the command refuses with a code that ends in _NOT_FOUND or _UNKNOWN
ANSWER = "answer"  # the command answers, with the sender's own data


@dataclass(frozen=True)
class Row:
    """One command, run in beta's world with alpha's ids (`f`, foreign) and beta's own (`h`, home).

    `refused` is what beta must get: MISSING, ANSWER, or an error code that the twin on alpha gets too. The twin runs the
    same call in alpha's world with alpha's own ids, and must answer (or get that same code).
    """
    command: Callable
    call: Callable  # (ctx, f, h) -> the command's answer
    refused: str = MISSING
    who: str = "developer"  # the key of the person the call is made as
    ends_something: bool = False  # the twin closes, deactivates or answers for good: it runs after the others
    shows_mark: bool = False  # the twin's answer carries alpha's texts: proof that the leak check can see them
    absent: tuple[str, ...] = ()  # more strings that beta's answer must not carry
    check: Callable | None = None  # an extra assertion on the answer or the error, for beta and for the twin: (out, h)
    twin: str | None = None  # what alpha's twin gets when it is not what beta gets (MISSING and ANSWER mean ANSWER)


def _steps():
    return [StepIn(action="x", expected="y")]


def _no_hits_on_beta(out, h):
    assert (not out.checks and not out.tickets) == h.is_beta, out


def _own_round_running(out, h):
    # a refusal names the sender's own running round; the twin, which starts one, has nothing to name
    assert not isinstance(out, DomainError) or out.params["number"] == h.round_number, out.params


def _own_events(out, h):
    # each project holds the event of its owner's roles, set as it was made; alpha's also an owner grant and the agent added
    assert len(out.events) == (1 if h.is_beta else 3), out


def _own_environments(out, h):
    assert [e.id for e in out.environments] == [h.environment] + ([h.spare_environment] * (not h.is_beta)), out
    assert [p.id for p in out.product_languages][:1] == [h.product_language], out
    assert len(out.product_languages) == (2 if h.is_beta else 3), out


def _own_releases(out, h):
    assert [r.id for r in out.releases] == [h.release], out


def _names_a_missing_node(out, h):
    # beta's refused batch says why, in the catalog's words: alpha's section does not exist there
    head, tail = ERROR_CATALOG["NODE_NOT_FOUND"][1].split("{node_id}")
    assert not h.is_beta or (out.params["reason"].startswith(head) and out.params["reason"].endswith(tail)), out


def _bug_tab(out, h):
    assert out.total == h.bug_total and out.kind_counts["bug"].open == h.bug_total, out


COMMANDS = [
    Row(commands_views.draft_review, lambda ctx, f, h: commands_views.draft_review(ctx, f.draft_batch), who="owner"),
    Row(workflows_checks.accept_drafts, lambda ctx, f, h: workflows_checks.accept_drafts(ctx, DraftIds(ids=[f.draft_accept])), who="owner", ends_something=True),
    Row(workflows_checks.edit_and_accept_draft, lambda ctx, f, h: workflows_checks.edit_and_accept_draft(ctx, f.draft_edit,
        CheckCreate(node_id=h.section, element="Edited draft", check_type="boundary", steps=_steps())), who="owner", ends_something=True),
    Row(commands_checks.reject_drafts, lambda ctx, f, h: commands_checks.reject_drafts(ctx, DraftIds(ids=[f.draft_reject])), who="owner", ends_something=True),
    # it names no id: it changes the sender's own project, and alpha's frame (the snapshot) keeps its link
    Row(commands_projects.update_project,
        lambda ctx, f, h: commands_projects.update_project(ctx, ProjectUpdate(repo_url=f"https://example.com/{ctx.slug}")),
        ANSWER, who="owner"),
    Row(tickets.set_fixer_does_not_judge, lambda ctx, f, h: tickets.set_fixer_does_not_judge(ctx, FixerDoesNotJudge(on=False)),
        ANSWER, who="owner"),
    # the settings: the rows that name no id change the sender's own project; one of beta's own
    # environments is moved before alpha's, which the project's scope must not find
    Row(commands_views.project_settings, lambda ctx, f, h: commands_views.project_settings(ctx), ANSWER, shows_mark=True,
        check=_own_environments),
    Row(workflows_settings.add_environment, lambda ctx, f, h: workflows_settings.add_environment(ctx, EnvironmentIn(name="Safari")),
        ANSWER, who="owner"),
    Row(workflows_settings.rename_environment,
        lambda ctx, f, h: workflows_settings.rename_environment(ctx, f.environment, EnvironmentIn(name="hijacked")),
        who="owner"),
    Row(workflows_settings.move_environment,
        lambda ctx, f, h: workflows_settings.move_environment(ctx, f.environment, EnvironmentMove(before_id=None)),
        who="owner"),
    Row(workflows_settings.move_environment,
        lambda ctx, f, h: workflows_settings.move_environment(ctx, h.environment, EnvironmentMove(before_id=f.environment)),
        who="owner"),
    Row(workflows_settings.set_environment_active,
        lambda ctx, f, h: workflows_settings.set_environment_active(ctx, f.environment, False), who="owner",
        ends_something=True),
    Row(commands_projects.delete_environment, lambda ctx, f, h: commands_projects.delete_environment(ctx, f.environment),
        who="owner", ends_something=True),
    # the product languages: the same rows as the environments, and a check that names one
    Row(workflows_settings.add_product_language,
        lambda ctx, f, h: workflows_settings.add_product_language(ctx, ProductLanguageIn(name="Deutsch")), ANSWER,
        who="owner"),
    Row(workflows_settings.rename_product_language,
        lambda ctx, f, h: workflows_settings.rename_product_language(ctx, f.product_language,
                                                               ProductLanguageIn(name="hijacked")),
        who="owner"),
    Row(workflows_settings.move_product_language,
        lambda ctx, f, h: workflows_settings.move_product_language(ctx, f.product_language,
                                                             ProductLanguageMove(before_id=None)),
        who="owner"),
    Row(workflows_settings.move_product_language,
        lambda ctx, f, h: workflows_settings.move_product_language(ctx, h.product_language,
                                                             ProductLanguageMove(before_id=f.product_language)),
        who="owner"),
    Row(workflows_checks.create_check, lambda ctx, f, h: workflows_checks.create_check(ctx, CheckCreate(
        node_id=h.section, check_type="boundary", element="x", steps=_steps(), languages="some",
        product_language_ids=[f.product_language]))),
    Row(workflows_settings.set_product_language_active,
        lambda ctx, f, h: workflows_settings.set_product_language_active(ctx, f.product_language, False), who="owner",
        ends_something=True),
    Row(workflows_settings.delete_product_language,
        lambda ctx, f, h: workflows_settings.delete_product_language(ctx, f.spare_language), who="owner",
        ends_something=True),
    # the releases: the read shows the project's own, and a correction names one of alpha's
    Row(commands_views.release_list, lambda ctx, f, h: commands_views.release_list(ctx), ANSWER, shows_mark=True,
        check=_own_releases),
    Row(commands_views.release_page, lambda ctx, f, h: commands_views.release_page(ctx, f.release)),
    Row(commands_releases.release_names, lambda ctx, f, h: commands_releases.release_names(ctx), ANSWER, shows_mark=True),
    Row(commands_views.release_rounds, lambda ctx, f, h: commands_views.release_rounds(ctx, f.release)),
    Row(workflows_releases.create_release, lambda ctx, f, h: workflows_releases.create_release(ctx, ReleaseIn(name="2.5")), ANSWER,
        who="owner"),
    Row(workflows_releases.update_release,
        lambda ctx, f, h: workflows_releases.update_release(ctx, f.release, ReleaseIn(name="hijacked")), who="owner"),
    # a verdict and "released" name one of alpha's releases; the twin of the second runs last, when a round of alpha's
    # runs in the release, so it is refused for that, which it can only be once the release is found in alpha's world
    Row(workflows_releases.give_verdict,
        lambda ctx, f, h: workflows_releases.give_verdict(ctx, f.release, VerdictIn(verdict="ready")), who="owner"),
    Row(workflows_releases.mark_released, lambda ctx, f, h: workflows_releases.mark_released(ctx, f.release), who="owner",
        ends_something=True, twin="RELEASE_ROUND_RUNNING"),
    Row(commands_views.project_security_log, lambda ctx, f, h: commands_views.project_security_log(ctx), ANSWER,
        who="owner", shows_mark=True, check=_own_events),
    Row(commands_views.bootstrap, lambda ctx, f, h: commands_views.bootstrap(ctx), ANSWER, shows_mark=True, absent=("AAA-",)),
    Row(commands_views.counts, lambda ctx, f, h: commands_views.counts(ctx), ANSWER, shows_mark=True, absent=("AAA-",)),
    Row(commands_views.round_page, lambda ctx, f, h: commands_views.round_page(ctx), ANSWER, shows_mark=True),
    Row(commands_views.tile_card, lambda ctx, f, h: commands_views.tile_card(ctx, f.check)),
    Row(commands_views.tile_page, lambda ctx, f, h: commands_views.tile_page(ctx, f.section, "all", 0, 104)),
    Row(commands_views.search, lambda ctx, f, h: commands_views.search(ctx, "ALPHA"), ANSWER, shows_mark=True,
        check=_no_hits_on_beta),
    Row(commands_views.node_page, lambda ctx, f, h: commands_views.node_page(ctx, f.section)),
    Row(commands_views.place_checks, lambda ctx, f, h: commands_views.place_checks(ctx, f.section, f.section, "all", "all", 0, 104, None)),
    Row(commands_views.place_closed_tickets, lambda ctx, f, h: commands_views.place_closed_tickets(ctx, f.section, "bug", None, None, None)),
    Row(commands_views.library, lambda ctx, f, h: commands_views.library(ctx, f.section, None)),
    Row(commands_views.library, lambda ctx, f, h: commands_views.library(ctx, f.section, None, True)),
    Row(commands_checks.create_node, lambda ctx, f, h: commands_checks.create_node(ctx, NodeCreate(parent_id=f.section, title="x"))),
    Row(commands_checks.update_node, lambda ctx, f, h: commands_checks.update_node(ctx, f.section, NodeUpdate(title="hijacked"))),
    Row(commands_checks.add_prerequisite, lambda ctx, f, h: commands_checks.add_prerequisite(ctx, f.section, PrerequisiteIn(title="x"))),
    # the project's own prerequisite names no id: it is written on the sender's own project
    Row(commands_checks.add_root_prerequisite, lambda ctx, f, h: commands_checks.add_root_prerequisite(ctx, PrerequisiteIn(title="x")),
        ANSWER),
    Row(workflows_checks.set_node_active, lambda ctx, f, h: workflows_checks.set_node_active(ctx, f.section, False), ends_something=True),
    Row(commands_checks.update_prerequisite,
        lambda ctx, f, h: commands_checks.update_prerequisite(ctx, f.prep, PrerequisiteIn(title="hijacked"))),
    Row(commands_checks.set_prerequisite_active, lambda ctx, f, h: commands_checks.set_prerequisite_active(ctx, f.prep, False),
        ends_something=True),
    # a tick names its round and its prerequisite: one row for each id that is alpha's while the other is the sender's
    Row(rounds.tick_prerequisite, lambda ctx, f, h: rounds.tick_prerequisite(ctx, h.round_id, f.prep, False),
        who="owner"),
    Row(rounds.tick_prerequisite, lambda ctx, f, h: rounds.tick_prerequisite(ctx, f.round_id, h.prep, False),
        who="owner"),
    Row(commands_views.check_page, lambda ctx, f, h: commands_views.check_page(ctx, f.check)),
    Row(commands_views.check_history, lambda ctx, f, h: commands_views.check_history(ctx, f.check)),
    Row(commands_views.check_read, lambda ctx, f, h: commands_views.check_read(ctx, f.check)),
    Row(rounds.next_check, lambda ctx, f, h: rounds.next_check(ctx, h.round_id, f.check)),
    Row(rounds.next_check, lambda ctx, f, h: rounds.next_check(ctx, f.round_id, h.check)),
    Row(workflows_checks.create_check, lambda ctx, f, h: workflows_checks.create_check(ctx, CheckCreate(
        node_id=f.section, check_type="boundary", element="x", steps=_steps()))),
    Row(workflows_checks.create_check, lambda ctx, f, h: workflows_checks.create_check(ctx, CheckCreate(
        node_id=h.section, check_type="boundary", element="x", steps=_steps(), related_ticket_code=f.ticket))),
    Row(workflows_checks.create_checks, lambda ctx, f, h: workflows_checks.create_checks(ctx, CheckBatch(checks=[CheckCreate(
        node_id=f.section, check_type="boundary", element="x", steps=_steps())])),
        refused="CHECK_BATCH_REFUSED", twin=ANSWER, check=_names_a_missing_node),
    Row(workflows_checks.update_check, lambda ctx, f, h: workflows_checks.update_check(ctx, f.check, CheckUpdate(element="hijacked",
                                                                                         change_reason="wording"))),
    Row(workflows_checks.rewrite_unclear_check, lambda ctx, f, h: workflows_checks.rewrite_unclear_check(ctx, f.check, CheckUpdate(
        element="rewritten", change_note="x"))),
    Row(workflows_checks.set_check_active, lambda ctx, f, h: workflows_checks.set_check_active(ctx, f.check, False), ends_something=True),
    Row(rounds.unclear_queue, lambda ctx, f, h: rounds.unclear_queue(ctx), ANSWER, shows_mark=True),
    Row(workflows_record_result.record_result, lambda ctx, f, h: workflows_record_result.record_result(
        ctx, h.round_id, f.check, ResultIn(result="pass", product_language_id=h.product_language)), who="owner"),
    Row(workflows_record_result.record_result, lambda ctx, f, h: workflows_record_result.record_result(
        ctx, f.round_id, h.check, ResultIn(result="pass", product_language_id=h.product_language)), who="owner"),
    Row(workflows_record_result.record_result, lambda ctx, f, h: workflows_record_result.record_result(
        ctx, h.round_id, h.check, ResultIn(result="pass", attachment_ids=[f.attachment_id],
                                           product_language_id=h.product_language)), who="owner"),
    Row(workflows_record_result.record_result, lambda ctx, f, h: workflows_record_result.record_result(
        ctx, h.round_id, h.check, ResultIn(result="pass", product_language_id=f.product_language)), who="owner"),
    Row(rounds.round_list, lambda ctx, f, h: rounds.round_list(ctx).rounds, ANSWER, shows_mark=True),
    # beta's own environment holds a running round, so beta overlaps it and names it; alpha's spare one holds none
    Row(rounds.start_rounds, lambda ctx, f, h: rounds.start_rounds(
        ctx, RoundCreate(environment_ids=[h.spare_environment or h.environment])),
        "ROUND_OVERLAPS", who="owner", check=_own_round_running, twin=ANSWER),
    # a running round's release is corrected: by a round of alpha's, or into a release of alpha's
    Row(rounds.set_round_release,
        lambda ctx, f, h: rounds.set_round_release(ctx, f.round_id, RoundReleaseIn(release_id=h.release)),
        who="owner"),
    Row(rounds.set_round_release,
        lambda ctx, f, h: rounds.set_round_release(ctx, h.round_id, RoundReleaseIn(release_id=f.release)),
        who="owner"),
    # a running round's name and build are corrected: by a round of alpha's, into a release of alpha's
    Row(rounds.update_round, lambda ctx, f, h: rounds.update_round(ctx, f.round_id, RoundUpdate(release_id=h.release, name="x", build=None)),
        who="owner"),
    Row(rounds.update_round, lambda ctx, f, h: rounds.update_round(ctx, h.round_id, RoundUpdate(release_id=f.release, name="x", build=None)),
        who="owner"),
    # a language joins a running round: the preview of each pairing, and the addition before the close
    Row(rounds.preview_round_language,
        lambda ctx, f, h: rounds.preview_round_language(ctx, f.round_id, h.late_language), who="owner"),
    Row(rounds.preview_round_language,
        lambda ctx, f, h: rounds.preview_round_language(ctx, h.round_id, f.late_language), who="owner"),
    Row(rounds.add_round_language, lambda ctx, f, h: rounds.add_round_language(
        ctx, f.round_id, RoundLanguageIn(product_language_id=h.late_language)), who="owner", ends_something=True),
    # a round's parts: alpha's round id with beta's own data, and beta's round with alpha's data
    # in the order the twin needs: the starter gives the round back, takes it, and then assigns it
    Row(rounds.give_back_part, lambda ctx, f, h: rounds.give_back_part(ctx, f.round_id, PartGiveBack(reason="x")),
        who="owner"),
    Row(rounds.take_part, lambda ctx, f, h: rounds.take_part(ctx, f.round_id, PartIn()), who="owner"),
    Row(rounds.assign_part,
        lambda ctx, f, h: rounds.assign_part(ctx, f.round_id, PartAssign(person_id=ctx.person.id)), who="owner"),
    Row(rounds.assign_part, lambda ctx, f, h: rounds.assign_part(ctx, h.round_id, PartAssign(person_id=f.colleague)),
        who="owner"),
    Row(rounds.round_sections, lambda ctx, f, h: rounds.round_sections(ctx, f.round_id)),
    Row(rounds.section_checks, lambda ctx, f, h: rounds.section_checks(ctx, f.round_id, f.section, "pool")),
    Row(workflows_rounds.close_round, lambda ctx, f, h: workflows_rounds.close_round(ctx, f.round_id), who="owner", ends_something=True),
    Row(commands_views.compare, lambda ctx, f, h: commands_views.compare(ctx, f.round_id, f.round_id)),
    Row(reports.round_report, lambda ctx, f, h: reports.round_report(ctx, f.round_id)),
    # a report takes no id of a thing: it answers the sender's own project
    Row(reports.report_quality, lambda ctx, f, h: reports.report_quality(ctx, None, None, 8), refused=ANSWER),
    Row(reports.report_flow, lambda ctx, f, h: reports.report_flow(ctx, None, None, 90), refused=ANSWER),
    Row(reports.report_stability, lambda ctx, f, h: reports.report_stability(ctx, None, None), refused=ANSWER),
    Row(reports.report_hot_spots, lambda ctx, f, h: reports.report_hot_spots(ctx, None, None, 90), refused=ANSWER),
    Row(reports.report_team, lambda ctx, f, h: reports.report_team(ctx, 90), refused=ANSWER, who="owner"),
    Row(reports.report_my_performance, lambda ctx, f, h: reports.report_my_performance(ctx, 90), refused=ANSWER),
    Row(reports.report_file, lambda ctx, f, h: reports.report_file(ctx, "quality", reports.ReportPicks()), refused=ANSWER),
    # a person's round in view: alpha's round cannot be entered from beta; leaving names no id
    Row(rounds.enter_round, lambda ctx, f, h: rounds.enter_round(ctx, f.round_id)),
    Row(rounds.leave_round, lambda ctx, f, h: rounds.leave_round(ctx), ANSWER),
    Row(tickets.ticket_list, lambda ctx, f, h: tickets.ticket_list(ctx, tickets.TicketFilters(status="all")), ANSWER,
        shows_mark=True, check=_bug_tab),
    Row(tickets.ticket_list, lambda ctx, f, h: tickets.ticket_list(ctx, tickets.TicketFilters(status="all", root_node_id=f.section)),
        ANSWER, shows_mark=True),
    Row(tickets.board, lambda ctx, f, h: tickets.board(ctx), ANSWER, shows_mark=True),
    Row(tickets.closed_tickets, lambda ctx, f, h: tickets.closed_tickets(ctx, None), ANSWER),
    Row(tickets.ticket_page, lambda ctx, f, h: tickets.ticket_page(ctx, f.ticket)),
    Row(tickets.follow_ticket, lambda ctx, f, h: tickets.follow_ticket(ctx, f.ticket)),
    Row(tickets.unfollow_ticket, lambda ctx, f, h: tickets.unfollow_ticket(ctx, f.ticket)),
    Row(tickets.ticket_read, lambda ctx, f, h: tickets.ticket_read(ctx, f.ticket)),
    Row(tickets.create_ticket, lambda ctx, f, h: tickets.create_ticket(ctx, TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title="x", node_id=f.section, severity="major")),
        who="owner"),
    Row(tickets.create_ticket, lambda ctx, f, h: tickets.create_ticket(ctx, TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title="x",
                                                                               check_code=f.check, severity="major")), who="owner"),
    Row(tickets.create_ticket, lambda ctx, f, h: tickets.create_ticket(ctx, TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title="x", node_id=h.section,
                                                                               parent_code=f.ticket, severity="major")), who="owner"),
    Row(tickets.create_ticket, lambda ctx, f, h: tickets.create_ticket(ctx, TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title="x", node_id=h.section,
                                                                               attachment_ids=[f.attachment_id], severity="major")),
        who="owner"),
    Row(tickets.act_on_ticket, lambda ctx, f, h: tickets.act_on_ticket(ctx, f.ticket, TicketAction(action="comment", body="x"))),
    # alpha's ticket is not awaiting a retest, so its twin is refused by the status, which only a ticket it reached can be
    Row(tickets.retest_verdict, lambda ctx, f, h: tickets.retest_verdict(ctx, f.ticket, True, "1.0"), who="owner",
        twin="TICKET_ACTION_NOT_ALLOWED"),
    Row(tickets.act_on_ticket, lambda ctx, f, h: tickets.act_on_ticket(ctx, h.leaf_ticket, TicketAction(
        action="close", close_reason="duplicate", duplicate_of=f.ticket)), who="owner", ends_something=True),
    Row(tickets.act_on_ticket, lambda ctx, f, h: tickets.act_on_ticket(ctx, h.leaf_ticket, TicketAction(
        action="comment", body="x", attachment_ids=[f.attachment_id]))),
    Row(commands_projects.upload, lambda ctx, f, h: commands_projects.upload(ctx, PNG, "image/png", "shot.png"), ANSWER),
    Row(commands_projects.attachment_file, lambda ctx, f, h: commands_projects.attachment_file(ctx, f.attachment_id)),
    # members, invitations and owner grants: the rows that name no id change the sender's own
    # project; an agent is taken out before it is added, so the beta attempt of the first finds it where it is not
    Row(commands_views.member_list, lambda ctx, f, h: commands_views.member_list(ctx), ANSWER, who="owner", shows_mark=True),
    Row(workflows_members.change_roles, lambda ctx, f, h: workflows_members.change_roles(ctx, f.colleague, RolesIn(roles=["tester"])),
        who="owner"),
    Row(commands_projects.grant_owner, lambda ctx, f, h: commands_projects.grant_owner(ctx, f.colleague), who="owner"),
    Row(commands_projects.cancel_owner_grant, lambda ctx, f, h: commands_projects.cancel_owner_grant(ctx, f.grant), who="owner",
        ends_something=True),
    Row(commands_projects.pending_invitations, lambda ctx, f, h: commands_projects.pending_invitations(ctx), ANSWER, who="owner",
        shows_mark=True),
    Row(commands_projects.invite, lambda ctx, f, h: commands_projects.invite(ctx, InviteIn(email="friend@example.com", roles=["tester"])),
        ANSWER, who="owner"),
    Row(commands_projects.invite_by_link, lambda ctx, f, h: commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=["tester"])),
        ANSWER, who="owner"),
    Row(commands_projects.cancel_invitation, lambda ctx, f, h: commands_projects.cancel_invitation(ctx, f.invitation), who="owner",
        ends_something=True),
    Row(commands_projects.remove_my_agent, lambda ctx, f, h: commands_projects.remove_my_agent(ctx, f.helper), who="owner",
        ends_something=True),
    Row(commands_projects.add_my_agent, lambda ctx, f, h: commands_projects.add_my_agent(ctx, f.helper, ["tester"]), ANSWER, who="owner"),
    Row(workflows_members.remove_member, lambda ctx, f, h: workflows_members.remove_member(ctx, f.colleague), who="owner",
        ends_something=True),
    Row(workflows_members.leave_project, lambda ctx, f, h: workflows_members.leave_project(ctx), ANSWER, who="leaver",
        ends_something=True),
    Row(commands_projects.set_my_state, lambda ctx, f, h: commands_projects.set_my_state(ctx, True), ANSWER, who="owner"),
    Row(workflows_members.set_member_away, lambda ctx, f, h: workflows_members.set_member_away(ctx, f.colleague), who="owner"),
]


@pytest.fixture
def two_projects(build):
    """Return the guards' world: alpha, every text marked, and beta, the intruder."""
    return build_world(build)


def _takes_a_project(module: str, name: str) -> bool:
    """Return whether the command's first parameter is a project's world."""
    parameters = list(inspect.signature(command_function(module, name)).parameters.values())
    return bool(parameters) and parameters[0].annotation in (InProject, "InProject")


def _key(command) -> str:
    """Return the key a command is found by: its package for a `commands.py`, else its file."""
    *_, parent, last = command.__module__.split(".")
    return parent if last == "commands" else last


def _name(i):
    row = COMMANDS[i]
    return f"{i + 1:02d} {_key(row.command)}.{row.command.__name__}"


def test_the_command_table_covers_every_command():
    # A command added to a package's commands.py and missing from COMMANDS fails here by its name: add its row, with what it must
    # refuse.
    public = public_commands()
    in_a_project = {c for c in public if _takes_a_project(*c)}
    assert len(in_a_project) > 25, "the guard found almost no commands: it read the wrong thing"
    # the guard must tell a command outside any project from one inside: the project commands that span projects
    # (the list, creation, a person's own projects and their last one), the accounts' commands,
    # the security log's reads and retention, a human's agents, the answers to
    # an invitation or an owner grant, and a person's notifications, the admin's commands, open sign-up
    # and the reset links, and the sign-up links are outside, a closed set
    assert public - in_a_project == {("projects", name) for name in ("create_project", "remember_last_project")} | {
        ("views", name) for name in ("project_list", "my_projects", "my_tasks", "agent_tasks", "home", "lookups",
                                     "my_sign_ins", "my_notifications")} | {
        ("accounts", name) for name in ("create_admin", "sign_in", "me", "update_profile", "set_browser_zone",
                                        "change_email", "cancel_email_change", "set_notify_every", "sign_up",
                                        "use_reset_link", "sign_up_by_link")} | {
        ("identity", name) for name in ("first_run_state", "make_setup_code", "sign_out", "turn_notifications_email",
                                        "change_password", "recover_admin", "ask_reset_link", "read_reset_link",
                                        "confirm_email", "read_sign_up_link", "delete_old_failures",
                                        "delete_ended_sessions", "message_health")} | {
        ("admin", name) for name in ("admin_accounts", "memberships_of", "suspend_account", "reactivate_account",
                                     "remove_from_all_projects", "give_reset_link", "tool_settings",
                                     "set_open_sign_up", "projects_overview", "owner_candidates", "name_owner",
                                     "make_sign_up_link", "sign_up_links",
                                     "cancel_sign_up_link", "save_mail_server", "set_email_on",
                                     "send_test_message", "admin_security_log", "abandoned_attachments",
                                     "remove_abandoned_attachments")} | {
        ("mail", name) for name in ("compose_notification_messages", "send_messages")} | {
        ("infrastructure", name) for name in ("delete_expired_events", "delete_expired_repeat_keys")} | {
        ("projects", name) for name in ("my_agents", "create_agent", "rename_agent", "set_agent_drafts", "create_token",
                                        "revoke_token", "retire_agent", "accept_invitation", "accept_owner_grant",
                                        "read_invitation", "my_invitations", "decline_invitation",
                                        "decline_owner_grant")} | {
        ("accounts", "accept_invitation_with_account")} | {
        ("bell", "read_notifications"), ("tickets", "tell_agent_stalls")}
    tabled = {(_key(row.command), row.command.__name__) for row in COMMANDS}
    assert not in_a_project - tabled, f"commands with no isolation row: {sorted(in_a_project - tabled)}"
    assert not tabled - in_a_project, f"rows for commands that no longer exist: {sorted(tabled - in_a_project)}"


def _call(row: Row, sender, foreign, home):
    """Run the row's call in `sender`'s world, with `foreign`'s ids as `f` and `home`'s as `h`; return the answer or
    the DomainError."""
    try:
        with in_project(sender.slug, proven(row.who)) as ctx:
            return row.call(ctx, foreign, home)
    except DomainError as error:
        return error


def _expect(row: Row, out, ids, expected: str) -> list[str]:
    """Return what is wrong with an outcome against what the row expects of it, empty when it is right."""
    if expected == ANSWER and isinstance(out, DomainError):
        return [f"an answer expected, got {out.code} {out.params}"]
    if expected == MISSING and not (isinstance(out, DomainError) and MISSING_CODE.search(out.code)):
        return [f"a refusal that says what is missing expected, got {_text(out)[:300]}"]
    if expected not in (ANSWER, MISSING) and getattr(out, "code", None) != expected:
        return [f"{expected} expected, got {_text(out)[:300]}"]
    if row.check:
        try:
            row.check(out, ids)
        except AssertionError as error:
            return [f"the answer is not the sender's own: {error}"]
    return []


def _text(out) -> str:
    """Return the outcome as text, for the leak check."""
    if isinstance(out, DomainError):
        return f"{out.code} {out.params}"
    if isinstance(out, ReportFile):  # a file is zipped bytes: the scan reads its cells
        book = load_workbook(BytesIO(out.content))
        return " ".join(str(v) for ws in book for row in ws.iter_rows(values_only=True) for v in row if v is not None)
    return to_json(out, fallback=str).decode()


def _attempt(two_projects, row: Row) -> list[str]:
    """Run the row on beta and return what is wrong, empty when beta is refused or answered with its own data."""
    try:
        out = _call(row, two_projects.beta, two_projects.alpha, two_projects.beta)
    except Exception as error:  # the database refused what the command let through: the guard counts it as broken
        return [f"the command crashed instead of refusing: {type(error).__name__}: {str(error)[:300]}"]
    problems = _expect(row, out, two_projects.beta, row.refused)
    text = _text(out)
    if MARK in text:
        problems.append(f"alpha's text reached beta: {text[:300]}")
    problems += [f"{absent!r} reached beta: {text[:300]}" for absent in row.absent if absent in text]
    return problems


def _twin(two_projects, row: Row) -> list[str]:
    """Run the row on alpha with its own ids and return what is wrong, empty when the call is valid."""
    try:
        out = _call(row, two_projects.alpha, two_projects.alpha, two_projects.alpha)
    except Exception as error:  # a crash of one twin is its row's problem: the rows after it still run
        return [f"the command crashed: {type(error).__name__}: {str(error)[:300]}"]
    problems = _expect(row, out, two_projects.alpha, row.twin or (ANSWER if row.refused == MISSING else row.refused))
    if not problems and row.shows_mark and MARK not in _text(out):
        problems.append("alpha's own answer does not carry its texts, so the leak check could not see them")
    return problems


def test_no_command_reaches_another_project(two_projects):
    # One world for every row and its twin: building it costs more than a call. The beta attempts run first, each with a
    # snapshot of alpha before and after (a row can change alpha and still refuse cleanly); then the twins, the rows that
    # end something last.
    failures = []
    before = snapshot()
    for index, row in enumerate(COMMANDS):
        problems = _attempt(two_projects, row)
        after = snapshot()
        if after != before:
            problems.append("the command changed what alpha looks like: "
                            + ", ".join(path for path in after if after[path] != before[path]))
        before = after
        failures += [f"[{_name(index)}] beta: {problem}" for problem in problems]
    for index in sorted(range(len(COMMANDS)), key=lambda i: COMMANDS[i].ends_something):
        failures += [f"[{_name(index)}] twin on alpha: {problem}" for problem in _twin(two_projects, COMMANDS[index])]
    assert failures == []


def read_rounds_of(slug):
    """Return the rounds of the project's rounds page, as its owner reads them."""
    with in_project(slug, proven("owner")) as ctx:
        return rounds.round_list(ctx).rounds


@pytest.mark.parametrize(("foreign", "code"), [("release", "RELEASE_NOT_FOUND"),
                                               ("environment", "ENVIRONMENT_NOT_FOUND")])
def test_a_round_does_not_start_in_another_projects_release_or_environment(two_projects, foreign, code):
    # Each refusal has the other of the two right, so the foreign id is the only thing that can refuse it.
    alpha, beta = two_projects.alpha, two_projects.beta
    beta.build.close(beta.round_id)  # so the twin does not overlap it
    before = snapshot()
    ids = {"release": beta.release, "environment": beta.environment, foreign: getattr(alpha, foreign)}
    with in_project("beta", proven("owner")) as ctx:
        refusal = refused(rounds.start_rounds, ctx,
                          RoundCreate(release_id=ids["release"], environment_ids=[ids["environment"]]))
    assert refusal.code == code
    assert [r.status for r in read_rounds_of("beta")] == ["closed", "closed"]  # nothing started
    assert snapshot() == before


def test_a_round_starts_in_its_own_projects_release_and_environment(two_projects):
    beta = two_projects.beta
    beta.build.close(beta.round_id)
    (started,) = beta.build.rounds(environments=(beta.environment,), release=beta.release)
    assert (started.release.id, started.environment.id) == (beta.release, beta.environment)


def test_an_upload_lands_in_the_uploading_projects_folder(two_projects, isolated_data_dir):
    alpha_dir = isolated_data_dir / "projects" / "alpha" / "attachments"
    before = sorted(p.name for p in alpha_dir.iterdir())
    with in_project("beta", proven("dev")) as ctx:
        commands_projects.upload(ctx, PNG, "image/png", "shot.png")
    assert len(list((isolated_data_dir / "projects" / "beta" / "attachments").iterdir())) == 1
    assert sorted(p.name for p in alpha_dir.iterdir()) == before
