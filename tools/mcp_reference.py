"""Print the reference of the MCP door's tools, as the file `docs/reference/mcp-tools.md`.

The page is made from the tools a client lists (name, description, read mark, input schema), in the door's order,
and from `docs/reference/mcp-examples.json` (when to call each tool, and one example call). Nobody edits the page by
hand. It needs the API's virtual environment, since it imports the app:

Usage:
    cd api && .venv/Scripts/python ../tools/mcp_reference.py > ../docs/reference/mcp-tools.md
"""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

import app.main  # noqa: E402,F401  (the app seals its registries when imported, before the door's files read them)
from app.mcp_entry import build  # noqa: E402  (the path above must be set before the app can be imported)

EXAMPLES = ROOT / "docs" / "reference" / "mcp-examples.json"

HEAD = """# The MCP tools

This page is generated from the server's own tools by `tools/mcp_reference.py`; do not edit it by hand.
An agent connects as [plugin/README.md](../../plugin/README.md) says, and acts as its owner with the roles its owner
gave it.
"""


def _type(schema: dict) -> str:
    """Return a schema's type as a short phrase: `integer`, `string[]`, `CheckCreate`, `integer or null`."""
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema:
        return " or ".join(_type(part) for part in schema["anyOf"])
    if "enum" in schema:
        return " or ".join(f'"{value}"' for value in schema["enum"])
    if schema["type"] == "array":
        return _type(schema["items"]) + "[]"
    return schema.get("type", "any")


def _arguments(schema: dict) -> str:
    """Return the table of a tool's arguments: name, type, whether it is required; or the line saying it has none."""
    properties = schema.get("properties", {})
    if not properties:
        return "No arguments."
    required = set(schema.get("required", []))
    rows = [f"| `{name}` | {_type(spec)} | {'yes' if name in required else 'no'} |"
            for name, spec in properties.items()]
    return "\n".join(["| Argument | Type | Required |", "|---|---|---|", *rows])


def _object_types(schema: dict) -> str:
    """Return a table per object type the tool's arguments name (`$defs`), each with its fields, so a reader needs no code."""
    tables = []
    for name, spec in schema.get("$defs", {}).items():
        required = set(spec.get("required", []))
        rows = [f"| `{field}` | {_type(field_spec)} | {'yes' if field in required else 'no'} |"
                for field, field_spec in spec.get("properties", {}).items()]
        tables.append("\n".join([f"**`{name}`**", "", "| Field | Type | Required |", "|---|---|---|", *rows]))
    return "\n\n".join(tables)


def _section(tool, example: dict) -> str:
    """Return one tool's section: its read mark, description, arguments, when to call it and its example call."""
    reads = "Only reads." if tool.annotations.read_only_hint else "Writes: the client asks its user first."
    description = "\n".join(line.rstrip() for line in tool.description.strip().splitlines())
    call = json.dumps({"name": tool.name, "arguments": example["arguments"]}, indent=2, ensure_ascii=False)
    parts = [f"## `{tool.name}`", f"**{reads}**", description, _arguments(tool.input_schema),
             _object_types(tool.input_schema), f"**When to call it:** {example['when']}", f"```json\n{call}\n```"]
    return "\n\n".join(part for part in parts if part)


def listed_tools() -> list:
    """Return the tools as a client lists them, in the door's order; no database and no token are needed."""
    return asyncio.run(build().list_tools())


def load_examples() -> dict:
    """Return the examples file: per tool, `when` (one sentence) and `arguments` (the example call's)."""
    return json.loads(EXAMPLES.read_text(encoding="utf-8"))


def render() -> str:
    """Return the whole page: its head, then one section per tool in the door's order."""
    examples = load_examples()
    tools = listed_tools()
    return "\n\n".join([HEAD.strip(), *(_section(tool, examples[tool.name]) for tool in tools)]) + "\n"


def main() -> None:
    """Write the page to stdout: UTF-8, LF line endings, one trailing newline."""
    sys.stdout.buffer.write(render().encode("utf-8"))


if __name__ == "__main__":
    main()
