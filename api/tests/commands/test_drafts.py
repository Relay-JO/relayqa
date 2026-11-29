"""The agent's draft setting keeps new checks apart from the tree and running rounds."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import func, select, text

from app.infrastructure.sessions import across_projects
from app.projects.world import InProject, in_project
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.checks import commands as commands_checks
from app.views import commands as commands_views
from app.infrastructure.errors import DomainError
from app.rounds.models import CheckState
from app.tickets.models import Ticket
from app.checks.models import (Check, CheckEvent, CheckLanguage, CheckVersion, DraftBatch, DraftCheck, Node,
                               Step)
from app.checks.shapes import CheckBatch
from app.admin.shapes import SuspendIn
from app.rounds.shapes import RoundScopeIn
from app.checks.shapes import (
    CheckCreate,
    CheckUpdate,
    DraftIds,
    JoinedRound,
    NodeCreate,
    StepIn,
)
from app.projects.shapes import AgentDrafts
from app.checks import checks as checks_engine
from app.infrastructure import counters
from app.rounds import holders, progress
from app.transfer import transfer
from app.checks import draft_cleanup, drafts
from app.projects.world import project_snapshot
from tests.build import AGENT_KEY, person_id, proven
from tests.commands.conftest import read_round_page, read_rounds, wait_for_contender
from app.workflows import members as workflows_members
from app.workflows import checks as workflows_checks
from app.workflows import settings as workflows_settings


def _elements(count):
    """Return the elements of `count` synthetic checks, in an order the answer must keep."""
    return tuple(f"Synthetic {i}" for i in range(count))


def _batch(node_id, count=3):
    """Return a batch of synthetic checks at this place: the argument of the act a test makes."""
    return CheckBatch(checks=[CheckCreate(node_id=node_id, element=element, check_type="boundary",
                                          steps=[StepIn(action="Open", expected="Visible")])
                              for element in _elements(count)])


def _written(build, count=3):
    """Turn the agent's drafts on, write a waiting batch at a new place, and return the place and the drafts' ids."""
    node = build.section("Synthetic drafts", "DFT").id
    build.drafts_on()
    made = build.checks(node, *_elements(count), action="Open", expected="Visible", who=AGENT_KEY)
    return node, [draft.draft_id for draft in made]


def _waiting(world):
    """Read waiting batches and drafts inside the current test project."""
    with world() as ctx:
        return (list(ctx.session.scalars(select(DraftBatch).order_by(DraftBatch.id))),
                list(ctx.session.scalars(select(DraftCheck).order_by(DraftCheck.id))))


def _batch_of(world, draft_id):
    """Return the batch of this waiting draft."""
    with world() as ctx:
        return ctx.session.get(DraftCheck, draft_id).batch_id


def _left(world):
    """Return how many drafts and batches still wait."""
    with world() as ctx:
        return (ctx.session.scalar(select(func.count()).select_from(DraftCheck)),
                ctx.session.scalar(select(func.count()).select_from(DraftBatch)))


def _holder_in_a_tree_round(build, node):
    """Start a tree round with a holder "b" of this place, and return the round."""
    build.person("b", "tester", name="Holder B")
    rnd = build.round()
    build.assign(rnd.id, person_id("b"), node=node)
    return rnd


def _drafts_lines(who):
    """Return the lines of the bell that tell the person of new waiting drafts, as the person reads them."""
    return [line for line in commands_views.my_notifications(proven(who)).notifications
            if line.kind == "drafts_written"]


def test_an_agent_with_drafts_on_writes_drafts_no_round_takes(build, world):
    section = build.section("Synthetic section", "DFT")
    build.check(section.id)
    build.round()
    before = read_round_page(world)
    assert build.drafts_on().drafts_on is True
    with world(AGENT_KEY) as ctx:
        out = workflows_checks.create_checks(ctx, _batch(section.id))
    assert [(row.code, row.current_version, row.is_active, row.joined) for row in out] == [(None, 0, False, [])] * 3
    assert [row.draft_id is not None for row in out] == [True] * 3
    assert read_round_page(world) == before
    with world() as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(Check)) == 1


def test_an_agent_with_drafts_off_writes_checks(build, world):
    section = build.section("Synthetic section", "DFT")
    rnd = build.round()
    with world(AGENT_KEY) as ctx:
        out = workflows_checks.create_checks(ctx, _batch(section.id))
    assert [row.code for row in out] == ["DFT-001", "DFT-002", "DFT-003"]
    assert [row.draft_id for row in out] == [None] * 3
    assert [(row.id, row.counts.total) for row in read_rounds(world)] == [(rnd.id, 3)]


def test_a_write_across_two_places_makes_two_batches(build, world):
    first, second = build.section("First", "ONE").id, build.section("Second", "TWO").id
    build.drafts_on()
    build.account("owner")
    one, two = _batch(first, 2).checks, _batch(second, 1).checks
    with world(AGENT_KEY) as ctx:
        out = workflows_checks.create_checks(ctx, CheckBatch(checks=[two[0], *one, two[0]]))
    batches, written = _waiting(world)
    assert [b.node_id for b in batches] == [second, first]
    assert [d.sort_order for d in written] == [1, 1, 2, 2]
    assert [d.id for d in written] == [o.draft_id for o in out]
    assert written[0].steps == [{"action": "Open", "expected": "Visible"}]
    lines = sorted(_drafts_lines("owner"), key=lambda line: line.facts.batch_id)
    assert [(line.facts.checks, line.facts.place, line.facts.node_id, line.facts.batch_id, line.done_by_kind)
            for line in lines] == [(2, "Second", second, batches[0].id, "agent"),
                                   (2, "First", first, batches[1].id, "agent")]


def test_a_batch_names_a_place_that_needs_quoting(build):
    place = '"' * 120
    node = build.section(place, "QUO").id
    build.drafts_on()
    build.account("owner")
    build.checks(node, *_elements(100), who=AGENT_KEY)
    (line,) = _drafts_lines("owner")
    assert (line.facts.checks, line.facts.place, line.facts.node_id) == (100, place, node)


@pytest.mark.parametrize("invalid,reason", [
    ({"check_type": "unknown"}, "CHECK_TYPE_UNKNOWN"),
    ({"node_id": 999999}, "NODE_NOT_FOUND"),
    ({"steps": []}, "CHECK_STEPS_REQUIRED"),
    ({"steps": [StepIn(action="A", expected="B")] * 2}, "CHECK_FIELD_ONE_STEP"),
    ({"related_ticket_code": "BUG-999"}, "TICKET_NOT_FOUND"),
    ({"languages": "some", "product_language_ids": []}, "CHECK_LANGUAGES_EMPTY"),
    ({"languages": "some", "product_language_ids": [999999]}, "PRODUCT_LANGUAGE_NOT_FOUND"),
])
def test_a_draft_is_refused_as_a_check_is(build, world, invalid, reason):
    data = _batch(build.section("Synthetic", "DFT").id, 2)
    data.checks[1] = data.checks[1].model_copy(update=invalid)
    with pytest.raises(DomainError) as direct, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, data)
    assert direct.value.code == "CHECK_BATCH_REFUSED"
    build.drafts_on()
    with pytest.raises(DomainError) as draft, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, data)
    assert draft.value.code == direct.value.code
    assert draft.value.params == direct.value.params
    assert draft.value.params["number"] == 2
    assert draft.value.__cause__.code == reason
    assert _waiting(world) == ([], [])
    with world() as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(Check)) == 0


def test_a_refused_draft_tells_the_owner_nothing(build, world):
    data = _batch(build.section("Synthetic", "DFT").id, 2)
    data.checks[1] = data.checks[1].model_copy(update={"check_type": "unknown"})
    build.drafts_on()
    build.account("owner")
    with pytest.raises(DomainError) as refused, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, data)
    assert refused.value.code == "CHECK_BATCH_REFUSED"
    assert _drafts_lines("owner") == []


def test_turning_drafts_off_keeps_the_waiting_drafts(build, world):
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Waiting", who=AGENT_KEY)
    out = commands_projects.set_agent_drafts(proven("owner"), person_id(AGENT_KEY), AgentDrafts(on=False))
    assert not out.drafts_on
    with world(AGENT_KEY) as ctx:
        direct = workflows_checks.create_checks(ctx, _batch(section, 1))
    assert (direct[0].code, direct[0].draft_id) == ("DFT-001", None)
    assert len(_waiting(world)[1]) == 1


@pytest.mark.parametrize("who,code", [("dev", "AGENT_NOT_YOURS"), (AGENT_KEY, "AGENT_NOT_ALLOWED")])
def test_only_the_owner_turns_the_setting(build, who, code):
    agent_id = person_id(AGENT_KEY)
    with pytest.raises(DomainError) as refused:
        commands_projects.set_agent_drafts(proven(who), agent_id, AgentDrafts(on=True))
    assert refused.value.code == code
    assert commands_projects.set_agent_drafts(proven("owner"), agent_id, AgentDrafts(on=True)).drafts_on


def test_the_owner_leaving_deletes_the_agents_drafts_there(build, world, project):
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Leaving", who=AGENT_KEY)
    kept = build.project("kept-drafts", "Kept drafts")
    kept.checks(kept.section("Kept", "KPT").id, "Kept", who=AGENT_KEY)
    build.person("second-owner", "owner")
    with world() as ctx:
        workflows_members.leave_project(ctx)
    with world("second-owner") as ctx:
        assert list(ctx.session.scalars(select(DraftBatch))) == []
        assert list(ctx.session.scalars(select(DraftCheck))) == []
    with in_project("kept-drafts", proven("owner")) as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(DraftCheck)) == 1


def test_an_owner_who_joins_again_keeps_their_agents_drafts(build, project):
    # Mutation: in `draft_cleanup.on_membership_changed`, forget on every change and not on "left" alone; this goes red.
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Waiting", who=AGENT_KEY)
    build.person("owner", "tester")  # `add_member` for a member they already are: a join, not a leave
    with in_project(project, proven("owner")) as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(DraftCheck)) == 1


@pytest.mark.parametrize("leaves", [
    pytest.param(lambda world: commands_projects.retire_agent(proven("owner"), person_id(AGENT_KEY)), id="retired"),
    pytest.param(lambda world: _removed_from_the_project(world), id="removed"),
])
def test_the_agent_leaving_keeps_them(build, world, leaves):
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Staying", who=AGENT_KEY)
    leaves(world)
    assert [len(rows) for rows in _waiting(world)] == [1, 1]


def _removed_from_the_project(world):
    """Remove the owner's agent from the test project, as its owner."""
    with world() as ctx:
        commands_projects.remove_my_agent(ctx, person_id(AGENT_KEY))


def test_the_owners_account_removed_deletes_the_drafts_everywhere(build):
    admin = build.admin()
    build.account("owner")
    build.drafts_on()
    build.checks(build.section("Synthetic", "DFT").id, "First place", who=AGENT_KEY)
    second = build.project("second", "Second")
    second.checks(second.section("Other", "OTH").id, "Second place", who=AGENT_KEY)
    commands_admin.suspend_account(admin, person_id("owner"), SuspendIn(remove_from_projects=False))
    commands_admin.remove_from_all_projects(admin, person_id("owner"))
    with across_projects() as session:
        assert list(session.scalars(select(DraftBatch))) == []
        assert list(session.scalars(select(DraftCheck))) == []


def test_a_check_edit_naming_an_inactive_language_is_refused(build, world):
    section = build.section("Synthetic", "DFT").id
    build.check(section)
    language = build.product_language("Synthetic language")
    data = CheckUpdate(languages="some", product_language_ids=[language])
    with world(AGENT_KEY) as ctx:
        workflows_checks.update_check(ctx, "DFT-001", data)
    build.product_language_active(language, False)
    with pytest.raises(DomainError) as refused, world(AGENT_KEY) as ctx:
        workflows_checks.update_check(ctx, "DFT-001", data)
    assert refused.value.code == "PRODUCT_LANGUAGE_INACTIVE"


def test_a_draft_naming_an_inactive_language_is_refused(build, world):
    section = build.section("Synthetic", "DFT").id
    language = build.product_language("Synthetic language")
    build.drafts_on()
    batch = _batch(section, 1)
    batch.checks[0] = batch.checks[0].model_copy(update={"languages": "some", "product_language_ids": [language]})
    with world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, batch)
    build.product_language_active(language, False)
    with pytest.raises(DomainError) as refused, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, batch)
    assert refused.value.__cause__.code == "PRODUCT_LANGUAGE_INACTIVE"


def test_deleting_a_language_removes_only_its_references_from_waiting_drafts(build, world):
    node = build.section("Synthetic", "DFT").id
    removed, kept = build.product_language("Removed"), build.product_language("Kept")
    build.drafts_on()
    data = _batch(node, 3)
    for row, ids in zip(data.checks, ([removed, kept], [removed], [kept]), strict=True):
        row.languages, row.product_language_ids = "some", ids
    with world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, data)
    with world() as ctx:
        workflows_settings.delete_product_language(ctx, removed)
    written = _waiting(world)[1]
    assert [d.product_language_ids for d in written] == [[kept], [], [kept]]
    assert [d.languages for d in written] == ["some"] * 3


def test_deleting_a_language_leaves_another_projects_drafts(build, world):
    node = build.section("Synthetic", "DFT").id
    removed = build.product_language("Removed")
    other = build.project("other-drafts", "Other drafts")
    other_language = other.product_language("Other language")
    build.drafts_on()
    build.checks(node, "Names the language", who=AGENT_KEY, languages="some", product_language_ids=[removed])
    other.checks(other.section("Other", "OTH").id, "Names the other", who=AGENT_KEY, languages="some",
                 product_language_ids=[other_language])
    with world() as ctx:
        workflows_settings.delete_product_language(ctx, removed)
    with in_project("other-drafts", proven("owner")) as ctx:
        assert ctx.session.scalar(select(DraftCheck)).product_language_ids == [other_language]


def test_the_export_holds_the_waiting_drafts_after_a_language_is_deleted(build, world, project):
    node = build.section("Synthetic", "DFT").id
    removed = build.product_language("Removed")
    build.drafts_on()
    build.checks(node, *_elements(3), who=AGENT_KEY, languages="some", product_language_ids=[removed])
    with world() as ctx:
        workflows_settings.delete_product_language(ctx, removed)
    with project_snapshot(project) as session:
        exported, _ = transfer.export_project(session, project)
    assert len(exported["tables"]["draft_checks"]) == 3


def test_a_language_deleted_as_a_draft_names_it_leaves_no_stale_id(build, world, monkeypatch):
    # The draft's write and the language's delete hold one lock, so the delete waits and then sees the draft's id. A
    # stale id breaks the project's export. Mutation: the draft's write takes no lock (`workflows_checks.create_checks`
    # checks on `ctx.roles`, and `checks.validate_batch` sends no `hold_write_lock`); this test fails on its last assert.
    node = build.section("Synthetic", "DFT").id
    language = build.product_language("Synthetic language")
    build.drafts_on()
    data = _batch(node, 1)
    data.checks[0].languages, data.checks[0].product_language_ids = "some", [language]
    written, started, passed_the_lock, release, backend = Event(), Event(), Event(), Event(), []
    write, under_lock, forget = drafts.write, InProject.roles_under_lock, draft_cleanup.forget_language

    def held_once_written(*args, **kwargs):
        """Write the draft, which takes the write lock, and keep the lock until the test lets it go."""
        made = write(*args, **kwargs)
        written.set()
        assert release.wait(10), "the test did not release the draft"
        return made

    def noting_the_wait(ctx):
        """Tell the test which backend asks for the lock once the draft is written, then ask for it."""
        if written.is_set():  # the delete's ask; the draft's own came before it wrote
            backend.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
            started.set()
        return under_lock(ctx)

    def noting_the_pass(session, language_id):
        """Tell the test the delete passed the lock, then forget the language."""
        passed_the_lock.set()
        return forget(session, language_id)

    monkeypatch.setattr(drafts, "write", held_once_written)
    monkeypatch.setattr(InProject, "roles_under_lock", noting_the_wait)
    monkeypatch.setattr(draft_cleanup, "forget_language", noting_the_pass)

    def write_the_draft():
        with world(AGENT_KEY) as ctx:
            return workflows_checks.create_checks(ctx, data)

    def delete_the_language():
        with world() as ctx:
            workflows_settings.delete_product_language(ctx, language)

    with ThreadPoolExecutor(max_workers=2) as pool:
        writing = pool.submit(write_the_draft)
        try:
            assert written.wait(10), "the draft was not written"
            deleting = pool.submit(delete_the_language)
            assert started.wait(10), "the delete did not ask for the lock"
            wait_for_contender(backend[0], deleting, passed_the_lock)
        finally:
            release.set()
        writing.result(10)
        deleting.result(10)
    assert [d.product_language_ids for d in _waiting(world)[1]] == [[]]


def test_a_draft_keeps_language_ids_only_when_it_names_its_languages(build, world):
    node = build.section("Synthetic", "DFT").id
    language = build.product_language("Synthetic language")
    build.drafts_on()
    data = _batch(node, 2)
    data.checks[0].languages, data.checks[0].product_language_ids = "all", [language]
    data.checks[1].languages, data.checks[1].product_language_ids = "some", [language, language]
    with world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, data)
    assert [d.product_language_ids for d in _waiting(world)[1]] == [[], [language]]


def test_the_agent_reads_its_drafts_in_its_tree(build, world):
    section, other = build.section("Synthetic", "DFT").id, build.section("Other", "OTH").id
    build.drafts_on()
    out = build.checks(section, *_elements(2), who=AGENT_KEY)
    with world(AGENT_KEY) as ctx:
        tree = commands_views.library(ctx, section, None, panel=True)
        assert [d.id for d in tree.drafts] == [d.draft_id for d in out]
        assert [d.element for d in tree.drafts] == ["Synthetic 0", "Synthetic 1"]
        assert commands_views.library(ctx, other, None).drafts == []
        assert commands_views.library(ctx, None, None).drafts == []


def test_an_agent_reads_none_of_another_agents_drafts(build, world):
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Written by the first", who=AGENT_KEY)
    second = build.agent("owner", "tester", name="Other agent")
    with world(second) as ctx:
        assert commands_views.library(ctx, section, None).drafts == []


@pytest.mark.parametrize("human", ["owner", "dev"])
def test_a_human_reads_no_drafts_in_the_library(build, world, human):
    section = build.section("Synthetic", "DFT").id
    build.drafts_on()
    build.checks(section, "Waiting", who=AGENT_KEY)
    with world(human) as ctx:
        assert commands_views.library(ctx, section, None).drafts == []


def test_a_rewrite_and_a_place_stay_direct_with_drafts_on(build, world):
    section = build.section("Synthetic", "DFT").id
    build.check(section)
    build.drafts_on()
    with world(AGENT_KEY) as ctx:
        place = commands_checks.create_node(ctx, NodeCreate(parent_id=section, title="Direct branch"))
        out = workflows_checks.rewrite_unclear_check(ctx, "DFT-001", CheckUpdate(element="Clearer", change_note="Answer"))
    assert (out.code, out.current_version, out.draft_id) == ("DFT-001", 2, None)
    assert place.id
    assert _waiting(world) == ([], [])


def test_a_human_writes_checks_with_the_agents_drafts_on(build, world):
    section = build.section("Synthetic", "DFT").id
    build.check(section)
    build.drafts_on()
    with world() as ctx:
        human = workflows_checks.create_checks(ctx, _batch(section, 1))
    assert (human[0].code, human[0].draft_id) == ("DFT-002", None)


def test_accepting_creates_the_check_written_by_the_agent_and_logs_the_owner(build, world):
    node, ids = _written(build)
    with world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=ids))
        check = ctx.session.scalars(select(Check).order_by(Check.id)).first()
        assert (check.created_by, check.node_id) == (person_id(AGENT_KEY), node)
        assert ctx.session.scalar(select(CheckVersion.created_by).where(CheckVersion.check_id == check.id)) \
            == person_id(AGENT_KEY)
        events = ctx.session.execute(select(CheckEvent.kind, CheckEvent.done_by).where(CheckEvent.check_id == check.id)
                                     .order_by(CheckEvent.id)).all()
        assert [tuple(e) for e in events] == [("created", person_id(AGENT_KEY)), ("accepted", ctx.person.id)]
    assert _left(world) == (0, 0)


def test_accepted_codes_follow_the_drafts_order(build, world):
    _, ids = _written(build)
    with world() as ctx:
        out = workflows_checks.accept_drafts(ctx, DraftIds(ids=list(reversed(ids))))
        assert [c.code for c in out.checks] == ["DFT-001", "DFT-002", "DFT-003"]
        elements = ctx.session.execute(
            select(Check.code, CheckVersion.element).join(CheckVersion, CheckVersion.check_id == Check.id)
            .order_by(Check.sort_order)).all()
        assert [tuple(e) for e in elements] == [("DFT-001", "Synthetic 0"), ("DFT-002", "Synthetic 1"),
                                                ("DFT-003", "Synthetic 2")]


def test_accepted_drafts_of_two_agents_keep_each_writer(build, world):
    node, ids = _written(build, 1)
    second = build.agent("owner", "tester", name="Other agent")
    build.drafts_on(second)
    (made,) = build.checks(node, "Written by the second", who=second)
    with world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=[*ids, made.draft_id]))
        assert list(ctx.session.scalars(select(Check.created_by).order_by(Check.sort_order))) \
            == [person_id(AGENT_KEY), person_id(second)]


def test_an_accepted_draft_keeps_its_related_ticket(build, world):
    node = build.section("Synthetic drafts", "DFT").id
    code = build.ticket(kind="enhancement", title="Linked", node=node)
    build.drafts_on()
    (made,) = build.checks(node, "Linked", who=AGENT_KEY, related_ticket_code=code)
    with world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=[made.draft_id]))
        assert ctx.session.scalar(select(Check.related_ticket_id)) == ctx.session.scalar(
            select(Ticket.id).where(Ticket.code == code))


def test_editing_then_accepting_with_the_ticket_cleared_leaves_the_check_with_none(build, world):
    # Mutation: in `drafts.accept`, pass the draft's stored ticket id also for an edited text; this test fails.
    node = build.section("Synthetic drafts", "DFT").id
    code = build.ticket(kind="enhancement", title="Linked", node=node)
    build.drafts_on()
    (made,) = build.checks(node, "Linked", who=AGENT_KEY, related_ticket_code=code)
    data = _batch(node, 1).checks[0]
    with world() as ctx:
        workflows_checks.edit_and_accept_draft(ctx, made.draft_id, data)
        assert ctx.session.scalar(select(Check.related_ticket_id)) is None


def test_editing_then_accepting_can_name_a_related_ticket_by_its_code(build, world):
    # Mutation: in tickets.ids_by_code, return {}; the accept is refused with TICKET_NOT_FOUND and this fails.
    node, ids = _written(build)
    code = build.ticket(kind="enhancement", title="Linked", node=node)
    data = _batch(node, 1).checks[0].model_copy(update={"related_ticket_code": code})
    with world() as ctx:
        workflows_checks.edit_and_accept_draft(ctx, ids[0], data)
        assert ctx.session.scalar(select(Check.related_ticket_id)) == ctx.session.scalar(
            select(Ticket.id).where(Ticket.code == code))


def test_editing_then_accepting_writes_the_edited_text_and_place(build, world):
    node, ids = _written(build)
    moved = build.section("New place", "NEW").id
    build.node_active(node, False)
    data = _batch(moved, 1).checks[0].model_copy(update={"element": "Edited text"})
    with world() as ctx:
        out = workflows_checks.edit_and_accept_draft(ctx, ids[0], data)
        assert (out.checks[0].node_id, out.checks[0].code) == (moved, "NEW-001")
        assert ctx.session.scalar(select(CheckVersion.element)) == "Edited text"
    assert _left(world) == (2, 1)


@pytest.mark.parametrize("which", [pytest.param(0, id="its-own"), pytest.param(1, id="the-one-below")])
def test_a_draft_in_a_disabled_place_is_refused(build, world, which):
    # a node above it disabled refuses it as well as its own
    node, ids = _written(build)
    branch = build.branch(node, "Below").id
    (below,) = build.checks(branch, "Below it", who=AGENT_KEY)
    drafts_here = [ids[0], below.draft_id]
    build.node_active(node, False)
    with pytest.raises(DomainError) as error, world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=[drafts_here[which]]))
    assert error.value.code == "DRAFT_PLACE_OUT_OF_USE"
    build.node_active(node, True)
    with world() as ctx:
        assert len(workflows_checks.accept_drafts(ctx, DraftIds(ids=drafts_here)).checks) == 2


def test_a_list_stops_at_its_first_refusal(build, world):
    _, ids = _written(build)
    disabled = build.section("Disabled", "OFF").id
    (extra,) = build.checks(disabled, "Waiting", who=AGENT_KEY)
    build.node_active(disabled, False)
    with pytest.raises(DomainError) as error, world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=[*ids, extra.draft_id]))
    assert error.value.code == "DRAFT_PLACE_OUT_OF_USE"
    with world() as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(Check)) == 0
    assert _left(world) == (4, 2)


def test_a_drafts_inactive_language_is_refused(build, world):
    node = build.section("Synthetic drafts", "DFT").id
    language = build.product_language("Synthetic language")
    build.drafts_on()
    (made,) = build.checks(node, "Names a language", who=AGENT_KEY, languages="some", product_language_ids=[language])
    build.product_language_active(language, False)
    with pytest.raises(DomainError) as error, world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=[made.draft_id]))
    assert error.value.code == "PRODUCT_LANGUAGE_INACTIVE"


def test_an_edit_to_an_unknown_place_is_not_found(build, world):
    _, ids = _written(build, 1)
    with pytest.raises(DomainError) as error, world() as ctx:
        workflows_checks.edit_and_accept_draft(ctx, ids[0], _batch(9999999, 1).checks[0])
    assert error.value.code == "NODE_NOT_FOUND"


def test_rejecting_deletes_the_draft_and_its_empty_batch(build, world):
    _, ids = _written(build)
    with world() as ctx:
        commands_checks.reject_drafts(ctx, DraftIds(ids=ids[:2]))
    assert _left(world) == (1, 1)
    with world() as ctx:
        commands_checks.reject_drafts(ctx, DraftIds(ids=ids[2:]))
        assert ctx.session.scalar(select(func.count()).select_from(Check)) == 0
    assert _left(world) == (0, 0)


# What the owner does with a batch: each takes the drafts and the place they are in.
ACTS = [
    pytest.param(lambda ctx, node, ids: workflows_checks.accept_drafts(ctx, DraftIds(ids=ids)), id="accept"),
    pytest.param(lambda ctx, node, ids: commands_checks.reject_drafts(ctx, DraftIds(ids=ids)), id="reject"),
    pytest.param(lambda ctx, node, ids: workflows_checks.edit_and_accept_draft(ctx, ids[0], _batch(node, 1).checks[0]),
                 id="edit"),
    pytest.param(lambda ctx, node, ids: commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id),
                 id="review"),
]


@pytest.mark.parametrize("act", ACTS)
def test_another_humans_draft_is_not_found(build, world, act):
    node, ids = _written(build)
    build.person("other", "tester")
    with world("other") as ctx, pytest.raises(DomainError) as error:
        act(ctx, node, ids)
    assert error.value.code == "DRAFT_NOT_FOUND"
    assert _left(world) == (3, 1)


@pytest.mark.parametrize("act", ACTS)
def test_an_agent_cannot_accept_or_reject(build, world, act):
    node, ids = _written(build)
    with world(AGENT_KEY) as ctx, pytest.raises(DomainError) as error:
        act(ctx, node, ids)
    assert error.value.code == "AGENT_NOT_ALLOWED"


def test_an_accepted_draft_tells_the_places_holder(build, world):
    node, ids = _written(build)
    build.check(node)
    _holder_in_a_tree_round(build, node)
    build.account("b")
    build.account("owner")
    with world() as ctx:
        workflows_checks.accept_drafts(ctx, DraftIds(ids=ids))
    told = {who: [line.facts.checks for line in commands_views.my_notifications(proven(who)).notifications
                  if line.kind == "checks_joined"] for who in ("b", "owner")}
    assert told == {"b": [3], "owner": []}


def test_accepting_into_anothers_part_answers_joined(build, world):
    node, ids = _written(build)
    build.check(node)
    rnd = _holder_in_a_tree_round(build, node)
    with world() as ctx:
        assert workflows_checks.accept_drafts(ctx, DraftIds(ids=ids)).joined == [JoinedRound(round=rnd.number, checks=3)]
    assert [(row.id, row.counts.total) for row in read_rounds(world)] == [(rnd.id, 4)]


def test_my_tasks_answers_the_waiting_batches_newest_first(build, world):
    node, first = _written(build, 3)
    build.checks(node, *_elements(2), who=AGENT_KEY)
    build.account("owner")
    lines = commands_views.my_tasks(proven("owner")).projects[0].drafts
    assert [line.drafts for line in lines] == [2, 3]
    assert (lines[1].batch_id, lines[0].node_id) == (_batch_of(world, first[0]), node)


def test_the_projects_count_adds_the_drafts(build, world):
    node, _ = _written(build, 3)
    build.checks(node, *_elements(2), who=AGENT_KEY)
    build.account("owner")
    assert [(p.slug, p.waiting) for p in commands_views.my_projects(proven("owner")).projects] == [("alpha", 5)]


def test_the_review_reads_the_batch_the_place_and_the_rounds(build, world):
    node, ids = _written(build)
    build.check(node)
    other = build.section("Other scope", "OTH").id
    build.check(other)
    tree = _holder_in_a_tree_round(build, node)
    picked = build.round(build="picked", scope=RoundScopeIn(kind="list", check_codes=["DFT-001"]))
    build.round(build="missed", scope=RoundScopeIn(kind="nodes", node_ids=[other]))
    with world() as ctx:
        out = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id)
    assert (out.batch.node_id, out.batch.left, out.next_code) == (node, 3, "DFT-002")
    assert [d.id for d in out.drafts] == ids
    assert [c.code for c in out.checks] == ["DFT-001"]
    assert [(r.id, r.joins, r.holder_name, r.held_by_me) for r in out.rounds] == [
        (tree.id, True, "Holder B", False), (picked.id, False, None, False)]


def test_a_round_a_check_joins_comes_before_a_lower_hand_picked_round(build, world):
    node, ids = _written(build)
    build.check(node)
    picked = build.round(build="picked", scope=RoundScopeIn(kind="list", check_codes=["DFT-001"]))
    tree = build.round(build="whole")
    assert picked.number < tree.number
    with world() as ctx:
        out = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id)
    assert [r.id for r in out.rounds] == [tree.id, picked.id]


def test_the_review_names_the_next_batch_of_another_project(build, world):
    _, ids = _written(build)
    other = build.project("next-project", "Next project")
    other.waiting_drafts(other.section("Next place", "NXT").id)
    with world() as ctx:
        out = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id)
    assert (out.next_batch.slug, out.next_batch.project_name, out.next_batch.place) \
        == ("next-project", "Next project", "Next place")


def test_the_next_batch_is_gone_once_the_person_leaves_its_project(build, world):
    # Leaving deletes the person's agents' drafts there, so no batch is left to name (`draft_cleanup.on_membership_changed`).
    _, ids = _written(build)
    other = build.project("next-project", "Next project")
    other.waiting_drafts(other.section("Next place", "NXT").id)
    other.person("second-owner", "owner")
    batch = _batch_of(world, ids[0])
    with world() as ctx:
        assert commands_views.draft_review(ctx, batch).next_batch.slug == "next-project"  # the positive twin
    with in_project("next-project", proven("owner")) as ctx:
        workflows_members.leave_project(ctx)
    with world() as ctx:
        assert commands_views.draft_review(ctx, batch).next_batch is None


def test_the_review_says_when_the_place_is_held_by_the_reader(build, world):
    node, ids = _written(build)
    build.check(node)
    rnd = build.round()
    build.assign(rnd.id, person_id("owner"), node=node)
    with world() as ctx:
        line = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id).rounds[0]
    assert line.held_by_me is True


def test_the_review_counts_a_rounds_chosen_places(build, world):
    node, ids = _written(build)
    other = build.section("Second chosen", "SEC").id
    tree = build.round()
    nodes = build.round(build="chosen", scope=RoundScopeIn(kind="nodes", node_ids=[node, other]))
    with world() as ctx:
        review = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id)
    assert {r.id: r.chosen for r in review.rounds} == {tree.id: 0, nodes.id: 2}


def test_the_review_lists_only_the_places_active_checks(build, world):
    node, ids = _written(build)
    build.check(node)
    build.check(node)
    build.check_active("DFT-001", False)
    with world() as ctx:
        out = commands_views.draft_review(ctx, ctx.session.get(DraftCheck, ids[0]).batch_id)
    assert [c.code for c in out.checks] == ["DFT-002"]


@pytest.mark.parametrize("scope, expected", [
    pytest.param(RoundScopeIn(), True, id="tree"),
    pytest.param(lambda node: RoundScopeIn(kind="nodes", node_ids=[node]), True, id="nodes"),
    pytest.param(lambda node: RoundScopeIn(kind="list", check_codes=["SCP-001"]), False, id="list"),
])
def test_place_in_scope_says_whether_a_place_is_in_the_rounds_scope(build, world, scope, expected):
    # Mutation: `place_in_scope` true for "list" fails on `expected`.
    node = build.section("Scoped place", "SCP", checks=("In",)).id
    other = build.section("Outside place", "OUT", checks=("Out",)).id
    rnd = build.round(scope=scope(node) if callable(scope) else scope)
    with world() as ctx:
        def place(node_id):
            return ctx.session.scalar(select(progress.place_in_scope(rnd.id, rnd.scope, ctx.session.get(Node, node_id).path)))

        assert (place(node), place(other)) == (expected, scope == RoundScopeIn())


@pytest.mark.parametrize("scope", [
    pytest.param(RoundScopeIn(), id="tree"),
    pytest.param(lambda node: RoundScopeIn(kind="nodes", node_ids=[node]), id="nodes"),
])
def test_place_in_scope_agrees_with_scope_of(build, world, scope):
    # A hand-picked round holds its checks and takes no new one, so the two differ there alone: it is no case here.
    # Mutation: `_scope_of` false for "tree" fails on the comparison.
    node = build.section("Scoped place", "SCP", checks=("In",)).id
    other = build.section("Outside place", "OUT", checks=("Out",)).id
    rnd = build.round(scope=scope(node) if callable(scope) else scope)
    with world() as ctx:
        def place(node_id):
            return ctx.session.scalar(select(progress.place_in_scope(rnd.id, rnd.scope, ctx.session.get(Node, node_id).path)))

        def check(code):
            return ctx.session.scalar(select(progress._scope_of(rnd.id, rnd.scope)).select_from(Check).where(Check.code == code))

        assert (place(node), place(other)) == (check("SCP-001"), check("OUT-001"))


def test_place_holder_agrees_with_held(build, world):
    node = build.section("Held place", "HLD", checks=("Held",)).id
    build.person("b", "tester", name="Holder B")

    def agrees(ctx, rnd, expected):
        held = holders.held([rnd.id], node_ids=[node])
        assert holders.place_holder(ctx.session, [rnd.id], ctx.session.get(Node, node))[rnd.id] == expected
        assert ctx.session.scalar(select(held.c.holder_id)) == expected

    rnd = build.round()
    with world() as ctx:
        agrees(ctx, rnd, None)
    build.assign(rnd.id, person_id("b"), node=node)
    with world() as ctx:
        agrees(ctx, rnd, person_id("b"))
    build.give_back(rnd.id, node=node, reason="Synthetic return", who="b")
    with world() as ctx:
        agrees(ctx, rnd, None)


def test_the_review_reads_a_fixed_number_of_queries(build, world, count_queries):
    node, ids = _written(build, 10)
    batch = _batch_of(world, ids[0])
    with count_queries(build.slug) as few, world() as ctx:
        assert len(commands_views.draft_review(ctx, batch).drafts) == 10
    more = build.checks(node, *_elements(100), who=AGENT_KEY)[0].draft_id
    batch = _batch_of(world, more)
    with count_queries(build.slug) as many, world() as ctx:
        assert len(commands_views.draft_review(ctx, batch).drafts) == 100
    assert len(few) > 0 and len(few) == len(many)


def _counted_acts(build, world, count_queries, act):
    """Return the statements of one act on 10 drafts and on 100, with a running round so the balances are written."""
    node, ten = _written(build, 10)
    build.check(node)
    build.round()
    hundred = [d.draft_id for d in build.checks(node, *_elements(100), who=AGENT_KEY)]
    with count_queries(build.slug) as few, world() as ctx:
        act(ctx, DraftIds(ids=ten))
    with count_queries(build.slug) as many, world() as ctx:
        act(ctx, DraftIds(ids=hundred))
    return few, many


def test_accepting_sends_the_same_queries_for_10_and_100_drafts(build, world, count_queries):
    # Mutation: in `accept`, call `create_many` once a draft; 243 and 2313 statements in the refused build.
    few, many = _counted_acts(build, world, count_queries, workflows_checks.accept_drafts)
    assert len(few) > 0 and len(few) == len(many), (len(few), len(many))


def test_rejecting_sends_the_same_queries_for_10_and_100_drafts(build, world, count_queries):
    few, many = _counted_acts(build, world, count_queries, commands_checks.reject_drafts)
    assert len(few) > 0 and len(few) == len(many), (len(few), len(many))


def test_creating_many_checks_sends_the_same_queries_for_10_and_100(build, world, count_queries):
    node = build.section("Bulk place", "BLK").id
    build.check(node)
    build.round()
    with count_queries(build.slug) as few, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, _batch(node, 10))
    with count_queries(build.slug) as many, world(AGENT_KEY) as ctx:
        workflows_checks.create_checks(ctx, _batch(node, 100))
    assert len(few) > 0 and len(few) == len(many), (len(few), len(many))


def test_create_many_of_one_writes_what_create_check_wrote(build, world):
    node = build.section("One place", "ONE").id
    language = build.product_language("Synthetic language")
    data = CheckCreate(node_id=node, element="  Trimmed  ", check_type="boundary", languages="some",
                       product_language_ids=[language], steps=[StepIn(action="  Open  ", expected="  Visible  ")])
    with world() as ctx:
        check = checks_engine.create_check(ctx.session, ctx.person, data)
        assert (check.code, check.sort_order, check.current_version, check.languages) == ("ONE-001", 1, 1, "some")
        version = ctx.session.scalar(select(CheckVersion).where(CheckVersion.check_id == check.id))
        assert (version.element, version.created_by) == ("Trimmed", ctx.person.id)
        step = ctx.session.scalar(select(Step).where(Step.check_version_id == version.id))
        assert (step.step_no, step.action, step.expected) == (1, "Open", "Visible")
        assert list(ctx.session.scalars(select(CheckLanguage.product_language_id)
                                        .where(CheckLanguage.check_id == check.id))) == [language]
        kind, done_by = ctx.session.execute(select(CheckEvent.kind, CheckEvent.done_by)
                                          .where(CheckEvent.check_id == check.id)).one()
        assert (kind, done_by) == ("created", ctx.person.id)
        assert ctx.session.scalar(select(func.count()).select_from(CheckState)
                                  .where(CheckState.check_id == check.id)) == 0


def test_take_many_gives_the_numbers_take_would_give(build, world):
    with world() as ctx:
        assert counters.take_many(ctx.session, {"check:AAA": 3}) == {"check:AAA": 3}
        assert counters.take_many(ctx.session, {"check:AAA": 2, "check:BBB": 1}) == {"check:AAA": 5, "check:BBB": 1}
        assert counters.take(ctx.session, "check:AAA") == 6
