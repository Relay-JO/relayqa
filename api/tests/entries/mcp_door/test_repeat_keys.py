"""What the MCP door adds to a repeat key: the `repeat_key` each keyed tool requires, and its first answer sent again."""
from app.tickets import commands as tickets
from app.projects.world import in_project
from tests.build import proven
from tests.entries.conftest import AGENT
from tests.entries.mcp_door.conftest import call_tool, connected

# The tools that make something: each requires a `repeat_key` in its schema.
KEYED_TOOLS = {"write_checks", "add_prerequisite", "start_round", "record_result", "open_ticket",
               "ask_for_information", "comment"}


def test_the_keyed_tools_require_a_repeat_key(project):
    async def schemas(client):
        return (await client.list_tools()).tools

    tools = connected(AGENT, schemas)
    assert tools
    assert {tool.name for tool in tools if "repeat_key" in tool.input_schema.get("required", [])} == KEYED_TOOLS


def test_a_tool_that_makes_something_needs_a_repeat_key(project):
    answer = call_tool(AGENT, "open_ticket", {"project": project, "ticket": {
        "kind": "bug", "title": "Synthetic MCP ticket", "severity": "major", "steps_to_reproduce": "Open"}},
        fill_key=False)
    assert answer.is_error
    assert "repeat_key" in str(answer.content)


def test_an_agents_call_sent_again_gets_its_first_answer(build):
    code = build.ticket()
    given = {"project": build.slug, "code": code, "text": "Synthetic comment", "repeat_key": "synthetic-mcp-key"}
    first = call_tool(AGENT, "comment", given)
    second = call_tool(AGENT, "comment", given)
    assert not first.is_error and not second.is_error
    assert first.structured_content == second.structured_content
    with in_project(build.slug, proven("owner")) as ctx:
        events = tickets.ticket_page(ctx, code).events
    assert [event.event_type for event in events].count("comment") == 1
