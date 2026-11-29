"""Tickets’ MCP tools for an agent working a ticket: read it, take it from the pool, open one and act on it."""
from mcp.server.mcpserver import Context

from app.mcp_tools import READS, WRITES, RepeatKeyField, ToolList, call_in_project, once, valid
from app.projects.world import InProject
from app.tickets import commands as commands_tickets
from app.tickets.shapes import TicketAction, TicketCreate, TicketDetail, TicketOut, TicketPool


def add_tools(server: ToolList) -> None:
    """Add tickets’ twelve tools to the door: the two reads, the acts of the fix cycle and the pause."""

    @server.tool(annotations=READS)
    def read_ticket(ctx: Context, project: str, code: str) -> TicketDetail:
        """A whole ticket by its code. Read it first.

        What its opener wrote, its check and that check's version, its steps, its images' ids, the tickets of its check,
        its timeline and the ticket it arose from. Read it again before `mark_ready`: an event newer than your
        last read refuses it.
        """
        return call_in_project(ctx, project, commands_tickets.ticket_read, code)

    @server.tool(annotations=READS)
    def ticket_pool(ctx: Context, project: str) -> TicketPool:
        """The tickets that wait for someone to take them, bugs, enhancements and features, by priority."""
        return call_in_project(ctx, project, _pool)

    _add_ticket_tools(server)
    _add_pause_tools(server)


def _add_ticket_tools(server: ToolList) -> None:
    """Add the tools of a ticket's fix cycle: open, take, start, mark ready, ask, comment, the verdict, the severity.

    One tool per act, each carrying only its act's fields. No tool assigns, gives back, closes, defers, reopens or
    sets a priority: those are the project owner's.
    """

    @server.tool(annotations=WRITES)
    def open_ticket(ctx: Context, project: str, ticket: TicketCreate, repeat_key: RepeatKeyField) -> TicketOut:
        """Open a ticket directly; it waits in your owner's pool.

        Name its kind (bug, enhancement, feature), title, severity, and a bug's steps to reproduce. Its section
        (`node_id`) is optional: name one, or the check it comes from (`check_code`), or neither for a ticket that belongs
        to no section.
        """
        return once(ctx, project, repeat_key, TicketOut, commands_tickets.create_ticket, ticket)

    @server.tool(annotations=WRITES)
    def set_severity(ctx: Context, project: str, code: str, severity: str) -> TicketOut:
        """Correct a ticket's severity: blocker, major or minor. The priority is the project owner's; never set it."""
        return _act(ctx, project, code, "set_severity", severity=severity)

    @server.tool(annotations=WRITES)
    def take_ticket(ctx: Context, project: str, code: str) -> TicketOut:
        """Take a ticket from its pool (from `ticket_pool`) into your owner's queue, to fix it."""
        return _act(ctx, project, code, "take")

    @server.tool(annotations=WRITES)
    def start_ticket(ctx: Context, project: str, code: str, text: str) -> TicketOut:
        """Start the work on a ticket you hold: its status moves to in progress. Start before you change any code.

        A ticket in progress that your owner holds and started by hand: start it too, to take its work over; until you
        do, you cannot mark it ready.

        `text`: what you understood, what you found (reproduced? the cause, by file), your plan, and how you will verify
        it. Your owner reads it and corrects you by a comment.
        """
        return _act(ctx, project, code, "start_fix", body=text)

    @server.tool(annotations=WRITES)
    def mark_ready(ctx: Context, project: str, code: str, commit: str, note: str) -> TicketOut:
        """Mark a ticket ready for its retest, with the commit that fixes it (its hash). The tester retests it.

        `note`: what changed (the feature and its effect), the tests, what to retest, what was not done.
        """
        return _act(ctx, project, code, "ready_for_retest", commit_ref=commit, body=note)

    @server.tool(annotations=WRITES)
    def ask_for_information(ctx: Context, project: str, code: str, question: str, repeat_key: RepeatKeyField) -> TicketOut:
        """Ask the ticket's opener one question you cannot answer from the code: the ball moves to them."""
        return once(ctx, project, repeat_key, TicketOut, commands_tickets.act_on_ticket, code,
                     valid(TicketAction, action="request_info", body=question))

    @server.tool(annotations=WRITES)
    def comment(ctx: Context, project: str, code: str, text: str, repeat_key: RepeatKeyField) -> TicketOut:
        """Add a comment to a ticket's timeline. If you cannot finish a ticket, say why here; your owner gives it back."""
        return once(ctx, project, repeat_key, TicketOut, commands_tickets.act_on_ticket, code,
                     valid(TicketAction, action="comment", body=text))

    @server.tool(annotations=WRITES)
    def retest_verdict(ctx: Context, project: str, code: str, fixed: bool, build: str,
                       note: str | None = None) -> TicketOut:
        """Give the retest verdict on a ticket awaiting it, on the build you checked.

        Fixed (or done) closes it; not fixed (or not done) reopens it to its developer, and then `note` is required:
        what you saw.
        """
        return call_in_project(ctx, project, commands_tickets.retest_verdict, code, fixed, build, note)


def _add_pause_tools(server: ToolList) -> None:
    """Add the two tools of a ticket's pause: the holder's mark that it waits or stopped."""

    @server.tool(annotations=WRITES)
    def pause_ticket(ctx: Context, project: str, code: str, reason: str, reached: str) -> TicketOut:
        """Pause a ticket in progress you hold: why, and where you reached.

        It stays yours and in progress; its pool's owner is told. Pause when you wait on an answer or stop for another
        task.
        """
        return _act(ctx, project, code, "pause", body=reason, reached=reached)

    @server.tool(annotations=WRITES)
    def resume_ticket(ctx: Context, project: str, code: str) -> TicketOut:
        """Resume a ticket you paused."""
        return _act(ctx, project, code, "resume")


def _act(ctx: Context, project: str, code: str, action: str, **fields) -> TicketOut:
    """Run one act of a ticket's lifecycle as the agent of the call: REST's `POST /tickets/{code}/actions`, one act."""
    given = {name: value for name, value in fields.items() if value is not None}
    return call_in_project(ctx, project, commands_tickets.act_on_ticket, code, valid(TicketAction, action=action, **given))


def _pool(world: InProject) -> TicketPool:
    """Return the pool's tickets of the three kinds: one call of `ticket_list` for each, composed and never decided."""
    return TicketPool(**{kind: commands_tickets.ticket_list(world, commands_tickets.TicketFilters(kind=kind, scope="pool"))
                         for kind in ("bug", "enhancement", "feature")})
