"""What the lifecycle table says by itself: its verdicts, the lines its rows owe, the acts of the work, the wire shape it
builds, its locks, and the fields a row sets itself."""
import pytest

from app.tickets import transitions
from app.tickets.transitions import TicketField, Transition
from app.tickets.shapes import TicketAction, ticket_action_shape
from app.tickets import lifecycle, work_lines, ticket_lines


def test_the_verdicts_are_the_lifecycles():
    assert transitions.VERDICTS_HELD == ("fixed", "done")
    assert transitions.VERDICTS_BACK == ("not_fixed", "not_done")


# Every line a row of the lifecycle owes has its writer, each name in one of the two tables, and no writer is idle.
# Mutation: in transitions.TRANSITIONS, give "close" `line="closd"`; this goes red on the first assert.
def test_every_line_a_row_owes_has_its_writer():
    pools_lines, conversation_lines = set(work_lines.ROW_LINES), set(ticket_lines.ROW_LINES)
    owed = {row.line for row in transitions.TRANSITIONS.values() if row.line is not None}
    assert owed <= pools_lines | conversation_lines
    assert not pools_lines & conversation_lines
    assert pools_lines | conversation_lines == owed


# The acts of the work: an away person who takes one is back. A comment, an information
# request, the priority and the severity are not. tests/commands/test_pools.py proves one row's effect; this holds
# every row's flag.
# Mutation: in transitions.TRANSITIONS, drop `not_done`'s `work=True`; this goes red.
def test_the_acts_of_the_work_are_the_rows_that_say_so():
    assert sorted(name for name, row in transitions.TRANSITIONS.items() if row.work) == [
        "done", "fixed", "give_back", "not_done", "not_fixed", "ready_for_retest", "start_fix", "take"]


def test_two_rows_that_declare_one_field_differently_build_no_shape():
    # the wire would have to choose one of the two limits; the build refuses instead
    wider = Transition("parked", "park", ("new",), "deferred", carries=(TicketField("body", 9000),))
    with pytest.raises(ValueError, match="body"):
        ticket_action_shape({**transitions.TRANSITIONS, "park": wider})


def test_every_lock_a_row_names_has_an_answer_and_every_answer_a_name():
    named = {name for row in transitions.TRANSITIONS.values() for name in row.locks}
    assert named, "no row names a lock: the guard read nothing"
    assert named <= set(transitions.LOCKS)
    assert set(lifecycle._LOCKS) == set(transitions.LOCKS)


def test_a_field_the_row_sets_itself_is_not_on_the_wire():
    assert "commit_ref" in TicketAction.model_fields, "the guard did not read the action's shape"
    assert "ready_by_id" not in TicketAction.model_fields
