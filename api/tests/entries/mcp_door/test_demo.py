"""The demo project's agents: each token `python -m app.cli demo` prints opens the door."""
import json
import re
from pathlib import Path

from app import cli
from tests.entries.mcp_door.conftest import call_tool, connected

EXAMPLES = Path(__file__).resolve().parents[4] / "docs" / "reference" / "mcp-examples.json"


def test_each_token_the_demo_prints_opens_the_door_on_the_demo_project(database, capsys):
    assert cli.main(["demo"]) == 0
    tokens = re.findall(r"token (rqa_\S+)", capsys.readouterr().out)
    answers = [call_tool({"Authorization": f"Bearer {token}"}, "my_tasks") for token in tokens]
    assert len(tokens) == 2
    assert [answer.is_error for answer in answers] == [False, False]
    assert [[p["slug"] for p in answer.structured_content["projects"]] for answer in answers] == [
        ["demo-shop"], ["demo-shop"]]


def test_the_demo_holds_what_every_read_example_of_the_reference_reads(database, capsys):
    cli.main(["demo"])
    identity = {"Authorization": "Bearer " + re.findall(r"token (rqa_\S+)", capsys.readouterr().out)[0]}

    async def read_marks(client):
        return {tool.name for tool in (await client.list_tools()).tools if tool.annotations.read_only_hint}

    reads = connected(identity, read_marks)
    examples = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    answers = {name: call_tool(identity, name, examples[name]["arguments"]) for name in sorted(reads)}
    assert len(reads) >= 12
    assert {name: answer.is_error for name, answer in answers.items()} == dict.fromkeys(reads, False)
