"""The page frame, the latest activity and the projects the frame and "My projects" list.

bootstrap draws the frame's shell, frame_counts its counts and the tree; the activity is the round's page's "Recent
activity". `summaries`, `member_projects` and its pulses read checks, rounds, tickets and releases for a person's
projects, across projects, in the session that sees every project.
"""
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.infrastructure.catalog import NOTE_SEVERITIES, OPEN_STATUSES, RESULT_RANK, ROLE_CODES, SEVERITY_RESULTS
from app.infrastructure.i18n import DEFAULT_LANG
from app.tickets.models import Ticket, TimelineEvent
from app.rounds.models import Result, Round
from app.checks.models import Check
from app.releases.models import Release
from app.identity.models import Person
from app.infrastructure.models import (
    ChangeReason,
    CheckType,
    CloseReason,
    TicketKind,
    TicketStatus,
    Priority,
    ResultValue,
    Severity,
)
from app.views.shapes import (
    ActivityRow, Bootstrap, CloseReasonLookupOut, FrameCounts, LookupOut, Lookups, MyProject, MyTasks, PersonOut,
    ProjectOut, ProjectPulse, PulseRelease, ResultLookupOut, SeverityLookupOut,
)
from app.projects import memberships
from app.projects.models import Membership, MembershipRole, Project
from app.releases import releases
from app.views import my_tasks
from app.rounds import progress, rounds
from app.projects.environments import active_environments
from app.projects.product_languages import active_product_languages
from app.identity.people import display_name, names_by_id, people_by_id
from app.tickets.found import found_round
from app.tickets.transitions import DEFERRABLE_KINDS
from app.rounds.counted import result_in
from app.tickets.tickets import kind_counts
from app.rounds.progress import progress_of_round
from app.rounds.rounds import round_actions, round_details, round_menu, round_out
from app.views.node_page import tree
from app.projects.team import has_two_people

ACTIVITY_LIMIT = 15


def lookups(session: Session) -> Lookups:
    """Return every lookup table, sorted."""
    def rows(model):
        return [LookupOut.model_validate(r) for r in session.scalars(select(model).order_by(model.sort_order))]

    reasons = [CloseReasonLookupOut(code=r.code, label_ar=r.label_ar, label_en=r.label_en, tone=r.tone,
                                    kinds=r.kinds.split(","))
               for r in session.scalars(select(CloseReason).order_by(CloseReason.sort_order))]
    # The UI reads how bad each result is from here (the "never better than the worst step" rule); it keeps no copy of
    # it.
    results = [ResultLookupOut(code=r.code, label_ar=r.label_ar, label_en=r.label_en, tone=r.tone,
                               rank=RESULT_RANK.get(r.code), takes_severity=r.code in SEVERITY_RESULTS)
               for r in session.scalars(select(ResultValue).order_by(ResultValue.sort_order))]
    severities = [SeverityLookupOut(code=s.code, label_ar=s.label_ar, label_en=s.label_en, tone=s.tone,
                            for_note=s.code in NOTE_SEVERITIES)
                  for s in session.scalars(select(Severity).order_by(Severity.sort_order))]
    # The deferred status says which kinds it takes, as a close reason does: the UI keeps no copy of `DEFERRABLE_KINDS`.
    statuses = [row.model_copy(update={"kinds": list(DEFERRABLE_KINDS)}) if row.code == "deferred" else row
                for row in rows(TicketStatus)]
    return Lookups(check_types=rows(CheckType), results=results,
                   severities=severities, ticket_statuses=statuses, ticket_kinds=rows(TicketKind),
                   priorities=rows(Priority), close_reasons=reasons,
                   change_reasons=rows(ChangeReason))


def bootstrap(session: Session, project: ProjectOut, my_roles: frozenset[str], person: Person, allowed: list[str],
              lang: str = DEFAULT_LANG) -> Bootstrap:
    """Return the project's page frame's shell: what stays while the person works in it.

    Args:
        my_roles: the roles the person who asks holds in this project.
        person: the person who asks.
        allowed: the project commands the person may run (`permissions.allowed_commands`).
        lang: the language an agent is named in, with its owner.
    """
    names = names_by_id(session, lang)
    members = memberships.members(session)
    suspended = memberships.suspended_ids(session)
    mine_since = next((since for p, _, since in members if p.id == person.id), None)
    return Bootstrap(
        project=project, my_roles=[role for role in ROLE_CODES if role in my_roles], allowed_commands=allowed,
        people=[PersonOut(id=p.id, key=p.key, name=names[p.id], kind=p.kind, roles=roles, away=since is not None,
                          assignable_to=[] if p.id in suspended else memberships.assignable_to(p, roles))
                for p, roles, since in members],
        two_people=has_two_people(p.kind for p, _, _ in members),
        lookups=lookups(session), away=mine_since is not None, away_since=mine_since,
        environments=active_environments(session), product_languages=active_product_languages(session),
    )


def frame_counts(session: Session, rnd: Round | None, my_projects: list[MyProject], my_roles: frozenset[str],
                 person: Person, lang: str = DEFAULT_LANG) -> FrameCounts:
    """Return what the page frame shows that a save changes, with the round given in view.

    Args:
        my_projects: the person's projects with their roles, state and what waits: the bar's "where" menu.
        my_roles: the roles the person who asks holds in this project; the round in view carries the actions they may take.
        person: the person who asks.
        lang: the language the rounds' titles and an agent's name are in.
    """
    names = names_by_id(session, lang)
    open_by_kind = {kind: c.open for kind, c in kind_counts(session).items()}
    return FrameCounts(
        my_projects=my_projects,
        round_in_view=(round_out(rnd, progress_of_round(session, rnd), names, round_details(session, [rnd], lang), None,
                                 round_actions(rnd, person, my_roles))
                       if rnd else None),
        round_menu=round_menu(session, rnd, names, lang), tree=tree(session, rnd),
        open_ticket_count=sum(open_by_kind.values()), open_by_kind=open_by_kind,
    )


def _done_by(person: Person, lang: str) -> dict[str, str]:
    """Return who a row of the activity names: their display name, their key and their kind."""
    return {"done_by_name": display_name(person, lang), "done_by_key": person.key, "done_by_kind": person.kind}


def _events():
    """Return the statement of ticket events with their ticket's code, newest first."""
    return (select(TimelineEvent, Ticket.code).join(Ticket, Ticket.id == TimelineEvent.ticket_id)
            .order_by(TimelineEvent.created_at.desc(), TimelineEvent.id.desc()))


def _round_events(session: Session, round_id: int, limit: int) -> list:
    """Return the newest events of the tickets the round found; no read of the events when it found none.

    The tickets first: walking the events newest first reads the project's whole history for a round with no ticket.
    """
    found = list(session.scalars(select(Ticket.id).where(found_round() == round_id)))
    if not found:
        return []
    return list(session.execute(_events().where(TimelineEvent.ticket_id.in_(found)).limit(limit)).all())


def activity(session: Session, lang: str = DEFAULT_LANG, round_id: int | None = None,
             limit: int = ACTIVITY_LIMIT) -> list[ActivityRow]:
    """Return the latest activity: the newest results and the newest ticket events, merged by time.

    Up to `limit` rows, from bounded queries however long the history. With a round given, the results are the
    round's counted results and the events are those of the tickets its results opened.
    """
    people: dict[int, Person] = people_by_id(session)
    results = (select(Result, Check.code).join(Check, Check.id == Result.check_id)
               .order_by(Result.tested_at.desc(), Result.id.desc()).limit(limit))
    if round_id is None:
        rows = session.execute(_events().limit(limit)).all()
    else:
        results = results.where(result_in(round_id, limit))
        rows = _round_events(session, round_id, limit)
    activity = [ActivityRow(kind="result", at=r.tested_at, **_done_by(people[r.tester_id], lang), check_code=code,
                          ticket_code=None, result=r.result, event_type=None, body=r.note)
                for r, code in session.execute(results).all()]
    activity += [ActivityRow(kind="event", at=e.created_at, **_done_by(people[e.done_by], lang), check_code=None,
                           ticket_code=code, result=None, event_type=e.event_type, body=e.body)
                 for e, code in rows]
    return sorted(activity, key=lambda i: i.at, reverse=True)[:limit]


def summaries(session: Session, member_id: int) -> list[ProjectOut]:
    """Return the active projects a person is a member of, with their number of checks and of open tickets, by slug.

    A read across projects: the session is the unscoped one a command opens. Three queries however many projects
    there are.
    """
    stmt = select(Project).where(Project.is_active.is_(True)).order_by(Project.slug).where(
        Project.id.in_(select(Membership.project_id).where(
            Membership.person_id == member_id, Membership.removed_at.is_(None))))
    rows = session.execute(stmt).scalars().all()
    checks = dict(session.execute(select(Check.project_id, func.count())
                                  .where(Check.is_active.is_(True)).group_by(Check.project_id)).all())
    tickets = dict(session.execute(select(Ticket.project_id, func.count())
                                 .where(Ticket.status.in_(OPEN_STATUSES)).group_by(Ticket.project_id)).all())
    return [ProjectOut(slug=p.slug, name=p.name, description=p.description, repo_url=p.repo_url,
                       fixer_does_not_judge=p.fixer_does_not_judge,
                       check_count=checks.get(p.id, 0), open_ticket_count=tickets.get(p.id, 0)) for p in rows]


def _pulses(session: Session, person: Person, project_ids: list[int], running: list[Round],
            lang: str) -> dict[int, ProjectPulse]:
    """Return {project id: its pulse} for the person: their round in view there, the open tickets, the nearest release.

    A fixed number of queries however many projects: the rounds in view, the progress of those rounds, their names, the
    tickets, and the releases with the two of their verdicts.
    """
    in_view = rounds.rounds_in_view(session, person, project_ids, running)
    counts = progress.progress_of_rounds(session, [rnd.id for rnd in in_view.values()])
    details = rounds.round_details(session, list(in_view.values()), lang)
    tickets = {project_id: rest for project_id, *rest in session.execute(
        select(Ticket.project_id, func.count(), func.count().filter(Ticket.priority == "urgent"),
               *(func.count().filter(Ticket.severity == severity) for severity in ("blocker", "major", "minor")))
        .where(Ticket.status.in_(OPEN_STATUSES), Ticket.project_id.in_(project_ids)).group_by(Ticket.project_id))}
    nearest = _nearest_releases(session, project_ids)
    out = {}
    for project_id in project_ids:
        rnd = in_view.get(project_id)
        open_tickets, urgent_tickets, blocker, major, minor = tickets.get(project_id, (0, 0, 0, 0, 0))
        out[project_id] = ProjectPulse(
            round_number=rnd.number if rnd else None, round_title=rounds.round_brief(rnd, details).title if rnd else None,
            tested=counts[rnd.id].tested if rnd else 0, total=counts[rnd.id].total if rnd else 0,
            open_tickets=open_tickets, urgent_tickets=urgent_tickets, open_blocker=blocker, open_major=major,
            open_minor=minor, release=nearest.get(project_id))
    return out


def _nearest_releases(session: Session, project_ids: list[int]) -> dict[int, PulseRelease]:
    """Return {project id: its nearest open release, with the verdict that counts} (design-system.md § 9.1).

    The earliest target date; an undated one after every dated one; ties to the newest. Three queries: the releases, and
    the rounds' last starts and the verdicts of `releases.verdicts_of`.
    """
    nearest: dict[int, Release] = {}
    for release in session.scalars(
            select(Release).where(Release.project_id.in_(project_ids), Release.status == "open")
            .order_by(Release.project_id, Release.target_date.asc().nulls_last(), Release.id.desc())):
        nearest.setdefault(release.project_id, release)
    ids = [r.id for r in nearest.values()]
    verdicts = releases.verdicts_of(session, ids, rounds.last_starts(session, ids))
    return {project_id: PulseRelease(name=r.name, target_date=r.target_date,
                                     verdict=verdicts[r.id][0].verdict if verdicts[r.id][0] else None)
            for project_id, r in nearest.items()}


def member_projects(session: Session, person: Person, pulse: bool = False, lang: str = DEFAULT_LANG,
                    tasks: MyTasks | None = None) -> list[MyProject]:
    """Return the projects a person is a member of, with their roles in each and how many rows of their "My tasks" wait there.

    A row waits for the person when its ball is theirs: the same rows "My tasks" lists. A fixed number
    of queries however many projects, in the unscoped session a command opens.

    Args:
        pulse: also read each project's pulse (`_pulses`), which only "My projects" draws; the frame does not.
        lang: the language of the rounds' titles in the pulse.
        tasks: the person's tasks when the caller has them, which `waiting` is read from, so the rows are not found twice.
    """
    rows = session.execute(
        select(Project.id, Project.slug, Project.name, Project.description, func.array_agg(distinct(MembershipRole.role)),
               func.bool_or(Membership.away_since.is_not(None)), func.max(Membership.last_opened_at))
        .join(Membership, Membership.project_id == Project.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .where(Membership.person_id == person.id, Membership.removed_at.is_(None), Project.is_active.is_(True))
        .group_by(Project.id).order_by(Project.slug)).all()
    project_ids = [row[0] for row in rows]
    # the running rounds, read once for the count and the pulse; a count read from the tasks given needs none
    running = rounds.running_rounds(session, project_ids) if tasks is None or pulse else []
    if tasks is None:
        counted = my_tasks.counts(session, person, project_ids, running)
        waiting = {slug: counted[project_id] for project_id, slug, *_ in rows}
    else:  # the rows `my_tasks.my_tasks` already read: what waits there is its lines
        # a project joined between its read and this one is not in them: nothing of it was found yet, so 0 waits
        waiting = {p.slug: len(p.checks) + len(p.tickets) + len(p.retests) for p in tasks.projects}
    pulses = _pulses(session, person, project_ids, running, lang) if pulse else {}
    return [MyProject(slug=slug, name=name, description=description,
                      roles=[role for role in ROLE_CODES if role in roles], waiting=waiting.get(slug, 0), away=away,
                      last_opened_at=last_opened_at, pulse=pulses.get(project_id))
            for project_id, slug, name, description, roles, away, last_opened_at in rows]
