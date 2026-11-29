"""Concurrent commands keep a ticket's current eligibility, ownership and history together."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import select, text

from app.tickets.transitions import TRANSITIONS
from app.infrastructure.sessions import across_projects
from app.projects.world import InProject, in_project
from app.admin import commands as admin_commands
from app.projects import commands as commands_projects
from app.tickets import commands as commands
from app.infrastructure.errors import DomainError
from app.tickets.models import EventAttachment, Ticket, TicketFollower, TimelineEvent
from app.rounds.models import Result
from app.projects.models import Project
from app.identity.models import Person
from app.infrastructure.models import Notification
from app.rounds.shapes import ResultIn
from app.projects.shapes import RolesIn
from app.admin.shapes import SuspendIn
from app.tickets.shapes import FixerDoesNotJudge, TicketAction, TicketCreate
from app.tickets import lifecycle
from app.projects import memberships, owner_grants
from app.identity import agents as agents_engine
from app.tickets.found import get_ticket
from app.projects.team import team_of
from app.projects.write_lock import hold_write_lock
from tests.build import person_id, proven
from tests.commands.conftest import wait_for_contender
from app.workflows import members as workflows_members
from app.workflows import record_result as workflows_record_result


@pytest.fixture
def free_ticket(build):
    """Return the code of a bug nobody holds, in a project with a second developer."""
    build.person("second-dev", "developer")
    return build.ticket()


@pytest.fixture
def ticket_image(build):
    """Return the id of an image an act can attach to its ticket."""
    return build.attachment()


def _snapshot(world, code):
    """Read all committed ticket effects so a refused command cannot hide extra writes."""
    with world() as ctx:
        ticket = get_ticket(ctx.session, code)
        events = list(ctx.session.scalars(select(TimelineEvent).where(TimelineEvent.ticket_id == ticket.id)
                                          .order_by(TimelineEvent.id)))
        notes = list(ctx.session.scalars(select(Notification).where(
            Notification.project_id == ticket.project_id, Notification.subject_id == ticket.id)
            .order_by(Notification.id)))
        links = list(ctx.session.scalars(select(EventAttachment).where(
            EventAttachment.event_id.in_([row.id for row in events])).order_by(EventAttachment.id)))
        follows = list(ctx.session.scalars(select(TicketFollower).where(TicketFollower.ticket_id == ticket.id)
                                           .order_by(TicketFollower.person_id)))
        return {"ticket": tuple(getattr(ticket, col.key) for col in Ticket.__table__.columns),
                "events": [(row.event_type, row.done_by, row.from_status, row.to_status, row.body) for row in events],
                "notifications": [(row.kind, row.person_id, row.done_by, row.detail) for row in notes],
                "links": [(row.event_id, row.attachment_id) for row in links],
                "followers": [row.person_id for row in follows]}


def _cached_command(world, monkeypatch, code, loser, loser_action, winner, winner_action):
    """Pause a real command before its protected interval while its identity map retains the old ticket.

    The pause is before the command's wait for the project's write lock, where the command asks for its roles.
    """
    entered, resume = Event(), Event()
    under_lock = InProject.roles_under_lock

    def pause(ctx):
        if ctx.person.key == loser:
            entered.set()
            assert resume.wait(15), "winner did not release the cached command"
        return under_lock(ctx)

    def act():
        try:
            with world(loser) as ctx:
                cached = get_ticket(ctx.session, code)
                assert cached.status == "new" and cached.assignee_id is None
                ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
                return commands.act_on_ticket(ctx, code, loser_action)
        except DomainError as refused:
            return refused

    monkeypatch.setattr(InProject, "roles_under_lock", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(act)
        try:
            assert entered.wait(15), "cached command did not reach the engine"
            with world(winner) as ctx:
                accepted = commands.act_on_ticket(ctx, code, winner_action)
            before = _snapshot(world, code)
        finally:
            resume.set()
        return accepted, future.result(timeout=15), before


def test_a_cached_take_is_refused_by_the_committed_holder(world, free_ticket, ticket_image, monkeypatch):
    take = TicketAction(action="take", attachment_ids=[ticket_image])
    accepted, result, before = _cached_command(
        world, monkeypatch, free_ticket, "second-dev", take, "dev", TicketAction(action="take"))
    assert isinstance(result, DomainError), "both conflicting commands reported success"
    assert result.code == "HELD_BY_ANOTHER"
    assert _snapshot(world, free_ticket) == before
    with world() as ctx:
        ticket = get_ticket(ctx.session, free_ticket)
        assert ticket.assignee_id == accepted.assignee_id
        assert len(list(ctx.session.scalars(select(TimelineEvent).where(
            TimelineEvent.ticket_id == ticket.id, TimelineEvent.event_type == TRANSITIONS["take"].event)))) == 1
    assert before["notifications"] == []  # taking free work owes no bell line


def test_a_cached_question_is_refused_by_the_committed_close(world, free_ticket, ticket_image, monkeypatch):
    question = TicketAction(action="request_info", body="Which browser?", attachment_ids=[ticket_image])
    _accepted, result, before = _cached_command(
        world, monkeypatch, free_ticket, "dev", question, "owner", TicketAction(action="close", close_reason="fixed"))
    assert isinstance(result, DomainError), "both conflicting commands reported success"
    assert result.code == "TICKET_ACTION_NOT_ALLOWED"
    assert _snapshot(world, free_ticket) == before


def test_a_cached_comment_resolves_the_current_question_before_selecting_its_row(
        world, free_ticket, ticket_image, monkeypatch):
    with world("dev") as ctx:
        commands.follow_ticket(ctx, free_ticket)
    _accepted, answered, _before = _cached_command(
        world, monkeypatch, free_ticket, "owner", TicketAction(action="comment", body="Firefox", attachment_ids=[ticket_image]),
        "dev", TicketAction(action="request_info", body="Which browser?"))
    assert not isinstance(answered, DomainError)
    assert answered.status == "new"
    snapshot = _snapshot(world, free_ticket)
    event = snapshot["events"][-1]
    assert (event[0], event[3]) == (TRANSITIONS["reply"].event, "new")
    assert [attachment_id for _event_id, attachment_id in snapshot["links"]] == [ticket_image]
    assert [(kind, person, done_by) for kind, person, done_by, _detail in snapshot["notifications"]] == [
        ("asked_you", person_id("owner"), person_id("dev")), ("ticket_reply", person_id("dev"), person_id("owner"))]


def test_overlapping_takes_commit_one_holder_and_one_take_event(world, free_ticket, monkeypatch):
    # Pause only the winner after its checks. A correct lock stops the contender before its own checks; a mutation
    # that drops protection lets it reach them. Neither schedule requires both writers to pass the protected read.
    winner_checked, contender_loaded, start_contender, release_winner, contender_checked = (Event() for _ in range(5))
    check = lifecycle._check_may
    contender_pid = []

    def pause(name, row, ticket, person, roles, relations):
        check(name, row, ticket, person, roles, relations)
        if name == "take" and person.key == "dev":
            winner_checked.set()
            assert release_winner.wait(15), "winner was not released"
        elif name == "take" and person.key == "second-dev":
            contender_checked.set()

    def take(person):
        try:
            with world(person) as ctx:
                cached = get_ticket(ctx.session, free_ticket)
                assert cached.assignee_id is None
                ctx.session.execute(text("SET LOCAL statement_timeout = '12s'"))
                if person == "second-dev":
                    contender_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
                    contender_loaded.set()
                    assert start_contender.wait(15), "contender was not released"
                return commands.act_on_ticket(ctx, free_ticket, TicketAction(action="take"))
        except DomainError as refused:
            return refused

    monkeypatch.setattr(lifecycle, "_check_may", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        contender = pool.submit(take, "second-dev")
        winner = None
        try:
            assert contender_loaded.wait(15)
            winner = pool.submit(take, "dev")
            assert winner_checked.wait(15)
            start_contender.set()
            wait_for_contender(contender_pid[0], contender, contender_checked)
        finally:
            start_contender.set()
            release_winner.set()
        first, second = winner.result(timeout=15), contender.result(timeout=15)
    assert not isinstance(first, DomainError)
    assert isinstance(second, DomainError), "both overlapping takers committed successfully"
    assert second.code == "HELD_BY_ANOTHER"
    with world() as ctx:
        ticket = get_ticket(ctx.session, free_ticket)
        assert ticket.assignee_id == first.assignee_id
        events = list(ctx.session.scalars(select(TimelineEvent).where(
            TimelineEvent.ticket_id == ticket.id, TimelineEvent.event_type == TRANSITIONS["take"].event)))
        assert [row.done_by for row in events] == [first.assignee_id]
    assert _snapshot(world, free_ticket)["notifications"] == []


def test_a_fresh_take_succeeds_and_a_fresh_steal_is_refused(build, world, free_ticket):
    accepted = build.act(free_ticket, "take", who="dev")
    before = _snapshot(world, free_ticket)
    with pytest.raises(DomainError) as refused:
        with world("second-dev") as ctx:
            commands.act_on_ticket(ctx, free_ticket, TicketAction(action="take"))
    assert refused.value.code == "HELD_BY_ANOTHER"
    assert _snapshot(world, free_ticket) == before
    another = build.ticket(title="Independent work", who="second-dev")
    with world("second-dev") as ctx:
        assert commands.act_on_ticket(ctx, another, TicketAction(action="take")).assignee_id != accepted.assignee_id


def test_an_internal_transition_refreshes_a_ticket_already_held_in_the_session(build, world, free_ticket):
    with pytest.raises(DomainError) as refused:
        with world("second-dev") as ctx:
            cached = get_ticket(ctx.session, free_ticket)
            assert cached.assignee_id is None
            build.act(free_ticket, "take", who="dev")
            before = _snapshot(world, free_ticket)
            lifecycle.transition(ctx.session, cached, ctx.person, "take", team=team_of(ctx.session))
    assert refused.value.code == "HELD_BY_ANOTHER"
    assert _snapshot(world, free_ticket) == before


def test_a_result_save_waits_before_holding_the_blocked_result_a_close_needs(build, world, free_ticket):
    code = build.check(build.section("Synthetic blocked check", "BLK").id).code
    round_id = build.round().id
    build.result(round_id, code, "blocked", blocked_by=free_ticket)
    ready, start = Event(), Event()
    saver_pid = []

    def save():
        with world() as ctx:
            ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
            saver_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
            ready.set()
            assert start.wait(15)
            return workflows_record_result.record_result(ctx, round_id, code, ResultIn(result="pass"))

    with ThreadPoolExecutor(max_workers=1) as pool:
        saver = pool.submit(save)
        try:
            assert ready.wait(15)
            with world() as closer:
                closer.session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(closer.session)
                start.set()
                wait_for_contender(saver_pid[0], saver)
                closed = commands.act_on_ticket(closer, free_ticket, TicketAction(action="close", close_reason="fixed"))
                assert closed.status == "closed"
        finally:
            start.set()
        assert saver.result(timeout=15).result.result == "pass"
    with world() as ctx:
        results = list(ctx.session.scalars(select(Result).where(Result.round_id == round_id).order_by(Result.id)))
        assert [(row.result, row.is_latest) for row in results] == [("blocked", False), ("pass", True)]
        assert results[0].block_lifted_at is not None
        assert get_ticket(ctx.session, free_ticket).status == "closed"


def test_a_manual_creation_waits_before_holding_the_counter_another_creation_needs(world):
    ready, start = Event(), Event()
    creator_pid = []
    data = TicketCreate(kind="bug", title="Synthetic ordered creation", severity="major", steps_to_reproduce="Open")

    def create():
        with world() as ctx:
            ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
            creator_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
            ready.set()
            assert start.wait(15)
            return commands.create_ticket(ctx, data)

    with ThreadPoolExecutor(max_workers=1) as pool:
        creator = pool.submit(create)
        try:
            assert ready.wait(15)
            with world() as first:
                first.session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(first.session)
                start.set()
                wait_for_contender(creator_pid[0], creator)
                accepted = commands.create_ticket(first, data)
                assert accepted.code == "BUG-001"
        finally:
            start.set()
        assert creator.result(timeout=15).code == "BUG-002"
    with world() as ctx:
        assert [row.code for row in ctx.session.scalars(select(Ticket).order_by(Ticket.id))] == ["BUG-001", "BUG-002"]


def test_an_act_judges_by_the_team_as_the_wait_for_the_lock_leaves_it(build, world):
    # A verdict that waited while an owner turned the fixer-does-not-judge setting on is refused by it: the act reads
    # the team after the wait (`tickets.apply_action`). Mutation: read the team before `hold_write_lock`; the verdict
    # of the developer who marked the ticket ready is accepted.
    build.roles("dev", "developer", "tester")
    code = build.ticket()
    build.act(code, "start_fix", who="dev", body="Plan")
    build.act(code, "ready_for_retest", who="dev", commit_ref="abc", body="Ready")
    build.act(code, "assign", who="owner", assignee_id=person_id("dev"))
    ready, start = Event(), Event()
    judge_pid = []

    def judge():
        try:
            with world("dev") as ctx:
                ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
                judge_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
                ready.set()
                assert start.wait(15)
                return commands.retest_verdict(ctx, code, True, "1.0")
        except DomainError as refused:
            return refused

    with ThreadPoolExecutor(max_workers=1) as pool:
        judged = pool.submit(judge)
        try:
            assert ready.wait(15)
            with world() as owner:
                owner.session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(owner.session)
                start.set()
                wait_for_contender(judge_pid[0], judged)
                commands.set_fixer_does_not_judge(owner, FixerDoesNotJudge(on=True))
        finally:
            start.set()
        refused = judged.result(timeout=15)
    assert isinstance(refused, DomainError) and refused.code == "VERDICT_BY_THE_FIXER"


def test_a_locked_project_does_not_stop_another_projects_ticket_transition(build, world, free_ticket):
    beta = build.project("beta", "Synthetic second project", alone=True)
    code = beta.ticket()
    with world() as alpha:
        hold_write_lock(alpha.session)
        with in_project("beta", proven("owner")) as beta_world:
            beta_world.session.execute(text("SET LOCAL statement_timeout = '5s'"))
            taken = commands.act_on_ticket(beta_world, code, TicketAction(action="take"))
            assert taken.assignee_id == beta_world.person.id
        assert get_ticket(alpha.session, free_ticket).assignee_id is None


def test_losing_the_owner_role_cancels_a_waiting_transfer_without_a_lock_inversion(build, world, monkeypatch):
    build.person("co-owner", "owner")
    with world() as ctx:
        grant = commands_projects.grant_owner(ctx, person_id("dev"), drop_mine=True)
    ready = Event()
    accept_pid = []
    for_member = owner_grants.for_member

    def identify(session, *args, **kwargs):
        session.execute(text("SET LOCAL statement_timeout = '10s'"))
        accept_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
        ready.set()
        return for_member(session, *args, **kwargs)

    def accept():
        try:
            return commands_projects.accept_owner_grant(proven("dev"), grant.id)
        except DomainError as refused:
            return refused

    monkeypatch.setattr(owner_grants, "for_member", identify)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with world() as owner:
            owner.session.execute(text("SET LOCAL statement_timeout = '5s'"))
            hold_write_lock(owner.session)
            memberships.lock_owners(owner.session, owner.project_id)
            acceptance = pool.submit(accept)
            assert ready.wait(15)
            wait_for_contender(accept_pid[0], acceptance)
            workflows_members.change_roles(owner, owner.person.id, RolesIn(roles=["tester"]))
        result = acceptance.result(timeout=15)
    assert isinstance(result, DomainError)
    assert result.code == "OWNER_GRANT_INVALID"
    with world("co-owner") as ctx:
        assert memberships.roles_of(ctx.session, ctx.project_id, person_id("owner")) == {"tester"}
        assert memberships.roles_of(ctx.session, ctx.project_id, person_id("dev")) == {"developer"}
        assert memberships.roles_of(ctx.session, ctx.project_id, ctx.person.id) == {"owner"}


def test_a_cached_command_uses_roles_changed_before_its_protected_interval(build, world, free_ticket):
    with pytest.raises(DomainError) as refused:
        with world("dev") as ctx:
            cached = get_ticket(ctx.session, free_ticket)
            assert cached.assignee_id is None
            assert ctx.roles == {"developer"}
            build.roles("dev", "tester")
            before = _snapshot(world, free_ticket)
            commands.act_on_ticket(ctx, free_ticket, TicketAction(action="take"))
    assert refused.value.code == "PERMISSION_DENIED"
    assert _snapshot(world, free_ticket) == before


def _retire(world, agent_id):
    """Retire the agent, as its owner."""
    commands_projects.retire_agent(proven("owner"), agent_id)


def _remove(world, agent_id):
    """Remove the agent from the project, as the project's owner."""
    with world() as owner:
        commands_projects.remove_my_agent(owner, agent_id)


@pytest.mark.parametrize(("target", "name", "remove", "retired"), [
    pytest.param(agents_engine, "own_agent", _retire, True, id="retire"),
    pytest.param(InProject, "roles_under_lock", _remove, False, id="remove"),
])
def test_an_agents_removal_allows_a_prior_ticket_transition_to_finish(
        world, free_ticket, monkeypatch, target, name, remove, retired):
    ready = Event()
    removal_pid = []
    original = getattr(target, name)

    def identify(first, *args, **kwargs):
        if not ready.is_set():  # the removal's call, before its wait; the agent's own command comes after it
            session = getattr(first, "session", first)  # a world's method takes the world, an engine the session
            session.execute(text("SET LOCAL statement_timeout = '10s'"))
            removal_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            ready.set()
        return original(first, *args, **kwargs)

    monkeypatch.setattr(target, name, identify)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with world("developer") as agent:
            agent_id = agent.person.id
            agent.session.execute(text("SET LOCAL statement_timeout = '5s'"))
            hold_write_lock(agent.session)
            removal_future = pool.submit(remove, world, agent_id)
            assert ready.wait(15)
            wait_for_contender(removal_pid[0], removal_future)
            accepted = commands.act_on_ticket(agent, free_ticket, TicketAction(action="take"))
            assert accepted.assignee_id == agent.person.owner_id
        removal_future.result(timeout=15)
    with world() as ctx:
        ticket = get_ticket(ctx.session, free_ticket)
        assert ctx.session.scalar(select(TimelineEvent.done_by).where(
            TimelineEvent.ticket_id == ticket.id, TimelineEvent.event_type == TRANSITIONS["take"].event)) == agent_id
        assert memberships.roles_of(ctx.session, ctx.project_id, agent_id) == set()
        assert (ctx.session.get(Person, agent_id).retired_at is not None) == retired


def test_membership_removal_waits_before_an_away_workers_availability_write(build, world, monkeypatch, free_ticket):
    ready, start = Event(), Event()
    removal_pid = []
    admin = build.admin()
    build.roles("dev", "developer", "tester")
    build.account("dev")
    build.check(build.section("Synthetic held check", "HLD").id)
    round_id = build.round().id
    build.assign(round_id, person_id("dev"))
    with world("dev") as ctx:
        commands_projects.set_my_state(ctx, True)
    acquire = memberships.hold_write_lock

    def identify_removal(session, project_ids=None, **kwargs):
        session.execute(text("SET LOCAL statement_timeout = '10s'"))
        if not removal_pid:
            removal_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            ready.set()
            assert start.wait(15)
        return acquire(session, project_ids, **kwargs)

    def remove():
        admin_commands.suspend_account(admin, person_id("dev"), SuspendIn(remove_from_projects=True))

    monkeypatch.setattr(memberships, "hold_write_lock", identify_removal)
    with ThreadPoolExecutor(max_workers=1) as pool:
        removal = pool.submit(remove)
        try:
            assert ready.wait(15)
            with world("dev") as worker:
                worker.session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(worker.session)
                start.set()
                wait_for_contender(removal_pid[0], removal)
                assert commands.act_on_ticket(worker, free_ticket, TicketAction(action="take")).assignee_id \
                    == person_id("dev")
        finally:
            start.set()
        removal.result(timeout=15)
    with world() as ctx:
        assert memberships.roles_of(ctx.session, ctx.project_id, person_id("dev")) == set()
        events = list(ctx.session.scalars(select(TimelineEvent).where(
            TimelineEvent.ticket_id == get_ticket(ctx.session, free_ticket).id,
            TimelineEvent.event_type == TRANSITIONS["take"].event)))
        assert [row.done_by for row in events] == [person_id("dev")]


def test_multi_project_writers_take_locks_in_id_order_even_when_requested_backwards(build):
    build.project("beta", "Synthetic second project", alone=True)
    with across_projects() as session:
        ids = list(session.scalars(select(Project.id).order_by(Project.id)))
    assert len(ids) == 2
    ready, start = Event(), Event()
    contender_pid = []

    def change():
        seen = []
        with across_projects() as session:
            session.execute(text("SET LOCAL statement_timeout = '10s'"))
            contender_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            ready.set()
            assert start.wait(15)
            hold_write_lock(session, list(reversed(ids)))
            for project_id in ids:
                project = session.get(Project, project_id)
                seen.append(project.name)
                project.name = "Second writer"
        return seen

    with ThreadPoolExecutor(max_workers=1) as pool:
        contender = pool.submit(change)
        try:
            assert ready.wait(15)
            with across_projects() as session:
                session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(session, [ids[0]])
                start.set()
                wait_for_contender(contender_pid[0], contender)
                hold_write_lock(session, [ids[1]])
                for project_id in ids:
                    session.get(Project, project_id).name = "First writer"
        finally:
            start.set()
        seen_by_the_contender = contender.result(timeout=15)
    assert seen_by_the_contender == ["First writer"] * 2
    with across_projects() as session:
        assert list(session.scalars(select(Project.name).order_by(Project.id))) == ["Second writer"] * 2
