"""What every MCP tool needs and is not a tool: the tool list, the annotations, the repeat key's field and the calls.

The calls run a command as the agent the door proved.
A module's `tools.py` and `mcp_entry.py` import this file; it never imports either, so a tool file never imports the
door's proof. A refusal is a tool error whose text is the catalog's message and its code.
"""
from typing import Annotated

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools import Tool
from mcp.types import ToolAnnotations
from pydantic import Field, ValidationError

from app.identity.proven import ProvenPerson
from app.infrastructure.errors import DomainError
from app.projects.world import answer_once, in_project
from app.infrastructure.shapes import REPEAT_KEY_PATTERN


# The field every tool that makes something takes: required, so every such call carries one.
RepeatKeyField = Annotated[str, Field(pattern=REPEAT_KEY_PATTERN, description=(
    "A new key (8 to 64 letters, digits, - or _) for each new write; the same key when you send again a call you got "
    "no answer to: it then gets the first answer, and nothing is made twice."))]


# A tool that changes no check, ticket, round or result, at most a mark of what its caller read or sees:
# a client may call it without asking its user (MCP's readOnlyHint).
READS = ToolAnnotations(read_only_hint=True)


# A tool that writes: the client asks its user, by its own rule.
WRITES = ToolAnnotations(read_only_hint=False)


class ToolList:
    """Collect the door's tools as `MCPServer.tool` would add them, so they are made once and shared by every app."""

    def __init__(self) -> None:
        """Start with no tool."""
        self.tools: list[Tool] = []

    def tool(self, annotations: ToolAnnotations, description: str | None = None):
        """Return a decorator that makes the function a tool, keeps it, and returns the function unchanged."""
        def keep(fn):
            self.tools.append(Tool.from_function(fn, annotations=annotations, description=description))
            return fn
        return keep


def call(ctx: Context, command, *args, **kwargs):
    """Run a command as the agent the door proved, and answer a refusal as a tool error with what to do next."""
    proven = ctx.request_context.request.state.proven
    try:
        return command(proven, *args, **kwargs)
    except DomainError as refused:
        raise ToolError(f"{refused.message(proven.lang)} (code: {refused.code})") from refused
    except ValidationError as refused:  # a shape the command builds from the tool's arguments
        raise _field_error(refused) from refused


def valid(shape, **fields):
    """Return the request's shape, or refuse it as a tool error that names each field and why.

    The SDK checks a tool's own arguments; a shape the tool builds is checked here, or its refusal would reach the
    agent as the SDK's bare "Error executing tool", with no reason.
    """
    try:
        return shape(**fields)
    except ValidationError as refused:
        raise _field_error(refused) from refused


def _field_error(refused: ValidationError) -> ToolError:
    """Return the tool error that names each field a shape refused, and why."""
    return ToolError("; ".join(f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in refused.errors()))


def once(ctx: Context, project: str, key: str, answer_type, command, *args):
    """Run a project's write once for its repeat key, as the agent of the call."""
    def command_in(proven: ProvenPerson):
        with in_project(project, proven) as world:
            return answer_once(world, key, answer_type, command, *args)
    return call(ctx, command_in)


def call_in_project(ctx: Context, project: str, command, *args, **kwargs):
    """Run a project's command as the agent of the call, inside that project's world (`world.in_project`)."""
    def command_in(proven: ProvenPerson):
        with in_project(project, proven) as world:
            return command(world, *args, **kwargs)
    return call(ctx, command_in)
