"""Checks' MCP entry for adding a place or a prerequisite."""
from mcp.server.mcpserver import Context

from app.checks import commands as commands_checks
from app.checks.shapes import NodeCreate, NodeOut, PrerequisiteIn, PrerequisiteOut
from app.mcp_tools import WRITES, RepeatKeyField, ToolList, call_in_project, once, valid


def add_tools(server: ToolList) -> None:
    """Add checks' tools to the door's list."""

    @server.tool(annotations=WRITES)
    def add_place(ctx: Context, project: str, title: str, parent_id: int | None = None,
                  code_prefix: str | None = None, description: str | None = None) -> NodeOut:
        """Add a branch under a section or branch (`parent_id`, from `read_tree`), or a top section with no parent.

        A top section takes its code prefix (`code_prefix`, 2 to 6 letters). Add one only when no place fits; your owner
        read it first.
        """
        place = valid(NodeCreate, parent_id=parent_id, title=title, code_prefix=code_prefix, description=description)
        return call_in_project(ctx, project, commands_checks.create_node, place)

    @server.tool(annotations=WRITES)
    def add_prerequisite(ctx: Context, project: str, place_id: int, title: str, repeat_key: RepeatKeyField, location: str | None = None,
                         reason: str | None = None) -> PrerequisiteOut:
        """Add a prerequisite to a section or branch: what a tester prepares before its checks (where, and why)."""
        return once(ctx, project, repeat_key, PrerequisiteOut, commands_checks.add_prerequisite, place_id,
                           valid(PrerequisiteIn, title=title, location=location, reason=reason))
