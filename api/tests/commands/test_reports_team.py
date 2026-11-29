"""The team and My performance, read through the command."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.reports import commands as commands_reports
from app.infrastructure.db import utcnow
from tests.build import AGENT_KEY, AGENT_TEXT, PEOPLE, person_id
from tests.commands.conftest import refused


@pytest.fixture
def team_section(build):
    return build.section()


def _team(world, days=90, who="owner"):
    with world(who) as ctx:
        return commands_reports.report_team(ctx, days)


def _mine(world, who="owner", days=90):
    with world(who) as ctx:
        return commands_reports.report_my_performance(ctx, days)


def _card(report, key):
    return next(c for c in report.cards if c.id == person_id(key))


def _ready(build, code, who=AGENT_KEY):
    """Start the ticket's fix and hand it back for its retest: an agent reads before it readies."""
    build.act(code, "start_fix", who=who, body=AGENT_TEXT)
    build.mark_ready(code, who=who)


def _verdict(build, code, held):
    if held:
        build.act(code, "fixed", who="owner", build="2.4.1")
    else:
        build.act(code, "not_fixed", who="owner", build="2.4.1", body="ما زال")


def test_only_an_owner_reads_the_team(world):
    with world("dev") as ctx:
        assert refused(commands_reports.report_team, ctx, 90).code == "PERMISSION_DENIED"
    # the twin: the owner reads it, every member on it
    assert {c.id for c in _team(world).cards} == {person_id("owner"), person_id("dev"), person_id(AGENT_KEY)}


def test_a_member_reads_their_own_and_their_agents(world):
    assert [c.id for c in _mine(world, "dev").cards] == [person_id("dev")]
    assert [c.id for c in _mine(world, "owner").cards] == [person_id("owner"), person_id(AGENT_KEY)]


def test_an_agent_follows_its_owner(world):
    cards = _team(world).cards
    ids = [c.id for c in cards]
    owner_at = ids.index(person_id("owner"))
    agent = cards[owner_at + 1]
    assert (agent.id, agent.kind, agent.owner) == (person_id(AGENT_KEY), "agent", cards[owner_at].name)
    assert cards[owner_at].owner is None


def test_results_count_the_latest_in_the_rounds_of_the_period(build, world, team_section):
    code = build.check(team_section.id).code
    round_id = build.round().id
    build.result(round_id, code, "fail", severity="major")
    build.result(round_id, code, "pass")
    assert _card(_team(world), "owner").results == 1


def test_a_fix_that_came_back_counts(build, world, team_section):
    code = build.ticket(node=team_section.id)
    _ready(build, code)
    _verdict(build, code, held=False)
    _ready(build, code)
    _verdict(build, code, held=True)
    agent = _card(_team(world), AGENT_KEY)
    assert (agent.fixes, agent.back_percent) == (2, 50)


def test_right_the_first_time_reads_the_first_fix_alone(build, world, team_section):
    code = build.ticket(node=team_section.id)
    _ready(build, code)
    _verdict(build, code, held=False)
    _ready(build, code)
    _verdict(build, code, held=True)
    assert _card(_team(world), AGENT_KEY).first_time_right_percent == 0
    # the twin: a ticket fixed once, and the fix held
    held = build.ticket(node=team_section.id)
    _ready(build, held)
    _verdict(build, held, held=True)
    assert _card(_team(world), AGENT_KEY).first_time_right_percent == 50


def test_a_first_fix_that_held_is_right(build, world, team_section):
    code = build.ticket(node=team_section.id)
    _ready(build, code)
    _verdict(build, code, held=True)
    assert _card(_team(world), AGENT_KEY).first_time_right_percent == 100


def test_a_fix_after_one_before_the_period_is_not_first(build, world, team_section, clock):
    # Proven by mutation: read the earlier fixes of the period alone and the second fix looks first.
    with clock(100 * 24):
        code = build.ticket(node=team_section.id)
        _ready(build, code)
        _verdict(build, code, held=False)
    _ready(build, code)
    _verdict(build, code, held=True)
    agent = _card(_team(world), AGENT_KEY)
    assert (agent.fixes, agent.first_time_right_percent, agent.back_percent) == (1, None, 0)


def test_a_fix_with_no_verdict_is_not_judged(build, world, team_section):
    _ready(build, build.ticket(node=team_section.id))
    agent = _card(_team(world), AGENT_KEY)
    assert (agent.fixes, agent.back_percent, agent.first_time_right_percent) == (1, None, None)


def test_a_retest_counts_for_who_judged_it(build, world, team_section):
    code = build.ticket(node=team_section.id)
    _ready(build, code)
    _verdict(build, code, held=True)
    report = _team(world)
    assert (_card(report, "owner").retests, _card(report, AGENT_KEY).retests, _card(report, "dev").retests) == (1, 0, 0)


def test_unclear_counts_the_agents_own_checks(build, world, team_section):
    code = build.check(team_section.id, who=AGENT_KEY).code
    build.check(team_section.id, "اسم المستخدم")
    round_id = build.round().id
    build.result(round_id, code, "unclear", note="غير واضح")
    report = _team(world)
    assert (_card(report, AGENT_KEY).unclear_checks, _card(report, "dev").unclear_checks) == (1, 0)


def test_the_months_are_four_and_the_readers(build, world, team_section, clock):
    # Proven by mutation: read the month in UTC and the fix falls in the month before.
    build.profile("owner", name=PEOPLE[0][1], lang="en", stall_days=7, time_zone="Asia/Amman")
    today = utcnow().astimezone(ZoneInfo("Asia/Amman")).date()  # the reader's day, as the command reads it
    this_month = today.replace(day=1)
    last_month = (this_month - timedelta(days=1)).replace(day=1)
    moment = datetime.combine(last_month - timedelta(days=1), time(23, 30), timezone.utc)
    with clock(at=moment):
        _ready(build, build.ticket(node=team_section.id))
    mine = _mine(world)
    assert [m.month for m in mine.months][-2:] == [last_month, this_month] and len(mine.months) == 4
    assert {m.month: m.agents for m in mine.months}[last_month] == 1


def test_a_colleagues_fix_is_not_the_readers(build, world, team_section):
    _ready(build, build.ticket(node=team_section.id))
    _ready(build, build.ticket(node=team_section.id), who="dev")
    assert sum(m.mine + m.agents for m in _mine(world).months) == 1


def test_a_period_narrows_the_numbers(build, world, team_section, clock):
    with clock(100 * 24):
        build.ticket(node=team_section.id)
    assert _card(_team(world, days=30), "owner").opened == 0
    assert _card(_team(world, days=365), "owner").opened == 1
