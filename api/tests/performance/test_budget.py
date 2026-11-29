"""The budget every page and act keeps at the size the tool is built for: its shared buffers, its bytes, its time.

Each page is the one read its row in web/src/lib/pages.ts sends, and the frame's reads beside them: a page added there
joins the budget, or fails here until it has a path and a ceiling. Each is sent once to warm, then three times; the
third's buffers are held to BUFFERS, each page's answer to BYTES, and the middle time is printed beside
them, against the 300ms a page and 200ms a save. A send that runs past the statement timeout fails. The acts on parts are saves.
"""
import math
import random
import re
import statistics
import threading
import time
import uuid
from contextlib import nullcontext
from pathlib import Path

import pytest
from psycopg.errors import QueryCanceled
from sqlalchemy import delete, select
from sqlalchemy import text as sql_text
from sqlalchemy.exc import OperationalError

from app.identity.proven import ProvenPerson
from app.projects.world import answer_once, in_project
from app.infrastructure.sessions import across_projects
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.checks.models import DraftCheck, Node
from app.infrastructure.models import Notification
from app.views.shapes import ResultRecorded
from app.checks.shapes import CheckCreate, StepIn
from app.checks import drafts
from tests.build import AGENT_KEY, person_id
from tests.entries.conftest import OWNER, Identity
from tests.performance.large_project import BOARD_CARDS, SLUG
from app.views import commands as commands_views

pytestmark = pytest.mark.performance

MARGIN = 1.10
# Each read's and act's shared buffers at the large project's size. A change that moves
# one on purpose writes the new number and says why; the test fails past it × MARGIN. The times are printed only: one
# page's moved 15-20% between runs, and a real loss went unseen.
BUFFERS: dict[str, int] = {
    "GET /api/admin/accounts": 10,
    "GET /api/admin/accounts, 20,000 old sessions": 11,  # the account's last sign-in, no session read
    "GET /api/p/{slug}/members, after the daily job over 20,000 old sessions": 259,  # 560 without the delete
    "POST /api/p/{slug}/nodes/{node_id}/activate": 46871,  # which of the place's checks joined, read before and after by their place (107,892 by the ids under it); the node page it answers with
    "POST /api/p/{slug}/nodes/{node_id}/deactivate": 46158,  # the same (106,163 before)
    "GET /api/admin/projects": 12940,  # Counts every project row by design; grows with the history
    "GET /api/admin/security-log": 9,  # the log holds the line `roles_changed` that `new_project` writes when the owner of `PEOPLE` leaves the developer's role
    "GET /api/admin/settings": 5,  # the page reads the queue's failures and the admin's address
    "GET /api/lookups": 11,
    "GET /api/me": 7,
    "GET /api/me/agents": 6,
    "GET /api/me/home": 35348,
    "GET /api/me/invitations": 3,
    "GET /api/me/notifications": 101,  # the unread count read from its index alone (2,576 when a sample of the table chose the reader's every line)
    "GET /api/me/projects": 14382,  # The history doubled; bounded by the running rounds' blocked and unclear checks, the tables bigger
    "GET /api/me/security-log": 5,  # as the admin's, the line `new_project` writes
    "GET /api/me/tasks": 35176,
    "GET /api/me/tasks, a tester who holds places": 47996,  # each row's last acts from its balances: 116,569 when it read the person's every result
    "GET /api/me/home, a tester who holds places": 48009,  # Home carries My tasks: 116,582 before
    "GET /api/p/{slug}/drafts/{batch_id}": 350,  # The history doubled; bounded by a batch of 100 drafts, the tables bigger
    "GET /api/p/{slug}/board": 1330,  # The project's tickets
    "GET /api/p/{slug}/bootstrap": 644,  # the read alone: it no longer looks up the membership to keep the last project
    "GET /api/p/{slug}/checks/{code}": 7500,  # the places out of use read once, as a set (`tree.is_live`): 8,988 before
    "GET /api/p/{slug}/counts": 14636,  # The history doubled; bounded by the running rounds' blocked and unclear checks, the tables bigger
    "GET /api/p/{slug}/library": 1204,
    "GET /api/p/{slug}/members": 263,  # what a member holds is the "Held by" rule over the open tickets
    "GET /api/p/{slug}/nodes/{node_id}": 32804,  # No check but the open window of 104; the project's tickets; no closed ticket
    "GET /api/p/{slug}/nodes/{node_id}/checks": 10748,  # A window of 104 of one place
    "GET /api/p/{slug}/nodes/{node_id}/tickets/closed": 152,  # 100 closed bugs of the first section
    "GET /api/p/{slug}/nodes/{node_id}/tiles": 2515,
    "GET /api/p/{slug}/releases/rounds": 46,  # "No release"'s next 10
    "GET /api/p/{slug}/checks/{code}/history": 47,  # The history's next 10, the check's states in them
    "GET /api/p/{slug}/releases": 7321,  # the places out of use read once, as a set (`tree.is_live`): 21,739 before
    "GET /api/p/{slug}/round": 5658,  # its newest results read by the round's index on its states (65,903 when it read all 15,000 and every result)
    "GET /api/p/{slug}/round, 100 tickets found in it": 5709,  # the same, and its own tickets' events
    "GET /api/p/{slug}/rounds/compare": 5289,  # The history doubled; bounded by the two rounds' results, the tables bigger
    "GET /api/p/{slug}/rounds/{round_id}/report": 25328,  # The comparison, the partial checks and the tickets read what the report shows; the testers' count and the failed rows read the choice the state rows keep
    "GET /api/p/{slug}/reports/quality": 1510,  # the bugs found after a release matched, 50 listed and counted in SQL, the count read from `ix_tickets_bugs_created` alone (1591 with the released release before); the closed rounds' balances, their regressions in one statement, the tree once
    "GET /api/p/{slug}/reports/flow": 328,  # The history doubled; bounded by the period's tickets and their events, the tables bigger
    "GET /api/p/{slug}/reports/hot-spots": 674,  # the tree once, the period's balances and bugs grouped by place, the live checks by place, the stored patterns
    "GET /api/p/{slug}/reports/team": 1845,  # the members, the latest results of the period's rounds by tester, the tickets opened, the unclear checks, the fix and verdict events since the period's start
    "GET /api/p/{slug}/reports/my-performance": 1908,  # the same, and the reader's fixes over 4 months
    "GET /api/p/{slug}/reports/stability": 2071,  # the stored patterns' page of 10 and 7 counts, the 50 most versions, the 50 untaken; 50 untaken checks listed, each one's newest state by its index
    "GET /api/p/{slug}/reports/stability, 5,000 unstable": 47181,  # the same over 5,000 stored rows; the places out of use read once, as a set (`tree.is_live`): 87,177 when each row's check asked it
    "a round closed: its patterns": 11647,  # The history doubled; bounded by the 4 windows' states and their fixes, the tables bigger; a state row 88 → 98 bytes
    "a round closed, 5,000 unstable: its patterns": 13305,  # The history doubled; bounded by the same with 5,000 candidates, the tables bigger; a state row 88 → 98 bytes
    "GET /api/p/{slug}/rounds/{round_id}/sections": 36,  # The balances, not a row a check
    "GET /api/p/{slug}/security-log": 11,  # as the admin's, the line `new_project` writes
    "GET /api/p/{slug}/settings": 12206,
    "GET /api/p/{slug}/tickets/closed": 125,  # The project's tickets
    "GET /api/p/{slug}/tickets/{code}": 451,  # The project's tickets
    "PUT /api/p/{slug}/rounds/{round_id}/results/{code}": 2221,
    "POST /api/p/{slug}/drafts/accept": 18001,  # a hundred drafts accepted in one write
    "POST /api/p/{slug}/rounds": 3761,  # The history doubled; bounded by the round's scope, the tables bigger
    "POST /api/p/{slug}/rounds/{round_id}/product-languages": 3585,
    "POST /api/p/{slug}/rounds/{round_id}/product-languages (recorded)": 361599,  # A state row 88 → 98 bytes
    "POST /api/p/{slug}/rounds/{round_id}/close": 16059,  # The running round closed; each state row holds its check's choice of languages already
    "DELETE /api/p/{slug}/members/{person_id}": 370,  # 347 + the 23 buffers of the log line's insert
    "DELETE /api/p/{slug}/members/{person_id}, holding the round": 3661,
    "POST /api/me/invitations/{invitation_id}/accept, a member who held branches": 18451,  # the balances again at the places their parts are on and under (57,633 at the round's every place)
    "POST …/parts/assign, a section": 31883,  # the holder's and the part's done_by's results in the round, for the balances' last acts (21,655 before)
    "POST …/parts/assign, the whole round": 15804,  # the same (24,053 before)
    "POST …/parts/give-back, a section": 21676,
    "POST …/parts/take, a section": 31882,  # the same (21,698 before)
    "agent read_check": 4999,  # The check page without the round's strip: its check, place and neighbours read once
    "agent rounds": 21710,  # The running rounds (their partial checks most of it) and the newest 10 closed
    "agent read_ticket": 47,  # The ticket without the board's lanes: the ticket and its team read once
}
# Each page's answer in bytes, as the browser receives it unzipped, at the large project's size with its tickets. Held
# as BUFFERS is: a change that moves one on purpose writes the new number and says why; the test fails past it ×
# MARGIN. The bell's is held by MOST_LINES: it answers 200 of the owner's 500 lines.
BYTES: dict[str, int] = {
    "GET /api/admin/accounts": 454,
    "GET /api/admin/projects": 190,
    "GET /api/admin/security-log": 377,  # the answer carries the line `new_project` writes
    "GET /api/admin/settings": 298,  # the answer carries the Email part
    "GET /api/lookups": 6842,  # two security log types, a changed email asked and cancelled
    "GET /api/me": 280,  # the new email that waits, with `email_on`; the time zone; the tool's address
    "GET /api/me/agents": 216,  # the required drafts_on field adds 18 bytes to the one agent's answer; the token's ending
    "GET /api/me/home": 191394,
    "GET /api/me/invitations": 2,
    "GET /api/me/notifications": 110434,
    "GET /api/me/projects": 427,
    "GET /api/me/security-log": 37,
    "GET /api/me/tasks": 191220,
    "GET /api/p/{slug}/drafts/{batch_id}": 22214,  # 100 draft texts
    "GET /api/p/{slug}/board": 211183,
    "GET /api/p/{slug}/bootstrap": 13044,  # each person carries the work they can be assigned, the deferred status its kinds
    "GET /api/p/{slug}/checks/{code}": 70887,
    "GET /api/p/{slug}/counts": 32708,
    "GET /api/p/{slug}/library": 17950,
    "GET /api/p/{slug}/members": 9033,  # each member carries its allowed actions and the work they can be assigned
    "GET /api/p/{slug}/nodes/{node_id}": 147663,
    "GET /api/p/{slug}/nodes/{node_id}/checks": 53797,
    "GET /api/p/{slug}/nodes/{node_id}/tickets/closed": 39141,
    "GET /api/p/{slug}/nodes/{node_id}/tiles": 13890,
    "GET /api/p/{slug}/releases/rounds": 7539,  # "No release"'s next 10
    "GET /api/p/{slug}/checks/{code}/history": 774,  # The history's next 10
    "agent rounds": 59406,  # The running rounds and the newest 10 closed, as the agent reads them
    "GET /api/p/{slug}/releases": 201937,
    "GET /api/p/{slug}/round": 91460,
    "GET /api/p/{slug}/rounds/compare": 24663,  # The selects offer the newest 20 and the two compared
    "GET /api/p/{slug}/rounds/{round_id}/report": 280445,  # Each row carries every ticket of its check by design; grows with the check's tickets
    "GET /api/p/{slug}/reports/quality": 8542,  # the large project holds a released release, so the 50 bugs found after it are listed
    "GET /api/p/{slug}/reports/flow": 6411,
    "GET /api/p/{slug}/reports/hot-spots": 1424,  # one row a section
    "GET /api/p/{slug}/reports/team": 6216,  # one card a member
    "GET /api/p/{slug}/reports/my-performance": 639,
    "GET /api/p/{slug}/reports/stability": 5046,  # 50 untaken checks listed, since the checks are dated
    "GET /api/p/{slug}/rounds/{round_id}/sections": 22564,
    "GET /api/p/{slug}/security-log": 346,  # as the admin's, the line `new_project` writes
    "GET /api/p/{slug}/settings": 615,
    "GET /api/p/{slug}/tickets/closed": 40973,
    "GET /api/p/{slug}/tickets/{code}": 80282,
}
PAGES_TS = Path(__file__).resolve().parents[3] / "web" / "src" / "lib" / "pages.ts"

# 30 testers in one project, each saving once every 20 seconds, the slowest save in twenty
# within 400ms; the project's lock is not split.
STEADY_RATE = 30 / 20  # saves a second
STEADY_SAVES = 60
STEADY_P95_MS = 400


def _reads() -> set[str]:
    """Return the read of every page a signed-in person opens, and the frame's reads, as pages.ts names them."""
    source = PAGES_TS.read_text(encoding="utf-8")
    pages = re.findall(r"where: '(?:project|both)'[^\n]*?read: '([^']+)'", source)
    frame = re.search(r"FRAME_READS[^=]*= \[(.*?)\]", source, re.S).group(1)
    return set(pages) | set(re.findall(r"'([^']+)'", frame))


def _paths(ids: dict) -> dict[str, str]:
    """Return the address each read is sent to in the large project, as the owner."""
    p = f"/api/p/{SLUG}"
    return {
        "GET /api/me": "/api/me",
        "GET /api/lookups": "/api/lookups",
        "GET /api/me/notifications": "/api/me/notifications",
        "GET /api/me/home": "/api/me/home",
        "GET /api/me/projects": "/api/me/projects",
        "GET /api/me/tasks": "/api/me/tasks",
        "GET /api/me/security-log": "/api/me/security-log",
        "GET /api/me/agents": "/api/me/agents",
        "GET /api/me/invitations": "/api/me/invitations",
        "GET /api/admin/accounts": "/api/admin/accounts",
        "GET /api/admin/projects": "/api/admin/projects",
        "GET /api/admin/settings": "/api/admin/settings",
        "GET /api/admin/security-log": "/api/admin/security-log",
        "GET /api/p/{slug}/bootstrap": f"{p}/bootstrap",
        "GET /api/p/{slug}/drafts/{batch_id}": f"{p}/drafts/{ids['batch']}",
        "GET /api/p/{slug}/counts": f"{p}/counts",
        "GET /api/p/{slug}/round": f"{p}/round",
        "GET /api/p/{slug}/nodes/{node_id}": f"{p}/nodes/{ids['section']}",
        "GET /api/p/{slug}/library": f"{p}/library",
        "GET /api/p/{slug}/rounds/{round_id}/sections": f"{p}/rounds/{ids['running']}/sections",
        "GET /api/p/{slug}/checks/{code}": f"{p}/checks/{ids['check']}",
        "GET /api/p/{slug}/rounds/compare": f"{p}/rounds/compare?a={ids['closed']}&b={ids['running']}",
        "GET /api/p/{slug}/rounds/{round_id}/report": f"{p}/rounds/{ids['closed']}/report",
        "GET /api/p/{slug}/reports/quality": f"{p}/reports/quality",
        "GET /api/p/{slug}/reports/flow": f"{p}/reports/flow",
        "GET /api/p/{slug}/reports/stability": f"{p}/reports/stability",
        "GET /api/p/{slug}/reports/hot-spots": f"{p}/reports/hot-spots",
        "GET /api/p/{slug}/reports/team": f"{p}/reports/team",
        "GET /api/p/{slug}/reports/my-performance": f"{p}/reports/my-performance",
        "GET /api/p/{slug}/releases": f"{p}/releases",
        "GET /api/p/{slug}/board": f"{p}/board",
        "GET /api/p/{slug}/tickets/closed": f"{p}/tickets/closed",
        "GET /api/p/{slug}/tickets/{code}": f"{p}/tickets/BUG-001",
        "GET /api/p/{slug}/members": f"{p}/members",
        "GET /api/p/{slug}/security-log": f"{p}/security-log",
        "GET /api/p/{slug}/settings": f"{p}/settings",
    }


def _act_paths(ids: dict) -> dict[str, str]:
    """Return the address of each read an act on a page sends, which no page names in pages.ts: a page of tiles, of a place's checks, of a section's closed tickets."""
    return {"GET /api/p/{slug}/nodes/{node_id}/tiles": f"/api/p/{SLUG}/nodes/{ids['branch']}/tiles?limit=104",
            "GET /api/p/{slug}/releases/rounds": f"/api/p/{SLUG}/releases/rounds?offset=10",
            "GET /api/p/{slug}/checks/{code}/history": f"/api/p/{SLUG}/checks/{ids['check']}/history?offset=10",
            "GET /api/p/{slug}/nodes/{node_id}/checks":
                f"/api/p/{SLUG}/nodes/{ids['section']}/checks?place={ids['branch']}&limit=104",
            "GET /api/p/{slug}/nodes/{node_id}/tickets/closed":
                f"/api/p/{SLUG}/nodes/{ids['section']}/tickets/closed?kind=bug"}


def _measured(send, buffers, before=lambda: None) -> tuple[float | None, int | None]:
    """Return the middle of three timings of `send` after one to warm, in ms, and the third's shared buffers.

    `before` runs ahead of each `send`, outside the timing and the count. None, None when a statement ran out of time.
    """
    try:
        before()
        send()
        times = []
        for send_number in range(3):
            before()
            with buffers() if send_number == 2 else nullcontext([None]) as count:
                started = time.perf_counter()
                send()
                times.append((time.perf_counter() - started) * 1000)
    except OperationalError as error:  # the statement timeout (conftest.STATEMENT_TIMEOUT_MS), and nothing else
        if not isinstance(error.orig, QueryCanceled):
            raise
        return None, None
    except DomainError as error:  # the same timeout, answered by a command's transaction
        if error.code != "SERVER_BUSY":
            raise
        return None, None
    return statistics.median(times), count[0]


def _busy(response) -> None:
    """Raise SERVER_BUSY again from a REST answer: a statement out of time reaches a send as a 503."""
    if response.status_code == 503 and response.json().get("code") == "SERVER_BUSY":
        raise DomainError("SERVER_BUSY")


def _report(measures: dict[str, tuple[float | None, int | None]]) -> tuple[str, list[str]]:
    """Return the table of every time and count against its ceiling, and the names timed out, over or of no ceiling."""
    lines, over = [], []
    for name, (ms, count) in sorted(measures.items()):
        ceiling = BUFFERS.get(name)
        if ms is None:
            line = "timed out"
        elif ceiling is None:
            line = f"{ms:7.0f}ms {count:9} buffers, no ceiling for it in BUFFERS"
        else:
            line = f"{ms:7.0f}ms {count:9} buffers of {ceiling}"
        lines.append(f"{name:66} {line}")
        if ms is None or ceiling is None or count > ceiling * MARGIN:
            over.append(name)
    return "\n".join(lines), over


def _report_bytes(sizes: dict[str, int]) -> tuple[str, list[str]]:
    """Return the table of every answer's bytes against its ceiling, and the names over or of no ceiling."""
    lines, over = [], []
    for name, size in sorted(sizes.items()):
        ceiling = BYTES.get(name)
        lines.append(f"{name:66} {size:9} bytes" + (f" of {ceiling}" if ceiling is not None
                                                     else ", no ceiling for it in BYTES"))
        if ceiling is None or size > ceiling * MARGIN:
            over.append(name)
    return "\n".join(lines), over


def _agents_drafts(agent_id: int, node_id: int, count: int, label: str) -> list[int]:
    """Write a waiting batch through the draft engine and return its drafts' ids."""
    with in_project(SLUG, ProvenPerson(person_id=agent_id, session_id=None, ip=None, lang="en")) as ctx:
        data = [CheckCreate(node_id=node_id, element=f"Synthetic {label} {i}", check_type="boundary",
                            steps=[StepIn(action="Open", expected="Visible")]) for i in range(count)]
        return [draft.draft_id for draft in drafts.write(ctx.session, ctx.person, data, utcnow())]


@pytest.fixture
def waiting_drafts(client, ids) -> dict:
    """Write the waiting drafts on this test's copy: 50 batches of 10 across the branches, and one of 100.

    On the copy, not in the kept project: the kept project stays as it is. The lines they make are deleted, so the
    notifications are read as they are without drafts.
    """
    agent_id = person_id(AGENT_KEY)
    with in_project(SLUG, ProvenPerson(person_id=agent_id, session_id=None, ip=None, lang="en")) as ctx:
        ctx.person.drafts_on = True
        branches = list(ctx.session.scalars(select(Node.id).where(Node.parent_id.is_not(None)).order_by(Node.id)))
    for n in range(50):
        _agents_drafts(agent_id, branches[n % len(branches)], 10, f"branch draft {n}")
    first = _agents_drafts(agent_id, ids["section"], 100, "section draft")[0]
    with across_projects() as session:
        session.execute(delete(Notification).where(Notification.kind == "drafts_written"))
        session.execute(sql_text("ANALYZE draft_batches"))
        session.execute(sql_text("ANALYZE draft_checks"))
        batch = session.scalar(select(DraftCheck.batch_id).where(DraftCheck.id == first))
    return {"agent": agent_id, "batch": batch}


def test_every_page_keeps_its_budget(client, ids, timed_out, buffers, waiting_drafts):
    # Every page within 300ms on the server, at 50,000 checks, 5 languages, 200 past rounds
    # and 30 testers; held by its buffers. Mutations: the report's ceiling × 0.5, the test
    # fails naming the report; `took_at_close(round_id)` replaced by `takes_language(status=status)` in
    # `counted.language_rows_in`, the report's buffers go from 25,328 to about 231,000 and the test names it; a read added to _paths with no ceiling is named.
    # Each answer's bytes against BYTES; mutation: MOST_LINES = 500 in infrastructure/bell.py, the test
    # names the bell.
    reads, paths = _reads(), _paths({**ids, "batch": waiting_drafts["batch"]})
    assert len(reads) >= 20, f"pages.ts gave {len(reads)} reads: the pattern no longer matches it"
    assert reads == set(paths), f"reads with no path: {reads - set(paths)}; paths of no page: {set(paths) - reads}"
    cards = len(client.get(f"/api/p/{SLUG}/board", headers=OWNER).json()["cards"])
    assert cards == BOARD_CARDS, (f"the board holds {cards} cards, not {BOARD_CARDS}: the kept large project is older"
                                  " than its 30 days of closed tickets; build it again with RELAYQA_PERF_REBUILD=1")
    sizes: dict[str, int] = {}

    def sender(read, path):
        def send():
            response = client.get(path, headers=OWNER)
            _busy(response)
            assert response.status_code == 200, f"{path}: {response.status_code} {response.text[:200]}"
            sizes[read] = len(response.content)
        return send

    paths |= _act_paths(ids)
    table, over = _report({read: _measured(sender(read, paths[read]), buffers) for read in sorted(paths)})
    sized, too_big = _report_bytes(sizes)
    print(f"\n{table}\n{sized}")
    assert not over, f"over its buffers:\n{table}"
    assert not too_big, f"over its bytes:\n{sized}"


# A tester of the large project, who holds branches of its running round and has recorded there and across it.
HOLDER = Identity("tester01")


def test_my_tasks_and_home_keep_their_budget_as_a_tester(client, ids, timed_out, buffers):
    # My tasks and Home read as a tester who holds places: each row's last acts come with its balances, so the work is
    # bounded by the rows, never by the person's results (92,290 buffers in one statement before the last acts came with the balances). Mutation:
    # `my_tasks._checks` calls the old `_newest_results` again; both go over their ceilings.
    def sender(path):
        def send():
            response = client.get(path, headers=HOLDER)
            _busy(response)
            assert response.status_code == 200, f"{path}: {response.status_code} {response.text[:200]}"
            tasks = response.json().get("tasks", response.json())  # Home carries My tasks whole
            rows = [r for p in tasks["projects"] for r in p["checks"] if r["row"] == "section"]
            assert any(r["started"] for r in rows), f"{path}: the tester has no started row"
        return send

    table, over = _report({
        "GET /api/me/tasks, a tester who holds places": _measured(sender("/api/me/tasks"), buffers),
        "GET /api/me/home, a tester who holds places": _measured(sender("/api/me/home"), buffers),
    })
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_the_rounds_page_keeps_its_budget_when_its_events_are_scattered(client, ids, timed_out, buffers, raw_db):
    # Rows written by people at once interleave on disk, and the page read one buffer an event.
    # Mutation: the old single statement in dashboard.activity; the round page goes over its ceiling.
    # Odd ids first, then even: the neighbours in time lie apart on disk, as two connections writing in turn left them.
    raw_db.execute(sql_text("CREATE INDEX ix_scattered ON timeline_events ((id % 2), id)"))
    raw_db.execute(sql_text("CLUSTER timeline_events USING ix_scattered"))
    raw_db.execute(sql_text("ANALYZE timeline_events"))
    raw_db.commit()
    read = "GET /api/p/{slug}/round"

    def send():
        response = client.get(f"/api/p/{SLUG}/round", headers=OWNER)
        _busy(response)
        assert response.status_code == 200, response.text[:200]

    table, over = _report({read: _measured(send, buffers)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_the_rounds_page_keeps_its_budget_with_tickets_it_found(client, ids, timed_out, buffers, raw_db):
    # The kept project's tickets name no opening result, so the page's second read is measured here, on
    # this test's copy. Mutation: its ceiling 1; the test fails.
    made = raw_db.execute(sql_text(
        "UPDATE tickets t SET opened_by_result_id = r.id, found_round_id = :round"
        " FROM (SELECT check_id, min(id) AS id FROM results WHERE round_id = :round AND result = 'fail'"
        "       GROUP BY check_id) r"
        " WHERE t.check_id = r.check_id AND t.code LIKE 'BUG-%'"), {"round": ids["running"]}).rowcount
    raw_db.execute(sql_text("ANALYZE tickets"))
    raw_db.commit()
    assert made == 100, f"{made} tickets took an opening result"

    def send():
        response = client.get(f"/api/p/{SLUG}/round", headers=OWNER)
        _busy(response)
        assert response.status_code == 200, response.text[:200]
        assert any(a["kind"] == "event" for a in response.json()["activity"])

    table, over = _report({"GET /api/p/{slug}/round, 100 tickets found in it": _measured(send, buffers)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


# The owner's sign-ins of two years, each ended or expired, which the daily job has not yet deleted.
OLD_SESSIONS = 20_000


def test_the_accounts_and_members_reads_keep_their_budget_over_old_sessions(client, ids, timed_out, buffers, raw_db):
    # the kept project holds the live sessions alone, as the daily job leaves a server;
    # this test's copy holds 20,000 old ones beside them. The accounts page reads the account, so the old sessions
    # change nothing; the members page reads the account's sessions beside it, so the daily job, which the server
    # runs at its start, is what bounds it. Mutations: in `admin.accounts`, read the newest `AccountSession.created_at`
    # of every session again (the accounts page goes over its ceiling); in `accounts.delete_ended`, delete nothing
    # (the members page goes over its ceiling).
    from app.identity import commands as commands_identity

    raw_db.execute(sql_text(
        "INSERT INTO sessions (id, account_id, created_at, last_used_at, expires_at, ended_at)"
        " SELECT md5(n::text) || md5(n::text || 'x'), a.id, t, t, t + interval '30 days',"
        "        CASE WHEN n % 2 = 0 THEN t + interval '1 hour' END"
        " FROM accounts a, generate_series(1, :old) n,"
        "      LATERAL (SELECT now() - (31 + n % 700) * interval '1 day' - (n % 1440) * interval '1 minute' AS t) x"
        " WHERE a.person_id = :owner"), {"old": OLD_SESSIONS, "owner": ids["owner"]})
    raw_db.execute(sql_text("ANALYZE sessions"))
    raw_db.commit()

    def sender(path):
        def send():
            response = client.get(path, headers=OWNER)
            _busy(response)
            assert response.status_code == 200, response.text[:200]
        return send

    accounts = _measured(sender("/api/admin/accounts"), buffers)
    commands_identity.delete_ended_sessions()
    raw_db.execute(sql_text("ANALYZE sessions"))
    raw_db.commit()
    members = _measured(sender(f"/api/p/{SLUG}/members"), buffers)
    table, over = _report({"GET /api/admin/accounts, 20,000 old sessions": accounts,
                           "GET /api/p/{slug}/members, after the daily job over 20,000 old sessions": members})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


# The rounds of every environment's window, and the 5,000 live checks the stability's measure fails in each.
_WINDOWS_AND_PICKED = (
    "WITH windows AS (SELECT id FROM (SELECT id, row_number() OVER (PARTITION BY environment_id ORDER BY number DESC)"
    "                 AS place FROM rounds WHERE status = 'closed') ranked WHERE place <= 5),"
    " picked AS (SELECT id FROM checks WHERE is_active ORDER BY id LIMIT 5000)")


def _patterns_written(ids) -> None:
    """Write the project's stability patterns again, as its round closes would have."""
    from app.tickets import stability_patterns

    with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
        stability_patterns.rebuild(ctx.session)


def test_the_stability_page_keeps_its_budget_with_many_unstable_checks(client, ids, timed_out, buffers, raw_db):
    # The kept project holds 506 checks with a non-pass in its windows; here 5,000 live checks fail in
    # every round of every window, on this test's copy, and their patterns are written as the closes would have. The
    # page reads a page of 10 of them and the 7 counts; a close works its 4 windows out again for the checks whose strip
    # moved, measured first on the project as kept. The states the measure
    # changes are put back after it, so the end-of-test check finds the history's.
    newest = raw_db.execute(sql_text("SELECT id FROM rounds WHERE status = 'closed' ORDER BY number DESC")).scalar()

    def close():
        from app.rounds.models import Round
        from app.tickets import stability_patterns

        with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
            stability_patterns.round_closed(ctx.session, ctx.session.get(Round, newest))

    as_kept = _measured(close, buffers)
    raw_db.execute(sql_text(_WINDOWS_AND_PICKED + " SELECT s.* INTO TEMP TABLE kept_states FROM check_states s"
                            " WHERE s.round_id IN (SELECT id FROM windows) AND s.check_id IN (SELECT id FROM picked)"))
    made = raw_db.execute(sql_text(_WINDOWS_AND_PICKED +
        " INSERT INTO check_states (project_id, round_id, check_id, node_id, counted, outcome, tested_at, steps_total,"
        "                           steps_recorded, partial, walked, finished)"
        " SELECT c.project_id, w.id, c.id, c.node_id, true, 'fail', now(), 1, 1, false, true, true"
        " FROM windows w CROSS JOIN picked p JOIN checks c ON c.id = p.id"
        " ON CONFLICT (round_id, check_id) DO UPDATE SET outcome = 'fail'")).rowcount
    raw_db.execute(sql_text("ANALYZE check_states"))
    raw_db.commit()
    try:
        assert made == 5000 * 15, f"{made} states fail"
        _patterns_written(ids)

        def read():
            response = client.get(f"/api/p/{SLUG}/reports/stability", headers=OWNER)
            _busy(response)
            assert response.status_code == 200, response.text[:200]
            assert response.json()["total"] >= 5000 and len(response.json()["checks"]) == 10

        table, over = _report({"GET /api/p/{slug}/reports/stability, 5,000 unstable": _measured(read, buffers),
                               "a round closed: its patterns": as_kept,
                               "a round closed, 5,000 unstable: its patterns": _measured(close, buffers)})
        print(f"\n{table}")
        assert not over, f"over its buffers:\n{table}"
    finally:
        raw_db.rollback()
        raw_db.execute(sql_text(_WINDOWS_AND_PICKED + " DELETE FROM check_states WHERE round_id IN (SELECT id FROM windows)"
                                " AND check_id IN (SELECT id FROM picked)"))
        raw_db.execute(sql_text("INSERT INTO check_states SELECT * FROM kept_states"))
        raw_db.commit()
        _patterns_written(ids)


def test_a_rounds_close_reads_no_fix_older_than_its_windows(client, ids, timed_out, buffers, raw_db):
    # A close read every ticket the project ever closed "fixed", and looked up the round each
    # was found in; the kept project closed none, so the budget saw nothing. Here every ticket of this copy is closed
    # "fixed" before the oldest round, and the close keeps the budget of the project as kept. Mutation: `_fixes` drops
    # `Ticket.closed_at >= since`; the test fails naming the close. The tickets are put back after the measure.
    raw_db.execute(sql_text("SELECT id, status, close_reason, closed_at INTO TEMP TABLE kept_tickets FROM tickets"))
    made = raw_db.execute(sql_text("UPDATE tickets SET status = 'closed', close_reason = 'fixed',"
                                   " closed_at = (SELECT min(started_at) FROM rounds) - interval '1 day'")).rowcount
    raw_db.execute(sql_text("ANALYZE tickets"))
    raw_db.commit()
    try:
        assert made >= 1000, f"{made} tickets: too few to see a read of each"
        newest = raw_db.execute(sql_text("SELECT id FROM rounds WHERE status = 'closed' ORDER BY number DESC")).scalar()

        def close():
            from app.rounds.models import Round
            from app.tickets import stability_patterns

            with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
                stability_patterns.round_closed(ctx.session, ctx.session.get(Round, newest))

        measured = _measured(close, buffers)
        table, over = _report({"a round closed: its patterns": measured})
        print(f"\n{made} tickets closed \"fixed\" before the oldest round\n{table}")
        assert not over, f"over its buffers:\n{table}"
    finally:
        raw_db.rollback()
        raw_db.execute(sql_text("UPDATE tickets t SET status = k.status, close_reason = k.close_reason,"
                                " closed_at = k.closed_at FROM kept_tickets k WHERE k.id = t.id"))
        raw_db.commit()


def test_a_save_keeps_its_budget(client, ids, timed_out, buffers):
    # A save within 200ms. A save is a result recorded, the act a tester repeats through every round. Each save is
    # a check of the fresh round never recorded, in its first language. Mutation: its ceiling 1; the test fails.
    # The owner takes the fresh round first, outside the measure: a check is recorded on once it is taken.
    taken = client.post(f"/api/p/{SLUG}/rounds/{ids['fresh']}/parts/take", json={}, headers=OWNER)
    assert taken.status_code == 200, taken.text[:200]
    codes = iter(ids["unrecorded"])

    def send():
        code = next(codes)
        response = client.put(f"/api/p/{SLUG}/rounds/{ids['fresh']}/results/{code}", headers=OWNER,
                              json={"result": "pass", "product_language_id": ids["language"]})
        _busy(response)
        assert response.status_code == 200, f"{code}: {response.status_code} {response.text[:200]}"

    table, over = _report({"PUT /api/p/{slug}/rounds/{round_id}/results/{code}": _measured(send, buffers)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_a_round_start_keeps_its_budget(client, ids, timed_out, buffers):
    # The build writes its running rounds in SQL, so a round's start is measured here, a save
    # within 200ms. Each start is a round over the whole tree in the environment no running round holds, with a build of
    # its own, so none overlaps the one before it. Mutation: its ceiling 1; the test fails.
    builds = iter(range(1, 5))

    def send():
        response = client.post(f"/api/p/{SLUG}/rounds", headers=OWNER,
                               json={"environment_ids": [ids["free_environment"]], "build": f"budget-{next(builds)}"})
        _busy(response)
        assert response.status_code == 201, f"{response.status_code} {response.text[:200]}"

    table, over = _report({"POST /api/p/{slug}/rounds": _measured(send, buffers)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_a_language_added_to_a_round_keeps_its_budget(client, ids, timed_out, buffers):
    # A language added to a round writes no row a check; its balances are worked out again,
    # a save within 200ms. Each run adds to the fresh round, which took the first language alone, one of the four
    # others. Mutation: its ceiling 1; the test fails.
    languages = iter(ids["other_languages"])
    assert len(ids["other_languages"]) == 4, ids["other_languages"]

    def send():
        response = client.post(f"/api/p/{SLUG}/rounds/{ids['fresh']}/product-languages", headers=OWNER,
                               json={"product_language_id": next(languages)})
        _busy(response)
        assert response.status_code == 200, f"{response.status_code} {response.text[:200]}"

    table, over = _report({"POST /api/p/{slug}/rounds/{round_id}/product-languages": _measured(send, buffers)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_a_language_added_to_a_recorded_round_keeps_its_budget(client, ids, timed_out, buffers):
    # A language added to the running round, a third of its checks recorded and every
    # branch handed out; it took 4.8s by `state.post`, 1.2s by `state.language_added` (held to 1,500ms and
    # by its buffers). One run alone: the round takes the language once. Mutation: in
    # rounds.add_round_language, call `state.post(session, [rnd.id])` again; the test fails.
    with buffers() as count:
        started = time.perf_counter()
        response = client.post(f"/api/p/{SLUG}/rounds/{ids['running']}/product-languages", headers=OWNER,
                               json={"product_language_id": ids["last_language"]})
        elapsed = (time.perf_counter() - started) * 1000
    assert response.status_code == 200, f"{response.status_code} {response.text[:200]}"
    table, over = _report({"POST /api/p/{slug}/rounds/{round_id}/product-languages (recorded)": (elapsed, count[0])})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_a_rounds_close_keeps_its_budget(client, ids, timed_out, buffers):
    # A close writes each state row's choice of languages, and a write
    # with no ceiling is how the closed round's report went unseen. The running round, a third of its checks
    # recorded and every branch handed out, closed through its route. One run alone: a round closes once.
    # Mutation: its ceiling 1; the test fails.
    with buffers() as count:
        started = time.perf_counter()
        response = client.post(f"/api/p/{SLUG}/rounds/{ids['running']}/close", headers=OWNER)
        elapsed = (time.perf_counter() - started) * 1000
    assert response.status_code == 200, f"{response.status_code} {response.text[:200]}"
    table, over = _report({"POST /api/p/{slug}/rounds/{round_id}/close": (elapsed, count[0])})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_the_acts_on_parts_keep_their_budget(client, ids, timed_out, buffers):
    # An act on a part is a save, within 200ms. They once took 1.7s to 6.5s,
    # and a removal of a member who held a whole round failed. In order, since each act moves who holds what: four
    # members removed, each holding the branches the build handed them; a fifth tester removed by the admin comes
    # back, four times; a section, then the whole round, assigned to them; four more members removed, each handed the
    # whole round first (the removal that once failed); the round assigned to the owner; four sections given back by the owner,
    # then taken from the pool. Mutation: their ceilings 1; the test fails naming the seven acts.
    assert len(ids["testers"]) == 9 and len(ids["sections"]) == 4, ids
    parts = f"/api/p/{SLUG}/rounds/{ids['running']}/parts"
    removed, given_back, taken = iter(ids["testers"][:4]), iter(ids["sections"]), iter(ids["sections"])
    receiver, holders = ids["testers"][4], iter(ids["testers"][5:])

    def act(method, path, body, expected=200):
        response = client.request(method, path, json=body, headers=OWNER)
        _busy(response)
        assert response.status_code == expected, f"{path}: {response.status_code} {response.text[:200]}"

    measures = {"DELETE /api/p/{slug}/members/{person_id}":
                _measured(lambda: act("DELETE", f"/api/p/{SLUG}/members/{next(removed)}", None, 204), buffers)}
    # The fifth comes back after the admin suspended them and removed them from every project, which keeps their
    # parts: they hold the build's branches again, and the round's every balance is worked out again
    # (`state.rebalance`, the last acts by `state._last_acts`).
    admin = f"/api/admin/accounts/{receiver}"
    back = Identity(f"tester{ids['testers'].index(receiver) + 1:02d}")
    client.get("/api/me", headers=back)  # their account, which the invitation names
    invitation = None

    def invite_back():
        nonlocal invitation
        act("POST", f"{admin}/suspend", {"remove_from_projects": True}, 204)
        act("POST", f"{admin}/reactivate", None, 204)
        back.sign_in_again()
        response = client.post(f"/api/p/{SLUG}/invitations", json={"email": f"{back.key}@example.com",
                                                                  "roles": ["tester"]}, headers=OWNER)
        assert response.status_code == 201, response.text[:200]
        invitation = response.json()["id"]

    def come_back():
        response = client.post(f"/api/me/invitations/{invitation}/accept", headers=back)
        _busy(response)
        assert response.status_code == 200, f"{response.status_code} {response.text[:200]}"

    measures["POST /api/me/invitations/{invitation_id}/accept, a member who held branches"] = _measured(
        come_back, buffers, before=invite_back)
    measures["POST …/parts/assign, a section"] = _measured(
        lambda: act("POST", f"{parts}/assign", {"node_id": ids["section"], "person_id": receiver}), buffers)
    measures["POST …/parts/assign, the whole round"] = _measured(
        lambda: act("POST", f"{parts}/assign", {"person_id": receiver}), buffers)
    holder = None

    def hand_the_round():
        nonlocal holder
        holder = next(holders)
        act("POST", f"{parts}/assign", {"person_id": holder})

    measures["DELETE /api/p/{slug}/members/{person_id}, holding the round"] = _measured(
        lambda: act("DELETE", f"/api/p/{SLUG}/members/{holder}", None, 204), buffers, before=hand_the_round)
    act("POST", f"{parts}/assign", {"person_id": ids["owner"]})  # the owner holds the round: what they give back
    measures["POST …/parts/give-back, a section"] = _measured(
        lambda: act("POST", f"{parts}/give-back", {"node_id": next(given_back), "reason": "the budget"}), buffers)
    measures["POST …/parts/take, a section"] = _measured(
        lambda: act("POST", f"{parts}/take", {"node_id": next(taken)}), buffers)
    table, over = _report(measures)
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_a_place_enabled_again_keeps_its_budget(client, ids, timed_out, buffers):
    # The act reads which of the place's checks joined before and after: the largest section held by a tester, so its
    # holder is told. Mutation: their ceilings 1; the test fails naming the two acts.
    node = f"/api/p/{SLUG}/nodes/{ids['section']}"
    assign = client.post(f"/api/p/{SLUG}/rounds/{ids['running']}/parts/assign",
                         json={"node_id": ids["section"], "person_id": ids["testers"][0]}, headers=OWNER)
    assert assign.status_code == 200, assign.text[:200]

    def act(state):
        response = client.post(f"{node}/{state}", headers=OWNER)
        _busy(response)
        assert response.status_code == 200, f"{state}: {response.status_code} {response.text[:200]}"

    measures = {
        "POST /api/p/{slug}/nodes/{node_id}/activate": _measured(lambda: act("activate"), buffers, before=lambda: act("deactivate")),
        "POST /api/p/{slug}/nodes/{node_id}/deactivate": _measured(lambda: act("deactivate"), buffers, before=lambda: act("activate")),
    }
    table, over = _report(measures)
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"


def test_the_agents_reads_keep_their_budget(ids, timed_out, buffers):
    # An agent's read of a check or a ticket builds no page's strip, so it costs less than its
    # page. Each is the command its tool calls, in-process, as the owner: the large project has no agent. Mutation: in
    # commands/checks.py, `check_read` returns `check_page(ctx, code)`; the test fails naming `agent read_check`.
    # The agent's rounds carried every round of the project into its context, held by its answer's
    # bytes (its buffers are the running rounds' partial checks); mutation: `round_list` carries every round, the test
    # fails naming `agent rounds`.
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.rounds import commands as commands_rounds
    from app.tickets import commands as commands_tickets

    def sender(read):
        def send():
            with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
                read(ctx)
        return send

    table, over = _report({
        "agent read_check": _measured(sender(lambda ctx: commands_views.check_read(ctx, ids["check"])), buffers),
        "agent read_ticket": _measured(sender(lambda ctx: commands_tickets.ticket_read(ctx, "BUG-001")), buffers),
        "agent rounds": _measured(sender(lambda ctx: commands_rounds.round_list(ctx)), buffers),
    })
    with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
        sized, too_big = _report_bytes({"agent rounds": len(commands_rounds.round_list(ctx).model_dump_json())})
    print(f"\n{table}\n{sized}")
    assert not over, f"over its buffers:\n{table}"
    assert not too_big, f"over its bytes:\n{sized}"


def test_a_projects_steady_saves_keep_their_wait(ids, timed_out, monkeypatch):
    # Every save of a project waits for its lock, from its first read to its commit. The saves arrive
    # at STEADY_RATE, at moments drawn from a fixed seed, each in its own thread and transaction, as the owner: the
    # lock is the project's, whoever saves. Each is a field check of the fresh round with no result. The middle and
    # p95 of the saves and of their waits for the lock are printed; the saves' p95 is held. Mutation:
    # `time.sleep(0.3)` after `hold_running` in services/results.check_save; the test fails.
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.rounds.models import Result
    from app.checks.models import Check
    from app.rounds import commands as rounds_commands
    from app.workflows import record_result as workflows_record_result
    from app.rounds.shapes import PartIn, ResultIn
    from app.projects import write_lock

    owner = ProvenPerson(ids["owner"], None, None, "en")
    with in_project(SLUG, owner) as ctx:  # the fresh round taken first: a check is recorded on once taken
        rounds_commands.take_part(ctx, ids["fresh"], PartIn())
    with in_project(SLUG, owner) as ctx:
        codes = list(ctx.session.scalars(
            select(Check.code).where(Check.is_active, Check.check_kind == "field",
                                     Check.id.not_in(select(Result.check_id).where(Result.round_id == ids["fresh"])))
            .order_by(Check.id.desc()).limit(STEADY_SAVES + 1)))
    waited = threading.local()
    lock = write_lock.hold_write_lock

    def timed_lock(session, *args, **kwargs):
        started = time.perf_counter()
        lock(session, *args, **kwargs)
        waited.ms += (time.perf_counter() - started) * 1000

    monkeypatch.setattr(write_lock, "hold_write_lock", timed_lock)
    saves: list[float] = []
    waits: list[float] = []

    def save(code):
        waited.ms = 0.0
        started = time.perf_counter()
        with in_project(SLUG, owner) as ctx:
            # Every save carries a repeat key, as the UI does.
            given = ResultIn(result="pass", product_language_id=ids["language"])
            answer_once(ctx, uuid.uuid4().hex, ResultRecorded, workflows_record_result.record_result, ids["fresh"], code, given)
        saves.append((time.perf_counter() - started) * 1000)
        waits.append(waited.ms)

    save(codes.pop())  # to warm
    saves.clear()
    waits.clear()
    arrivals = random.Random(12)
    threads, moment, began = [], 0.0, time.perf_counter()
    for code in codes:
        moment += arrivals.expovariate(STEADY_RATE)
        time.sleep(max(0.0, began + moment - time.perf_counter()))
        threads.append(threading.Thread(target=save, args=(code,)))
        threads[-1].start()
    for thread in threads:
        thread.join()
    assert len(saves) == STEADY_SAVES, f"{STEADY_SAVES - len(saves)} saves failed: see the threads' errors above"

    def p95(times):
        return sorted(times)[math.ceil(0.95 * len(times)) - 1]

    print(f"\n{STEADY_SAVES} saves at {STEADY_RATE} a second: middle {statistics.median(saves):.0f}ms,"
          f" p95 {p95(saves):.0f}ms; their waits for the lock: middle {statistics.median(waits):.0f}ms,"
          f" p95 {p95(waits):.0f}ms")
    assert p95(saves) <= STEADY_P95_MS, f"the p95 save took {p95(saves):.0f}ms, over G3-3's {STEADY_P95_MS}ms"


def test_accepting_a_hundred_drafts_keeps_its_budget(client, ids, timed_out, buffers, waiting_drafts):
    # Accepting is one bulk write. The last test here: each send adds 100 checks to this test's copy.
    written: list[int] = []

    def before():
        written[:] = _agents_drafts(waiting_drafts["agent"], ids["section"], 100, "accepted draft")

    def send():
        response = client.post(f"/api/p/{SLUG}/drafts/accept", json={"ids": written}, headers=OWNER)
        _busy(response)
        assert response.status_code == 200, f"{response.status_code} {response.text[:200]}"

    table, over = _report({"POST /api/p/{slug}/drafts/accept": _measured(send, buffers, before=before)})
    print(f"\n{table}")
    assert not over, f"over its buffers:\n{table}"
