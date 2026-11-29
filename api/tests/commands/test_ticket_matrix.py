# The ticket matrix: what every action does to a ticket in every status, kind and role. A cell is an error code, or
# the ticket's state and the events written. The owner's reply, and a round's result on a check whose ticket awaits
# its retest, are extra cells. Each status is reached by the acts that make it (PATHS); a cell acts on a ticket no
# earlier accepted act changed, and a refused act commits nothing
# (test_lifecycle.py::test_a_refused_act_leaves_the_ticket_as_it_was), so refused cells share their ticket.
#
# To take the golden file again on purpose (a decision, never a fix for a red cell): RELAYQA_WRITE_MATRIX=1 pytest this file.
import json
import os
import typing
from pathlib import Path

import pytest

from app.tickets import commands as commands_tickets
from app.infrastructure.errors import DomainError
from app.tickets.shapes import TicketAction
from app.checks.shapes import StepIn
from tests.build import person_id

GOLDEN = Path(__file__).with_name("ticket_matrix.json")
KINDS = ("bug", "enhancement", "feature")
STATUSES = ("new", "needs_info", "in_progress", "awaiting_retest", "closed", "reopened", "deferred")
# The owner of the test project checks too (owner and tester), the developer is the owner's agent, and the tester holds
# that role alone.
ROLES = ("owner", "developer", "tester")
# Every person a cell can name: the golden file names a person by key, never by id.
PEOPLE = ("owner", "dev", "developer", "tester")
ACTIONS = typing.get_args(TicketAction.model_fields["action"].annotation)
COMMIT = "a1b2c3d"
BUILD = "2.4.1"
# A code no ticket of the matrix reaches: well past the bugs the matrix opens.
NO_TICKET = "BUG-999"

# The smallest payload each action accepts.
VALID = {
    "comment": {"body": "x"},
    "request_info": {"body": "x"},
    "start_fix": {"body": "x"},  # an agent must write its plan
    "ready_for_retest": {"commit_ref": COMMIT},
    "assign": {"assignee_id": None},
    "take": {},
    "pause": {"body": "x"},
    "resume": {},
    "give_back": {"body": "x"},
    "close": {"close_reason": "fixed"},
    "reopen": {"body": "x"},
    "defer": {"body": "x"},
    "set_severity": {"severity": "major"},
    "set_priority": {"priority": "urgent"},
    "fixed": {"build": BUILD},
    "not_fixed": {"build": BUILD, "body": "x"},
    "done": {"build": BUILD},
    "not_done": {"build": BUILD, "body": "x"},
}

# The reason a ticket of each kind closes with on its path: its positive retest verdict's.
CLOSED_AS = {"bug": "fixed", "enhancement": "done", "feature": "done"}


def _step(who, action, **fields):
    """Return a step of a path: one act as one person."""
    return lambda build, code, kind: build.act(code, action, who=who, **fields)


def _ready(build, code, kind):
    """Mark the ticket ready as the agent that started it, which reads it first."""
    build.mark_ready(code, who="developer", commit_ref=COMMIT, body="x")


def _close(build, code, kind):
    """Close the ticket as the owner, with the reason its kind closes with."""
    build.act(code, "close", who="owner", close_reason=CLOSED_AS[kind])


START = _step("developer", "start_fix", body="x")
ASKED = _step("developer", "request_info", body="أي متصفح؟")

# How each status is made: the acts after the owner opens the ticket, each through its command. The agent starts the
# fix, so a ticket in progress or awaiting its retest has a holder. A bug is never deferred
# (transitions.DEFERRABLE_KINDS), so no path makes a deferred bug.
PATHS = {
    "new": (),
    "needs_info": (_step("developer", "request_info", body="x"),),
    "in_progress": (START,),
    "awaiting_retest": (START, _ready),
    "closed": (_close,),
    "reopened": (_close, _step("owner", "reopen", body="x")),
    "deferred": (_step("owner", "defer", body="x"),),
}

# The paths of the owner's reply on a ticket that needs info: it returns to the status it was asked in.
REPLY_PATHS = {
    "from_new": (ASKED,),
    "from_in_progress": (START, ASKED),
    "from_reopened": (_step("owner", "close", close_reason="fixed"), _step("owner", "reopen", body="x"), ASKED),
    "asked_twice": (START, ASKED, _step("owner", "comment", body="ج"), ASKED),
}


class _Shelf:
    """Hand each cell a ticket made by its path, and a fresh one after an accepted act changed the last."""

    def __init__(self, build, world, node):
        """Bind the shelf to the build, the world and the section its tickets open in; look the people up once."""
        self.build, self.world, self.node = build, world, node
        self.ids = {key: person_id(key) for key in PEOPLE}
        self.keys = {person: key for key, person in self.ids.items()}
        self.held = {}  # (kind, path's name) -> the code of its unchanged ticket
        # (kind, path's name) -> how many events its path writes, read on its first ticket: the same acts write the
        # same events, and a ticket that held more would show them in its cell, which the golden file would refuse
        self.events = {}
        self.spent = []  # (the cell of an accepted act, the code of the ticket it changed)

    def read(self, code):
        """Return the ticket as the owner reads it, with no board's lanes: a person's read writes nothing."""
        with self.world(self.ids["owner"]) as ctx:
            return commands_tickets.ticket_read(ctx, code)

    def ticket(self, kind, name, path):
        """Return the code of an unchanged ticket of this kind made by the path, and how many events it holds."""
        if (kind, name) not in self.held:
            code = self.build.ticket(kind=kind, title="x", node=self.node)
            for step in path:
                step(self.build, code, kind)
            self.held[kind, name] = code
            if (kind, name) not in self.events:
                self.events[kind, name] = len(self.read(code).events)
        return self.held[kind, name], self.events[kind, name]

    def probe(self, kind, name, path, role, payload, lang="en"):
        """Run one action as one person on an unchanged ticket made by the path, and return the outcome."""
        code, before = self.ticket(kind, name, path)
        try:
            with self.world(self.ids[role], lang=lang) as ctx:
                out = commands_tickets.act_on_ticket(ctx, code, TicketAction(**payload))
        except DomainError as refused:
            return {"error": refused.code}
        del self.held[kind, name]
        page = self.read(code)
        cell = {"status": out.status, "ball": self.ball(out.ball), "close_reason": out.close_reason,
                "resolution": page.resolution, "severity": out.severity, "commit_ref": page.commit_ref,
                "priority": out.priority, "duplicate_of": page.duplicate_of and page.duplicate_of.code,
                "events": [[e.event_type, e.from_status, e.to_status, e.body] for e in page.events[before:]]}
        self.spent.append((cell, code))
        return cell

    def mark_closed(self):
        """Give each accepted cell whether its ticket holds a closing moment, from one read of the board.

        The ticket page does not carry the moment; the board's card does, for every ticket the matrix opens (open,
        deferred, or closed in the last 30 days). No act reaches a ticket after its cell, so the board shows it as the
        cell left it.
        """
        with self.world(self.ids["owner"]) as ctx:
            closed = {card.code: card.closed_at is not None for card in commands_tickets.board(ctx).cards}
        for cell, code in self.spent:
            cell["closed"] = closed[code]

    def ball(self, ball):
        """Return whose turn it is, each person by key."""
        return {"people": [self.keys[person] for person in ball.people], "owners": ball.owners}


def _action_cells(shelf):
    """Return the cell for every (kind, status, action, role) with the smallest valid payload."""
    cells = {}
    for kind in KINDS:
        for status in STATUSES:
            if status == "deferred" and kind == "bug":
                continue  # no command makes it
            for action in ACTIONS:
                payload = {"action": action, **VALID[action]}
                if action == "assign":
                    payload["assignee_id"] = shelf.ids["developer"]  # the agent: its answer is the cell's
                for role in ROLES:
                    cells[f"{kind}/{status}/{action}/{role}"] = shelf.probe(kind, status, PATHS[status], role,
                                                                             payload)
    return cells


def _gap_cells(shelf, other):
    """Return the cells where a payload has a gap or a wrong value, and the close rules; `other` is the bug a duplicate
    names."""
    bug, enhancement, deferred = ("bug", "new"), ("enhancement", "new"), ("enhancement", "deferred")
    fixing, waiting = ("bug", "in_progress"), ("bug", "awaiting_retest")
    variants = {
        "comment_empty": ("owner", bug, {"action": "comment"}),
        "comment_blank": ("owner", bug, {"action": "comment", "body": "   "}),
        "request_info_no_body": ("developer", bug, {"action": "request_info"}),
        "reopen_no_body": ("owner", ("bug", "closed"), {"action": "reopen"}),
        "defer_no_body": ("owner", enhancement, {"action": "defer"}),
        "ready_for_retest_no_commit": ("developer", fixing, {"action": "ready_for_retest", "body": "x"}),
        "start_fix_with_body": ("developer", bug, {"action": "start_fix", "body": "قيد العمل"}),
        "set_severity_none": ("owner", bug, {"action": "set_severity"}),
        "set_severity_unknown": ("owner", bug, {"action": "set_severity", "severity": "huge"}),
        "set_priority_none": ("owner", bug, {"action": "set_priority"}),
        "set_priority_unknown": ("owner", bug, {"action": "set_priority", "priority": "huge"}),
        "close_no_reason": ("owner", bug, {"action": "close"}),
        "close_unknown_reason": ("owner", bug, {"action": "close", "close_reason": "because"}),
        "close_reason_not_for_an_enhancement": ("owner", enhancement, {"action": "close", "close_reason": "by_design"}),
        "close_reason_not_for_a_bug": ("owner", bug, {"action": "close", "close_reason": "wont_do"}),
        "close_duplicate_no_origin": ("owner", bug, {"action": "close", "close_reason": "duplicate"}),
        "close_duplicate_of_nothing": ("owner", bug, {"action": "close", "close_reason": "duplicate",
                                                        "duplicate_of": NO_TICKET}),
        "close_duplicate_of_another": ("owner", bug, {"action": "close", "close_reason": "duplicate",
                                                        "duplicate_of": other.lower()}),
        "close_with_a_note_and_a_body": ("owner", bug, {"action": "close", "close_reason": "by_design",
                                                          "resolution": "سلوك مقصود", "body": "شرح"}),
        "close_from_deferred": ("owner", deferred, {"action": "close", "close_reason": "wont_do"}),
        "reopen_a_deferred_enhancement": ("owner", deferred, {"action": "reopen", "body": "x"}),
        "fixed_no_build": ("owner", waiting, {"action": "fixed"}),
        "fixed_blank_build": ("owner", waiting, {"action": "fixed", "build": "  "}),
        "not_fixed_no_body": ("owner", waiting, {"action": "not_fixed", "build": BUILD}),
        "done_on_a_bug": ("owner", waiting, {"action": "done", "build": BUILD}),
    }
    cells = {f"gap/{name}": shelf.probe(kind, status, PATHS[status], role, payload)
             for name, (role, (kind, status), payload) in variants.items()}
    itself, _ = shelf.ticket("bug", "new", ())  # the bug the next cell acts on
    cells["gap/close_duplicate_of_itself"] = shelf.probe("bug", "new", (), "owner", {
        "action": "close", "close_reason": "duplicate", "duplicate_of": itself})
    cells["gap/not_found"] = _not_found(shelf)
    cells["gap/close_in_arabic"] = shelf.probe("bug", "new", (), "owner",
                                               {"action": "close", "close_reason": "by_design"}, "ar")
    return cells


def _not_found(shelf):
    """Return the cell of an action on a ticket no one opened."""
    try:
        with shelf.world(shelf.ids["owner"]) as ctx:
            commands_tickets.act_on_ticket(ctx, NO_TICKET, TicketAction(action="comment", body="x"))
    except DomainError as refused:
        return {"error": refused.code}
    return {"error": None}


def _reply_cells(shelf):
    """Return the cells for the owner's comment on a ticket that needs info: it returns to where it was."""
    cells = {}
    for name, path in REPLY_PATHS.items():
        for role in ROLES:
            cells[f"reply/{name}/{role}"] = shelf.probe("bug", f"reply/{name}", path, role,
                                                         {"action": "comment", "body": "كروم"})
        cells[f"reply/{name}/owner_without_a_body"] = shelf.probe("bug", f"reply/{name}", path, "owner",
                                                                  {"action": "comment"})
    return cells


def _detail(shelf, code):
    """Return a ticket reduced to what a verdict can change."""
    page = shelf.read(code)
    return {"status": page.status, "ball": shelf.ball(page.ball), "close_reason": page.close_reason,
            # the title after its check's code: the code follows how many checks the cells before it wrote
            "kind": page.kind, "title": page.title.split(" · ", 1)[1], "severity": page.severity,
            "opened_round_number": page.opened_round and page.opened_round.number,
            "events": [[e.event_type, e.from_status, e.to_status, e.body, e.round_number] for e in page.events]}


def _changes(saved):
    """Return the ticket changes a saved result answers, each ticket by its kind's prefix alone: its number follows
    how many tickets the cells before it opened, so a change to one cell would move the others."""
    return [{**change.model_dump(), "code": change.code.split("-")[0]} for change in saved.ticket_changes]


def _opened(saved):
    """Return the result's changes as a cell holds them, and the code of the ticket it opened."""
    return {"ticket_changes": _changes(saved)}, saved.ticket_changes[0].code


# what a step that opens a ticket names
BAD_STEP = {"fail": {"severity": "major"}, "note": {"severity": "minor", "ticket_kind": "enhancement"}}
SCENARIO_STEPS = [StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in range(1, 4)]


def _steps(*results):
    """Return step results numbered from 1; a bad step names its ticket's severity and kind."""
    return [{"step_no": i, "result": r, **BAD_STEP.get(r, {})} for i, r in enumerate(results, start=1)]


def _retest_cells(shelf, section):
    """Return the cells for a round's result on a check whose ticket awaits its retest (it judges none), and for
    opening a ticket from a result."""
    build = shelf.build
    round_id = build.round().id
    node = build.branch(section).id
    cells = {}

    def check(name, scenario=False):
        """Write a field check, or a scenario check of three steps, and return its code."""
        if scenario:
            return build.check(node, name, check_type="scenario", check_kind="scenario", steps=SCENARIO_STEPS).code
        return build.check(node, name).code

    def waiting(check_name, scenario=False, ready=True):
        """Open a bug from a failed result and bring it to the status the verdict acts on."""
        code = check(check_name, scenario)
        body = {"severity": "major", "note": "سقط", "steps": [{"step_no": 2, "result": "fail", "note": "هنا",
                                                               "severity": "major"}]} \
            if scenario else {"severity": "major", "note": "سقط"}
        opened = build.result(round_id, code, "fail", **body).ticket_changes[0].code
        build.act(opened, "start_fix")
        if ready:
            build.act(opened, "ready_for_retest", commit_ref=COMMIT, body="جاهز")
        return code, opened

    def judged(code, ticket, result, extra):
        """Return the outcome of saving one more result on a check whose ticket waits for it."""
        saved = build.result(round_id, code, result, **extra)
        return {"ticket_changes": _changes(saved), "ticket": _detail(shelf, ticket)}

    field = {
        "pass": ("pass", {"note": "تمام"}),
        "pass_no_note": ("pass", {}),
        "fail": ("fail", {"severity": "major", "note": "ما زال"}),
        "note": ("note", {"note": "ملاحظة", "ticket_kind": "enhancement"}),
        "na": ("na", {}),
        "unclear": ("unclear", {"note": "غير واضح"}),
    }
    for name, (result, extra) in field.items():
        code, ticket = waiting(f"field {name}")
        cells[f"retest/field_{name}"] = judged(code, ticket, result, extra)

    code, ticket = waiting("not waiting", ready=False)
    cells["retest/pass_while_in_progress"] = judged(code, ticket, "pass", {})

    scenario = {
        "all_pass": ("pass", {"steps": _steps("pass", "pass", "pass")}),
        "step_na": ("pass", {"steps": _steps("pass", "na", "pass")}),
        "step_fail": ("fail", {"severity": "major", "note": "ما زال",
                               "steps": [{"step_no": 2, "result": "fail", "severity": "major"}]}),
        "step_note": ("note", {"note": "ملاحظة", "steps": _steps("pass", "note", "pass")}),
        "step_unclear": ("unclear", {"note": "؟", "steps": _steps("pass", "unclear", "pass")}),
    }
    for name, (result, extra) in scenario.items():
        code, ticket = waiting(f"scenario {name}", scenario=True)
        cells[f"retest/scenario_{name}"] = judged(code, ticket, result, extra)
    code, ticket = waiting("scenario opened", scenario=True, ready=False)
    cells["retest/scenario_opened_ticket"] = {"ticket": _detail(shelf, ticket)}

    cell, code = _opened(build.result(round_id, check("fresh fail"), "fail", severity="blocker",
                                      note="سطر أول\nسطر ثان"))
    cells["retest/fail_opens_a_bug"] = {**cell, "ticket": _detail(shelf, code)}
    # a note never opens a feature: test_ticket_kinds holds the refusal
    cell, code = _opened(build.result(round_id, check("fresh note enhancement"), "note", ticket_kind="enhancement",
                                      note="ملاحظة", severity="minor"))
    cells["retest/note_opens_a_enhancement"] = {**cell, "ticket": _detail(shelf, code)}
    covered = check("covered")
    first = _changes(build.result(round_id, covered, "fail", severity="major", note="أول"))
    cells["retest/fail_on_a_covered_check"] = {
        "first": first, "second": _changes(build.result(round_id, covered, "fail", severity="major", note="ثان"))}
    cells["retest/pass_with_no_tickets"] = {"ticket_changes": _changes(build.result(round_id, check("clean"), "pass"))}
    return cells


def _failures(golden, cells):
    """Return each cell that is missing, extra, or differs from the golden file, by its name."""
    missing = [f"{key}: missing" for key in golden if key not in cells]
    extra = [f"{key}: extra" for key in cells if key not in golden]
    differing = [f"{key}: golden {golden[key]} != now {cells[key]}" for key in golden
                 if key in cells and golden[key] != cells[key]]
    return missing + extra + differing


def test_every_cell_matches_the_golden_matrix(build, world):
    build.person("tester", "tester", name="الفاحص")
    section = build.section().id
    other = build.ticket(title="x", node=section)  # opened first, so its code is the same however the cells go
    shelf = _Shelf(build, world, section)
    cells = {**_action_cells(shelf), **_gap_cells(shelf, other), **_reply_cells(shelf),
             **_retest_cells(shelf, section)}
    shelf.mark_closed()
    # through JSON, as the golden file is read, so a tuple and a list compare equal
    cells = json.loads(json.dumps(cells, ensure_ascii=False))
    # a guard proves it read something: enough cells, enough refusals and enough accepted acts
    assert len(cells) >= 600, "the matrix has too few cells"
    assert sum("error" in cell for cell in cells.values()) >= 100, "the matrix has too few refusals"
    assert sum("status" in cell for cell in cells.values()) >= 100, "the matrix has too few accepted acts"
    if os.environ.get("RELAYQA_WRITE_MATRIX"):
        GOLDEN.write_text(json.dumps(cells, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        pytest.skip("the golden file was written")
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert _failures(golden, cells) == []
