"""What the tickets compute from values alone: the lanes' order and a list of steps in each language."""
from app.infrastructure import catalog
from app.tickets import tickets


def test_every_ticket_status_has_a_place_among_the_lanes():
    assert sorted(tickets._LANE_ORDER) == sorted(code for code, *_ in catalog.TICKET_STATUSES)


def test_a_list_of_steps_reads_as_each_language_says_it():
    assert [tickets.step_list(s, "en") for s in ([3], [3, 5], [3, 5, 7])] == ["3", "3 and 5", "3, 5 and 7"]
    assert [tickets.step_list(s, "ar") for s in ([3], [3, 5], [3, 5, 7])] == ["3", "3 و5", "3 و5 و7"]
