"""Ticket kinds (bug / enhancement / feature): the kind is fixed and numbers with its own prefix, a manual ticket may
have no section, every kind carries a severity and is born with the priority it gives, the owner alone changes the
priority after, only an enhancement or a feature can be deferred, a ticket may grow out of any other kind, and the list
sorts by priority with the tab counters in the same response."""
import pytest

from tests.commands.conftest import read_board, read_lookups, read_round_page, read_ticket, read_tickets, refused
from app.views import commands as commands_views


def _node(world, node_id):
    """Return the section's page as the owner reads it."""
    with world("owner") as ctx:
        return commands_views.node_page(ctx, node_id)


def _six_tickets(build, node):
    """Open three enhancements of three severities, a fourth closed, a feature and a bug."""
    for title, severity in (("لاحقاً", "minor"), ("عاجل", "blocker"), ("قريب", "major")):
        build.ticket(kind="enhancement", title=title, node=node, severity=severity)
    build.ticket(kind="enhancement", title="عاجل مغلق", node=node, severity="blocker")
    build.act("ENH-004", "close", who="owner", close_reason="done")
    build.ticket(kind="feature", node=node, severity="blocker")
    build.ticket(node=node)


def _three_kinds(build, node):
    """Open an urgent enhancement, an urgent feature and a bug that is closed."""
    build.ticket(kind="enhancement", title="عاجل", node=node, severity="blocker")
    build.ticket(kind="feature", node=node, severity="blocker")
    build.act(build.ticket(node=node), "close", who="owner", close_reason="fixed")


@pytest.mark.parametrize("kind", ["bug", "enhancement", "feature"])
def test_a_manual_ticket_may_have_no_section(build, world, kind):
    code = build.ticket(kind=kind)
    page = read_ticket(world, code)
    assert page.node_id is None and page.crumbs == []


def test_a_check_ticket_takes_the_checks_section(build, world, items_section):
    screen = build.branch(items_section.id, "قائمة الأصناف")
    build.check(screen.id)
    assert refused(build.ticket, check="ITM-001", node=items_section.id).code == "TICKET_NODE_WITH_CHECK"
    ticket = read_ticket(world, build.ticket(check="ITM-001"))
    assert ticket.node_id == screen.id and [c.title for c in ticket.crumbs] == ["الأصناف", "قائمة الأصناف"]


def test_a_ticket_with_no_section_counts_in_no_section(build, world, items_section):
    build.ticket(node=items_section.id)
    build.ticket()
    page = _node(world, items_section.id)
    assert [t.code for t in page.tickets] == ["BUG-001"]
    assert page.counts.open_tickets == 1
    # the board holds both; the map counts the section's own bug alone
    assert {card.code for card in read_board(world).cards} == {"BUG-001", "BUG-002"}
    on_map = {s.id: s for s in read_round_page(world).sections}[items_section.id]
    assert on_map.open_bugs == 1


def test_unknown_section_is_rejected(build):
    assert refused(build.ticket, kind="enhancement", node=999).code == "NODE_NOT_FOUND"


def test_every_kind_takes_a_severity(build, items_section):
    assert refused(build.ticket, kind="feature", node=items_section.id,
                   severity=None).code == "TICKET_SEVERITY_REQUIRED"
    # the twin: the same feature with its severity opens
    assert build.ticket(kind="feature", node=items_section.id, severity="minor") == "FEA-001"


def test_every_kind_is_born_with_the_priority_its_severity_gives(build, world, items_section):
    born = {kind: read_ticket(world, build.ticket(kind=kind, node=items_section.id, severity=severity)).priority
            for kind, severity in (("bug", "blocker"), ("enhancement", "major"), ("feature", "minor"))}
    assert born == {"bug": "urgent", "enhancement": "soon", "feature": "later"}
    # the kind never enters it: an enhancement that stops the work is born urgent, as a bug is
    enhancement = build.ticket(kind="enhancement", node=items_section.id, severity="blocker")
    assert read_ticket(world, enhancement).priority == "urgent"


def test_a_later_severity_change_keeps_the_priority(build, world, items_section):
    # every kind's severity is changed after, and a later change of it does not move the priority
    feature = build.ticket(kind="feature", node=items_section.id, severity="minor")
    assert "set_severity" in read_ticket(world, feature).allowed_actions
    after = build.act(feature, "set_severity", who="owner", severity="blocker")
    assert (after.severity, after.priority) == ("blocker", "later")


def test_priority_is_the_owners_alone_after_the_opening(build, world, items_section):
    build.person("tester", "tester")
    ticket = build.ticket(kind="feature", node=items_section.id, who="tester", severity="minor")
    assert read_ticket(world, ticket).priority == "later"
    assert refused(build.act, ticket, "set_priority", who="tester", priority="soon").code == "PERMISSION_DENIED"
    after = build.act(ticket, "set_priority", who="owner", priority="urgent")
    assert after.priority == "urgent"
    last = read_ticket(world, ticket).events[-1]
    assert (last.event_type, last.body) == ("priority_changed", "later → urgent")


def test_an_unknown_priority_is_refused(build, items_section):
    ticket = build.ticket(kind="feature", node=items_section.id)
    assert refused(build.act, ticket, "set_priority", who="owner", priority="someday").code == "PRIORITY_UNKNOWN"
    # the twin: a known priority is set
    assert build.act(ticket, "set_priority", who="owner", priority="urgent").priority == "urgent"


def test_only_an_enhancement_or_a_feature_can_be_deferred(build, world, items_section):
    bug = build.ticket(node=items_section.id)
    assert "defer" not in read_ticket(world, bug).allowed_actions
    assert refused(build.act, bug, "defer", who="owner", body="لاحقاً").code == "TICKET_ACTION_KIND"

    feature = build.ticket(kind="feature", node=items_section.id)
    assert "defer" in read_ticket(world, feature).allowed_actions
    deferred = build.act(feature, "defer", who="owner", body="بعد الإطلاق")
    assert deferred.status == "deferred" and deferred.ball.model_dump() == {"people": [], "owners": False}


def test_only_the_owner_defers(build, items_section):
    build.person("tester", "tester")
    feature = build.ticket(kind="feature", node=items_section.id)
    assert refused(build.act, feature, "defer", who="dev", body="x").code == "PERMISSION_DENIED"
    assert refused(build.act, feature, "defer", who="tester", body="x").code == "PERMISSION_DENIED"
    assert build.act(feature, "defer", who="owner", body="x").status == "deferred"  # the twin: the owner defers


def test_a_deferral_needs_its_reason(build, items_section):
    feature = build.ticket(kind="feature", node=items_section.id)
    assert refused(build.act, feature, "defer", who="owner").code == "TICKET_BODY_REQUIRED"
    assert build.act(feature, "defer", who="owner", body="x").status == "deferred"  # the twin: with its reason


def test_a_deferred_ticket_is_not_open(build, world, items_section):
    feature = build.ticket(kind="feature", node=items_section.id)
    build.act(feature, "defer", who="owner", body="بعد الإطلاق")
    assert read_tickets(world, kind="feature").rows == []  # deferred is not open


def test_a_deferred_ticket_is_reopened_or_closed(build, items_section):
    feature = build.ticket(kind="feature", node=items_section.id)
    build.act(feature, "defer", who="owner", body="بعد الإطلاق")
    assert build.act(feature, "reopen", who="owner", body="عاد مهماً").status == "reopened"
    build.act(feature, "defer", who="owner", body="مرة ثانية")
    assert build.act(feature, "close", who="owner", close_reason="wont_do").status == "closed"


def test_lineage_spans_kinds_from_root_to_parent(build, world, items_section):
    fea = build.ticket(kind="feature", node=items_section.id)
    chg = build.ticket(kind="enhancement", node=items_section.id, parent_code=fea)
    bug = build.ticket(node=items_section.id, parent_code=chg)
    grown = build.ticket(kind="feature", node=items_section.id, parent_code=bug)

    detail = read_ticket(world, grown)
    assert [(a.code, a.kind, a.parent_code) for a in detail.ancestors] == [
        ("FEA-001", "feature", None), ("ENH-001", "enhancement", "FEA-001"), ("BUG-001", "bug", "ENH-001")]
    assert read_ticket(world, "FEA-001").ancestors == []
    assert [(c.code, c.kind) for c in read_ticket(world, "ENH-001").children] == [("BUG-001", "bug")]


def test_a_bug_under_an_enhancement_sits_at_the_top_of_the_bug_tab(build, world, items_section):
    fea = build.ticket(kind="feature", node=items_section.id)
    chg = build.ticket(kind="enhancement", node=items_section.id, parent_code=fea)
    build.ticket(node=items_section.id, parent_code=chg)
    # in the bug tab, a bug whose parent is an enhancement sits at the top level and names its parent's kind
    row = read_tickets(world).rows[0]
    assert (row.code, row.depth, row.parent_code, row.parent_kind) == ("BUG-001", 0, "ENH-001", "enhancement")


def test_list_sorts_open_by_priority_then_age(build, world, items_section):
    _six_tickets(build, items_section.id)
    data = read_tickets(world, kind="enhancement", status="all")
    assert [r.title for r in data.rows] == ["عاجل", "قريب", "لاحقاً", "عاجل مغلق"]


def test_list_carries_the_tab_counters(build, world, items_section):
    _six_tickets(build, items_section.id)
    data = read_tickets(world, kind="enhancement", status="all")
    assert {k: v.model_dump() for k, v in data.kind_counts.items()} == {
        "bug": {"open": 1, "urgent": 0}, "enhancement": {"open": 3, "urgent": 1}, "feature": {"open": 1, "urgent": 1}}
    assert data.open_count == 3 and data.total == 4


def test_the_list_filters_by_priority(build, world, items_section):
    _six_tickets(build, items_section.id)
    assert [r.title for r in read_tickets(world, kind="enhancement", priority="urgent").rows] == ["عاجل"]


def test_section_page_shows_manual_tickets_and_the_tree_counts_only_bugs(build, world, items_section):
    build.ticket(node=items_section.id)
    build.ticket(kind="feature", node=items_section.id)
    page = _node(world, items_section.id)
    assert [i.code for i in page.tickets] == ["BUG-001", "FEA-001"]
    assert page.counts.open_tickets == 1


def test_the_round_page_counts_the_severities_of_every_kind(build, world, items_section):
    build.ticket(node=items_section.id)
    build.ticket(kind="feature", node=items_section.id)
    # the round's page counts the severities of every open ticket, whatever its kind
    assert read_round_page(world).open_by_severity == {"major": 2}


def test_bootstrap_carries_kinds_with_prefixes_and_priorities(world):
    lookups = read_lookups(world)
    assert [(k.code, k.prefix) for k in lookups.ticket_kinds] == [
        ("bug", "BUG"), ("enhancement", "ENH"), ("feature", "FEA")]
    assert [p.code for p in lookups.priorities] == ["urgent", "soon", "later"]
    assert "deferred" in [s.code for s in lookups.ticket_statuses]


def test_section_page_counts_each_kind(build, world, items_section):
    _three_kinds(build, items_section.id)
    page = _node(world, items_section.id)
    assert {k: v.model_dump() for k, v in page.ticket_counts.items()} == {
        "bug": {"open": 0, "urgent": 0}, "enhancement": {"open": 1, "urgent": 1}, "feature": {"open": 1, "urgent": 1}}


def test_section_page_sorts_its_tickets_like_the_ticket_list(build, world, items_section):
    _three_kinds(build, items_section.id)
    page = _node(world, items_section.id)
    assert [i.title for i in page.tickets if i.kind == "enhancement"] == ["عاجل"]


def test_an_ticket_nests_only_under_a_parent_of_its_own_kind(build, world, items_section):
    bug = build.ticket(node=items_section.id)
    build.ticket(title="ابن خلل", node=items_section.id, parent_code=bug)
    build.ticket(kind="enhancement", title="تعديل من خلل", node=items_section.id, parent_code=bug)
    rows = {r.title: r for r in _node(world, items_section.id).tickets}
    assert rows["ابن خلل"].depth == 1
    assert (rows["تعديل من خلل"].depth, rows["تعديل من خلل"].parent_code) == (0, bug)


def test_a_note_that_opens_a_ticket_names_its_severity(build, items_section):
    build.check(items_section.id)  # ITM-001
    rnd = build.round()
    # a note that opens a ticket names its severity, as a fail does; without it the server says so by its own code
    assert refused(build.result, rnd.id, "ITM-001", "note", note="ينقصه زر", ticket_kind="enhancement",
                   severity=None).code == "RESULT_SEVERITY_REQUIRED"
    # the twin: an enhancement opens, with its own prefix
    saved = build.result(rnd.id, "ITM-001", "note", note="ينقصه زر", ticket_kind="enhancement", severity="minor")
    assert [c.code for c in saved.ticket_changes] == ["ENH-001"]
