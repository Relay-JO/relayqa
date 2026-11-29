"""The review page of a batch of drafts."""
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.infrastructure.errors import DomainError
from app.rounds.models import Round
from app.tickets.models import Ticket
from app.checks.models import Check, CheckVersion, DraftBatch, DraftCheck, Node
from app.projects.models import Project
from app.identity.models import Person
from app.views.shapes import DraftOut, DraftPlaceCheck, DraftReview, DraftReviewBatch, DraftRound
from app.infrastructure import counters
from app.rounds import holders, progress
from app.checks.tree import crumbs_for_paths, root_prefix
from app.identity.people import display_name, own_name


def _review_rounds(session: Session, owner: Person, node: Node, lang: str) -> list[DraftRound]:
    """Return the running rounds a check at the place would join, then the hand-picked ones. Three queries."""
    rows = list(session.execute(select(Round, progress.chosen_places(Round.id))
                                .where(Round.status == "running", (Round.scope == "list")
                                       | progress.place_in_scope(Round.id, Round.scope, node.path))
                                .order_by(Round.scope == "list", Round.number)))
    held = holders.place_holder(session, [rnd.id for rnd, _ in rows], node)
    people = {p.id: p for p in session.scalars(select(Person).options(joinedload(Person.owner))
                                               .where(Person.id.in_({i for i in held.values() if i})))}
    return [DraftRound(id=rnd.id, number=rnd.number, scope=rnd.scope, chosen=count, joins=rnd.scope != "list",
                       holder_name=display_name(people[held[rnd.id]], lang) if held.get(rnd.id) else None,
                       held_by_me=held.get(rnd.id) == owner.id) for rnd, count in rows]


def review(session: Session, owner: Person, batch_id: int, lang: str) -> DraftReview:
    """Return a batch whole for its review page, with the place's checks, the next code and the rounds.

    A fixed number of queries. The next batch spans projects, so its command adds it.

    Raises:
        DomainError: DRAFT_NOT_FOUND when the batch is gone or is not of the owner's agents.
    """
    row = session.execute(select(DraftBatch, Node, Person, Project).join(Node, Node.id == DraftBatch.node_id)
                          .join(Person, Person.id == DraftBatch.agent_id).join(Project, Project.id == DraftBatch.project_id)
                          .where(DraftBatch.id == batch_id, Person.owner_id == owner.id)).first()
    if row is None:
        raise DomainError("DRAFT_NOT_FOUND", draft_id=batch_id)
    batch, node, agent, project = row
    drafts = [DraftOut(id=d.id, element=d.element, check_type=d.check_type, check_kind=d.check_kind, steps=d.steps,
                       languages=d.languages, product_language_ids=d.product_language_ids, related_ticket_code=code)
              for d, code in session.execute(select(DraftCheck, Ticket.code)
                                             .outerjoin(Ticket, Ticket.id == DraftCheck.related_ticket_id)
                                             .where(DraftCheck.batch_id == batch.id)
                                             .order_by(DraftCheck.sort_order, DraftCheck.id))]
    checks = [DraftPlaceCheck(code=code, check_type=check_type, element=element) for code, check_type, element in session.execute(
        select(Check.code, CheckVersion.check_type, CheckVersion.element)
        .join(CheckVersion, (CheckVersion.check_id == Check.id) & (CheckVersion.version == Check.current_version))
        .where(Check.node_id == node.id, Check.is_active.is_(True)).order_by(Check.sort_order, Check.id))]
    prefix = root_prefix(session, node)
    path = [crumb.title for crumb in crumbs_for_paths(session, [node.path])[node.path]]
    return DraftReview(batch=DraftReviewBatch(id=batch.id, place=node.title, path=path, node_id=node.id,
                                              project_name=project.name, agent_name=own_name(agent, lang),
                                              written_at=batch.created_at, left=len(drafts)),
                       drafts=drafts, checks=checks, rounds=_review_rounds(session, owner, node, lang),
                       next_code=counters.code(prefix, counters.peek(session, counters.check_scope(prefix))))
