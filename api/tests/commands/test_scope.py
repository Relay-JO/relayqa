"""Project isolation (scope.py): a scoped session reads and writes its own project alone, however the query is built."""
# Two projects in every test, each with data made through the commands: one project cannot prove isolation, any query
# would hit its own data by chance.
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.infrastructure.db import new_session
from app.tickets.models import Ticket
from app.checks.models import Check, Node
from app.projects.models import Project
from app.identity.models import Person
from app.infrastructure.scope import ProjectScopeMismatchError, ProjectScopeMissingError, scope_project, scope_unscoped
from app.tickets.tickets import _ancestors


@pytest.fixture
def two_projects(build):
    """Return the ids of alpha and beta, each with a section, a check and a bug."""
    beta = build.project("beta")
    for slug, prefix, made in (("alpha", "AAA", build), ("beta", "BBB", beta)):
        section = made.section(f"باب {slug}", prefix)
        made.check(section.id)
        made.ticket(title="x", node=section.id)
    with scope_unscoped(new_session()) as session:
        return {p.slug: p.id for p in session.scalars(select(Project))}


def _alpha_session(ids):
    return scope_project(new_session(), ids["alpha"])


def test_scope_reaches_aliases_subqueries_and_get(two_projects):
    with scope_unscoped(new_session()) as admin:
        beta_node = admin.scalar(select(Node.id).where(Node.project_id == two_projects["beta"]))
        assert beta_node  # the positive twin: the row exists, only the scoped session cannot see it
    with _alpha_session(two_projects) as session:
        assert session.scalar(select(func.count()).select_from(Ticket)) == 1
        assert session.get(Node, beta_node) is None
        other = aliased(Ticket)
        assert {i.project_id for i in session.scalars(select(other))} == {two_projects["alpha"]}
        in_subquery = select(Check).where(Check.node_id.in_(select(Node.id)))
        assert {c.project_id for c in session.scalars(in_subquery)} == {two_projects["alpha"]}
        assert _ancestors(session, session.scalar(select(Ticket))) == []


def test_a_session_without_scope_cannot_touch_project_tables(two_projects):
    with new_session() as session:
        with pytest.raises(ProjectScopeMissingError):
            session.scalars(select(Ticket)).all()
        assert len(session.scalars(select(Project)).all()) == 2
        assert len(session.scalars(select(Person)).all()) == 3


def test_a_new_row_takes_its_sessions_project_and_refuses_another(two_projects):
    with _alpha_session(two_projects) as session:
        owner = session.scalar(select(Person.id))
        node = Node(title="t", code_prefix="NEW", sort_order=9, created_by=owner)
        session.add(node)
        session.flush()
        assert node.project_id == two_projects["alpha"]
        session.add(Node(project_id=two_projects["beta"], title="t", code_prefix="ZZZ", sort_order=9,
                         created_by=owner))
        with pytest.raises(ProjectScopeMismatchError):
            session.flush()


def test_an_unscoped_session_sees_every_project(two_projects):
    with scope_unscoped(new_session()) as session:
        assert session.scalar(select(func.count()).select_from(Node)) == 2


def test_a_session_takes_one_scope_only(two_projects):
    with pytest.raises(ProjectScopeMismatchError):
        scope_project(scope_unscoped(new_session()), two_projects["alpha"])
    with pytest.raises(ProjectScopeMismatchError):
        scope_unscoped(scope_project(new_session(), two_projects["alpha"]))
