"""Who is who in a project, for the ball: its team, and whose turn it is.

A team is a project's members, its owners, its testers and who is away, with the fixer-does-not-judge setting's stored value in effect only
when the project has two humans. A ball is whose turn it is; `ball.ticket_ball` works it out.
"""
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.infrastructure.catalog import OWNER_ROLE, TESTER_ROLE
from app.projects.models import Membership, MembershipRole, Project
from app.projects.shapes import BallOut


@dataclass(frozen=True)
class Team:
    """Who is who in one project, for the ball: its members, its owners, its testers, and who is away."""
    members: frozenset[int]
    owners: frozenset[int]
    testers: frozenset[int]
    away: frozenset[int]
    bars_the_fixer: bool = False  # The fixer-does-not-judge setting in effect: the stored setting, with at least two people

    def here(self, person_id: int | None) -> bool:
        """Return whether the person is a member and available: the one who may hold a ball now."""
        return person_id is not None and person_id in self.members and person_id not in self.away


@dataclass(frozen=True)
class Ball:
    """Whose turn it is: these people, and the project's owners when `owners` is true, the first of whom acts."""
    people: frozenset[int]
    owners: bool

    def waits_for(self, person_id: int, team: Team) -> bool:
        """Return whether the ball is this person's: theirs by name, or an owner's while it is the owners'."""
        return person_id in self.people or (self.owners and person_id in team.owners)


NO_BALL = Ball(frozenset(), False)


NO_TEAM = Team(frozenset(), frozenset(), frozenset(), frozenset())


def teams(session: Session, project_ids: list[int] | None = None) -> dict[int, Team]:
    """Return {project id: its team}: the session's project with no ids, or these projects across projects. One query."""
    stmt = (select(Membership.project_id, Membership.person_id, MembershipRole.role, Membership.away_since,
                   Project.fixer_does_not_judge, Person.kind)
            .join(MembershipRole, MembershipRole.membership_id == Membership.id)
            .join(Project, Project.id == Membership.project_id)
            .join(Person, Person.id == Membership.person_id)
            .where(Membership.removed_at.is_(None)))
    if project_ids is not None:
        stmt = stmt.where(Membership.project_id.in_(project_ids))
    found: dict[int, dict[str, set[int]]] = {}
    settings: dict[int, bool] = {}
    kinds: dict[int, dict[int, str]] = {}  # by person, since a member has one row a role
    for project_id, person_id, role, away_since, setting, kind in session.execute(stmt):
        sets = found.setdefault(project_id, {"members": set(), "owners": set(), "testers": set(), "away": set()})
        settings[project_id] = setting
        kinds.setdefault(project_id, {})[person_id] = kind
        sets["members"].add(person_id)
        if role == OWNER_ROLE:
            sets["owners"].add(person_id)
        if role == TESTER_ROLE:
            sets["testers"].add(person_id)
        if away_since is not None:
            sets["away"].add(person_id)
    return {project_id: Team(frozenset(s["members"]), frozenset(s["owners"]), frozenset(s["testers"]), frozenset(s["away"]),
                             bars_the_fixer=settings[project_id] and has_two_people(kinds[project_id].values()))
            for project_id, s in found.items()}


def team_of(session: Session) -> Team:
    """Return the team of the session's project. One query."""
    return only_team(teams(session))


def only_team(by_project: dict[int, Team]) -> Team:
    """Return the one team of `teams(session)` read in a project's session; no team for a project with no member."""
    return next(iter(by_project.values()), NO_TEAM)


def has_two_people(kinds: Iterable[str]) -> bool:
    """Return whether these members' kinds hold at least two humans: the fewest the fixer-does-not-judge setting has a meaning for."""
    return sum(1 for kind in kinds if kind == "human") >= 2


def project_has_two_people(session: Session) -> bool:
    """Return whether the session's project has at least two human members now. One query."""
    return has_two_people(session.scalars(select(Person.kind).join(Membership, Membership.person_id == Person.id)
                                          .where(Membership.removed_at.is_(None))))


def ball_out(ball: Ball) -> BallOut:
    """Return the ball's wire shape, its people by id in order."""
    return BallOut(people=sorted(ball.people), owners=ball.owners)
