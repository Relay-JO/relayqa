"""Project isolation in one place.

Every session declares its scope in session.info. Every ORM statement on a project table gets "project_id = <the
session's project>" added before it runs, and every new row takes the session's project. A session that declared
nothing cannot touch a project table at all (ADR 0004).
"""
from sqlalchemy import Delete, ForeignKey, Select, Update, event
from sqlalchemy.orm import Mapped, ORMExecuteState, Session, declared_attr, mapped_column, with_loader_criteria

PROJECT_KEY = "project_id"
UNSCOPED_KEY = "unscoped"


class ProjectScopeMissingError(RuntimeError):
    """A project table was touched by a session that declared no scope — a bug, never a user error."""


class ProjectScopeMismatchError(RuntimeError):
    """A session given two scopes, or a new row of another project than its session's — a bug, never a user error."""


class ProjectScoped:
    """The mixin of every table that belongs to one project: its project_id column, indexed."""

    @declared_attr
    def project_id(cls) -> Mapped[int]:  # noqa: N805 — declared_attr hands the method the class
        """Return the project_id column."""
        return mapped_column(ForeignKey("projects.id"), index=True)


def scope_project(session: Session, project_id: int) -> Session:
    """Declare the session's project, and return the session.

    Raises:
        ProjectScopeMismatchError: when the session already declared itself unscoped.
    """
    if session.info.get(UNSCOPED_KEY):
        raise ProjectScopeMismatchError("an unscoped session cannot take a project: open a new session")
    session.info[PROJECT_KEY] = project_id
    return session


def scope_unscoped(session: Session) -> Session:
    """Declare an administration session that sees every project, and return it.

    Used by the project list and project creation.

    Raises:
        ProjectScopeMismatchError: when the session already declared a project.
    """
    if PROJECT_KEY in session.info:
        raise ProjectScopeMismatchError("a project session cannot become unscoped: open a new session")
    session.info[UNSCOPED_KEY] = True
    return session


def _touches_project_tables(state: ORMExecuteState) -> bool:
    """Return whether the statement reads or writes a project table."""
    return any(issubclass(m.class_, ProjectScoped) for m in state.all_mappers)


@event.listens_for(Session, "do_orm_execute")
def _add_project_criteria(state: ORMExecuteState) -> None:
    """Add the project condition to every ORM statement of a scoped session.

    Raises:
        ProjectScopeMissingError: when a session that declared no scope touches a project table.
    """
    if not isinstance(state.statement, (Select, Update, Delete)):
        return
    info = state.session.info
    if info.get(UNSCOPED_KEY):
        return
    project_id = info.get(PROJECT_KEY)
    if project_id is None:
        if _touches_project_tables(state):
            raise ProjectScopeMissingError("a session with no declared scope touched a project table")
        return
    state.statement = state.statement.options(
        with_loader_criteria(ProjectScoped, lambda cls: cls.project_id == project_id, include_aliases=True))


@event.listens_for(Session, "before_flush")
def _stamp_project(session: Session, _context, _instances) -> None:
    """Give every new project row its session's project, and refuse a row of another project.

    Raises:
        ProjectScopeMissingError: when a project row is added in a session that declared no scope.
        ProjectScopeMismatchError: when a new row already carries another project.
    """
    if session.info.get(UNSCOPED_KEY):
        return
    project_id = session.info.get(PROJECT_KEY)
    for obj in session.new:
        if not isinstance(obj, ProjectScoped):
            continue
        if project_id is None:
            raise ProjectScopeMissingError(f"a new {type(obj).__name__} in a session with no declared scope")
        if obj.project_id is None:
            obj.project_id = project_id
        elif obj.project_id != project_id:
            raise ProjectScopeMismatchError(
                f"a new {type(obj).__name__} of project {obj.project_id} in project {project_id}")
