"""The security log's pages: a person's sign-ins, a project's log and the admin's, newest first."""
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased, joinedload

from app.infrastructure.i18n import DEFAULT_LANG
from app.identity.models import Person
from app.projects.models import Project
from app.infrastructure.models import SecurityEvent
from app.views.shapes import SecurityEventOut, SecurityLogOut
from app.identity.people import display_name
from app.infrastructure.security_log import EVENT_TYPES, PAGE_SIZE


def page(session: Session, *, done_by: int | None = None, project_id: int | None = None,
         event_types: tuple[str, ...] | None = None, offset: int = 0,
         limit: int | None = None, lang: str = DEFAULT_LANG) -> SecurityLogOut:
    """Return a page of the log, newest first, and how many events it holds, under the filters given.

    The log is narrowed by the person who did it, the project or the types. Two queries, whatever the page holds: the
    page, with the people, an agent's owner and the project in its rows, and the count under the same conditions (the
    pager's total, docs/design-system.md § 5.2). No `limit` is `PAGE_SIZE` lines.

    Args:
        offset: how many of the newest events come before the page.
        lang: the language an agent is named in, with its owner.
    """
    limit = PAGE_SIZE if limit is None else limit
    done_by_person, subject = aliased(Person), aliased(Person)
    query = (select(SecurityEvent, done_by_person, subject, Project.slug)
             .outerjoin(done_by_person, done_by_person.id == SecurityEvent.done_by)
             .outerjoin(subject, subject.id == SecurityEvent.subject_id)
             .outerjoin(Project, Project.id == SecurityEvent.project_id)
             .options(joinedload(done_by_person.owner), joinedload(subject.owner))
             .order_by(SecurityEvent.id.desc()).offset(offset).limit(limit))
    rows = session.execute(_narrow(query, done_by, project_id, event_types)).all()
    total = session.scalar(_narrow(select(func.count(SecurityEvent.id)), done_by, project_id, event_types))
    return SecurityLogOut(events=[_out(*row, lang) for row in rows], total=total or 0)


def _narrow(query: Select, done_by: int | None, project_id: int | None, event_types: tuple[str, ...] | None) -> Select:
    """Return the query with the conditions that were given."""
    if done_by is not None:
        query = query.where(SecurityEvent.done_by == done_by)
    if project_id is not None:
        query = query.where(SecurityEvent.project_id == project_id)
    if event_types is not None:
        query = query.where(SecurityEvent.event_type.in_(event_types))
    return query


def _out(event: SecurityEvent, done_by_person: Person | None, subject: Person | None, project_slug: str | None,
         lang: str) -> SecurityEventOut:
    """Return a row of the log as the wire shows it, each person by their display name."""
    name_ar, name_en = EVENT_TYPES[event.event_type]
    return SecurityEventOut(id=event.id, at=event.at, event_type=event.event_type, name_ar=name_ar, name_en=name_en,
                            done_by=event.done_by, done_by_name=display_name(done_by_person, lang) if done_by_person else None,
                            subject_id=event.subject_id, subject_name=display_name(subject, lang) if subject else None,
                            project_slug=project_slug, ip=event.ip, detail=event.detail)
