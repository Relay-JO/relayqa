"""The MCP door: the agent's only entry (ADR 0002), an MCP server mounted at /mcp inside the tool's server.

It proves the agent once per request from its `Authorization: Bearer` header, and translates each tool call
into a call of a function in a package's `commands.py`, as each `routes.py` translates a route; it decides nothing. A refusal is a
tool error whose text is the catalog's message and its code. Each package adds its tools in one call.
"""
from functools import cache

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver.tools import Tool
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import parse_lang
from app.infrastructure.sessions import client_address, from_the_tool
from app.identity.proven import ProvenPerson, agent_of_token, bearer_token
from app.rounds import tools as rounds_tools
from app.tickets import tools as tickets_tools
from app.checks import tools as checks_tools
from app.mcp_tools import ToolList
from app.projects import tools as projects_tools
from app.views import tools as views_tools
from app.workflows import tools as workflows_tools

# Where the agent is: which folder is a project's code, and what a general question gets in each case.
# A folder the owner names counts too: a project with no `repo_url`, or a repo with no `origin`,
# has no other proof.
# The two skills carry the same words in their § 0; the review holds them equal.
WHERE = (
    "Where you are: a folder is a project's code when it holds `.relayqa.json` naming the project, when its `origin` "
    "names the project's `repo_url` from `my_projects` (same host and path; `.git`, `git@` or web form aside), or when "
    "your owner names it and its `origin` names no other repo. "
    "Check two folders alone: the open one, and one your owner names. Never another (the session's extra working "
    "directories, a folder with code in sight, one from memory or an earlier session, the plugin's), and never search "
    "the disk. "
    "In a project's code, a general question gets that project's work in `my_tasks` order, offering its first item, "
    "then one line on what waits in other projects, in another folder. "
    "Elsewhere, answer about the folder, then one line: it is linked to no project, and what waits by project; offer "
    "no work of the tool there. "
    "For a project whose code is not open, ask your owner for its folder; with no `repo_url`, add that an owner of the "
    "project can set it in the project's settings. A folder whose `origin` names another repo is refused: name both. "
    "In an accepted folder with no `.relayqa.json`, write {\"project\": \"<slug>\"} at its root, then tell your "
    "owner where, and that they may commit it.")

# What every agent reads when it connects: its first call, what the order of its work means, and
# where it is.
INSTRUCTIONS = (
    "You are an agent of RelayQA, working for your owner with the roles your owner chose for you. "
    "Call `my_tasks` first, and show your owner its `summary` line. Work in the order it gives: a ticket's priority is "
    "the project owner's to set; read it, never change it. Every refusal says what to do next; do it, or tell your "
    "owner. Read a ticket again before you mark it ready."
    " A tool that makes something takes `repeat_key`: a new one for each write, the same one for a call you send again "
    "because its answer did not come." + " " + WHERE)


TOOL_ORDER = (
    "my_tasks",
    "my_projects",
    "read_ticket",
    "read_image",
    "ticket_pool",
    "read_tree",
    "read_check",
    "unclear_checks",
    "search",
    "write_checks",
    "rewrite_check",
    "add_place",
    "add_prerequisite",
    "rounds",
    "project_settings",
    "enter_round",
    "start_round",
    "take_part",
    "tick_prerequisite",
    "record_result",
    "open_ticket",
    "set_severity",
    "take_ticket",
    "start_ticket",
    "mark_ready",
    "ask_for_information",
    "comment",
    "retest_verdict",
    "pause_ticket",
    "resume_ticket",
)


@cache
def _tools() -> tuple[Tool, ...]:
    """Return the door's tools, made once a process.

    Each package adds its tools in one call. The door lists them in `TOOL_ORDER`.
    Making a tool reads its function's types into pydantic models: 30 tools cost 0.585 s, and every app builds its own
    door, since a door's session manager runs once (the tests built an app per test).
    """
    tools = ToolList()
    views_tools.add_tools(tools)
    projects_tools.add_tools(tools)
    checks_tools.add_tools(tools)
    workflows_tools.add_tools(tools)
    rounds_tools.add_tools(tools)
    tickets_tools.add_tools(tools)
    order = {name: index for index, name in enumerate(TOOL_ORDER)}
    return tuple(sorted(tools.tools, key=lambda tool: order[tool.name]))


def build() -> MCPServer:
    """Return the MCP server with its tools, one per app: its session manager runs once per instance."""
    return MCPServer("qa-tools", instructions=INSTRUCTIONS, tools=list(_tools()))


def routes(server: MCPServer) -> list:
    """Return the server's HTTP route at /mcp, stateless and answering JSON: every request carries its own token.

    The SDK's app holds this one route and no middleware (no auth is set), so the route joins the tool's app directly,
    behind the door's own proof (`_Door`).
    """
    # The SDK's own check (`enable_dns_rebinding_protection`) stays off: it needs a list of allowed hosts, and the door's
    # rule (`_Door`, the request's `Origin` against its own `Host`) needs none.
    door = server.streamable_http_app(
        streamable_http_path="/mcp", stateless_http=True, json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
    (route,) = door.routes
    return [Route(route.path, endpoint=_Door(route.endpoint))]


class _Door:
    """The SDK's ASGI app at /mcp behind the door's proof; an app, not a function, so Starlette calls it as one.

    Every request is checked for its origin first (`sessions.from_the_tool`, the rule REST's cookie writes follow), so a
    page of another site that makes a browser post here learns nothing of the token, valid or not, and costs no database
    read; an agent sends no `Origin` and passes. Then it proves its agent token before the SDK reads it, so nothing of
    the door answers without one, not the handshake nor the tools' names. The proven agent travels in the request's
    state to the tool, which proves nothing again. The request limit: a request the proof refuses counts on its
    address, and a proven one on its agent alone, whatever its address. A GET is answered 405, as MCP says of a server
    that offers no stream: a stateless door never speaks first, and the SDK would hold the stream open until the client
    leaves.
    """

    def __init__(self, sdk):
        """Keep the SDK's app, which answers every proven request but a GET."""
        self.sdk = sdk

    async def __call__(self, scope, receive, send):
        """Answer a refusal as REST does (its status, code and message); hand every other request to the SDK."""
        request = Request(scope)
        try:
            request.state.proven = await self._proven_and_counted(request)
        except DomainError as refused:
            return await JSONResponse(**refused.answer(request.headers.get("accept-language")))(scope, receive, send)
        if scope["method"] == "GET":
            return await Response(status_code=405, headers={"Allow": "POST, DELETE"})(scope, receive, send)
        await self.sdk(scope, receive, send)

    @staticmethod
    async def _proven_and_counted(request: Request) -> ProvenPerson:
        """Return the agent the request is, its origin checked and its request counted by the request limit.

        It raises what `_proven` raises, ORIGIN_MISMATCH, and the limit's refusal.
        """
        limit = request.app.state.request_limit
        ip = client_address(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
        try:
            if not from_the_tool(request.headers.get("origin"), request.headers.get("host")):
                raise DomainError("ORIGIN_MISMATCH")
            proven = await anyio.to_thread.run_sync(_proven, request, ip)
        except DomainError as refused:
            limit.by_refused_proof(ip, refused)
            raise
        limit.by_agent(proven.person_id)
        return proven


def _proven(request: Request, ip: str | None) -> ProvenPerson:
    """Return the agent a request is, from its Bearer header; never a name the request writes.

    With no `Accept-Language` (Claude Code sends none) or with "*", any language (Node's fetch sends it), the agent
    speaks its owner's language.

    Raises:
        DomainError: SIGN_IN_REQUIRED for a request with no Bearer header.
    """
    token = bearer_token(request.headers.get("authorization"))
    if token is None:
        raise DomainError("SIGN_IN_REQUIRED")
    header = request.headers.get("accept-language")
    return agent_of_token(token, ip=ip, lang=parse_lang(header) if header and header.strip() != "*" else None)


