"""The one way an MCP test calls a tool."""
from tests.entries.conftest import AGENT, Identity
from tests.entries.mcp_door.conftest import call_tool


def test_a_tool_whose_schema_requires_a_repeat_key_gets_one(project):
    # Mutation: call with fill_key=False in the first call; the door refuses the missing key and this fails.
    filled = call_tool(AGENT, "write_checks", {"project": project, "checks": []})
    unfilled = call_tool(AGENT, "write_checks", {"project": project, "checks": []}, fill_key=False)
    assert "repeat_key" not in str(filled.content)
    assert unfilled.is_error and "repeat_key" in str(unfilled.content)


def test_a_tool_that_takes_no_key_is_called_as_it_is(project):
    assert not call_tool(AGENT, "my_tasks").is_error


def test_an_agent_a_test_made_is_proved_by_its_token(build):
    key = build.agent("owner", "tester", name="Tester-bot")
    answer = call_tool(Identity(key), "my_tasks")
    assert not answer.is_error, answer.content
    assert [p["roles"] for p in answer.structured_content["projects"]] == [["tester"]]
