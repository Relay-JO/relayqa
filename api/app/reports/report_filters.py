"""What the reports share: the filters' choices, a round's place in them, and a place's section. Nothing is written."""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.rounds.models import Round
from app.checks.models import Node
from app.releases.models import Release
from app.projects.models import Environment
from app.checks.tree import path_ids
from app.reports.shapes import ReportChoices
from app.projects.shapes import Ref
from app.tickets.found import found_release, found_round


def percent(part: int, whole: int) -> int | None:
    """Return the rounded percent, None of nothing: every report's percents."""
    return round(part * 100 / whole) if whole else None


@dataclass(frozen=True)
class ReportFilter:
    """The release and the environment a report is narrowed to; None for all."""
    release_id: int | None = None
    environment_id: int | None = None


def of_rounds(picked: ReportFilter) -> list:
    """Return the conditions on `Round` that a filter adds."""
    conditions = []
    if picked.release_id is not None:
        conditions.append(Round.release_id == picked.release_id)
    if picked.environment_id is not None:
        conditions.append(Round.environment_id == picked.environment_id)
    return conditions


def of_tickets(picked: ReportFilter) -> list:
    """Return the conditions on `Ticket` a filter adds: where the ticket was found."""
    conditions = []
    if picked.release_id is not None:
        conditions.append(found_release() == picked.release_id)
    if picked.environment_id is not None:
        conditions.append(select(Round.environment_id).where(Round.id == found_round()).scalar_subquery()
                          == picked.environment_id)
    return conditions


def choices(session: Session) -> ReportChoices:
    """Return every release, newest first, and every environment in its order. Two queries."""
    return ReportChoices(
        releases=[Ref(id=i, name=n) for i, n in session.execute(select(Release.id, Release.name).order_by(Release.id.desc()))],
        environments=[Ref(id=i, name=n) for i, n in session.execute(
            select(Environment.id, Environment.name).order_by(Environment.sort_order, Environment.id))])


def sections_by_node(session: Session) -> dict[int, Node]:
    """Return {any place's id: its section}, reading the tree once. One query."""
    nodes = {node.id: node for node in session.scalars(select(Node))}
    return {node.id: nodes[path_ids(node.path)[0]] for node in nodes.values()}
