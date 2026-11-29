"""Project isolation over REST: every route under /api/p/{slug}, called on beta with alpha's ids, sees nothing and changes nothing; no identity and a stranger are refused."""
# A route added later and missing from ROUTES fails by its name.
#
# Two mechanisms are guarded here: the project condition added to
# every ORM statement (app/infrastructure/scope.py), and the composite keys. Each row has a positive twin: the same request sent to the
# project that owns the ids must succeed, so a wrongly written request cannot pass as a refusal.
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from fastapi.routing import APIRoute

from app.workflows import accounts as workflows_accounts
from tests.build import PEOPLE, PNG, person_id
from tests.conftest import ALPHA
from tests.entries.conftest import DEV, OWNER, Identity
from tests.isolation import MARK, MISSING_CODE, build_world, snapshot

FILE = object()  # a body that means "upload the tiny PNG"
FOUR_XX = "4xx"  # a refusal of the request's meaning: 400 <= status < 500, never 422 (a mistake in its shape)
PREFIX = "/api/p/{slug}"
NOBODY: dict = {}  # a request that carries no identity: no session's cookie, no agent token
# The third party: a person signed in to the tool who is a member of neither project.
STRANGER = Identity("stranger")
# A member of both projects who leaves one: the row that proves a leave reaches its own project.
LEAVER = Identity("leaver")


@dataclass(frozen=True)
class Row:
    """One route, called on beta with alpha's ids (`f`, foreign) and beta's own (`h`, home).

    `refused` is what beta must get; `ok` is what alpha gets from the same request with its own ids, so alpha is the
    twin that proves the request itself is valid. A path or body template reads `f` and `h`.
    """
    method: str
    path: str
    route: str  # the route's FastAPI path under /api/p/{slug}, as the app declares it
    refused: int | tuple[int, ...] | str
    ok: int
    body: Callable | object | None = None
    who: dict = None
    ends_something: bool = False  # the twin closes, deactivates or answers for good: it runs after the others
    shows_mark: bool = False  # the twin's answer carries alpha's texts: proof that the leak check can see them
    names_missing: bool = True  # the refusal's code ends in _NOT_FOUND or _UNKNOWN
    absent: tuple[str, ...] = ()  # more strings that beta's answer must not carry
    check: Callable | None = None  # an extra assertion on the answer, for beta and for the twin: (response, h)

    def __post_init__(self):
        if self.who is None:
            object.__setattr__(self, "who", DEV)


def _steps():
    return [{"action": "x", "expected": "y"}]


def _bug_tab(r, h):
    # The default tab is the bugs: beta has none, so a bug of alpha's would be a leak, and the counter must agree.
    assert r.json()["total"] == h.bug_total and r.json()["kind_counts"]["bug"]["open"] == h.bug_total, r.text


def _search_hits(r, h):
    assert (r.json() == {"checks": [], "tickets": []}) == h.is_beta, r.text


def _own_events(r, h):
    # each project holds the event of its owner's roles, set as it was made; alpha's also an owner grant and the agent added
    assert len(r.json()["events"]) == (1 if h.is_beta else 3), r.text


def _own_environments(r, h):
    # alpha's world holds two environments (the spare one starts the twin's round) and two product languages, whose
    # names are marked; beta's holds one environment and one language of its own, unmarked
    assert [e["id"] for e in r.json()["environments"]] == [h.environment] + ([h.spare_environment] * (not h.is_beta)), r.text
    assert [p["id"] for p in r.json()["product_languages"]][:1] == [h.product_language], r.text
    assert len(r.json()["product_languages"]) == (2 if h.is_beta else 3), r.text


def _own_releases(r, h):
    # alpha's world holds one release, whose name is marked; beta's holds one of its own, unmarked
    assert [x["id"] for x in r.json()["releases"]] == [h.release], r.text


def _round_number(r, h):
    # a refusal names the sender's own running round; the twin, which starts one, has nothing to name
    assert r.status_code != 409 or f"Round {h.round_number} " in r.text, r.text


ROUTES = [
    Row("GET", "/drafts/{f.draft_batch}", "/drafts/{batch_id}", 404, 200, who=OWNER),
    Row("POST", "/drafts/accept", "/drafts/accept", 404, 200, body=lambda f, h: {"ids": [f.draft_accept]}, who=OWNER, ends_something=True),
    Row("POST", "/drafts/{f.draft_edit}/accept", "/drafts/{draft_id}/accept", 404, 200,
        body=lambda f, h: {"node_id": h.section, "element": "Edited draft", "check_type": "boundary", "steps": _steps()}, who=OWNER, ends_something=True),
    Row("POST", "/drafts/reject", "/drafts/reject", 404, 204, body=lambda f, h: {"ids": [f.draft_reject]}, who=OWNER, ends_something=True),
    # it names no id: it changes the sender's own project, and alpha's frame (the snapshot) keeps its link
    Row("PATCH", "", "", 204, 204, lambda f, h: {"repo_url": "https://example.com/repo"}, OWNER, names_missing=False),
    Row("PATCH", "/fixer-does-not-judge", "/fixer-does-not-judge", 200, 200, lambda f, h: {"on": False}, OWNER, names_missing=False),
    # the settings: the rows that name no id change the sender's own project; one of beta's own
    # environments is moved before alpha's, which the project's scope must not find
    Row("GET", "/settings", "/settings", 200, 200, shows_mark=True, check=_own_environments),
    Row("POST", "/environments", "/environments", 201, 201, body=lambda f, h: {"name": "Safari"}, who=OWNER,
        names_missing=False),
    Row("PATCH", "/environments/{f.environment}", "/environments/{environment_id}", 404, 200,
        body=lambda f, h: {"name": "hijacked"}, who=OWNER),
    Row("POST", "/environments/{f.environment}/move", "/environments/{environment_id}/move", 404, 200,
        body=lambda f, h: {"before_id": None}, who=OWNER),
    Row("POST", "/environments/{h.environment}/move", "/environments/{environment_id}/move", 404, 200,
        body=lambda f, h: {"before_id": f.environment}, who=OWNER),
    Row("POST", "/environments/{f.environment}/deactivate", "/environments/{environment_id}/{state}", 404, 200,
        who=OWNER, ends_something=True),
    Row("DELETE", "/environments/{f.environment}", "/environments/{environment_id}", 404, 204, who=OWNER,
        ends_something=True),
    # the product languages follow the environments: the same rows, and a check that names one
    Row("POST", "/product-languages", "/product-languages", 201, 201, body=lambda f, h: {"name": "Deutsch"},
        who=OWNER, names_missing=False),
    Row("PATCH", "/product-languages/{f.product_language}", "/product-languages/{product_language_id}", 404, 200,
        body=lambda f, h: {"name": "hijacked"}, who=OWNER),
    Row("POST", "/product-languages/{f.product_language}/move", "/product-languages/{product_language_id}/move", 404,
        200, body=lambda f, h: {"before_id": None}, who=OWNER),
    Row("POST", "/product-languages/{h.product_language}/move", "/product-languages/{product_language_id}/move", 404,
        200, body=lambda f, h: {"before_id": f.product_language}, who=OWNER),
    Row("POST", "/checks", "/checks", FOUR_XX, 201,
        body=lambda f, h: {"node_id": h.section, "check_type": "boundary", "element": "x", "steps": _steps(),
                           "languages": "some", "product_language_ids": [f.product_language]}),
    Row("POST", "/product-languages/{f.product_language}/deactivate",
        "/product-languages/{product_language_id}/{state}", 404, 200, who=OWNER, ends_something=True),
    Row("DELETE", "/product-languages/{f.spare_language}", "/product-languages/{product_language_id}", 404, 204,
        who=OWNER, ends_something=True),
    # the releases: the read shows the project's own, and a correction names one of alpha's
    Row("GET", "/releases", "/releases", 200, 200, shows_mark=True, check=_own_releases),
    Row("GET", "/releases/names", "/releases/names", 200, 200, shows_mark=True),
    Row("GET", "/releases/rounds?release_id={f.release}", "/releases/rounds", 404, 200),
    Row("GET", "/releases/{f.release}", "/releases/{release_id}", 404, 200),
    Row("POST", "/releases", "/releases", 201, 201, body=lambda f, h: {"name": "2.5"}, who=OWNER, names_missing=False),
    Row("PATCH", "/releases/{f.release}", "/releases/{release_id}", 404, 200, body=lambda f, h: {"name": "hijacked"},
        who=OWNER),
    # a verdict and "released" name one of alpha's releases; the second runs last, when a round of alpha's runs in the
    # release, so it is refused for that once the release is found in alpha's own world
    Row("POST", "/releases/{f.release}/verdict", "/releases/{release_id}/verdict", 404, 200,
        body=lambda f, h: {"verdict": "ready"}, who=OWNER),
    Row("POST", "/releases/{f.release}/release", "/releases/{release_id}/release", 404, 409, who=OWNER,
        ends_something=True, check=lambda r, h: h.is_beta or r.json()["code"] == "RELEASE_ROUND_RUNNING"),
    Row("GET", "/bootstrap", "/bootstrap", 200, 200, shows_mark=True, absent=("AAA-",)),
    Row("GET", "/counts", "/counts", 200, 200, shows_mark=True, absent=("AAA-",)),
    Row("GET", "/security-log", "/security-log", 200, 200, who=OWNER, shows_mark=True, check=_own_events),
    Row("GET", "/round", "/round", 200, 200, shows_mark=True),
    Row("GET", "/tiles/{f.check}", "/tiles/{code}", 404, 200),
    Row("GET", "/nodes/{f.section}/tiles", "/nodes/{node_id}/tiles", 404, 200),
    Row("GET", "/search?q=ALPHA", "/search", 200, 200, shows_mark=True,
        check=_search_hits),
    Row("GET", "/nodes/{f.section}", "/nodes/{node_id}", 404, 200),
    Row("GET", "/nodes/{f.section}/checks?place={f.section}", "/nodes/{node_id}/checks", 404, 200),
    Row("GET", "/nodes/{f.section}/tickets/closed?kind=bug", "/nodes/{node_id}/tickets/closed", 404, 200),
    Row("GET", "/library?place={f.section}", "/library", 404, 200),
    Row("POST", "/nodes", "/nodes", FOUR_XX, 201, body=lambda f, h: {"parent_id": f.section, "title": "x"}),
    Row("PATCH", "/nodes/{f.section}", "/nodes/{node_id}", 404, 200, body=lambda f, h: {"title": "hijacked"}),
    # the project's own prerequisite names no id: it is written on the sender's own project
    Row("POST", "/prerequisites", "/prerequisites", 201, 201, body=lambda f, h: {"title": "x"}, names_missing=False),
    Row("GET", "/library?place={f.section}&pre=1", "/library", 404, 200),
    Row("POST", "/nodes/{f.section}/prerequisites", "/nodes/{node_id}/prerequisites", 404, 201,
        body=lambda f, h: {"title": "x"}),
    Row("POST", "/nodes/{f.section}/deactivate", "/nodes/{node_id}/{state}", 404, 200, ends_something=True),
    Row("PATCH", "/prerequisites/{f.prep}", "/prerequisites/{prerequisite_id}", 404, 200,
        body=lambda f, h: {"title": "hijacked"}),
    Row("POST", "/prerequisites/{f.prep}/deactivate", "/prerequisites/{prerequisite_id}/{state}", 404, 204, ends_something=True),
    # a tick names its round and its prerequisite: one row for each id that is alpha's while the other is the sender's
    Row("PUT", "/rounds/{h.round_id}/prerequisites/{f.prep}", "/rounds/{round_id}/prerequisites/{prerequisite_id}",
        404, 204, body=lambda f, h: {"ticked": False}, who=OWNER),
    Row("PUT", "/rounds/{f.round_id}/prerequisites/{h.prep}", "/rounds/{round_id}/prerequisites/{prerequisite_id}",
        404, 204, body=lambda f, h: {"ticked": False}, who=OWNER),
    Row("GET", "/checks/{f.check}", "/checks/{code}", 404, 200),
    Row("GET", "/checks/{f.check}/history", "/checks/{code}/history", 404, 200),
    Row("POST", "/checks", "/checks", FOUR_XX, 201,
        body=lambda f, h: {"node_id": f.section, "check_type": "boundary", "element": "x", "steps": _steps()}),
    Row("POST", "/checks", "/checks", FOUR_XX, 201,
        body=lambda f, h: {"node_id": h.section, "check_type": "boundary", "element": "x", "steps": _steps(),
                           "related_ticket_code": f.ticket}),
    Row("PATCH", "/checks/{f.check}", "/checks/{code}", 404, 200, body=lambda f, h: {"element": "hijacked", "change_reason": "wording"}),
    Row("POST", "/checks/{f.check}/deactivate", "/checks/{code}/{state}", 404, 200, ends_something=True),
    Row("GET", "/unclear", "/unclear", 200, 200, shows_mark=True),
    # a result names its round and its check: one row for each id that is alpha's while the other is the sender's
    Row("PUT", "/rounds/{h.round_id}/results/{f.check}", "/rounds/{round_id}/results/{code}", 404, 200,
        body=lambda f, h: {"result": "pass", "product_language_id": h.product_language}, who=OWNER),
    Row("PUT", "/rounds/{f.round_id}/results/{h.check}", "/rounds/{round_id}/results/{code}", 404, 200,
        body=lambda f, h: {"result": "pass", "product_language_id": h.product_language}, who=OWNER),
    Row("PUT", "/rounds/{h.round_id}/results/{h.check}", "/rounds/{round_id}/results/{code}", FOUR_XX, 200,
        body=lambda f, h: {"result": "pass", "attachment_ids": [f.attachment_id],
                           "product_language_id": h.product_language}, who=OWNER),
    Row("PUT", "/rounds/{h.round_id}/results/{h.check}", "/rounds/{round_id}/results/{code}", 404, 200,
        body=lambda f, h: {"result": "pass", "product_language_id": f.product_language}, who=OWNER),
    Row("GET", "/rounds", "/rounds", 200, 200, shows_mark=True),
    # beta's own environment holds a running round, so beta overlaps it and says which; alpha's spare one holds none
    Row("POST", "/rounds", "/rounds", 409, 201, body=lambda f, h: {"environment_ids": [h.spare_environment or h.environment]}, who=OWNER,
        names_missing=False, check=_round_number),
    # a language joins a running round: the preview of each pairing, and the addition last
    Row("GET", "/rounds/{f.round_id}/product-languages/{h.late_language}/preview",
        "/rounds/{round_id}/product-languages/{product_language_id}/preview", 404, 200, who=OWNER),
    Row("GET", "/rounds/{h.round_id}/product-languages/{f.late_language}/preview",
        "/rounds/{round_id}/product-languages/{product_language_id}/preview", 404, 200, who=OWNER),
    Row("POST", "/rounds/{f.round_id}/product-languages", "/rounds/{round_id}/product-languages", 404, 200,
        body=lambda f, h: {"product_language_id": h.late_language}, who=OWNER, ends_something=True),
    # a round's parts, in the order the twin needs: the starter gives the round back, takes it, and
    # then assigns it, to themself (beta's round id with their own id) and to alpha's colleague
    Row("POST", "/rounds/{f.round_id}/parts/give-back", "/rounds/{round_id}/parts/give-back", 404, 200,
        body=lambda f, h: {"reason": "x"}, who=OWNER),
    Row("POST", "/rounds/{f.round_id}/parts/take", "/rounds/{round_id}/parts/take", 404, 200, body=lambda f, h: {},
        who=OWNER),
    Row("POST", "/rounds/{f.round_id}/parts/assign", "/rounds/{round_id}/parts/assign", 404, 200,
        body=lambda f, h: {"person_id": person_id("owner")}, who=OWNER),  # the owner is a member of both
    Row("POST", "/rounds/{h.round_id}/parts/assign", "/rounds/{round_id}/parts/assign", 404, 200,
        body=lambda f, h: {"person_id": f.colleague}, who=OWNER),
    Row("GET", "/rounds/{f.round_id}/sections", "/rounds/{round_id}/sections", 404, 200),
    Row("GET", "/rounds/{f.round_id}/sections/{f.section}/checks?held=pool", "/rounds/{round_id}/sections/{node_id}/checks", 404, 200),
    Row("POST", "/rounds/{f.round_id}/close", "/rounds/{round_id}/close", 404, 200, who=OWNER, ends_something=True),
    # a running round's release is corrected: by a round of alpha's, or into a release of alpha's
    Row("PATCH", "/rounds/{f.round_id}/release", "/rounds/{round_id}/release", 404, 200,
        body=lambda f, h: {"release_id": h.release}, who=OWNER),
    Row("PATCH", "/rounds/{h.round_id}/release", "/rounds/{round_id}/release", 404, 200,
        body=lambda f, h: {"release_id": f.release}, who=OWNER),
    # a running round's release, name and build are corrected together: a round of alpha's, or a release of alpha's
    Row("PATCH", "/rounds/{f.round_id}", "/rounds/{round_id}", 404, 200,
        body=lambda f, h: {"release_id": h.release, "name": None, "build": None}, who=OWNER),
    Row("PATCH", "/rounds/{h.round_id}", "/rounds/{round_id}", 404, 200,
        body=lambda f, h: {"release_id": f.release, "name": None, "build": None}, who=OWNER),
    Row("GET", "/rounds/compare?a={f.round_id}&b={f.round_id}", "/rounds/compare", 404, 200),
    Row("GET", "/rounds/{f.round_id}/report", "/rounds/{round_id}/report", 404, 200),
    Row("POST", "/rounds/{f.round_id}/enter", "/rounds/{round_id}/enter", 404, 200),
    Row("POST", "/rounds/leave", "/rounds/leave", 204, 204),
    Row("GET", "/tickets?status=all", "/tickets", 200, 200, shows_mark=True, check=_bug_tab),
    Row("GET", "/tickets?status=all&root_node_id={f.section}", "/tickets", 200, 200, shows_mark=True),
    Row("GET", "/board", "/board", 200, 200, shows_mark=True),
    Row("GET", "/reports/quality", "/reports/quality", 200, 200, shows_mark=True),
    Row("GET", "/reports/flow", "/reports/flow", 200, 200, shows_mark=True),
    Row("GET", "/reports/stability", "/reports/stability", 200, 200, shows_mark=True),
    Row("GET", "/reports/hot-spots", "/reports/hot-spots", 200, 200, shows_mark=True),
    Row("GET", "/reports/team", "/reports/team", 200, 200, who=OWNER),
    Row("GET", "/reports/my-performance", "/reports/my-performance", 200, 200),
    # a file is zipped bytes: its cells are scanned by the command's row (tests/commands/test_isolation.py)
    Row("GET", "/reports/quality/file", "/reports/{report}/file", 200, 200),
    Row("GET", "/tickets/closed", "/tickets/closed", 200, 200),
    Row("GET", "/tickets/{f.ticket}", "/tickets/{code}", 404, 200),
    Row("POST", "/tickets/{f.ticket}/follow", "/tickets/{code}/follow", 404, 200),
    Row("POST", "/tickets/{f.ticket}/unfollow", "/tickets/{code}/unfollow", 404, 200),
    Row("POST", "/tickets", "/tickets", FOUR_XX, 201,
        body=lambda f, h: {"kind": "bug", "steps_to_reproduce": "1. افتح الشاشة", "title": "x", "severity": "major", "node_id": f.section}, who=OWNER),
    Row("POST", "/tickets", "/tickets", FOUR_XX, 201,
        body=lambda f, h: {"kind": "bug", "steps_to_reproduce": "1. افتح الشاشة", "title": "x", "severity": "major", "check_code": f.check}, who=OWNER),
    Row("POST", "/tickets", "/tickets", FOUR_XX, 201,
        body=lambda f, h: {"kind": "bug", "steps_to_reproduce": "1. افتح الشاشة", "title": "x", "severity": "major", "node_id": h.section, "parent_code": f.ticket}, who=OWNER),
    Row("POST", "/tickets", "/tickets", FOUR_XX, 201,
        body=lambda f, h: {"kind": "bug", "steps_to_reproduce": "1. افتح الشاشة", "title": "x", "severity": "major", "node_id": h.section, "attachment_ids": [f.attachment_id]},
        who=OWNER),
    Row("POST", "/tickets/{f.ticket}/actions", "/tickets/{code}/actions", 404, 200,
        body=lambda f, h: {"action": "comment", "body": "x"}),
    Row("POST", "/tickets/{h.leaf_ticket}/actions", "/tickets/{code}/actions", FOUR_XX, 200,
        body=lambda f, h: {"action": "close", "close_reason": "duplicate", "duplicate_of": f.ticket}, who=OWNER, ends_something=True),
    Row("POST", "/tickets/{h.leaf_ticket}/actions", "/tickets/{code}/actions", FOUR_XX, 200,
        body=lambda f, h: {"action": "comment", "body": "x", "attachment_ids": [f.attachment_id]}),
    Row("POST", "/attachments", "/attachments", 201, 201, body=FILE),
    Row("GET", "/attachments/{f.attachment_id}", "/attachments/{attachment_id}", 404, 200),
    # members, invitations and owner grants. The rows that name no id change the sender's own
    # project, and alpha's frame (the snapshot) keeps what it was. The agent is taken out before it is added, in this
    # order, so the beta attempt of the first finds it where it is not.
    Row("GET", "/members", "/members", 200, 200, who=OWNER, shows_mark=True),
    Row("PUT", "/members/{f.colleague}/roles", "/members/{person_id}/roles", 404, 204,
        body=lambda f, h: {"roles": ["tester", "developer"]}, who=OWNER),
    Row("POST", "/members/{f.colleague}/owner-grants", "/members/{person_id}/owner-grants", 404, 201,
        body=lambda f, h: {"drop_mine": False}, who=OWNER),
    Row("POST", "/owner-grants/{f.grant}/cancel", "/owner-grants/{grant_id}/cancel", 404, 204, who=OWNER,
        ends_something=True),
    Row("GET", "/invitations", "/invitations", 200, 200, who=OWNER, shows_mark=True),
    Row("POST", "/invitations", "/invitations", 201, 201,
        body=lambda f, h: {"email": "friend@example.com", "roles": ["tester"]}, who=OWNER, names_missing=False),
    Row("POST", "/invitations/link", "/invitations/link", 201, 201, body=lambda f, h: {"roles": ["tester"]},
        who=OWNER, names_missing=False),
    Row("POST", "/invitations/{f.invitation}/cancel", "/invitations/{invitation_id}/cancel", 404, 204, who=OWNER,
        ends_something=True),
    Row("DELETE", "/agents/{f.helper}", "/agents/{agent_id}", 404, 204, who=OWNER, ends_something=True),
    Row("POST", "/agents", "/agents", 204, 204, body=lambda f, h: {"agent_id": f.helper, "roles": ["tester"]},
        who=OWNER, names_missing=False),
    Row("DELETE", "/members/{f.colleague}", "/members/{person_id}", 404, 204, who=OWNER, ends_something=True),
    Row("POST", "/leave", "/leave", 204, 204, who=LEAVER, ends_something=True, names_missing=False),
    Row("PUT", "/state", "/state", 204, 204, body=lambda f, h: {"away": True}, who=OWNER, names_missing=False),
    Row("POST", "/members/{f.colleague}/away", "/members/{person_id}/away", 404, 204, who=OWNER),
]


@pytest.fixture
def two_projects(build):
    """Return the guards' world: alpha, every text marked, and beta, the intruder."""
    return build_world(build)


def _send(client, row: Row, sender, foreign, home, who=None):
    """Send the row's request to `sender`, with `foreign`'s ids as `f` and `home`'s own ids as `h`.

    The request is made as the row's person, or as `who` when one is given; `NOBODY` sends no identity at all.
    """
    path = f"/api/p/{sender.slug}{row.path.format(f=foreign, h=home)}"
    headers = row.who if who is None else who
    if row.body is FILE:
        return client.post(path, files={"file": ("shot.png", PNG, "image/png")}, headers=headers)
    body = row.body(foreign, home) if row.body else None
    return client.request(row.method, path, json=body, headers=headers)


def _status_matches(expected, status) -> bool:
    if expected == FOUR_XX:
        return 400 <= status < 500 and status != 422
    return status in (expected if isinstance(expected, tuple) else (expected,))


def _routes_of(app):
    """Return every (path, methods) the app serves, looking inside the routers it includes."""
    for route in app.routes:
        if isinstance(route, APIRoute):
            yield route.path, route.methods
        elif hasattr(route, "effective_route_contexts"):
            for context in route.effective_route_contexts():
                yield context.path, context.methods


def _name(i):
    row = ROUTES[i]
    return f"{i + 1:02d} {row.method} {row.path}"


def test_the_route_table_covers_every_project_route():
    # A route added to the app and missing from ROUTES fails here by its name: add it to ROUTES with what it must refuse.
    from app.main import create_app

    served = {(method, path) for path, methods in _routes_of(create_app(serve_web=False)) if path.startswith(PREFIX)
              for method in methods}
    assert len(served) > 20, "the guard found almost no project routes: it read the wrong thing"
    tabled = {(row.method, PREFIX + row.route) for row in ROUTES}
    assert not served - tabled, f"routes with no isolation check: {sorted(served - tabled)}"
    assert not tabled - served, f"rows of ROUTES for routes that no longer exist: {sorted(tabled - served)}"


def _attempt(client, world, row: Row) -> list[str]:
    """Send the row's request on beta and return what is wrong with the answer, empty when beta is refused cleanly."""
    try:
        r = _send(client, row, world.beta, world.alpha, world.beta)
    except Exception as error:  # the database refused what the app let through: the guard counts it as broken
        return [f"the request crashed instead of being refused: {type(error).__name__}: {str(error)[:300]}"]
    problems = []
    if not _status_matches(row.refused, r.status_code):
        problems.append(f"{row.refused} expected, got {r.status_code}: {r.text}")
    elif row.names_missing and r.status_code >= 400 and not MISSING_CODE.search(r.json()["code"]):
        problems.append(f"the refusal must say what is missing: {r.text}")
    if MARK in r.text:
        problems.append(f"alpha's text reached beta: {r.text}")
    problems += [f"{text!r} reached beta: {r.text}" for text in row.absent if text in r.text]
    if row.check and not problems:
        try:
            row.check(r, world.beta)
        except AssertionError as error:
            problems.append(f"the answer is not beta's own: {error}")
    return problems


def test_beta_cannot_see_or_change_alpha(client, two_projects):
    # One world for every row: building it costs more than a request, and a failure still names its rows, with a
    # snapshot of alpha before and after each one (a row can change alpha and still answer cleanly).
    failures = []
    before = snapshot()
    for index in range(len(ROUTES)):
        row = ROUTES[index]
        problems = _attempt(client, two_projects, row)
        after = snapshot()
        if after != before:
            problems.append("the request changed what alpha looks like: "
                            + ", ".join(path for path in after if after[path] != before[path]))
        before = after
        failures += [f"[{_name(index)}] {problem}" for problem in problems]
    assert failures == []


def test_the_same_requests_on_alpha_with_their_own_ids_work(client, two_projects):
    # The positive twin of the test above: without it, a wrong path or a malformed body would pass as a refusal. One
    # world for all of them, so the rows that end something (a section, a prerequisite, a check, a round, a ticket) run last.
    failures = []
    for index in sorted(range(len(ROUTES)), key=lambda i: ROUTES[i].ends_something):
        row = ROUTES[index]
        r = _send(client, row, two_projects.alpha, two_projects.alpha, two_projects.alpha)
        if r.status_code != row.ok:
            failures.append(f"[{_name(index)}] {row.ok} expected, got {r.status_code}: {r.text}")
        elif row.shows_mark and MARK not in r.text:
            failures.append(f"[{_name(index)}] alpha's own answer does not carry its texts, so the leak check could not "
                            "see them")
        elif row.check:
            try:
                row.check(r, two_projects.alpha)
            except AssertionError as error:
                failures.append(f"[{_name(index)}] the answer is not alpha's own: {error}")
    assert failures == []


def test_alpha_still_works_after_every_attempt(client, two_projects):
    # A failed attempt that left something hanging (a closed round, a lock) shows here.
    alpha, beta = two_projects.alpha, two_projects.beta
    for row in ROUTES:
        _send(client, row, beta, alpha, beta)
    saved = client.put(f"/api/p/alpha/rounds/{alpha.round_id}/results/AAA-002", headers=OWNER,
                       json={"result": "pass", "product_language_id": alpha.product_language,
                             "steps": [{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "pass"}]})
    assert saved.json()["result"]["result"] == "pass", saved.text
    ticket = client.post("/api/p/alpha/tickets/BUG-001/actions", headers=DEV,
                         json={"action": "comment", "body": "still works"})
    assert ticket.json()["events"][-1]["body"] == "still works", ticket.text
    served = client.get(f"/api/p/alpha/attachments/{alpha.attachment_id}", headers=OWNER)
    assert (served.status_code, served.content) == (200, PNG)


def test_no_identity_is_refused_on_every_project_route(client, two_projects):
    # Every row on alpha with alpha's own ids, the requests the twin above proves valid, sent with no identity. Mutation:
    # let `deps.who` answer the owner for a request with no identity; every row goes red by its name.
    failures = []
    for index in range(len(ROUTES)):
        r = _send(client, ROUTES[index], two_projects.alpha, two_projects.alpha, two_projects.alpha, who=NOBODY)
        if r.status_code != 401 or r.json()["code"] != "SIGN_IN_REQUIRED":
            failures.append(f"[{_name(index)}] 401 SIGN_IN_REQUIRED expected, got {r.status_code}: {r.text}")
    assert failures == []


def test_non_member_sees_nothing(client, two_projects):
    # A person signed in who is a member of neither project gets alpha's own requests answered as for a project that
    # does not exist, and alpha does not change. The twin is test_the_same_requests_on_alpha_with_their_own_ids_work.
    # Mutation: let `in_project` skip the membership check; the rows go red by their names.
    failures = []
    before = snapshot()
    missing = client.get("/api/p/no-such-project/round", headers=STRANGER).json()
    for index in range(len(ROUTES)):
        try:
            r = _send(client, ROUTES[index], two_projects.alpha, two_projects.alpha, two_projects.alpha, who=STRANGER)
        except Exception as error:  # the app crashed instead of refusing: the guard counts it, and goes on
            failures.append(f"[{_name(index)}] crashed instead of being refused: {type(error).__name__}")
            continue
        if r.status_code != 404 or r.json()["code"] != "PROJECT_NOT_FOUND":
            failures.append(f"[{_name(index)}] 404 PROJECT_NOT_FOUND expected, got {r.status_code}: {r.text}")
        elif MARK in r.text:
            failures.append(f"[{_name(index)}] alpha's text reached the stranger: {r.text}")
        elif r.json()["message"] != missing["message"].replace("no-such-project", "alpha"):
            failures.append(f"[{_name(index)}] the refusal differs from a missing project's: {r.text}")
    assert failures == []
    assert snapshot() == before, "a stranger's request changed alpha"



# ── the admin sees no project content ──


def _admin(build) -> Identity:
    """Run the tool's first run, before any account exists, and answer the admin's proof."""
    return Identity(workflows_accounts.me(build.admin()).key)


def _roles_in(client, slug, who) -> list[str] | None:
    """Return the roles the person holds in the project, or None when the project does not exist for them."""
    r = client.get(f"/api/p/{slug}/bootstrap", headers=who)
    return r.json()["my_roles"] if r.status_code == 200 else None


def test_admin_sees_no_project_content(client, build):
    # Mutation: let `in_project` admit an admin who is not a member; the rows go red by their names.
    admin = _admin(build)
    world = build_world(build)
    listed = client.get("/api/admin/projects", headers=admin)
    assert listed.status_code == 200 and MARK not in listed.text, listed.text
    alpha = {p["slug"]: p for p in listed.json()}["alpha"]
    assert (alpha["name"], alpha["owners"]) == (ALPHA["name"], [{"name": PEOPLE[0][1], "suspended": False}])
    assert alpha["has_active_owner"] and alpha["member_count"] >= 5 and alpha["row_count"] > 20
    assert alpha["attachment_bytes"] > 0
    # the admin mark gives no role: every project route answers the admin as it answers a stranger
    failures = []
    for index in range(len(ROUTES)):
        r = _send(client, ROUTES[index], world.alpha, world.alpha, world.alpha, who=admin)
        if (r.status_code, r.json()["code"]) != (404, "PROJECT_NOT_FOUND") or MARK in r.text:
            failures.append(f"[{_name(index)}] 404 PROJECT_NOT_FOUND expected, got {r.status_code}: {r.text[:200]}")
    assert failures == []
    assert client.get("/api/projects", headers=admin).json() == []


def test_an_admin_who_is_a_member_reads_their_project_as_a_member(client, build):
    # the twin: the admin is also a person. With a membership they read the project, by the role and not by the mark.
    admin = _admin(build)
    build_world(build)
    build.person(admin.key, "tester")
    board = client.get("/api/p/alpha/round", headers=admin)
    assert board.status_code == 200 and MARK in board.text
    assert _roles_in(client, "alpha", admin) == ["tester"]
    assert [p["slug"] for p in client.get("/api/projects", headers=admin).json()] == ["alpha"]
    assert _roles_in(client, "beta", admin) is None  # and still nothing of a project they did not join
    # the overview stays free of content, whoever the admin is a member of
    assert MARK not in client.get("/api/admin/projects", headers=admin).text
