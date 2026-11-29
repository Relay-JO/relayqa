"""The agent's drafts: kept apart from checks while its draft setting is on."""
from collections.abc import Mapping
from datetime import datetime

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.infrastructure.bell import detail, notify
from app.infrastructure.errors import DomainError
from app.checks.models import Check, DraftBatch, DraftCheck, Node
from app.projects.models import Membership, Project
from app.projects import write_lock
from app.identity.models import Person
from app.checks.shapes import CheckCreate, CheckOut, DraftLine, DraftNextBatch, TaskDrafts
from app.checks import checks as checks_engine
from app.checks import check_log, tree
from app.identity.people import own_name


def keeps_as_drafts(person: Person) -> bool:
    """Return whether the person's new checks wait as drafts for their owner: an agent whose draft setting is on."""
    return person.kind == "agent" and person.drafts_on


def write(session: Session, agent: Person, checks: list[CheckCreate], at: datetime,
          lang: str = "en", ticket_ids: Mapping[str, int] | None = None) -> list[CheckOut]:
    """Write drafts in request order, one batch per place and one notification per batch to the agent's owner.

    Validate all rows before writing any. Drafts enter no round and consume no check code.
    `ticket_ids` are the ids tickets found for the related ticket codes the drafts name.
    """
    nodes, refs = checks_engine.validate_batch(session, checks, lang, ticket_ids)
    batches = {node_id: DraftBatch(agent_id=agent.id, node_id=node_id, created_at=at) for node_id in nodes}
    session.add_all(batches.values())
    session.flush()
    made = []
    counts = dict.fromkeys(nodes, 0)
    for data in checks:
        counts[data.node_id] += 1
        ticket_id = refs.tickets.get((data.related_ticket_code or "").strip().upper())
        draft = DraftCheck(batch_id=batches[data.node_id].id, sort_order=counts[data.node_id],
                           check_kind=data.check_kind, check_type=data.check_type, element=data.element.strip(),
                           steps=[{"action": s.action.strip(), "expected": s.expected.strip()} for s in data.steps],
                           related_ticket_id=ticket_id, languages=data.languages,
                           product_language_ids=list(dict.fromkeys(data.product_language_ids)) if data.languages == "some" else [],
                           created_at=at)
        made.append((data.node_id, draft))
    session.add_all(draft for _, draft in made)
    session.flush()
    for node_id, batch in batches.items():
        drafts_written(session, batch, nodes[node_id].title, counts[node_id], agent, at)
    return [CheckOut(code=None, draft_id=draft.id, node_id=node_id, check_kind=draft.check_kind,
                     current_version=0, is_active=False) for node_id, draft in made]


def of_agent_at(session: Session, agent_id: int, node_id: int) -> list[DraftLine]:
    """Return the agent's own waiting drafts at this place, oldest batch first, in one query."""
    rows = session.scalars(select(DraftCheck).join(DraftBatch, DraftBatch.id == DraftCheck.batch_id)
                           .where(DraftBatch.agent_id == agent_id, DraftBatch.node_id == node_id)
                           .order_by(DraftBatch.created_at, DraftBatch.id, DraftCheck.sort_order, DraftCheck.id))
    return [DraftLine(id=d.id, batch_id=d.batch_id, element=d.element, check_type=d.check_type,
                      check_kind=d.check_kind, created_at=d.created_at) for d in rows]


def own_drafts(session: Session, owner: Person, ids: list[int]) -> list[DraftCheck]:
    """Lock and return these drafts, in their batches' and their own order, when every one is of the owner's agents.

    Raises:
        DomainError: DRAFT_NOT_FOUND naming the first id that is another's or gone.
    """
    write_lock.hold_write_lock(session)
    rows = list(session.scalars(select(DraftCheck).join(DraftBatch, DraftBatch.id == DraftCheck.batch_id)
                                .join(Person, Person.id == DraftBatch.agent_id)
                                .where(DraftCheck.id.in_(ids), Person.owner_id == owner.id)
                                .order_by(DraftBatch.created_at, DraftBatch.id, DraftCheck.sort_order, DraftCheck.id)
                                .with_for_update(of=DraftCheck)))
    found = {draft.id for draft in rows}
    for draft_id in ids:
        if draft_id not in found:
            raise DomainError("DRAFT_NOT_FOUND", draft_id=draft_id)
    return rows


def _as_create(draft: DraftCheck, batches: dict[int, DraftBatch]) -> CheckCreate:
    """Return the draft's text as a new check, at its batch's place; its related ticket goes by the id it stored."""
    return CheckCreate(node_id=batches[draft.batch_id].node_id, element=draft.element, check_type=draft.check_type,
                       check_kind=draft.check_kind, steps=draft.steps, languages=draft.languages,
                       product_language_ids=draft.product_language_ids)


def accept(session: Session, owner: Person, drafts: list[DraftCheck], at: datetime,
           texts: dict[int, CheckCreate] | None = None, ticket_ids: Mapping[str, int] | None = None) -> list[Check]:
    """Create a check from each draft, its agent the writer, log the owner's acceptance, and delete the drafts.

    `texts` holds an edited text by draft id, its related ticket named by code, which `ticket_ids` resolve; a draft
    kept as written passes the ticket id it stored. One write for all of them: a fixed number of statements however many
    drafts. The first refusal, in the drafts' order, stops the act whole.

    Raises:
        DomainError: DRAFT_PLACE_OUT_OF_USE, and the codes of `checks.validate_new`.
    """
    batches = {b.id: b for b in session.scalars(select(DraftBatch).where(DraftBatch.id.in_({d.batch_id for d in drafts})))}
    edited = texts or {}
    data = [edited.get(d.id) or _as_create(d, batches) for d in drafts]
    refs = checks_engine.new_references(session, data, ticket_ids)
    live = set(session.scalars(select(Node.id).where(Node.id.in_({d.node_id for d in data}), tree.place_is_live(Node))))
    for text in data:
        checks_engine.validate_new(session, text, refs)
        if text.node_id not in live:
            raise DomainError("DRAFT_PLACE_OUT_OF_USE")
    made = checks_engine.create_many(
        session, [checks_engine.NewCheck(batches[d.batch_id].agent_id, text, None if d.id in edited else d.related_ticket_id)
                  for d, text in zip(drafts, data, strict=True)], at, references=refs)
    check_log.record_many(session, [(check, owner.id) for check in made], "accepted", at)
    _delete_answered(session, drafts)
    return made


def reject(session: Session, drafts: list[DraftCheck]) -> None:
    """Delete the drafts, and each batch left empty, with no log and no line."""
    _delete_answered(session, drafts)


def _delete_answered(session: Session, drafts: list[DraftCheck]) -> None:
    """Delete the answered drafts and each batch left with none, in two statements."""
    batches = {draft.batch_id for draft in drafts}
    session.execute(delete(DraftCheck).where(DraftCheck.id.in_([draft.id for draft in drafts])))
    session.execute(delete(DraftBatch).where(DraftBatch.id.in_(batches), ~exists().where(DraftCheck.batch_id == DraftBatch.id)))


def _waiting_batches(owner: Person):
    """Return the one grouped query of the owner's agents' waiting batches, newest first."""
    return (select(DraftBatch, Node.title, Person, Project, func.count(DraftCheck.id))
            .join(DraftCheck, DraftCheck.batch_id == DraftBatch.id).join(Node, Node.id == DraftBatch.node_id)
            .join(Person, Person.id == DraftBatch.agent_id).join(Project, Project.id == DraftBatch.project_id)
            .where(Person.owner_id == owner.id).group_by(DraftBatch.id, Node.id, Person.id, Project.id)
            .order_by(DraftBatch.created_at.desc(), DraftBatch.id.desc()))


def _task_drafts(batch: DraftBatch, title: str, agent: Person, count: int, lang: str) -> TaskDrafts:
    """Return a waiting batch's line, the agent named in the reader's language."""
    return TaskDrafts(batch_id=batch.id, place=title, node_id=batch.node_id, drafts=count,
                      agent_name=own_name(agent, lang), written_at=batch.created_at)


def waiting(session: Session, owner: Person, project_ids: list[int], lang: str = "en") -> dict[int, list[TaskDrafts]]:
    """Return {project id: the owner's agents' waiting batches there, newest first}. One query."""
    out: dict[int, list[TaskDrafts]] = {project_id: [] for project_id in project_ids}
    for batch, title, agent, _, count in session.execute(_waiting_batches(owner).where(DraftBatch.project_id.in_(project_ids))):
        out[batch.project_id].append(_task_drafts(batch, title, agent, count, lang))
    return out


def next_waiting(session: Session, owner: Person, batch_id: int, lang: str) -> DraftNextBatch | None:
    """Return the owner's newest waiting batch but this one, in any project they are a member of. One query.

    The session is the one that sees every project.
    """
    row = session.execute(_waiting_batches(owner).join(Membership, Membership.project_id == Project.id)
                          .where(Membership.person_id == owner.id, DraftBatch.id != batch_id).limit(1)).first()
    if row is None:
        return None
    batch, title, agent, project, count = row
    return DraftNextBatch(**_task_drafts(batch, title, agent, count, lang).model_dump(), slug=project.slug,
                          project_name=project.name)


def drafts_written(session: Session, batch: DraftBatch, place: str, drafts: int, agent: Person, at: datetime) -> None:
    """Tell the agent's owner about one batch of new waiting drafts."""
    notify(session, "drafts_written", agent.owner_id, done_by=agent.id, project_id=batch.project_id, at=at,
           detail=detail(checks=drafts, place=place, node_id=batch.node_id, batch_id=batch.id))
