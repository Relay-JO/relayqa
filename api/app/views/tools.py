"""The read side's MCP tools: what an agent reads of its work, its projects, the tree, a check and the settings."""
from mcp.server.mcpserver import Context

from app.mcp_tools import READS, ToolList, call, call_in_project
from app.views import commands as commands_views
from app.views.shapes import AgentTasks, CheckDetail, Library, ProjectOut, ProjectSettings, SearchHits


def add_tools(server: ToolList) -> None:
    """Add the six read tools to the door: the agent's work, its projects, the tree, a check, the search, the settings."""

    @server.tool(annotations=READS)
    def my_tasks(ctx: Context) -> AgentTasks:
        """What do I have? One line, then the checks, tickets and retests waiting for you, in the order of the work."""
        return call(ctx, commands_views.agent_tasks)

    @server.tool(annotations=READS)
    def my_projects(ctx: Context) -> list[ProjectOut]:
        """The projects you are a member of: each one's slug and the link of its code repo.

        Every other tool takes the slug as `project`; the link (`repo_url`) is null when the project names none.
        """
        return call(ctx, commands_views.project_list)

    @server.tool(annotations=READS)
    def read_tree(ctx: Context, project: str, place: int | None = None) -> Library:
        """The project's tree of sections and branches, and the checks and prerequisites of one place: a node's id, or none.

        Read it to find where a new check belongs before `write_checks`. The place's prerequisites (`panel`) are its own
        and those it inherits: propose a new one only when none of them says it.
        """
        return call_in_project(ctx, project, commands_views.library, place, None, True)

    @server.tool(annotations=READS)
    def read_check(ctx: Context, project: str, code: str) -> CheckDetail:
        """A check by its code: its text and steps, its version, its results and its tickets."""
        return call_in_project(ctx, project, commands_views.check_read, code)

    @server.tool(annotations=READS)
    def search(ctx: Context, project: str, words: str) -> SearchHits:
        """Checks by code or text, and tickets by code or title."""
        return call_in_project(ctx, project, commands_views.search, words)

    @server.tool(annotations=READS)
    def project_settings(ctx: Context, project: str) -> ProjectSettings:
        """The project's environments and product languages, with their ids: what a new round names."""
        return call_in_project(ctx, project, commands_views.project_settings)
