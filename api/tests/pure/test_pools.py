"""The pools' rules computed from values: the locks, a pools line's facts, and My tasks' lanes."""
import json
from types import SimpleNamespace
from typing import get_args

import pytest
from pydantic import ValidationError

from app.infrastructure import catalog, permissions
from app.views.shapes import TaskLane
from app.infrastructure import bell
from app.rounds import parts
from app.views.my_tasks import _lane
from app.rounds.parts import blocked_ball, check_ball, unclear_ball
from app.tickets.ball import ticket_ball
from app.projects.team import Ball, Team


# The locks' keys copy the check's actions by hand, so a rule said once needs this to hold the copy. Mutation: add a
# key to `parts.CHECK_LOCKS`; this test fails, though every page read still passes.
def test_every_check_action_has_one_lock():
    assert list(parts.CHECK_LOCKS) == list(permissions.CHECK_ACTIONS)


# A pools line's facts are the bell's type at the write, so a value the type does not name fails the act that
# writes the line, not its reader's bell. Mutation: delete `NotificationFacts(**facts)` from
# `bell.detail`; the first `pytest.raises` fails.
def test_a_pools_line_refuses_a_fact_its_type_does_not_name():
    with pytest.raises(ValidationError):
        bell.detail(code="BUG-001", why="moved")
    with pytest.raises(ValidationError):
        bell.detail(code="BUG-001", colour="red")
    assert json.loads(bell.detail(code="BUG-001", why="reopened")) == {"code": "BUG-001", "why": "reopened"}


# A line's `detail` holds 300 characters, so a long place is cut and ends with "…", and the JSON stays valid even when
# every character of the place is escaped. Mutation: return `json.dumps(facts)` from `bell.detail` with no cut;
# this test fails on the length.
def test_a_long_quoted_place_is_cut_to_the_column_and_stays_valid_json():
    detail = bell.detail(checks=100, place='"' * 120, node_id=12345678, batch_id=12345678)
    facts = json.loads(detail)
    assert (facts["checks"], facts["batch_id"], facts["node_id"]) == (100, 12345678, 12345678)
    assert facts["place"].endswith("…")
    assert len(detail) <= 300


def test_the_lane_rule_covers_every_row_and_why():
    # Line by line: a status or a why the table forgot leaves a row in the wrong lane
    assert [_lane("unclear", why) for why in ("queue", "owners")] == ["answer", "answer"]
    assert [_lane("blocked", why) for why in ("assign", "owners")] == ["assign", "assign"]
    assert [_lane("section", why) for why in ("queue", "assign", "owners")] == ["check", "assign", "assign"]
    assert [_lane("retest", why) for why in ("queue", "owners")] == ["verdict", "assign"]
    assert {"fix", "assign", "answer"} <= set(get_args(TaskLane))
    assert sorted({status for status, _why, _lane_ in _TICKET_LANES}) == sorted(catalog.OPEN_STATUSES)


# Each open status, by whose turn it is: a status fixed by work goes to the fix's lane; one waiting on an answer or a
# retest goes to the answer's.
_TICKET_LANES = [("new", "queue", "fix"), ("new", "assign", "assign"), ("new", "owners", "assign"),
                 ("in_progress", "queue", "fix"), ("in_progress", "assign", "assign"),
                 ("in_progress", "owners", "assign"),
                 ("reopened", "queue", "fix"), ("reopened", "assign", "assign"), ("reopened", "owners", "assign"),
                 ("needs_info", "queue", "answer"), ("needs_info", "assign", "answer"),
                 ("needs_info", "owners", "answer"),
                 ("awaiting_retest", "queue", "answer"), ("awaiting_retest", "assign", "answer"),
                 ("awaiting_retest", "owners", "answer")]


@pytest.mark.parametrize(("status", "why", "lane"), _TICKET_LANES)
def test_a_tickets_lane_follows_its_status_and_why(status, why, lane):
    assert _lane("ticket", why, status) == lane


@pytest.mark.parametrize(("status", "why"), [(status, why) for status, why, _lane_ in _TICKET_LANES])
def test_a_ticket_that_waits_an_answer_is_in_the_answer_lane(status, why):
    assert _lane("ticket", why, status, waits_answer=True) == "answer"


# The ball's rule: a ticket's columns and a project's team in, whose turn out.
OPENER, DEV, OTHER_TESTER, OWNER = 1, 2, 3, 4
TEAM = Team(members=frozenset({OPENER, DEV, OTHER_TESTER, OWNER}), owners=frozenset({OWNER}),
            testers=frozenset({OPENER, OTHER_TESTER}), away=frozenset())


def _ticket(status, assignee=None, answer=None, asked=()):
    return SimpleNamespace(status=status, assignee_id=assignee, answer_assignee_id=answer, asked_ids=list(asked))


def _away(*ids):
    return Team(TEAM.members, TEAM.owners, TEAM.testers, frozenset(ids))


@pytest.mark.parametrize(("ticket", "team", "ball"), [
    (_ticket("new"), TEAM, Ball(frozenset({OPENER}), False)),
    (_ticket("new"), _away(OPENER), Ball(frozenset(), True)),
    (_ticket("in_progress", DEV), TEAM, Ball(frozenset({DEV}), False)),
    (_ticket("in_progress", DEV), _away(DEV), Ball(frozenset({OPENER}), True)),
    (_ticket("in_progress", DEV), _away(DEV, OPENER), Ball(frozenset(), True)),
    (_ticket("reopened"), TEAM, Ball(frozenset({OPENER}), False)),
    (_ticket("needs_info", DEV), TEAM, Ball(frozenset({OPENER}), False)),
    (_ticket("needs_info", DEV, OTHER_TESTER), TEAM, Ball(frozenset({OTHER_TESTER}), False)),
    (_ticket("needs_info", DEV), _away(OPENER), Ball(frozenset(), True)),
    # a question's members mentioned hold it beside its holder; one away is skipped
    (_ticket("needs_info", DEV, asked=(OWNER,)), TEAM, Ball(frozenset({OPENER, OWNER}), False)),
    (_ticket("needs_info", DEV, asked=(OWNER,)), _away(OPENER), Ball(frozenset({OWNER}), False)),
    (_ticket("needs_info", DEV, asked=(OWNER,)), _away(OWNER), Ball(frozenset({OPENER}), False)),
    (_ticket("awaiting_retest", DEV), TEAM, Ball(frozenset({OPENER}), False)),
    (_ticket("awaiting_retest", DEV, OTHER_TESTER), _away(OTHER_TESTER), Ball(frozenset(), True)),
    (_ticket("closed"), TEAM, Ball(frozenset(), False)),
    (_ticket("deferred"), TEAM, Ball(frozenset(), False)),
])
def test_the_ball_follows_the_pools_rule(ticket, team, ball):
    assert ticket_ball(ticket, OPENER, team) == ball


def test_a_retest_whose_pool_owner_is_no_tester_is_the_owners():
    no_tester = Team(TEAM.members, TEAM.owners, frozenset({OTHER_TESTER}), frozenset())
    assert ticket_ball(_ticket("awaiting_retest", DEV), OPENER, no_tester) == Ball(frozenset(), True)


def test_an_owner_sees_what_waits_on_the_owners():
    ball = Ball(frozenset(), True)
    assert (ball.waits_for(OWNER, TEAM), ball.waits_for(DEV, TEAM)) == (True, False)


def test_an_unclear_check_waits_for_the_owners_its_starter_and_its_writer_while_members():
    assert unclear_ball(OPENER, DEV, TEAM) == Ball(frozenset({OPENER, DEV}), True)
    left = Team(frozenset({OPENER, OTHER_TESTER, OWNER}), TEAM.owners, TEAM.testers, frozenset())
    assert unclear_ball(OPENER, DEV, left) == Ball(frozenset({OPENER}), True)  # the writer has left
    assert unclear_ball(OPENER, DEV, _away(OPENER, DEV)) == Ball(frozenset({OPENER, DEV}), True)  # away: still theirs


STARTER, HOLDER = OPENER, OTHER_TESTER


@pytest.mark.parametrize(("holder", "team", "ball"), [
    (HOLDER, TEAM, Ball(frozenset({HOLDER}), False)),
    (HOLDER, _away(HOLDER), Ball(frozenset({STARTER}), True)),
    (HOLDER, _away(HOLDER, STARTER), Ball(frozenset(), True)),
    (None, TEAM, Ball(frozenset({STARTER}), False)),
    (None, _away(STARTER), Ball(frozenset(), True)),
])
def test_a_waiting_check_follows_the_pools_rule(holder, team, ball):
    assert check_ball(holder, STARTER, team) == ball


def test_a_check_blocked_by_a_note_waits_for_the_starter_or_the_owners():
    assert blocked_ball(STARTER, TEAM) == Ball(frozenset({STARTER}), False)
    assert blocked_ball(STARTER, _away(STARTER)) == Ball(frozenset(), True)
