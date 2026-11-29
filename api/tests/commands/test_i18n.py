"""The words the commands carry in both languages: the lookups travel with both labels, and the texts the server writes
into project data follow the language of the person who acts."""
import re

import pytest

from app.tickets import commands as commands_tickets
from app.workflows import record_result as workflows_record_result
from app.rounds.shapes import ResultIn, StepResultIn
from app.tickets.shapes import TicketAction
from app.checks.shapes import StepIn
from tests.build import CHECK_ELEMENT
from tests.commands.conftest import read_lookups, read_ticket

ARABIC = re.compile("[؀-ۿ]")
LOOKUP_TABLES = ("check_types", "results", "severities", "ticket_statuses", "ticket_kinds", "priorities",
                 "close_reasons")


@pytest.mark.parametrize("table", LOOKUP_TABLES)
def test_bootstrap_carries_both_labels_for_every_lookup_value(world, table):
    rows = getattr(read_lookups(world), table)
    assert rows, table
    assert [row.code for row in rows if not row.label_en or ARABIC.search(row.label_en)] == []
    assert [row.code for row in rows if not ARABIC.search(row.label_ar)] == []


def test_the_status_awaiting_retest_reads_awaiting_your_retest(world):
    assert {r.code: r.label_en for r in read_lookups(world).ticket_statuses}["awaiting_retest"] == "Awaiting your retest"


def test_a_close_reason_is_written_into_the_timeline_in_the_language_of_who_did_it(world, build):
    bug = build.ticket(node=build.section().id)
    with world("owner", lang="ar") as ctx:
        commands_tickets.act_on_ticket(ctx, bug, TicketAction(action="close", close_reason="cannot_reproduce",
                                                              resolution="note"))
    assert read_ticket(world, bug).events[-1].body == "لا يتكرر\nnote"


def test_a_scenario_tickets_title_names_its_step_in_the_language_of_who_did_it(world, build):
    build.check(build.section().id, CHECK_ELEMENT, check_kind="scenario", check_type="scenario",
                steps=[StepIn(action="a", expected="b")] * 2)
    rnd = build.round()
    build.take(rnd.id, "USR-001")
    steps = [StepResultIn(step_no=1, result="pass"), StepResultIn(step_no=2, result="fail", severity="major")]
    with world("owner", lang="ar") as ctx:
        workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="fail", severity="major", steps=steps))
    assert read_ticket(world, "BUG-001").title == f"USR-001 · {CHECK_ELEMENT} — الخطوة 2"
