"""Two writers of memberships at once: account removal keeps ordered project locks when an in-flight request adds a
membership; two owners leaving at once leave one; two invitations at once keep the person's hourly limit and send one
invitation to an address."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event, current_thread, local
from time import sleep

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app.infrastructure.sessions import across_projects, outside_projects
from app.projects.world import in_project, project_snapshot
from app.admin import commands as admin_commands
from app.projects import commands as commands_projects
from app.rounds import commands as round_commands
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.identity.models import Account
from app.rounds.models import RoundPart, RoundProgress
from app.projects.models import Membership, MembershipRole, Project
from app.infrastructure.models import SecurityEvent
from app.rounds.shapes import PartIn
from app.admin.shapes import SuspendIn
from app.projects.shapes import InviteByLinkIn, InviteIn
from app.infrastructure.scope import PROJECT_KEY
from app.rounds import state
from app.transfer import transfer
from app.projects import invitations, memberships
from tests.build import proven, set_mail_server
from tests.commands.conftest import logged_details, twice_at_once, wait_for_contender
from app.views import commands as commands_views
from app.workflows import members as workflows_members
from app.projects import availability
from app.projects.write_lock import hold_write_lock


def _assert_removed(person_ids, round_id, project_ids):
    """Check committed suspension, ended memberships and unchanged balances returned to the pool."""
    with across_projects() as session:
        accounts = list(session.scalars(select(Account).where(Account.person_id.in_(person_ids))))
        assert len(accounts) == 2
        assert [account.suspended_at is not None for account in accounts] == [True, True]
        ended = list(session.scalars(select(Membership).where(Membership.person_id.in_(person_ids))))
        assert [membership.removed_at is not None for membership in ended] == [True] * 4
        assert not list(session.scalars(select(MembershipRole.id).where(
            MembershipRole.membership_id.in_([membership.id for membership in ended]))))
        balances = list(session.scalars(select(RoundProgress).where(RoundProgress.round_id == round_id)))
        assert [(row.holder_id, row.part_id, row.total, row.waiting, row.tested) for row in balances] \
            == [(None, None, 1, 1, 0)]
        events = list(session.execute(select(SecurityEvent.subject_id, SecurityEvent.project_id).where(
            SecurityEvent.subject_id.in_(person_ids), SecurityEvent.event_type == "member_removed")))
        assert sorted(events) == sorted((person, project_id) for person in person_ids for project_id in project_ids)


@pytest.fixture
def two_subjects(build):
    """Make two people with an account each, a project above alpha they are both members of, and a round in alpha.

    Return the admin, the ids of the people and the projects, the round, and the link that invites the first person to
    alpha. The second person is a member of alpha already; the first joins it by the link.
    """
    admin = build.admin()
    higher = build.project("higher", "Synthetic higher project", alone=True)
    first, second = higher.person("subject-a", "tester"), higher.person("subject-b", "tester")
    build.person("subject-b", "tester")
    build.account("subject-a")
    build.account("subject-b")
    with across_projects() as session:
        ids = dict(session.execute(select(Project.slug, Project.id)).all())
    assert ids["alpha"] < ids["higher"]
    build.check(build.section("Synthetic lower check", "LOW").id)
    round_id = build.round().id
    with in_project("alpha", proven("owner")) as ctx:
        invitation = commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=["tester"]))
    return {"admin": admin, "first": first, "second": second, "ids": ids, "round": round_id,
            "link": invitation.token}


def _join_and_assign(build, subjects):
    """Let the first person join alpha by their link, and give them the round's part."""
    commands_projects.accept_invitation(proven(subjects["first"]), link=subjects["link"])
    build.assign(subjects["round"], subjects["first"])
    with in_project("alpha", proven("owner")) as ctx:
        assert ctx.session.scalar(select(RoundProgress.id).where(RoundProgress.holder_id == subjects["first"])) \
            is not None


def _two_removals(monkeypatch, subjects, while_the_first_waits=lambda: None):
    """Suspend the two people with their memberships at once; hold the first before it takes its project locks.

    `while_the_first_waits` runs once the first removal has found its projects and waits for its locks. The first
    removal then takes its locks and holds them, the second starts, and the first releases once the second waits on a
    lock. Return the outcome of each: "saved", or the database's refusal.
    """
    discovered, allow_first_lock, first_ready, allow_first_writes, second_started = (Event() for _ in range(5))
    labels = local()
    second_pid = []
    acquire = memberships.hold_write_lock

    def controlled(session, project_ids=None, **kwargs):
        session.execute(text("SET LOCAL statement_timeout = '8s'"))
        label = getattr(labels, "value", None)
        if label == "first" and not discovered.is_set():
            discovered.set()
            assert allow_first_lock.wait(15), "first removal was not released to acquire project locks"
            acquire(session, project_ids, **kwargs)
            first_ready.set()
            assert allow_first_writes.wait(15), "first removal was not released to end memberships"
            return
        if label == "second" and not second_started.is_set():
            second_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            second_started.set()
        return acquire(session, project_ids, **kwargs)

    def remove(label, person):
        labels.value = label
        try:
            admin_commands.suspend_account(subjects["admin"], person, SuspendIn(remove_from_projects=True))
            return "saved"
        except OperationalError as error:
            return {"sqlstate": getattr(error.orig, "sqlstate", None), "error": str(error.orig)}

    monkeypatch.setattr(memberships, "hold_write_lock", controlled)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(remove, "first", subjects["first"])
        second = None
        try:
            assert discovered.wait(15), "first removal did not reach project lock acquisition"
            while_the_first_waits()
            allow_first_lock.set()
            assert first_ready.wait(15), "first removal did not acquire project locks"
            second = pool.submit(remove, "second", subjects["second"])
            assert second_started.wait(15), "second removal did not reach project lock acquisition"
            wait_for_contender(second_pid[0], second)
        finally:
            allow_first_lock.set()
            allow_first_writes.set()
        return [first.result(timeout=15), second.result(timeout=15)]


def test_two_account_removals_finish_when_a_member_of_a_lower_project_holds_a_part(build, two_subjects, monkeypatch):
    _join_and_assign(build, two_subjects)
    outcomes = _two_removals(monkeypatch, two_subjects)
    assert outcomes == ["saved", "saved"], outcomes
    _assert_removed([two_subjects["first"], two_subjects["second"]], two_subjects["round"],
                    list(two_subjects["ids"].values()))


def test_two_account_removals_finish_when_a_member_joins_a_lower_project_during_them(build, two_subjects, monkeypatch):
    # A request proven before suspension can join before the removal acquires its protection.
    outcomes = _two_removals(monkeypatch, two_subjects, lambda: _join_and_assign(build, two_subjects))
    assert outcomes == ["saved", "saved"], outcomes
    _assert_removed([two_subjects["first"], two_subjects["second"]], two_subjects["round"],
                    list(two_subjects["ids"].values()))


def test_an_away_workers_part_take_finishes_before_account_removal(build, monkeypatch):
    admin = build.admin()
    worker = build.person("away-worker", "tester")
    build.account("away-worker")
    build.check(build.section("Synthetic available check", "AVL").id)
    round_id = build.round().id
    with in_project("alpha", proven("away-worker")) as ctx:
        commands_projects.set_my_state(ctx, True)
    available, continue_take, removal_started = (Event() for _ in range(3))
    removal_pid = []
    set_state = availability.set_state
    acquire = memberships.hold_write_lock

    def pause_after_available(session, person, away, done_by, at):
        session.execute(text("SET LOCAL statement_timeout = '8s'"))
        set_state(session, person, away, done_by, at)
        if person.id == worker and not away:
            available.set()
            assert continue_take.wait(15), "worker was not released after becoming available"

    def identify_removal(session, project_ids=None, **kwargs):
        session.execute(text("SET LOCAL statement_timeout = '8s'"))
        if not removal_started.is_set():
            removal_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            removal_started.set()
        return acquire(session, project_ids, **kwargs)

    def take():
        with in_project("alpha", proven("away-worker")) as ctx:
            round_commands.take_part(ctx, round_id, PartIn())
        return "taken"

    def remove():
        admin_commands.suspend_account(admin, worker, SuspendIn(remove_from_projects=True))
        return "removed"

    monkeypatch.setattr(availability, "set_state", pause_after_available)
    monkeypatch.setattr(memberships, "hold_write_lock", identify_removal)
    with ThreadPoolExecutor(max_workers=2) as pool:
        taking = pool.submit(take)
        removal = None
        try:
            assert available.wait(15), "worker did not become available"
            removal = pool.submit(remove)
            assert removal_started.wait(15), "removal did not reach its project protection"
            wait_for_contender(removal_pid[0], removal)
        finally:
            continue_take.set()
        assert taking.result(timeout=15) == "taken"
        assert removal.result(timeout=15) == "removed"
    with across_projects() as session:
        account = session.scalar(select(Account).where(Account.person_id == worker))
        membership = session.scalar(select(Membership).where(Membership.person_id == worker))
        assert account.suspended_at is not None and membership.removed_at is not None
        assert membership.away_since is None
        assert not list(session.scalars(select(MembershipRole.id).where(MembershipRole.membership_id == membership.id)))
        acts = list(session.scalars(select(RoundPart).where(RoundPart.round_id == round_id)))
        assert [(part.act, part.done_by) for part in acts] == [("take", worker)]
        balances = list(session.scalars(select(RoundProgress).where(RoundProgress.round_id == round_id)))
        assert [(row.holder_id, row.part_id, row.total, row.waiting, row.tested) for row in balances] \
            == [(None, None, 1, 1, 0)]


def _admission_during_removal(monkeypatch, admin, departing, admit, joining, target_slug, probe=None):
    """Suspend the departing person with their memberships, and hold the removal once it holds every project's lock.

    `admit` runs in a second thread; the removal is released once the admission waits on a lock. `probe(session)` reads
    the admission's session at its first protection. Return the removal's outcome, the admission's, and what `probe`
    read; fail when `joining` holds a membership of `target_slug` before the removal is released.
    """
    protected, finish_removal, admission_started = (Event() for _ in range(3))
    labels = local()
    admission_pid = []
    probed = []
    acquire = memberships.hold_write_lock

    def controlled(session, project_ids=None, **kwargs):
        session.execute(text("SET LOCAL statement_timeout = '8s'"))
        if getattr(labels, "value", None) == "admission" and not admission_started.is_set():
            if probe:
                probed.append(probe(session))
            admission_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
            admission_started.set()
        acquire(session, project_ids, **kwargs)
        if kwargs.get("all_projects"):
            protected.set()
            assert finish_removal.wait(15), "protected removal was not released"

    def remove():
        admin_commands.suspend_account(admin, departing, SuspendIn(remove_from_projects=True))
        return "removed"

    def admission():
        labels.value = "admission"
        admit()
        return "joined"

    monkeypatch.setattr(memberships, "hold_write_lock", controlled)
    monkeypatch.setattr(transfer, "hold_write_lock", controlled)
    monkeypatch.setattr(state, "hold_write_lock", controlled)
    with ThreadPoolExecutor(max_workers=2) as pool:
        removal = pool.submit(remove)
        admitting = None
        try:
            assert protected.wait(15), "removal did not acquire cross-project protection"
            admitting = pool.submit(admission)
            assert admission_started.wait(15), "admission did not reach project protection"
            wait_for_contender(admission_pid[0], admitting)
            with across_projects() as session:
                assert session.scalar(select(Membership.id).join(Project, Project.id == Membership.project_id).where(
                    Membership.person_id == joining, Project.slug == target_slug)) is None
        finally:
            finish_removal.set()
        return removal.result(timeout=15), admitting.result(timeout=15), probed


def _admitted_roles(person, slug):
    """Return the roles of the person's membership of the project, and whether that membership has ended."""
    with across_projects() as session:
        admitted = session.scalar(select(Membership).join(Project, Project.id == Membership.project_id).where(
            Membership.person_id == person, Project.slug == slug))
        return (list(session.scalars(select(MembershipRole.role).where(MembershipRole.membership_id == admitted.id))),
                admitted.removed_at is not None)


def _ended(person):
    """Return whether the person's one membership has ended."""
    with across_projects() as session:
        return session.scalar(select(Membership).where(Membership.person_id == person)).removed_at is not None


def test_an_invitation_accepted_during_a_cross_project_removal_waits_for_it(build, monkeypatch):
    admin = build.admin()
    departing = build.person("departing", "tester")
    joining = build.person("joining")
    build.account("departing")
    build.account("joining")
    build.project("unrelated", "Synthetic unrelated project", alone=True)
    with in_project("unrelated", proven("owner")) as ctx:
        invitation = commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=["tester"]))

    removed, joined, _probed = _admission_during_removal(
        monkeypatch, admin, departing,
        lambda: commands_projects.accept_invitation(proven("joining"), link=invitation.token), joining, "unrelated")
    assert (removed, joined) == ("removed", "joined")
    assert _ended(departing)
    assert _admitted_roles(joining, "unrelated") == (["tester"], False)


def test_a_project_imported_during_a_cross_project_removal_waits_for_it(build, monkeypatch):
    admin = build.admin()
    departing = build.person("departing", "tester")
    build.account("departing")
    unrelated = build.project("unrelated", "Synthetic unrelated project", alone=True)
    joining = unrelated.person("joining", "tester")
    build.account("joining")
    with project_snapshot("unrelated") as session:
        exported, files = transfer.export_project(session, "unrelated")
    assert not files

    def import_it():
        with outside_projects() as session:
            transfer.import_project(session, exported, lambda _stored_name: b"", "copied")

    def membership_of_joining(session):
        return session.scalar(select(Membership.id).where(
            Membership.project_id == session.info[PROJECT_KEY], Membership.person_id == joining))

    removed, joined, probed = _admission_during_removal(
        monkeypatch, admin, departing, import_it, joining, "copied", membership_of_joining)
    assert (removed, joined) == ("removed", "joined")
    assert probed == [None], "import wrote memberships before protection"
    assert _ended(departing)
    assert _admitted_roles(joining, "copied") == (["tester"], False)


# ── two owners leaving at once ──


def test_two_owners_leaving_at_once_leave_one(build, world, monkeypatch):
    # Three locks keep two owners apart, and any one of them is enough: the project's write lock `members._leave`
    # takes, the one `memberships.lock_owners` takes, and its row lock (`with_for_update`). Mutation: drop all three;
    # both leave, the project has no owner, and this goes red. Dropping the row lock alone stays green.
    build.person("tester", "owner", "tester")
    labels = local()
    first_inside, release = Event(), Event()
    started = {"first": Event(), "second": Event()}
    backends = {}
    set_member_roles = memberships.set_member_roles

    def paused(*args, **kwargs):
        # the first owner has passed the last-owner check; with the lock, the second waits for it outside
        if getattr(labels, "value", None) == "first":
            first_inside.set()
            assert release.wait(15), "the first owner was not released"
        return set_member_roles(*args, **kwargs)

    def leave(label, key):
        labels.value = label
        try:
            with world(key) as ctx:
                backends[label] = ctx.session.scalar(text("SELECT pg_backend_pid()"))
                started[label].set()
                workflows_members.leave_project(ctx)
            return "left"
        except DomainError as error:
            return error.code

    monkeypatch.setattr(memberships, "set_member_roles", paused)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(leave, "first", "owner")
        try:
            assert first_inside.wait(15), "the first owner never reached its pause"
            second = pool.submit(leave, "second", "tester")
            assert started["second"].wait(15), "the second owner never started"
            wait_for_contender(backends["second"], second)
        finally:
            release.set()
        outcomes = [first.result(timeout=15), second.result(timeout=15)]
    assert outcomes == ["left", "LAST_OWNER"]
    with world("tester") as ctx:
        assert [m.roles for m in commands_views.member_list(ctx).members if "owner" in m.roles] == [["owner", "tester"]]


# ── two invitations by email at once ──


def _pause_after_address_read(monkeypatch, pause) -> None:
    """Hold the first invitation after its duplicate check so the next request must wait or expose the race."""
    original = invitations.waiting_to

    def held(*args):
        found = original(*args)
        pause()
        return found

    monkeypatch.setattr(invitations, "waiting_to", held)


def test_parallel_email_invitations_keep_the_persons_limit_across_projects(build, world, monkeypatch):
    admin = build.admin()
    set_mail_server(admin)
    now = utcnow()
    build.project("beta", "Beta")
    for i in range(29):
        with world("owner") as ctx:
            commands_projects.invite(ctx, InviteIn(email=f"friend{i}@example.com", roles=["tester"]), now=now)
    owner = proven("owner")

    def send():
        first = current_thread().name == "first"
        with in_project("alpha" if first else "beta", owner) as ctx:
            try:
                commands_projects.invite(ctx, InviteIn(email=f"{ctx.slug}@example.com", roles=["tester"]), now=now)
            except DomainError as error:
                return error.code
        return "sent"

    answers = twice_at_once(send, lambda pause: _pause_after_address_read(monkeypatch, pause), owner.person_id)
    assert answers == ["sent", "INVITATION_EMAIL_LIMIT_REACHED"]
    assert len(logged_details(admin, "invitation_emailed")) == 30
    with in_project("beta", owner) as ctx:
        assert commands_projects.invite(ctx, InviteIn(email="beta@example.com", roles=["tester"]),
                                      now=now + timedelta(hours=1)).kind == "email"


@pytest.mark.parametrize("email", ["sara@example.com", "nobody@example.com"])
def test_parallel_owners_send_only_one_invitation_to_an_address(build, world, monkeypatch, email):
    admin = build.admin()
    set_mail_server(admin)
    build.person("omar", "owner")
    build.person("sara")
    build.account("sara")
    now = utcnow()
    with world("owner") as ctx:
        project_id = ctx.project_id

    def send():
        who = "owner" if current_thread().name == "first" else "omar"
        with world(who) as ctx:
            try:
                commands_projects.invite(ctx, InviteIn(email=email, roles=["tester"]), now=now)
            except DomainError as error:
                return error.code
        return "sent"

    answers = twice_at_once(send, lambda pause: _pause_after_address_read(monkeypatch, pause), project_id)
    assert answers == ["sent", "INVITATION_PENDING"]
    assert logged_details(admin, "invitation_emailed") == [email]
    with world("owner") as ctx:
        [waiting] = commands_projects.pending_invitations(ctx, now=now)
        commands_projects.cancel_invitation(ctx, waiting.id, now=now)
        assert commands_projects.invite(ctx, InviteIn(email=email, roles=["tester"]), now=now).kind == "email"


def test_setting_oneself_away_waits_for_the_projects_write_lock(build):
    # Mutation: `availability.set_state` skips `hold_write_lock`; the command then ends without waiting, and this fails.
    build.person("away-worker", "tester")
    pids = []

    def set_away():
        with in_project(build.slug, proven("away-worker")) as ctx:
            pids.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
            commands_projects.set_my_state(ctx, True)
        return "away"

    with ThreadPoolExecutor(max_workers=1) as pool:
        with in_project(build.slug, proven("owner")) as holder:
            hold_write_lock(holder.session)
            waiting = pool.submit(set_away)
            while not pids and not waiting.done():
                sleep(0.01)
            wait_for_contender(pids[0], waiting)
        assert waiting.result(timeout=15) == "away"
    with in_project(build.slug, proven("away-worker")) as ctx:
        assert availability.away_ids(ctx.session) == {ctx.person.id}
