"""Identity as the person's actions appear in the timeline."""
from app.tickets import commands as commands_tickets
from app.tickets.shapes import TicketAction
from tests.build import AGENT_KEY
from tests.commands.conftest import read_ticket


def test_timeline_carries_the_real_person_who_did_it(build, world):
    bug = build.ticket(node=build.section().id, title="Bug", severity="major", steps="1. افتح الشاشة")
    build.act(bug, "comment", who=AGENT_KEY, body="by the agent")
    with world("owner") as ctx:
        commands_tickets.act_on_ticket(ctx, bug, TicketAction(action="comment", body="by the human"))
    by_body = {line.body: line for line in read_ticket(world, bug).events if line.body}
    agent, human = by_body["by the agent"], by_body["by the human"]
    assert (agent.done_by_key, agent.done_by_kind) == (AGENT_KEY, "agent")
    assert (human.done_by_key, human.done_by_kind) == ("owner", "human")
    assert agent.done_by_name != human.done_by_name
