"""Workflows' MCP entry: the checks written in one batch, the rewrite of an unclear check, and a result recorded."""
import inspect
from typing import Annotated, get_args

from mcp.server.mcpserver import Context
from pydantic import Field

from app.checks.shapes import CheckBatch, CheckCreate, CheckOut, CheckUpdate, StepIn
from app.mcp_tools import WRITES, RepeatKeyField, ToolList, call_in_project, once, valid
from app.rounds.shapes import RecordedResult, ResultIn
from app.views.shapes import CheckTypeCode, ResultRecorded
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result


def add_tools(server: ToolList) -> None:
    """Add workflows' tools to the door's list."""

    def write_checks(ctx: Context, project: str, checks: list[CheckCreate], repeat_key: RepeatKeyField) -> list[CheckOut]:
        """Write many checks at once, after your owner read them: all are written, or none.

        Each names its place (`node_id`, from `read_tree`), its type, its element and its steps; a refusal names the one
        to correct.
        If your owner turned your drafts on, each check is answered as a draft (`draft_id`, no code): it waits for your
        owner and joins no round.
        """
        return once(ctx, project, repeat_key, list[CheckOut], workflows_checks.create_checks, valid(CheckBatch, checks=checks))

    # no other tool lists the check types, so this one names them, as the catalog holds them
    types = ", ".join(get_args(CheckTypeCode))
    server.tool(annotations=WRITES, description=f"{inspect.cleandoc(write_checks.__doc__)}\n\nA check's type is one of: {types}.")(
        write_checks)

    @server.tool(annotations=WRITES)
    def rewrite_check(ctx: Context, project: str, code: str, steps: list[StepIn],
                      answer: Annotated[str, Field(pattern=r"\S")], element: str | None = None) -> CheckOut:
        """Rewrite a check a tester found unclear (from `unclear_checks`): its new steps, and your answer.

        `answer` answers the tester's question; the check's page shows it beside the new version. Steps and element the
        same as the check's are refused: nothing would reach the tester.
        """
        update = valid(CheckUpdate, steps=steps, element=element, change_note=answer)
        return call_in_project(ctx, project, workflows_checks.rewrite_unclear_check, code, update)

    @server.tool(annotations=WRITES)
    def record_result(ctx: Context, project: str, round_id: int, code: str, result: RecordedResult, repeat_key: RepeatKeyField) -> ResultRecorded:
        """Record a check's result in a running round.

        A check of the pool, or an away person's, is taken first with `take_part`; a result is recorded on a check in
        your owner's queue.

        A fail, or a step with a note, opens its ticket by the round's rule: name its severity, and for a note the
        ticket's kind. A bad step whose cause is an earlier bad step's in this save joins that step's ticket with
        `with_step`, and names no severity or kind. With "blocked", name the open ticket that stops it.

        A severity goes with "fail" or "note" alone; a note's is "major" or "minor".
        """
        return once(ctx, project, repeat_key, ResultRecorded, workflows_record_result.record_result, round_id, code,
                           ResultIn(**result.model_dump()))
