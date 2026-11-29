"""The export's list of tables covers every table a project owns."""
from app.infrastructure.db import Base
from app.tickets.models import CheckPattern, TicketFollower
from app.rounds.models import CheckState, RoundProgress, RoundView
from app.projects.models import Invitation, OwnerGrant
from app.infrastructure.models import ProjectCounter
from app.infrastructure.scope import ProjectScoped
from app.transfer import transfer


def test_every_project_table_is_exported():
    # A table added later and forgotten in TABLES fails here by its name.
    project_tables = {m.class_ for m in Base.registry.mappers if issubclass(m.class_, ProjectScoped)}
    assert len(project_tables) >= 14, "the guard found almost no project tables: it read the wrong thing"
    # the counters are computed again by the import; an invitation and an owner grant wait for a person of the tool that
    # made them, and a link's hash must not live twice; the round a person has in view is their
    # session's state, not the project's; a follow only brings bell lines, which stay in their tool;
    # a check's state in a round is derived from the history, and the import rebuilds it,
    # and its balances with it, and a check's stability patterns from
    # those states
    missing = project_tables - set(transfer.TABLES) - {ProjectCounter, Invitation, OwnerGrant, RoundView, TicketFollower,
                                                       CheckState, RoundProgress, CheckPattern}
    assert not missing, sorted(m.__name__ for m in missing)
