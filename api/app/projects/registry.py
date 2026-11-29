"""The project registry: a project is a row of the projects table, and its folder holds only its attachments.

A project cannot see another's data because every session is scoped to one project (scope.py) and the database refuses
a link across projects, not because a query remembered a condition (ADR 0004). The reads here that span projects
run in the one session that sees every project, which a command opens.
"""
import re
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.identity.accounts import keep_last_project
from app.identity.models import Account, Person
from app.infrastructure import config
from app.infrastructure.catalog import ROLE_CODES
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.projects import memberships
from app.projects.models import Membership, Project

_REPO_URL = re.compile(r"^https://\S+$")


def slug_is_valid(slug: str | None) -> bool:
    """Return whether the project id is a valid slug: the fact `create_project` refuses by and the import words."""
    return bool(config.SLUG_PATTERN.match(slug or ""))


def _validate_slug(slug: str) -> None:
    """Check the project id.

    Raises:
        DomainError: PROJECT_SLUG_INVALID when the id is not a valid slug.
    """
    if not slug_is_valid(slug):
        raise DomainError("PROJECT_SLUG_INVALID", shortest=config.SLUG_MIN, longest=config.SLUG_MAX)


def slug_is_free(session: Session, slug: str) -> bool:
    """Return whether no project, active or not, has this slug: the fact `create_project` refuses by and the import words."""
    return session.scalar(select(Project.id).where(Project.slug == slug)) is None


def project_id_for(session: Session, slug: str) -> int:
    """Return the id of the active project with this slug.

    It needs no scope, because Project is not a project table.

    Raises:
        DomainError: PROJECT_NOT_FOUND when no active project has the slug, so a typo never creates anything.
    """
    project_id = session.scalar(select(Project.id).where(Project.slug == slug, Project.is_active.is_(True)))
    if project_id is None:
        raise DomainError("PROJECT_NOT_FOUND", slug=slug)
    return project_id


def _clean_repo_url(repo_url: str | None) -> str | None:
    """Return the repo link trimmed, or None for an empty one.

    Raises:
        DomainError: PROJECT_REPO_URL_INVALID for a link that is not `https://…`.
    """
    cleaned = (repo_url or "").strip()
    if not cleaned:
        return None
    if not _REPO_URL.match(cleaned):
        raise DomainError("PROJECT_REPO_URL_INVALID")
    return cleaned


def add_project(session: Session, slug: str, name: str, description: str | None, repo_url: str | None = None,
                *, fixer_does_not_judge: bool = False, created_at: datetime | None = None) -> Project:
    """Add the project's row and return it: the one place a project's row is built.

    A project made now takes the defaults; an imported one brings its setting and its date. Nothing checks the slug
    here: `create_project` refuses by the two facts above, and the import words them among all its reasons. The repo
    link is checked: a link that is not `https://…` is refused by `_clean_repo_url`.
    """
    project = Project(slug=slug, name=name, description=description, repo_url=_clean_repo_url(repo_url),
                      fixer_does_not_judge=fixer_does_not_judge, created_at=created_at or utcnow())
    session.add(project)
    session.flush()
    return project


def create_project(session: Session, creator: Person, slug: str, name: str, description: str | None,
                   repo_url: str | None = None) -> None:
    """Add the project's row, and make its creator its first owner, in one transaction.

    The first owner takes the three roles, as the create dialog tells them:
    alone in a new project, they write its checks, check and fix until they invite someone. The session is
    the unscoped one a command opens, and commits: a project is not inside any project.

    Raises:
        DomainError: PROJECT_EXISTS when the id is already taken.
    """
    _validate_slug(slug)
    if not slug_is_free(session, slug):
        raise DomainError("PROJECT_EXISTS", slug=slug)
    project = add_project(session, slug, name, description, repo_url)
    memberships.add_member(session, project.id, creator.id, ROLE_CODES)


def set_repo_url(session: Session, project_id: int, repo_url: str | None) -> None:
    """Set or clear the link of the project's code repo."""
    session.get(Project, project_id).repo_url = _clean_repo_url(repo_url)


def set_fixer_does_not_judge(session: Session, project_id: int, on: bool) -> None:
    """Turn the fixer-does-not-judge setting on or off for the project: whether the person who fixed a ticket may judge its retest."""
    session.get(Project, project_id).fixer_does_not_judge = on


def remember_last_project(session: Session, account: Account, slug: str) -> None:
    """Keep the project a person just opened as the one their next sign-in lands on.

    A project they are no member of is not kept. Written only when it changes, so opening the same project again writes
    nothing; and stamps the membership's `last_opened_at`, which orders the bar's projects.
    """
    project_id = session.scalar(
        select(Project.id).join(Membership, Membership.project_id == Project.id)
        .where(Project.slug == slug, Project.is_active.is_(True), Membership.person_id == account.person_id,
               Membership.removed_at.is_(None)))
    if project_id is not None and account.last_project_id != project_id:
        keep_last_project(account, project_id)
        session.execute(update(Membership).where(Membership.project_id == project_id,
                                                 Membership.person_id == account.person_id)
                        .values(last_opened_at=utcnow()))


def last_project_slug(session: Session, account: Account) -> str | None:
    """Return the slug of the project the person opened last, or None when there is none or they left it.

    One query either way, so the read costs the same before and after a person opened a project.
    """
    return session.scalar(
        select(Project.slug).join(Membership, Membership.project_id == Project.id)
        .where(Project.id == account.last_project_id, Project.is_active.is_(True),
               Membership.person_id == account.person_id, Membership.removed_at.is_(None)))


def my_project_count(session: Session, account: Account) -> int:
    """Return the count of the active projects the person is an active member of, in one query."""
    return session.scalar(
        select(func.count()).select_from(Membership).join(Project, Project.id == Membership.project_id)
        .where(Membership.person_id == account.person_id, Membership.removed_at.is_(None),
               Project.is_active.is_(True)))
