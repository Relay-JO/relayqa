"""The large project the budget is measured on: 50,000 checks, 5 product languages, 400 past rounds, 30 testers,
and 2,000 tickets, of which 200 open, 100 deferred and 200 closed in the board's 30 days.

It also holds an older half of its history, before every window, period and page the tool reads by default: 200
more past rounds, 1,500 more closed tickets, 500 bugs on a check closed "fixed", and 5,000 read bell lines of the
owner's. A read that grows with the project's history goes over its ceiling.

It holds a release released 900 days ago, which the bugs opened by hand since are found after.

Its skeleton is made through the commands (`tests/build.py`), so its rows are the ones the tool writes: the people, the
languages, the environments, a release, 10 sections of 10 branches, one check in each branch, and the first hundred
tickets. The other tickets, their acts and their comments are made through the commands, in-process, for the same
reason. The rest is written in SQL, which the commands would take hours to write: each branch's check 499
times, the past rounds with their results, the two running rounds (the API's start answers with counters that
take minutes at this size), a third of the first running round recorded and handed out to the testers, and the old
tickets' dates.
"""
from datetime import date, timedelta

from sqlalchemy import func, select, text

from app.checks.shapes import StepIn
from tests.build import Build, add_person, new_project

SLUG = "large"
LANGUAGES = ("العربية", "English", "Français", "Deutsch", "Español")
ENVIRONMENTS = ("Staging", "Production", "Demo")
SECTIONS = 10
BRANCHES = 10  # in each section
COPIES = 499  # of each branch's check, so a branch holds 500 and the project 50,000
PAST_ROUNDS = 400
# A second, older half of the history, before every window, period and page the tool reads by default, so a
# read that grows with the project's history goes over its ceiling. The past rounds' older half is 798 to 400 days old.
OLD_ROUNDS = 200
OLD_CLOSED = 1500  # tickets closed 400 to 730 days ago
OLD_FIXES = 500  # bugs on a check, opened by a past round's fail and closed "fixed" 400 to 730 days ago
OLD_BELL_LINES = 5000  # the owner's, read, older than every other line
TESTERS = 29  # beside the owner, who holds the tester role too: 30 testers
TICKETS = 100
# The tickets opened by hand beside the hundred on failed checks
OPEN_TICKETS = 100
DEFERRED_TICKETS = 100
RECENTLY_CLOSED = 200  # in the board's 30 days
LONG_CLOSED = 1500  # before them
TIMELINE = 200  # BUG-001's events: its opening and the testers' comments
BELL_LINES = 500  # the owner's
BOARD_CARDS = TICKETS + OPEN_TICKETS + DEFERRED_TICKETS + RECENTLY_CLOSED
KINDS = ("bug", "enhancement", "feature")


def build() -> dict:
    """Build the large project in the database RELAYQA_DATABASE_URL names, and return the ids the pages are read with."""
    testers, places = _skeleton()
    _copy(places["project"], testers)
    running, fresh = _start(places)
    _rebuild_counters(places["owner"])
    _record(places["project"], running, places["owner"], testers)
    _tickets(places["project"])
    _old_fixes(places["project"], places["owner"])
    _ticket_history(places, testers)
    _rebuild_state()
    ids = _ids(places, running, fresh, testers)
    _released(places["project"], places["owner"])
    _finish(places["project"], places["owner"])
    return ids


def _rebuild_state() -> None:
    """Write the stored state of every round from the history the SQL wrote around the tool.

    The planner's statistics first: the rebuild runs on tables the SQL has just filled, and planned on none it ran past
    32 minutes once, or 12 seconds when autovacuum's analyze came in time.
    """
    from app.infrastructure.sessions import across_projects
    from app.rounds import state

    with across_projects() as session:
        session.execute(text("ANALYZE"))
        state.rebuild(session, closed=True)


def _skeleton() -> tuple[list[int], dict]:
    """Make, through the commands, the project, 30 testers, languages, environments, release, tree and 100 checks."""
    new_project(SLUG, "Large")
    large = Build(SLUG)
    testers = [add_person("owner", "كريم")]
    testers += [large.person(f"tester{n:02d}", "tester") for n in range(1, TESTERS + 1)]
    # An install's accounts table is never empty, and a table with no row at the build's last ANALYZE is planned as
    # empty for the rows a copy adds: the member removal read 460 buffers for 347. The budget proves as the owner.
    large.account("owner")
    for name in LANGUAGES:
        large.product_language(name)
    environments = [large.environment(name) for name in ENVIRONMENTS]
    release = large.release("5.0")
    sections = []
    for s in range(SECTIONS):
        section = large.section(f"Section {s + 1}", "S" + chr(ord("A") + s))
        sections.append(section.id)
        for b in range(BRANCHES):
            branch = large.branch(section.id, f"Branch {s + 1}.{b + 1}")
            if b == 0:  # one scenario of three steps in each section, the rest fields
                steps = [StepIn(action=f"step {n}", expected=f"outcome {n}") for n in (1, 2, 3)]
                large.check(branch.id, f"Scenario {s + 1}.{b + 1}", languages="all", check_kind="scenario", steps=steps)
            else:
                large.check(branch.id, f"Field {s + 1}.{b + 1}", languages="all")
    from app.infrastructure.sessions import across_projects
    from app.projects.models import Project

    with across_projects() as session:
        project = session.scalar(select(Project.id).where(Project.slug == SLUG))
    return testers, {"project": project, "owner": testers[0], "environments": environments,
                     "release": release, "sections": sections}


# Each statement names its project: a raw INSERT is not scoped (app/infrastructure/scope.py). Run in this order, in one transaction.
COPY_STATEMENTS = (
    # the skeleton's checks were made before the oldest past round (798 days, below), as a real install's are: a closed
    # round reads its check log at its close; the copies take their moment
    "UPDATE checks SET created_at = now() - interval '801 days' WHERE project_id = :project",
    "UPDATE check_versions SET created_at = now() - interval '801 days' WHERE project_id = :project",
    # the log is append-only: its trigger is off for this one correction of the build's own lines, in its transaction
    "ALTER TABLE check_events DISABLE TRIGGER trg_check_events_append_only",
    "UPDATE check_events SET at = now() - interval '801 days' WHERE project_id = :project",
    "ALTER TABLE check_events ENABLE TRIGGER trg_check_events_append_only",
    # each branch's check, 499 times in its branch: the numbers 11 to 5,000 of its section, after the skeleton's 1 to 10
    """
    INSERT INTO checks (project_id, node_id, code, check_kind, current_version, sort_order, is_active, languages,
                        created_at, created_by)
    SELECT c.project_id, c.node_id,
           split_part(c.code, '-', 1) || '-' || lpad((split_part(c.code, '-', 2)::int + 10 * k)::text,
                                                     greatest(3, length((split_part(c.code, '-', 2)::int + 10 * k)::text)), '0'),
           c.check_kind, 1, c.sort_order + k, true, CASE WHEN (c.id + k) % 5 = 0 THEN 'some' ELSE 'all' END,
           c.created_at, c.created_by
    FROM checks c CROSS JOIN generate_series(1, :copies) AS k
    WHERE c.project_id = :project
    """,
    """
    INSERT INTO check_versions (project_id, check_id, version, element, check_type, created_at, created_by)
    SELECT c.project_id, c.id, 1, left(v.element || ' ' || c.code, 160), v.check_type, c.created_at, c.created_by
    FROM checks c
    JOIN checks source ON source.node_id = c.node_id AND source.sort_order = 1
    JOIN check_versions v ON v.check_id = source.id AND v.version = 1
    WHERE c.project_id = :project AND c.sort_order > 1
    """,
    """
    INSERT INTO steps (project_id, check_version_id, step_no, action, expected)
    SELECT cv.project_id, cv.id, st.step_no, st.action, st.expected
    FROM check_versions cv
    JOIN checks c ON c.id = cv.check_id
    JOIN checks source ON source.node_id = c.node_id AND source.sort_order = 1
    JOIN check_versions sv ON sv.check_id = source.id AND sv.version = 1
    JOIN steps st ON st.check_version_id = sv.id
    WHERE c.project_id = :project AND c.sort_order > 1
    """,
    # a check with some languages names the first and, by its id, the second or the third
    """
    INSERT INTO check_languages (project_id, check_id, product_language_id)
    SELECT c.project_id, c.id, pl.id
    FROM checks c JOIN product_languages pl ON pl.project_id = c.project_id
    WHERE c.project_id = :project AND c.languages = 'some'
      AND pl.sort_order IN (1, CASE WHEN c.id % 2 = 0 THEN 2 ELSE 3 END)
    """,
    # the log's line of each copied check, as `create_check` writes one for the checks the skeleton made
    """
    INSERT INTO check_events (project_id, check_id, kind, is_active, languages, done_by, at)
    SELECT c.project_id, c.id, 'created', c.is_active, c.languages, c.created_by, c.created_at
    FROM checks c WHERE c.project_id = :project AND NOT EXISTS (SELECT 1 FROM check_events e WHERE e.check_id = c.id)
    ORDER BY c.id
    """,
    """
    INSERT INTO check_event_languages (project_id, check_event_id, product_language_id)
    SELECT e.project_id, e.id, cl.product_language_id
    FROM check_events e JOIN check_languages cl ON cl.check_id = e.check_id
    JOIN checks c ON c.id = e.check_id AND c.languages = 'some'
    WHERE e.project_id = :project AND NOT EXISTS (SELECT 1 FROM check_event_languages x WHERE x.check_event_id = e.id)
    """,
    # the past rounds: every tenth over a section, the others over a branch, in the three environments in turn; the
    # newest :past - :old (399 to 200 days old, the same environments), the older :old every 2 days
    """
    INSERT INTO rounds (project_id, number, status, scope, build, environment_id, started_by, started_at, closed_at,
                        checks_total)
    SELECT :project, n, 'closed', 'nodes', 'b' || n, (CAST(:environments AS int[]))[1 + ((n - :old) % 3 + 3) % 3],
           :owner, now() - days * interval '1 day', now() - days * interval '1 day' + interval '6 hours', 0
    FROM generate_series(1, :past) AS n,
         LATERAL (SELECT CASE WHEN n <= :old THEN 800 - 2 * n ELSE 400 - (n - :old) END AS days) AS age
    """,
    """
    INSERT INTO round_scope_nodes (project_id, round_id, node_id)
    SELECT r.project_id, r.id,
           CASE WHEN r.number % 10 = 0 THEN (CAST(:sections AS int[]))[1 + (r.number / 10) % 10]
                ELSE (SELECT n.id FROM nodes n WHERE n.project_id = r.project_id AND n.parent_id IS NOT NULL
                      ORDER BY n.id OFFSET r.number % 100 LIMIT 1) END
    FROM rounds r WHERE r.project_id = :project AND r.status = 'closed'
    """,
    """
    INSERT INTO round_languages (project_id, round_id, product_language_id)
    SELECT r.project_id, r.id, pl.id
    FROM rounds r JOIN product_languages pl ON pl.project_id = r.project_id
    WHERE r.project_id = :project AND r.status = 'closed'
    """,
    # what each check of a past round took, as a round's close writes it, and a result in each
    """
    CREATE TEMP TABLE taken ON COMMIT DROP AS
    SELECT r.project_id, r.id AS round_id, r.started_at, c.id AS check_id, pl.id AS language_id
    FROM rounds r
    JOIN round_scope_nodes s ON s.round_id = r.id
    JOIN nodes place ON place.id = s.node_id
    JOIN nodes home ON home.path LIKE place.path || '%'
    JOIN checks c ON c.node_id = home.id
    JOIN product_languages pl ON pl.project_id = r.project_id
    WHERE r.project_id = :project AND r.status = 'closed'
      AND (c.languages = 'all'
           OR EXISTS (SELECT 1 FROM check_languages cl WHERE cl.check_id = c.id AND cl.product_language_id = pl.id))
    """,
    """
    INSERT INTO results (project_id, round_id, check_id, check_version, result, severity, tested_at, tester_id,
                         is_latest, product_language_id)
    SELECT project_id, round_id, check_id, 1,
           CASE WHEN check_id % 31 = 0 THEN 'fail' WHEN check_id % 97 = 0 THEN 'note' ELSE 'pass' END,
           CASE WHEN check_id % 31 = 0 THEN 'minor' END,
           started_at + (check_id % 300) * interval '1 minute', (CAST(:testers AS int[]))[1 + check_id % 30], true,
           language_id
    FROM taken
    """,
    """
    UPDATE rounds r SET checks_total = (SELECT count(DISTINCT t.check_id) FROM taken t WHERE t.round_id = r.id)
    WHERE r.project_id = :project AND r.status = 'closed'
    """,
)


def _copy(project: int, testers: list[int]) -> None:
    """Copy the checks, and write the past rounds with their results, in SQL. One transaction."""
    from app.infrastructure.sessions import across_projects
    from app.checks.models import Node
    from app.projects.models import Environment

    with across_projects() as session:
        environments = list(session.scalars(select(Environment.id).where(Environment.project_id == project)
                                            .order_by(Environment.id)))
        sections = list(session.scalars(select(Node.id).where(Node.project_id == project, Node.parent_id.is_(None))
                                        .order_by(Node.id)))
        values = {"project": project, "copies": COPIES, "past": PAST_ROUNDS, "old": OLD_ROUNDS, "owner": testers[0],
                  "testers": testers, "environments": environments, "sections": sections}
        for statement in COPY_STATEMENTS:
            session.execute(text(statement), {k: v for k, v in values.items() if f":{k}" in statement})


# The two running rounds as `rounds.start_rounds` writes them, over the whole tree in the first two environments,
# numbered after the past rounds; the first takes the five languages and is in the owner's view, as an enter writes it;
# the fresh one takes the first language alone, so the budget adds the four others.
START_STATEMENTS = (
    """
    INSERT INTO rounds (project_id, number, status, scope, environment_id, release_id, started_by, started_at)
    SELECT :project, :past + n, 'running', 'tree', (CAST(:environments AS int[]))[n], :release, :owner, now()
    FROM generate_series(1, 2) AS n
    """,
    """
    INSERT INTO round_languages (project_id, round_id, product_language_id)
    SELECT r.project_id, r.id, pl.id
    FROM rounds r JOIN product_languages pl ON pl.project_id = r.project_id
    WHERE r.project_id = :project AND r.status = 'running'
      AND ((r.number = :past + 1 AND pl.sort_order < 5) OR pl.sort_order = 1)
    """,
    """
    INSERT INTO round_views (project_id, person_id, round_id)
    SELECT :project, :owner, id FROM rounds WHERE project_id = :project AND number = :past + 1
    """,
)


def _start(places: dict) -> tuple[int, int]:
    """Start the two running rounds in SQL, and return (the running one in view, the fresh one). One transaction."""
    from app.infrastructure.sessions import across_projects
    from app.rounds.models import Round
    from app.rounds import state

    values = {"project": places["project"], "past": PAST_ROUNDS, "owner": places["owner"],
              "environments": places["environments"][:2], "release": places["release"]}
    with across_projects() as session:
        for statement in START_STATEMENTS:
            session.execute(text(statement), {k: v for k, v in values.items() if f":{k}" in statement})
        rounds = list(session.scalars(select(Round.id).where(Round.project_id == places["project"],
                                                             Round.status == "running").order_by(Round.number)))
        state.open_round(session, rounds)  # as start_rounds writes them
    return rounds[0], rounds[1]


def _rebuild_counters(owner: int) -> None:
    """Fill the project's counters from the codes and round numbers the SQL wrote, so the API's next ones follow them."""
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.infrastructure import counters

    with in_project(SLUG, ProvenPerson(person_id=owner, session_id=None, ip=None, lang="en")) as ctx:
        counters.rebuild(ctx.session)


# A third of the checks recorded in the running round, in every language they take but one in ten, which is left with a
# language to record (partial); some failed, blocked or unclear. Then each branch handed to a tester in turn.
RECORD_STATEMENTS = (
    """
    INSERT INTO results (project_id, round_id, check_id, check_version, result, severity, note, tested_at, tester_id,
                         is_latest, product_language_id)
    SELECT c.project_id, :round, c.id, 1,
           CASE WHEN c.id % 23 = 0 THEN 'fail' WHEN c.id % 41 = 0 THEN 'blocked' WHEN c.id % 53 = 0 THEN 'unclear'
                ELSE 'pass' END,
           CASE WHEN c.id % 23 = 0 THEN 'minor' END,
           CASE WHEN c.id % 23 = 0 THEN NULL WHEN c.id % 41 = 0 THEN 'waits for the build'
                WHEN c.id % 53 = 0 THEN 'which field is meant?' END,
           now() - (c.id % 600) * interval '1 minute', (CAST(:testers AS int[]))[1 + c.id % 30], true, pl.id
    FROM checks c JOIN product_languages pl ON pl.project_id = c.project_id
    WHERE c.project_id = :project AND c.id % 10 < 3
      AND (c.languages = 'all'
           OR EXISTS (SELECT 1 FROM check_languages cl WHERE cl.check_id = c.id AND cl.product_language_id = pl.id))
      AND (c.id % 10 < 2 OR pl.sort_order = 1) AND pl.sort_order < 5
    """,
    """
    INSERT INTO round_parts (project_id, round_id, node_id, holder_id, act, done_by, at)
    SELECT n.project_id, :round, n.id, (CAST(:testers AS int[]))[1 + (row_number() OVER (ORDER BY n.id))::int % 30],
           'assign', :owner, now()
    FROM nodes n WHERE n.project_id = :project AND n.parent_id IS NOT NULL
    """,
)


def _record(project: int, round_id: int, owner: int, testers: list[int]) -> None:
    """Record a third of the running round and hand its branches out, in SQL. One transaction."""
    from app.infrastructure.sessions import across_projects

    values = {"project": project, "round": round_id, "owner": owner, "testers": testers}
    with across_projects() as session:
        for statement in RECORD_STATEMENTS:
            session.execute(text(statement), {k: v for k, v in values.items() if f":{k}" in statement})


def _tickets(project: int) -> None:
    """Open a hundred bugs through the commands, each on a check that failed in the running round."""
    from app.infrastructure.sessions import across_projects
    from app.checks.models import Check

    with across_projects() as session:
        codes = list(session.scalars(select(Check.code).where(Check.project_id == project, Check.id % 23 == 0,
                                                              Check.id % 10 < 3).order_by(Check.id).limit(TICKETS)))
    large = Build(SLUG)
    for code in codes:
        large.ticket(title=f"Fails on {code}", check=code, steps="1. Open the screen")


def _ticket_history(places: dict, testers: list[int]) -> None:
    """Grow the tickets to their size through the commands, each act in its own transaction.

    1,900 tickets opened by hand by the owner in the first section: 100 deferred, 100 left open and 1,700 closed, of
    which the last 1,500 are dated before the board's 30 days. Then the testers' comments, in turn: 199 on BUG-001,
    one on every other open or deferred ticket, and the rest on BUG-002, so the owner, their opener, has 500 lines.
    """
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.infrastructure.sessions import across_projects
    from app.tickets import commands as commands_tickets
    from app.infrastructure.models import Notification
    from app.tickets.models import Ticket
    from app.tickets.shapes import TicketAction, TicketCreate

    owner, section, project = places["owner"], places["sections"][0], places["project"]

    def act(person: int, code: str, action: TicketAction) -> None:
        with in_project(SLUG, ProvenPerson(person_id=person, session_id=None, ip=None, lang="en")) as ctx:
            commands_tickets.act_on_ticket(ctx, code, action)

    made: dict[str, list[tuple[str, str]]] = {}
    for share, count, kinds in (("old", OLD_CLOSED, KINDS), ("deferred", DEFERRED_TICKETS, KINDS[1:]),
                                ("open", OPEN_TICKETS, KINDS), ("closed", RECENTLY_CLOSED + LONG_CLOSED, KINDS)):
        for n in range(count):
            kind = kinds[n % len(kinds)]
            steps = {"steps_to_reproduce": "1. Open the screen"} if kind == "bug" else {}
            with in_project(SLUG, ProvenPerson(person_id=owner, session_id=None, ip=None, lang="en")) as ctx:
                code = commands_tickets.create_ticket(ctx, TicketCreate(
                    kind=kind, title=f"{share.capitalize()} {kind} {n + 1}", node_id=section, severity="major",
                    **steps)).code
            made.setdefault(share, []).append((kind, code))
    # The owner's older bell, read, before every other line: the testers' comments on the first old ticket
    oldest = made["old"][0][1]
    for n in range(OLD_BELL_LINES):
        act(testers[1 + n % TESTERS], oldest, TicketAction(action="comment", body=f"Old comment {n + 1}"))
    for kind, code in made["old"]:
        act(owner, code, TicketAction(action="close", close_reason="fixed" if kind == "bug" else "done"))
    _date_back([code for _, code in made["old"]], project)
    with across_projects() as session:
        session.execute(text(
            "UPDATE notifications SET created_at = now() - (400 + id % 330) * interval '1 day',"
            " read_at = now() - (400 + id % 330) * interval '1 day' WHERE person_id = :owner"), {"owner": owner})
    back = date.today() + timedelta(days=90)
    for _, code in made["deferred"]:
        act(owner, code, TicketAction(action="defer", body="Later", return_date=back))
    for kind, code in made["closed"]:
        act(owner, code, TicketAction(action="close", close_reason="fixed" if kind == "bug" else "done"))
    with across_projects() as session:
        session.execute(text(
            "UPDATE tickets SET closed_at = now() - (31 + id % 330) * interval '1 day',"
            " created_at = now() - (34 + id % 330) * interval '1 day'"
            " WHERE project_id = :project AND code = ANY(:codes)"),
            {"project": project, "codes": [code for _, code in made["closed"][RECENTLY_CLOSED:]]})
    others = [f"BUG-{n:03d}" for n in range(2, TICKETS + 1)] + [code for _, code in made["open"] + made["deferred"]]
    commented = ["BUG-001"] * (TIMELINE - 1) + others
    commented += ["BUG-002"] * (BELL_LINES - len(commented))
    for n, code in enumerate(commented):
        act(testers[1 + n % TESTERS], code, TicketAction(action="comment", body=f"Comment {n + 1}"))
    with across_projects() as session:
        tickets = session.scalar(select(func.count()).select_from(Ticket).where(Ticket.project_id == project))
        lines = session.scalar(select(func.count()).select_from(Notification).where(Notification.person_id == owner))
    with in_project(SLUG, ProvenPerson(person_id=owner, session_id=None, ip=None, lang="en")) as ctx:
        events = len(commands_tickets.ticket_read(ctx, "BUG-001").events)
        cards = len(commands_tickets.board(ctx).cards)
    every = TICKETS + OPEN_TICKETS + DEFERRED_TICKETS + RECENTLY_CLOSED + LONG_CLOSED + OLD_CLOSED + OLD_FIXES
    assert (tickets, events, lines, cards) == (every, TIMELINE, BELL_LINES + OLD_BELL_LINES, BOARD_CARDS), (
        tickets, events, lines, cards)


def _date_back(codes: list[str], project: int) -> None:
    """Date these tickets and their events 400 to 730 days back, before every window and period."""
    from app.infrastructure.sessions import across_projects

    with across_projects() as session:
        session.execute(text(
            "UPDATE tickets SET closed_at = now() - (400 + id % 330) * interval '1 day',"
            " created_at = now() - (403 + id % 330) * interval '1 day', updated_at = now() - (400 + id % 330) * interval '1 day'"
            " WHERE project_id = :project AND code = ANY(:codes)"), {"project": project, "codes": codes})
        # the timeline is append-only to the tool (a trigger refuses an update); the build dates its own rows back,
        # with the trigger off for this statement alone, in its transaction
        session.execute(text("ALTER TABLE timeline_events DISABLE TRIGGER USER"))
        session.execute(text(
            "UPDATE timeline_events e SET created_at = t.created_at + (e.id % 1440) * interval '1 minute'"
            " FROM tickets t WHERE t.id = e.ticket_id AND t.project_id = :project AND t.code = ANY(:codes)"),
            {"project": project, "codes": codes})
        session.execute(text("ALTER TABLE timeline_events ENABLE TRIGGER USER"))


def _old_fixes(project: int, owner: int) -> None:
    """Open OLD_FIXES bugs on checks that failed in a past round, close them "fixed", and date them back.

    Each is linked to its check's first past fail, as a save that opens a bug links it, so `found_round()` reads a round.
    """
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.infrastructure.sessions import across_projects
    from app.tickets import commands as commands_tickets
    from app.checks.models import Check
    from app.tickets.shapes import TicketAction, TicketCreate

    with across_projects() as session:
        checks = list(session.scalars(select(Check.code).where(Check.project_id == project, Check.id % 31 == 0,
                                                               Check.id % 10 >= 3).order_by(Check.id).limit(OLD_FIXES)))
    codes = []
    for check in checks:
        with in_project(SLUG, ProvenPerson(person_id=owner, session_id=None, ip=None, lang="en")) as ctx:
            code = commands_tickets.create_ticket(ctx, TicketCreate(
                kind="bug", title=f"Old fix of {check}", severity="major", steps_to_reproduce="1. Open the screen",
                check_code=check)).code
            commands_tickets.act_on_ticket(ctx, code, TicketAction(action="close", close_reason="fixed"))
        codes.append(code)
    _date_back(codes, project)
    with across_projects() as session:
        linked = session.execute(text(
            "UPDATE tickets t SET (opened_by_result_id, found_round_id) = (SELECT r.id, r.round_id FROM results r"
            " WHERE r.check_id = t.check_id AND r.result = 'fail' ORDER BY r.tested_at LIMIT 1)"
            " WHERE t.project_id = :project AND t.code = ANY(:codes)"),
            {"project": project, "codes": codes}).rowcount
    assert len(codes) == linked == OLD_FIXES, (len(codes), linked)


def _ids(places: dict, running: int, fresh: int, testers: list[int]) -> dict:
    """Return what the pages and the acts are read with: a section and its first branch, the rounds, a check, and the
    ids a save, a start and the acts on parts need."""
    from app.infrastructure.sessions import across_projects
    from app.rounds.models import Round
    from app.checks.models import Check, Node
    from app.projects.models import ProductLanguage

    with across_projects() as session:
        closed = session.scalar(select(Round.id).where(Round.project_id == places["project"], Round.number == 100 + OLD_ROUNDS))
        check = session.scalar(select(Check.code).where(Check.project_id == places["project"], Check.id % 10 == 2)
                               .order_by(Check.id).limit(1))
        language = session.scalar(select(ProductLanguage.id).where(ProductLanguage.project_id == places["project"],
                                                                   ProductLanguage.sort_order == 1))
        others = list(session.scalars(select(ProductLanguage.id).where(ProductLanguage.project_id == places["project"],
                                                                       ProductLanguage.sort_order > 1)
                                      .order_by(ProductLanguage.sort_order)))
        last = session.scalar(select(ProductLanguage.id).where(ProductLanguage.project_id == places["project"],
                                                               ProductLanguage.sort_order == 5))
        unrecorded = list(session.scalars(select(Check.code).where(Check.project_id == places["project"])
                                          .order_by(Check.id.desc()).limit(4)))
        branch = session.scalar(select(Node.id).where(Node.parent_id == places["sections"][0])
                                .order_by(Node.sort_order).limit(1))
    return {"section": places["sections"][0], "branch": branch, "running": running, "fresh": fresh, "closed": closed, "check": check,
            "language": language, "other_languages": others, "last_language": last, "unrecorded": unrecorded, "free_environment": places["environments"][2],
            "owner": testers[0], "testers": testers[1:10], "sections": places["sections"][1:5]}


def _released(project: int, owner: int) -> None:
    """Write a release released 900 days ago, in SQL.

    No bug is older than the release, so each bug no result opened is found after it, approximate.
    """
    from app.infrastructure.sessions import across_projects

    with across_projects() as session:
        session.execute(text(
            "INSERT INTO releases (project_id, name, status, released_at, created_at, created_by)"
            " VALUES (:project, '4.0', 'released', now() - interval '900 days', now() - interval '950 days', :owner)"),
            {"project": project, "owner": owner})


def _finish(project: int, owner: int) -> None:
    """Give the owner the admin mark, so the admin's pages are read too, and refresh the planner's statistics."""
    from app.infrastructure.sessions import across_projects

    with across_projects() as session:
        session.execute(text("UPDATE people SET is_admin = true WHERE id = :owner"), {"owner": owner})
        session.execute(text("ANALYZE"))
