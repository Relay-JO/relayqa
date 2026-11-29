"""Rounds’ MCP tools for a tester working in a round."""
from mcp.server.mcpserver import Context

from app.mcp_tools import READS, WRITES, RepeatKeyField, ToolList, call_in_project, once
from app.rounds import commands as commands_rounds
from app.rounds.shapes import PartIn, RoundCreate, RoundOut, RoundsPage, UnclearCheck


def add_tools(server: ToolList) -> None:
    """Add rounds’ six tools to the door."""

    @server.tool(annotations=READS)
    def unclear_checks(ctx: Context, project: str) -> list[UnclearCheck]:
        """The checks a tester found unclear, each with the tester's question: rewrite each with `rewrite_check`."""
        return call_in_project(ctx, project, commands_rounds.unclear_queue)

    @server.tool(annotations=READS)
    def rounds(ctx: Context, project: str, offset: int = 0) -> RoundsPage:
        """The project's running rounds and its newest 10 closed ones, each with its id, build, environment and progress.

        `total` is how many rounds are closed; `offset` reads the next 10 closed ones.
        """
        return call_in_project(ctx, project, commands_rounds.round_list, offset)

    @server.tool(annotations=READS)
    def enter_round(ctx: Context, project: str, round_id: int) -> RoundOut:
        """Work in this round: `read_check` then shows its prerequisites' ticks and results in it."""
        return call_in_project(ctx, project, commands_rounds.enter_round, round_id)

    @server.tool(annotations=WRITES)
    def start_round(ctx: Context, project: str, round: RoundCreate, repeat_key: RepeatKeyField) -> list[RoundOut]:
        """Start a round: one per environment named (from `project_settings`), on the scope given.

        It starts in its pool: any tester records on a check no one took; `take_part` puts a part in your owner's queue.
        """
        return once(ctx, project, repeat_key, list[RoundOut], commands_rounds.start_rounds, round)

    @server.tool(annotations=WRITES)
    def take_part(ctx: Context, project: str, round_id: int, part: PartIn) -> RoundOut:
        """Take a part of a running round for your owner's queue: a section, a branch, a check, or the whole round.

        You take a part no one holds, or one an away person holds.
        """
        return call_in_project(ctx, project, commands_rounds.take_part, round_id, part)

    @server.tool(annotations=WRITES)
    def tick_prerequisite(ctx: Context, project: str, round_id: int, prerequisite_id: int, ticked: bool = True) -> str:
        """Tick a prerequisite you prepared in this round (its id from `read_check`), or untick it."""
        call_in_project(ctx, project, commands_rounds.tick_prerequisite, round_id, prerequisite_id, ticked)
        return "ticked" if ticked else "unticked"
