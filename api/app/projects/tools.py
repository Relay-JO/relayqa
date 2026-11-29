"""Projects' MCP tool: `read_image`, an image of a ticket or a result, read inside the project's world.

An entry: it proves nothing and decides nothing, it calls a projects command. `mcp_entry.py` adds the tool to the list.
"""
from mcp.server.mcpserver import Context, Image

from app.mcp_tools import READS, ToolList, call_in_project
from app.projects import commands as commands_projects


def add_tools(server: ToolList) -> None:
    """Add projects' tools to the door's list."""

    @server.tool(annotations=READS)
    def read_image(ctx: Context, project: str, attachment_id: int) -> Image:
        """One image of a ticket or a result, by the id `read_ticket` or `read_check` names."""
        path, mime = call_in_project(ctx, project, commands_projects.attachment_file, attachment_id)
        return Image(data=path.read_bytes(), format=mime.removeprefix("image/"))
