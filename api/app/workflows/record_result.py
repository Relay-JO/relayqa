"""The workflow of recording a result: rounds checks the save, tickets says what it opens, rounds writes it, tickets opens.

Rounds keeps every refusal about the save and the severity's rule; tickets keeps which steps open a ticket, the
severity of the open tickets, a blocking ticket that is closed or unknown, and the opening itself. The project's write
lock comes first, so every row the save reads is read once, as the lock lets it, and handed on.
"""
from app.projects.world import InProject
from app.infrastructure import permissions
from app.rounds.shapes import ResultIn
from app.views.shapes import ResultRecorded
from app.tickets.shapes import TicketChange
from app.views import check_page
from app.tickets import tickets
from app.rounds import results
from app.rounds.rounds import get_round


def record_result(ctx: InProject, round_id: int, code: str, data: ResultIn) -> ResultRecorded:
    """Save the check's result in the round given and answer the result and its effect on the tickets."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "record_result")
    checked = results.check_save(ctx.session, ctx.person, code, data, get_round(ctx.session, round_id))
    answer = tickets.save_answer(ctx.session, checked.check.id, data.result, checked.language, checked.by_step,
                                 checked.blocked_by)
    saved = results.write_result(ctx.session, ctx.person, checked, data, answer)
    changes = tickets.open_tickets_from_result(
        ctx.session, ctx.person, saved.check, saved.result, saved.element, saved.openings, at=saved.at,
        step_notes=saved.step_notes, version_steps=saved.steps, lang=ctx.lang)
    return ResultRecorded(result=check_page.saved_result_out(ctx.session, saved, ctx.person, ctx.lang),
                          ticket_changes=[TicketChange(code=c, change=ch) for c, ch in changes])
