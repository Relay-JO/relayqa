"""Lifting a block when its ticket closes.

It imports the models, `common` and `state` alone, so the lifecycle may call it.
"""
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.rounds.models import Result
from app.rounds import state
from app.rounds.counted import block_waiting_for


def lift_blocks(session: Session, ticket_id: int, at: datetime) -> int:
    """Lift every block that waits for this ticket in a running round, and return how many.

    One UPDATE: the latest "blocked" results with this ticket, not lifted yet, whose round runs. A closed round keeps the
    block it closed with.
    """
    lifted = session.execute(
        update(Result).where(block_waiting_for(ticket_id)).values(block_lifted_at=at)
        .returning(Result.round_id, Result.check_id).execution_options(synchronize_session="fetch")).all()
    if lifted:
        state.post_result(session, sorted(set(lifted)))
    return len(lifted)
