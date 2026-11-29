"""Remove obsolete waiting drafts or their references, without depending on the check engine."""
from collections.abc import Iterable

from sqlalchemy import cast, delete, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.checks.models import DraftBatch, DraftCheck
from app.identity.models import Person
from app.projects.memberships import MembershipChanged


def on_membership_changed(session: Session, signal: MembershipChanged) -> None:
    """Forget the drafts of the agents of the people who left: in the project, or in every project."""
    if signal.change == "left":
        forget_owners(session, signal.person_ids, signal.project_id)


def forget_owners(session: Session, owner_ids: Iterable[int], project_id: int | None) -> None:
    """Delete waiting batches of these people's agents in one project, or all projects with None."""
    query = delete(DraftBatch).where(DraftBatch.agent_id.in_(select(Person.id).where(Person.owner_id.in_(list(owner_ids)))))
    if project_id is not None:
        query = query.where(DraftBatch.project_id == project_id)
    session.execute(query.execution_options(synchronize_session=False))


def forget_language(session: Session, product_language_id: int) -> None:
    """Remove a deleted language from waiting drafts in this project.

    Keep the language mode and the rest of the draft unchanged, including an empty list for a sole language removed.
    One read and one batched update however many drafts; the caller holds the project's write lock.
    """
    rows = session.scalars(select(DraftCheck).where(cast(DraftCheck.product_language_ids, JSONB).contains([product_language_id])))
    for draft in rows:
        draft.product_language_ids = [i for i in draft.product_language_ids if i != product_language_id]
    session.flush()
