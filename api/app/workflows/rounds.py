"""The workflow that closes a round: rounds closes it, tickets writes the stability patterns of the windows it moves."""
from app.projects.world import InProject
from app.infrastructure import permissions
from app.rounds.shapes import RoundOut
from app.rounds import parts
from app.tickets import stability_patterns
from app.rounds import rounds as engine


def close_round(ctx: InProject, round_id: int) -> RoundOut:
    """Close a running round, and answer it as the list shows it: an owner, or the round's starter."""
    roles = ctx.roles_under_lock()
    rnd = engine.get_round(ctx.session, round_id)
    permissions.require(ctx.person, roles, "close_round", parts.round_relations(rnd, ctx.person))
    closed = engine.close_round(ctx.session, round_id)
    stability_patterns.round_closed(ctx.session, closed)
    return engine.show_round(ctx.session, closed, ctx.person, ctx.roles, ctx.lang)
