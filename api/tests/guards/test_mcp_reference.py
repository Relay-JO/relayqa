# The MCP tools' reference (docs/reference/mcp-tools.md) is generated from the door's own tools, and every tool has an
# example call that fits it. One tool, tools/mcp_reference.py, writes the page; a change to a tool is told to regenerate.
import importlib.util
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("mcp_reference", ROOT / "tools" / "mcp_reference.py")
mcp_reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcp_reference)

PAGE = ROOT / "docs" / "reference" / "mcp-tools.md"


def _read_tools() -> list:
    """Return the door's tools, after proving the guard read them: a listing that came back empty passes for nothing."""
    tools = mcp_reference.listed_tools()
    assert len(tools) >= 30
    return tools


def test_the_committed_mcp_reference_matches_the_server():
    _read_tools()
    # read as text, so a checkout that turned the page's LF into CRLF (git's autocrlf on Windows) does not fail it
    committed = PAGE.read_text(encoding="utf-8")
    assert committed == mcp_reference.render(), (
        "docs/reference/mcp-tools.md differs from the door's tools: regenerate it with "
        "`cd api && .venv/Scripts/python ../tools/mcp_reference.py > ../docs/reference/mcp-tools.md`")


def test_every_mcp_tool_has_an_example_that_fits_its_arguments():
    tools = _read_tools()
    examples = mcp_reference.load_examples()
    names = [tool.name for tool in tools]
    failures = [f"{name}: no example in docs/reference/mcp-examples.json" for name in names if name not in examples]
    failures += [f"{name}: an example for no tool" for name in examples if name not in names]
    for tool in tools:
        if tool.name not in examples:
            continue
        if not examples[tool.name].get("when"):
            failures.append(f"{tool.name}: its example says no `when`")
        # the tool's whole input schema, nested objects and value types included
        failures += [f"{tool.name}: {'.'.join(map(str, error.absolute_path)) or 'arguments'}: {error.message}"
                     for error in Draft202012Validator(tool.input_schema).iter_errors(examples[tool.name]["arguments"])]
    assert failures == []
