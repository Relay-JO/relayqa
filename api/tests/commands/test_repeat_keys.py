"""Repeat keys through the commands: a write sent again gets its first answer, inside the person's and the project's bounds.

What each entry adds (the `Repeat-Key` header, the tool's `repeat_key`) is in `tests/entries/rest/test_repeat_keys.py`
and `tests/entries/mcp_door/test_repeat_keys.py`.
"""
from datetime import timedelta

import pytest

from app.projects.world import answer_once, in_project
from app.infrastructure import commands
from app.tickets import commands as tickets
from app.infrastructure.db import utcnow
from app.rounds.shapes import ResultIn
from app.views.shapes import ResultRecorded
from app.tickets.shapes import TicketAction, TicketCreate, TicketOut
from tests.build import proven
from tests.commands.conftest import read_check, read_ticket, read_ticket_codes, refused, while_the_first_is_held
from app.workflows import record_result as workflows_record_result


def _given(title="Synthetic repeated ticket"):
    """Return a valid synthetic bug with no project-specific references."""
    return TicketCreate(kind="bug", title=title, severity="major", steps_to_reproduce="Open")


def _create(world, key="synthetic-key-1", data=None):
    """Send a keyed ticket creation in its own committed transaction."""
    data = data or _given()
    with world() as ctx:
        return answer_once(ctx, key, TicketOut, tickets.create_ticket, data)


def _comment(ctx, code, key, data):
    """Send a keyed comment on the ticket in the world's transaction."""
    return answer_once(ctx, key, TicketOut, tickets.act_on_ticket, code, data)


def _comments(world, code):
    """Return the bodies of the ticket's comments, oldest first, as its page shows them."""
    return [event.body for event in read_ticket(world, code).events if event.event_type == "comment"]


def test_a_ticket_sent_again_with_its_key_is_opened_once(world):
    first = _create(world)
    assert _create(world) == first
    assert read_ticket_codes(world) == [first.code]


def test_a_new_key_is_a_new_write(world):
    first, second = _create(world), _create(world, "synthetic-key-2")
    assert first.code != second.code
    assert sorted(read_ticket_codes(world)) == sorted([first.code, second.code])


def test_a_key_with_another_content_is_refused(world):
    first = _create(world)
    assert refused(_create, world, data=_given("Another synthetic ticket")).code == "REPEAT_KEY_REUSED"
    assert read_ticket_codes(world) == [first.code]


def test_a_key_with_another_command_is_refused(world):
    first = _create(world)
    data = TicketAction(action="comment", body="Synthetic comment")
    with world() as ctx:
        assert refused(_comment, ctx, first.code, "synthetic-key-1", data).code == "REPEAT_KEY_REUSED"
    assert _comments(world, first.code) == []


def test_a_refused_write_keeps_no_key(world):
    # The key is sent again with another content: a key kept by the refused write would refuse it.
    refused(_create, world, data=TicketCreate(kind="bug", title="Synthetic refusal", steps_to_reproduce="Open"))
    made = _create(world)
    assert read_ticket_codes(world) == [made.code]


def test_two_sends_of_one_key_at_once_make_one_comment(world, build, monkeypatch):
    # Mutation: in infrastructure/repeat_keys.py `answer_once`, read the key before the insert (a select, then a plain
    # insert); the second send gets no answer of the first's and this goes red.
    code = build.ticket()
    data = TicketAction(action="comment", body="Synthetic concurrent comment")

    def send(ctx):
        return _comment(ctx, code, "synthetic-comment-key", data)

    first, second = while_the_first_is_held(world, monkeypatch, tickets, "act_on_ticket",
                                            ("owner", send), ("owner", send))
    assert first == second
    assert _comments(world, code) == ["Synthetic concurrent comment"]


def test_another_persons_key_is_their_own(world, build):
    build.person("tester", "tester")
    code = build.ticket()
    data = TicketAction(action="comment", body="Synthetic person's comment")
    for person in ("owner", "tester"):
        with world(person) as ctx:
            _comment(ctx, code, "synthetic-comment-key", data)
    assert _comments(world, code) == ["Synthetic person's comment"] * 2


@pytest.mark.parametrize(("hours", "deleted"), [(23, 0), (24, 0), (25, 1)])
def test_keys_older_than_a_day_are_deleted(build, monkeypatch, hours, deleted):
    # Mutation: in infrastructure/repeat_keys.py `delete_expired`, compare with `<=`; the key of exactly 24 hours goes, and
    # the case of 24 hours goes red. The key is stamped at a fixed moment, so its age is exactly `hours`.
    kept = utcnow()
    monkeypatch.setattr(commands, "utcnow", lambda: kept)
    build.repeat_key("synthetic-age")
    assert commands.delete_expired_repeat_keys(now=kept + timedelta(hours=hours)) == deleted


def test_a_result_sent_again_is_saved_once(world, build):
    check = build.check(build.section().id)
    round_ = build.round()
    build.take(round_.id, check.code)  # a check is recorded on once it is taken
    data = ResultIn(result="pass")
    answers = []
    for _ in range(2):
        with world() as ctx:
            answers.append(answer_once(ctx, "synthetic-result-key", ResultRecorded, workflows_record_result.record_result,
                                       round_.id, check.code, data))
    page = read_check(world, check.code)
    assert answers[0] == answers[1]
    assert (page.current_result.result, page.earlier_results) == ("pass", [])


def test_a_key_cannot_replay_another_projects_answer(world, build):
    # Mutation: in `projects/world.py` `answer_once`, leave `world.project_id` out of the fingerprint's arguments; this goes red.
    _create(world)
    beta = build.project("beta", "Synthetic beta")
    with in_project(beta.slug, proven()) as ctx:
        data = _given()
        refusal = refused(answer_once, ctx, "synthetic-key-1", TicketOut, tickets.create_ticket, data)
    assert refusal.code == "REPEAT_KEY_REUSED"


def test_a_write_without_a_key_is_performed(world):
    assert _create(world, None).code != _create(world, None).code


def test_a_failed_transaction_keeps_no_answer(world):
    with pytest.raises(RuntimeError), world() as ctx:
        data = _given()
        answer_once(ctx, "synthetic-key-1", TicketOut, tickets.create_ticket, data)
        raise RuntimeError("Synthetic lost transaction")
    assert read_ticket_codes(world) == []
    # The key is sent again: an answer kept by the lost transaction would name a ticket that does not exist.
    made = _create(world)
    assert read_ticket_codes(world) == [made.code]
