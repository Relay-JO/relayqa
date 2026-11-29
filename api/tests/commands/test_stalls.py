"""The bell's line of an agent's stall: the server's scan tells the agent's owner once per
silence, and no one else."""
from datetime import datetime, timedelta, timezone

import pytest

from tests.build import AGENT_KEY, AGENT_TEXT, PEOPLE, person_id, proven
from tests.commands.conftest import read_bell, twice_at_once
from app.views import commands as commands_views
from app.projects import commands as commands_projects
from app.tickets import commands as commands_tickets
from app.tickets import stalls

START = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)


@pytest.fixture
def bell_section(build) -> int:
    """Return alpha's one section, where the tickets are opened, and give the owner their account: the bell needs one."""
    build.account("owner")
    return build.section("باب", "AAA").id


def _bug(build, clock, section: int) -> str:
    """Open a bug in alpha as the owner an hour before START, and return its code."""
    with clock(at=START - timedelta(hours=1)):
        return build.ticket(title="خطأ", node=section, who="owner")


def _act(build, clock, at: datetime, key: str, code: str, action: str, /, **fields) -> datetime:
    """Act on the ticket as the person at this moment, and return the moment. `fields` are what the action carries."""
    with clock(at=at):
        if action == "ready_for_retest":
            build.mark_ready(code, who=key, **fields)
        else:
            build.act(code, action, who=key, **({"body": AGENT_TEXT} if key == AGENT_KEY else {}) | fields)
    return at


def _stall_lines(key: str) -> list[tuple]:
    """Return the person's `agent_stalled` lines, oldest first, as (`done_by`, project, facts)."""
    return [(line.done_by_name, line.project_slug, line.facts.model_dump(exclude_none=True))
            for line in reversed(read_bell(key).notifications) if line.kind == "agent_stalled"]


# Mutation: in `stalls.tell_agent_stalls`, skip the "has a line" check; the second scan writes one more line.
def test_an_agents_stall_tells_its_owner_once(build, clock, bell_section):
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, AGENT_KEY, code, "start_fix")
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(hours=23)) == 0
    assert _stall_lines("owner") == []
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1)) == 1
    (line,) = _stall_lines("owner")
    assert line[1:] == ("alpha", {"code": code, "since": acted.isoformat()})
    assert "المطوّر" in line[0]  # the person who did it is the agent
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1, minutes=15)) == 0
    assert len(_stall_lines("owner")) == 1


# Mutation: in `ball._works`, count a retired agent as at work; the scan tells for it and this fails (the ticket's page
# and My tasks go red in `test_pools.py::test_a_retired_agents_ticket_is_no_longer_its_work`).
def test_a_retired_agent_stalls_nothing(build, clock, bell_section):
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, AGENT_KEY, code, "start_fix")
    commands_projects.retire_agent(proven("owner"), person_id(AGENT_KEY))
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1)) == 0
    assert _stall_lines("owner") == []


def test_a_new_act_and_a_new_silence_tell_again(build, clock, bell_section):
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, AGENT_KEY, code, "start_fix")
    commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1))
    commented = _act(build, clock, START + timedelta(days=2), AGENT_KEY, code, "comment", body="ما زلت أعمل عليه")
    assert commands_tickets.tell_agent_stalls(now=commented + timedelta(hours=23)) == 0
    assert commands_tickets.tell_agent_stalls(now=commented + timedelta(days=1)) == 1
    assert [facts["since"] for _, _, facts in _stall_lines("owner")] == [acted.isoformat(), commented.isoformat()]


# Mutation: in `stalls.tell_agent_stalls`, send the line to every owner of the project; the lead's line goes red.
def test_no_one_else_hears_of_it(build, clock, bell_section):
    build.person("lead", "owner", name="القائد")
    build.person("sara", "tester", name="سارة")
    build.account("lead")
    build.account("sara")
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, AGENT_KEY, code, "start_fix")
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1)) == 1
    assert len(_stall_lines("owner")) == 1  # the twin: its owner hears of it
    assert _stall_lines("lead") == []
    assert _stall_lines("sara") == []


def test_a_ticket_the_owner_took_has_no_line(build, clock, bell_section):
    build.roles("owner", "owner", "tester", "developer")
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, "owner", code, "start_fix")
    assert commands_tickets.tell_agent_stalls(now=acted + timedelta(days=30)) == 0
    assert _stall_lines("owner") == []


# Mutation: in `stalls.agent_stalls`, begin the silence at the agent's act alone; the first scan writes a line.
def test_a_reopened_ticket_tells_a_day_after_it_came_back(build, clock, bell_section):
    code = _bug(build, clock, bell_section)
    _act(build, clock, START, AGENT_KEY, code, "start_fix")
    ready = _act(build, clock, START + timedelta(hours=1), AGENT_KEY, code, "ready_for_retest", body="أصلحته",
                 commit_ref="abc1234")
    reopened = _act(build, clock, START + timedelta(hours=2), "owner", code, "not_fixed", body="ما زال", build="1.2")
    assert commands_tickets.tell_agent_stalls(now=ready + timedelta(days=1)) == 0
    assert commands_tickets.tell_agent_stalls(now=reopened + timedelta(days=1)) == 1
    assert [facts["since"] for _, _, facts in _stall_lines("owner")] == [reopened.isoformat()]


# Mutation: in `timeline.tickets_last_acts`, leave the "paused" events out of the agent's acts; the stall counts from the
# start and the first assert goes red.
def test_a_pause_starts_the_stalls_clock_again(build, clock, bell_section):
    code = _bug(build, clock, bell_section)
    _act(build, clock, START, AGENT_KEY, code, "start_fix", body="خطتي")
    _act(build, clock, START + timedelta(hours=12), AGENT_KEY, code, "pause", body="أنتظر", reached="الخطوة 2")
    assert commands_tickets.tell_agent_stalls(now=START + timedelta(hours=35, minutes=59)) == 0  # 36 hours since the start
    assert commands_tickets.tell_agent_stalls(now=START + timedelta(hours=36)) == 1
    (line,) = _stall_lines("owner")
    assert line[2]["since"] == (START + timedelta(hours=12)).isoformat()


# Mutation: the lock line removed from `stalls.tell_agent_stalls`; the second scan writes a second line.
def test_two_scans_at_once_tell_a_stall_once(build, clock, bell_section, monkeypatch):
    code = _bug(build, clock, bell_section)
    acted = _act(build, clock, START, AGENT_KEY, code, "start_fix")
    write = stalls.notify

    def hold(pause):
        # the first scan pauses at its write: it has read the lines already told
        def paused(*args, **kwargs):
            pause()
            return write(*args, **kwargs)
        monkeypatch.setattr(stalls, "notify", paused)

    told = twice_at_once(lambda: commands_tickets.tell_agent_stalls(now=acted + timedelta(days=1)), hold,
                         stalls.STALL_SCAN_LOCK)
    assert len(_stall_lines("owner")) == 1
    assert sum(told) == 1


def test_a_deferral_comes_back_on_the_owners_own_day(build, clock, bell_section):
    with clock(at=datetime(2026, 10, 10, 9, 0, tzinfo=timezone.utc)):
        code = build.ticket(kind="enhancement", title="تحسين", node=bell_section, who="owner")
        build.act(code, "defer", who="owner", body="لاحقاً", return_date="2026-10-11")

    def back_at(zone: str) -> list[tuple]:
        """Return the deferrals on the owner's Home at 20:00 UTC on the 10th, from this zone."""
        build.profile("owner", name=PEOPLE[0][1], lang="en", stall_days=7, time_zone=zone)
        at = datetime(2026, 10, 10, 20, 0, tzinfo=timezone.utc)
        return [(row.code, row.since) for row in commands_views.home(proven("owner"), now=at).stuck
                if row.why == "date"]

    assert back_at("UTC") == []  # 20:00 of the 10th
    assert back_at("Asia/Tokyo") == [(code, datetime(2026, 10, 10, 15, 0, tzinfo=timezone.utc))]  # 05:00 of the 11th
