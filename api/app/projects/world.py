"""The project's world: the one way into a command or a read that runs inside a project, for a person.

The rules a request runs under live here, not in FastAPI: the project's scoped session, who the person is, the
language, and the commit that lands before the answer. Every module above projects opens its world here.
"""
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, TypeVar

from sqlalchemy.orm import Session

from app.infrastructure import repeat_keys
from app.infrastructure.db import new_session, utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.scope import PROJECT_KEY, scope_project
from app.infrastructure.sessions import SNAPSHOT, transaction
from app.identity.models import Person
from app.identity.proven import ProvenPerson
from app.projects import memberships, write_lock
from app.projects.registry import _validate_slug, project_id_for


@dataclass(frozen=True)
class InProject:
    """One command's or read's world: the project, its scoped session, the person, and how the entry proved them."""
    session: Session
    person: Person  # a member of the project: `in_project` lets no one else in
    proven: ProvenPerson  # what the entry handed over: the address and the language travel with it
    slug: str  # the project's slug: where its files live on disk is resolved from it

    @property
    def lang(self) -> str:
        """Return the request's language."""
        return self.proven.lang

    @property
    def ip(self) -> str | None:
        """Return the address the request came from, for the security log."""
        return self.proven.ip

    @property
    def project_id(self) -> int:
        """Return the id of the project this world is scoped to."""
        return self.session.info[PROJECT_KEY]

    @property
    def roles(self) -> frozenset[str]:
        """Return the roles the person holds in this project: what a read checks.

        Read once for the world's session, however often it is asked, until the project's write lock waits.
        """
        return memberships.roles_in(self.session, self.person)

    def roles_under_lock(self) -> frozenset[str]:
        """Wait for the project's write lock, then return the roles the person holds under it: what a write checks.

        A role change or a removal holds the same lock, so one committed while the write waited refuses it, and one
        that waits for the write lets it finish. A person the wait left with no role is answered as `in_project`
        answers a non-member.

        Raises:
            DomainError: PROJECT_NOT_FOUND.
        """
        write_lock.hold_write_lock(self.session)
        roles = self.roles
        if not roles:
            raise DomainError("PROJECT_NOT_FOUND", slug=self.slug)
        return roles


@contextmanager
def in_project(slug: str, proven: ProvenPerson) -> Iterator[InProject]:
    """Open the project's scoped session for one of its members; commit on a clean exit, roll back on an error.

    The proven person is what the entry's proof returned (`person_of_session`, `agent_of_token`), never a name it wrote. A person
    who holds no role in the project, or was deactivated, gets the answer of a project that does not exist, so a
    non-member cannot tell which slugs exist. A read and a write both take a person.

    Raises:
        DomainError: PROJECT_NOT_FOUND.
    """
    _validate_slug(slug)
    with transaction(new_session()) as session:
        scope_project(session, project_id_for(session, slug))
        person = session.get(Person, proven.person_id)
        if person is None or not person.is_active or not memberships.roles_in(session, person):
            raise DomainError("PROJECT_NOT_FOUND", slug=slug)
        yield InProject(session, person, proven, slug)


@contextmanager
def project_snapshot(slug: str) -> Iterator[Session]:
    """Open the project's scoped session that reads it as it stood at one moment and writes nothing, and close it.

    For an export: its tables are read one by one, and at READ COMMITTED a node and its check saved between two reads
    came out as the check alone. The snapshot is set before the project's lookup, the first read. It takes
    no person: only the tool's own commands open it.
    """
    _validate_slug(slug)
    session = new_session()
    with transaction(session) as session:
        session.connection(execution_options={**SNAPSHOT, "postgresql_readonly": True})
        yield scope_project(session, project_id_for(session, slug))


Answer = TypeVar("Answer")


def answer_once(world: InProject, key: str | None, answer_type: Any, command: Callable[..., Answer], *args: Any) -> Answer:
    """Run a write once for its repeat key, as `command(world, *args)`, in the world's transaction; with no key, run it.

    The command's name and its arguments are the write's fingerprint, so an entry names the call once and a key sent
    again with another command or another content is refused. A person uses keys across projects; the
    content also names the project the write belongs to. The entry composes its page after, as it does after any write.
    """
    if key is None:
        return command(world, *args)
    return repeat_keys.answer_once(world.session, world.person.id, key, command.__name__, (world.project_id, *args),
                                   answer_type, lambda: command(world, *args), utcnow())
