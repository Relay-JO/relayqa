"""A release's page: its verdict, each environment's latest round in it, and the open tickets.

An open release's page also carries the open tickets found in the rounds of the released releases.

It lives apart from `releases` because `rounds` imports `releases` (a round's release is checked there), and this page
reads the rounds' wire shapes; one module for both would be an import cycle. Nothing is written.
"""
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import OPEN_STATUSES
from app.tickets.models import Ticket
from app.rounds.models import Round
from app.releases.models import ReadinessVerdict, Release
from app.projects.models import Environment
from app.views.shapes import CarriedTicket, ReleaseEnvironmentRow, ReleaseOut, ReleasePage
from app.tickets.shapes import TicketBrief
from app.releases.shapes import Stamp
from app.rounds import rounds
from app.tickets.found import found_release
from app.rounds.progress import not_checked, progress_of_rounds
from app.releases.releases import get_release, verdict_out, verdicts_of
from app.tickets.tickets import ticket_brief


def _latest_by_environment(session: Session, release: Release) -> tuple[dict[int | None, Round], dict[int | None, int]]:
    """Return the release's latest round for each environment id (None for no environment), and how many rounds each has.

    One query: the release's rounds, newest first, so the first round met for an environment is its latest.
    """
    latest: dict[int | None, Round] = {}
    counts: dict[int | None, int] = {}
    for rnd in session.scalars(select(Round).where(Round.release_id == release.id).order_by(Round.number.desc())):
        latest.setdefault(rnd.environment_id, rnd)
        counts[rnd.environment_id] = counts.get(rnd.environment_id, 0) + 1
    return latest, counts


def _open_tickets(session: Session, release: Release) -> list[TicketBrief]:
    """Return the open tickets found in the release, in one of its rounds or naming it, in code order. One query."""
    parent = aliased(Ticket)
    stmt = (select(Ticket, parent.code).outerjoin(parent, Ticket.parent_ticket_id == parent.id)
            .where(Ticket.status.in_(OPEN_STATUSES), found_release() == release.id).order_by(Ticket.code))
    return [ticket_brief(ticket, parent_code) for ticket, parent_code in session.execute(stmt)]


def _carried_tickets(session: Session, release: Release) -> list[CarriedTicket]:
    """Return the open tickets found in a released release, in a round or naming it, with its name, in code order.

    For an open release alone: a released release carries none. One query.
    """
    if release.status != "open":
        return []
    parent = aliased(Ticket)
    stmt = (select(Ticket, parent.code, Release.name).outerjoin(parent, Ticket.parent_ticket_id == parent.id)
            .join(Release, Release.id == found_release())
            .where(Ticket.status.in_(OPEN_STATUSES), Release.status == "released").order_by(Ticket.code))
    return [CarriedTicket(ticket=ticket_brief(ticket, parent_code), release=name)
            for ticket, parent_code, name in session.execute(stmt)]


def _release_blockers(session: Session, release: Release,
                      ready: bool) -> list[Literal["round_running", "not_ready"]]:
    """Return what stops the release from being marked released now, given whether its counting verdict is "ready".

    A round of the release that still runs is rounds' fact and the verdict that counts is releases': this read composes them.
    """
    blockers: list[Literal["round_running", "not_ready"]] = []
    if rounds.lowest_running_number(session, release.id) is not None:
        blockers.append("round_running")
    if not ready:
        blockers.append("not_ready")
    return blockers


def release_page(session: Session, release_id: int, names: dict[int, str], lang: str) -> ReleasePage:
    """Return the page of the release with this id: a row for each environment the release's rounds checked, in the environments' order.

    An active environment no round of the release checked has a row with no round ("not checked yet"), and the rounds
    of the release with no environment share one row, last. A fixed number of queries however many rounds the release
    has: the counts, the names and the tickets are each read for all the rounds at once. The verdict is the one that
    counts; `dropped_verdict` is the latest one when a round of the release started after it. `names` are the people's
    (`names_by_id`).
    """
    release = get_release(session, release_id)
    latest, counted = _latest_by_environment(session, release)
    shown = list(latest.values())
    all_counts = progress_of_rounds(session)
    details = rounds.round_details(session, shown, lang)

    def row(environment_id: int | None, name: str | None) -> ReleaseEnvironmentRow:
        """Build the row of one environment: its latest round in the release, if any."""
        rnd = latest.get(environment_id)
        return ReleaseEnvironmentRow(
            environment=name, rounds=counted.get(environment_id, 0),
            latest=rounds.round_out(rnd, all_counts[rnd.id], names, details) if rnd else None,
            not_checked=not_checked(all_counts[rnd.id]) if rnd else None)

    environments = session.scalars(select(Environment).order_by(Environment.sort_order, Environment.id))
    rows = [row(e.id, e.name) for e in environments if e.is_active or e.id in latest]
    if None in latest:
        rows.append(row(None, None))
    release_wire, dropped = _with_dropped(session, [release], names)[0]
    return ReleasePage(release=release_wire, verdict=release_wire.verdict, dropped_verdict=verdict_out(dropped, names),
                       dropped_by_round=rounds.dropping_round(session, release.id, dropped.given_at) if dropped else None,
                       release_blockers=_release_blockers(session, release, release_wire.verdict is not None
                                                          and release_wire.verdict.verdict == "ready"),
                       environments=rows, open_tickets=_open_tickets(session, release),
                       carried_tickets=_carried_tickets(session, release))


def releases_out(session: Session, listed: list[Release], names: dict[int, str]) -> list[ReleaseOut]:
    """Return the releases as the wire shows them, each with its rounds and its verdict: a fixed number of queries.

    `names` are the people's (`names_by_id`).
    """
    return [release for release, _dropped in _with_dropped(session, listed, names)]


def _with_dropped(session: Session, listed: list[Release],
                  names: dict[int, str]) -> list[tuple[ReleaseOut, ReadinessVerdict | None]]:
    """Return each release as the wire shows it, with its verdict a later round dropped (`releases.verdicts_of`)."""
    ids = [r.id for r in listed]
    counts = dict(session.execute(select(Round.release_id, func.count()).where(Round.release_id.in_(ids))
                                  .group_by(Round.release_id)).all())
    verdicts = verdicts_of(session, ids, rounds.last_starts(session, ids))
    return [(ReleaseOut(id=r.id, name=r.name, target_date=r.target_date, status=r.status, released_at=r.released_at,
                        released_by=names[r.released_by] if r.released_by else None,
                        created=Stamp(at=r.created_at, by=names[r.created_by]), round_count=counts.get(r.id, 0),
                        verdict=verdict_out(verdicts[r.id][0], names)), verdicts[r.id][1])
            for r in listed]
