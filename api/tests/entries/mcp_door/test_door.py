"""The MCP door: an agent connects with its token over HTTP, and the SDK's client proves what any agent sees."""
import base64

import anyio
import pytest
from mcp.server.mcpserver.tools import Tool

from app.infrastructure.catalog import CHECK_TYPES
from app.main import create_app
from app.mcp_entry import TOOL_ORDER, WHERE
from app.checks.shapes import StepIn
from app.views import round_page as round_page_engine
from app.tickets import tickets as tickets_engine
from tests.build import AGENT_KEY, PNG
from tests.entries.conftest import AGENT, OWNER, Identity
from tests.entries.mcp_door.conftest import INITIALIZE, _over_http, call_tool, connected, handshake


def _page(client, build, path):
    """Return a page of the project as the owner reads it through REST: what a tool's act changed."""
    answer = client.get(f"/api/p/{build.slug}{path}", headers=OWNER)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_an_agent_connects_and_reads_its_line(build):
    answer = call_tool(AGENT, "my_tasks")
    assert not answer.is_error, answer.content
    assert answer.structured_content["summary"] == "Nothing waits for you."
    assert [(p["slug"], p["roles"]) for p in answer.structured_content["projects"]] == [(build.slug, ["developer"])]


def test_the_line_is_in_the_agents_language(build):
    answer = call_tool(AGENT, "my_tasks", lang="ar")
    assert answer.structured_content["summary"] == "لا شيء ينتظرك."


def test_with_no_language_asked_the_agent_speaks_its_owners(build):
    assert call_tool(AGENT, "my_tasks", lang=None).structured_content["summary"] == "Nothing waits for you."
    build.profile("owner", name="ليث", lang="ar", stall_days=7, time_zone=None)
    assert call_tool(AGENT, "my_tasks", lang=None).structured_content["summary"] == "لا شيء ينتظرك."
    # "*", any language, names none: Node's fetch sends it when its caller sets no language
    assert call_tool(AGENT, "my_tasks", lang="*").structured_content["summary"] == "لا شيء ينتظرك."
    # the twin: a client that names its language is answered in it, whatever the owner's
    assert call_tool(AGENT, "my_tasks", lang="en").structured_content["summary"] == "Nothing waits for you."


# Nothing of the door answers without a token: not the handshake, not the tools' names, not a stream. Mutation: hand every request to the SDK unproved; the handshake answers 200, and this goes red.
@pytest.mark.parametrize(("method", "lang", "expected"), [
    ("POST", "en", (401, "SIGN_IN_REQUIRED", "Sign in first")),
    ("GET", "en", (401, "SIGN_IN_REQUIRED", "Sign in first")),
    ("POST", "ar", (401, "SIGN_IN_REQUIRED", "ادخل إلى حسابك أولاً"))], ids=["handshake", "stream", "arabic"])
def test_a_request_with_no_token_is_refused_before_the_door(build, method, lang, expected):
    assert handshake({}, method, lang) == expected


def test_a_request_with_a_wrong_token_is_refused(build):
    assert handshake({"Authorization": "Bearer rqa_wrong"}) == (401, "TOKEN_INVALID", "The agent token is not valid")
    # the twin: the same handshake with the agent's token is answered
    assert handshake(AGENT)[0] == 200


ANOTHER_SITE = "https://another-site.example"
THE_TOOL = "http://tool"  # the origin of the page whose requests carry `Host: tool`, as `_over_http` sends them


# Mutation: remove the origin check from `_Door.__call__`; the first case goes red. The wrong token and the other site's
# page together prove the origin is read before the token: the answer is the origin's, never the token's.
@pytest.mark.parametrize(("origin", "token"), [
    (ANOTHER_SITE, AGENT), ("null", AGENT), (ANOTHER_SITE, {"Authorization": "Bearer rqa_wrong"})],
    ids=["another-site", "sandboxed-frame", "another-site-with-a-wrong-token"])
def test_a_request_from_another_sites_page_is_refused_before_its_token_is_read(build, origin, token):
    assert handshake({**dict(token), "Origin": origin})[:2] == (403, "ORIGIN_MISMATCH")


# The twins: the tool's own origin passes, and so does an agent, which sends no Origin (`handshake(AGENT)` above).
def test_a_request_from_the_tools_own_origin_is_answered(build):
    assert handshake({**dict(AGENT), "Origin": THE_TOOL})[0] == 200


def test_a_human_session_is_no_agent(build):
    # a cookie proves a person to REST, never to the door, which reads a Bearer token alone
    assert handshake(OWNER) == (401, "SIGN_IN_REQUIRED", "Sign in first")


def _tickets_in_the_owners_queue(build):
    """Open three tickets of three priorities and take them as the owner, who holds the developer role; return their codes."""
    build.person("owner", "developer")
    section = build.section("باب", "ORD").id
    codes = {}
    for priority in ("later", "urgent", "soon"):
        code = build.ticket(title=priority, node=section)
        build.act(code, "set_priority", who="owner", priority=priority)
        build.act(code, "take", who="owner")
        codes[priority] = code
    return codes


def test_the_agent_sees_only_what_its_roles_admit_in_the_order_of_the_work(build):
    # The owner's queue is the agent's work, in the order of the work: the priority first.
    codes = _tickets_in_the_owners_queue(build)
    (project,) = call_tool(AGENT, "my_tasks").structured_content["projects"]
    assert [(t["code"], t["lane"]) for t in project["tickets"]] == [
        (codes["urgent"], "fix"), (codes["soon"], "fix"), (codes["later"], "fix")]
    # the twin: an agent that is a tester and no developer sees none of its owner's fixes
    build.roles(AGENT_KEY, "tester")
    (project,) = call_tool(AGENT, "my_tasks").structured_content["projects"]
    assert (project["roles"], project["tickets"]) == (["tester"], [])


def test_the_summary_counts_with_each_languages_plural(build):
    _tickets_in_the_owners_queue(build)
    assert call_tool(AGENT, "my_tasks").structured_content["summary"] == "مشروع ألفا: 0 checks, 3 tickets, 0 retests"
    # in Arabic each count takes its plural form, as the UI words it
    assert call_tool(AGENT, "my_tasks", lang="ar").structured_content["summary"] == "مشروع ألفا: 0 فحص، 3 تذاكر، 0 إعادة فحص"


def test_the_door_lists_its_tools(build):
    async def tool_names(client):
        return [tool.name for tool in (await client.list_tools()).tools]

    assert connected(AGENT, tool_names) == list(TOOL_ORDER)


def test_the_door_gives_its_instructions(build):
    async def read_instructions(client):
        return client.instructions

    instructions = connected(AGENT, read_instructions)
    assert instructions.startswith("You are an agent of RelayQA")
    # the folder file that links a repo to a project; the agent writes it at its first visit
    assert "holds `.relayqa.json` naming the project" in instructions
    assert "with no `.relayqa.json`, write" in instructions
    # The "where" reaches every agent at the handshake, with or without a skill, within what Claude
    # Code reads of a server's instructions
    assert instructions.endswith(WHERE) and len(instructions) <= 2048


def test_each_tool_says_whether_it_only_reads(build):
    # A client calls a read without asking its user only when the tool says it only reads; a mark of the
    # caller's own read (`read_ticket`) or view (`enter_round`) counts as a read.
    # Mutations: drop `annotations=` from `search`, red (None); give `mark_ready` READS, red (the set differs).
    async def hints(client):
        return {tool.name: tool.annotations and tool.annotations.read_only_hint
                for tool in (await client.list_tools()).tools}

    hint = connected(AGENT, hints)
    assert set(hint) == set(TOOL_ORDER)
    assert [name for name, value in hint.items() if value is None] == []
    assert {name for name, value in hint.items() if value} == {
        "my_tasks", "my_projects", "read_ticket", "read_image", "ticket_pool", "read_tree", "read_check",
        "unclear_checks", "search", "rounds", "project_settings", "enter_round"}


def _door_beside_the_ui(monkeypatch, tmp_path):
    """Serve the UI from a folder of its own; return the answers to POST /mcp, GET /mcp, and GET /rounds twice."""
    (tmp_path / "index.html").write_text("<html>ui</html>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    monkeypatch.setattr("app.main.WEB_DIST_DIR", tmp_path)

    async def post_and_get(http):
        door = await http.post("/mcp", json=INITIALIZE, headers={"Accept": "application/json, text/event-stream"})
        # a stateless door never speaks first, so it opens no stream: a GET is answered, never held open
        with anyio.fail_after(5):
            stream = await http.get("/mcp", headers={"Accept": "text/event-stream"})
        # a browser sends no token: an empty Authorization header stands for none
        return door, stream, await http.get("/rounds"), await http.get("/rounds", headers={"Authorization": ""})

    return _over_http(AGENT, post_and_get, app=create_app())


# Mutation: mount the door at /mcp (`app.mount("/mcp", …)` with `streamable_http_path="/"`); the UI's catch-all
# then answers POST /mcp with 405, and this goes red. Mutation: route a GET to the SDK's app; it opens a stream
# that never closes, and this goes red on the deadline.
def test_the_door_answers_at_mcp_beside_the_ui(build, monkeypatch, tmp_path):
    door, stream, _, _ = _door_beside_the_ui(monkeypatch, tmp_path)
    assert stream.status_code == 405
    assert (door.status_code, door.headers["content-type"]) == (200, "application/json")
    assert door.json()["result"]["serverInfo"]["name"] == "qa-tools"
    # and an agent's call goes through it, on an app of its own: a door runs once per app
    assert not call_tool(AGENT, "my_tasks", app=create_app()).is_error


def test_the_ui_answers_beside_the_door(build, monkeypatch, tmp_path):
    _, _, refused, page = _door_beside_the_ui(monkeypatch, tmp_path)
    # the catch-all was there, refuses the agent's token, and answers a browser the UI's page
    assert (refused.status_code, refused.json()["code"]) == (403, "AGENT_USES_MCP")
    assert page.text == "<html>ui</html>"


def test_an_agent_lists_its_projects(build):
    build.project("beta", "Beta", alone=True)
    answer = call_tool(AGENT, "my_projects")
    assert not answer.is_error, answer.content
    # the twin: beta, which the agent's owner holds and the agent is no member of, is not listed
    assert [(p["slug"], p["repo_url"]) for p in answer.structured_content["result"]] == [(build.slug, None)]


def test_an_agent_lists_the_repo_url_of_a_linked_project(build):
    build.link_repo("https://github.com/example/shop")
    assert [p["repo_url"] for p in call_tool(AGENT, "my_projects").structured_content["result"]] == [
        "https://github.com/example/shop"]


def test_an_agent_reads_a_whole_ticket(build):
    code = build.ticket(node=build.section().id)
    answer = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": code})
    assert not answer.is_error, answer.content
    ticket = answer.structured_content
    assert (ticket["title"], ticket["steps_to_reproduce"], len(ticket["events"])) == ("لا يحفظ", "1. افتح الشاشة", 1)
    # the twin: a project the agent is no member of answers as one that does not exist
    build.project("beta", "Beta", alone=True)
    refused = call_tool(AGENT, "read_ticket", {"project": "beta", "code": code})
    assert refused.is_error and refused.content[0].text.endswith("(code: PROJECT_NOT_FOUND)")


def test_an_agent_sees_a_tickets_image(build):
    image = build.attachment("shot.png")
    build.check(build.section().id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", attachment_ids=[image])
    answer = call_tool(AGENT, "read_image", {"project": build.slug, "attachment_id": image})
    assert not answer.is_error, answer.content
    (content,) = answer.content
    assert (content.type, content.mime_type, base64.b64decode(content.data)) == ("image", "image/png", PNG)
    ticket = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": "BUG-001"}).structured_content
    assert [a["id"] for a in ticket["events"][0]["attachments"]] == [image]


def test_the_pool_holds_the_three_kinds(build):
    section = build.section().id
    bug = build.ticket(node=section)
    for kind in ("enhancement", "feature"):
        build.ticket(kind=kind, node=section)
    pool = call_tool(AGENT, "ticket_pool", {"project": build.slug}).structured_content
    assert [len(pool[kind]["rows"]) for kind in ("bug", "enhancement", "feature")] == [1, 1, 1]
    # the twin: a bug the owner takes leaves the pool, and the other kinds keep theirs
    build.person("owner", "developer")
    build.act(bug, "take", who="owner")
    pool = call_tool(AGENT, "ticket_pool", {"project": build.slug}).structured_content
    assert [len(pool[kind]["rows"]) for kind in ("bug", "enhancement", "feature")] == [0, 1, 1]


def test_an_agent_finds_a_place_and_reads_a_check(build):
    section = build.section().id
    branch = build.branch(section).id
    code = build.check(branch, "زر الحفظ").code
    tree = call_tool(AGENT, "read_tree", {"project": build.slug}).structured_content
    assert {section, branch} <= {node["id"] for node in tree["nodes"]}
    place = call_tool(AGENT, "read_tree", {"project": build.slug, "place": branch}).structured_content
    assert code in [check["code"] for check in place["checks"]]
    check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code}).structured_content
    assert check["current"]["element"] == "زر الحفظ"
    found = call_tool(AGENT, "search", {"project": build.slug, "words": "الحفظ"}).structured_content
    assert [hit["code"] for hit in found["checks"]] == [code]


def test_read_tree_gives_a_place_its_prerequisites(build):
    # /qa-checks proposes a prerequisite only when the place has none like it, so it must read their words, not a count
    section = build.section().id
    branch = build.branch(section).id
    build.prerequisite(section, "حساب مفعَّل", location="الإعدادات")
    place = call_tool(AGENT, "read_tree", {"project": build.slug, "place": branch}).structured_content
    assert [(group["own"], row["title"]) for group in place["panel"]["groups"] for row in group["prerequisites"]] == [
        (False, "حساب مفعَّل")]


def test_write_checks_names_every_check_type(build):
    # no other tool lists the types, and the batch is refused whole for one wrong type
    async def descriptions(client):
        return {tool.name: tool.description for tool in (await client.list_tools()).tools}

    described = connected(AGENT, descriptions)["write_checks"]
    assert ", ".join(row[0] for row in CHECK_TYPES) in described


def test_an_agent_reads_the_unclear_checks(build):
    code = build.check(build.section().id).code
    rnd = build.round()
    build.result(rnd.id, code, "unclear", note="أين أجد زر التعطيل؟")
    answer = call_tool(AGENT, "unclear_checks", {"project": build.slug})
    assert not answer.is_error, answer.content
    assert [(row["code"], row["question"]) for row in answer.structured_content["result"]] == [
        (code, "أين أجد زر التعطيل؟")]


def _checks(node_id, *types):
    """Return the checks of a batch under the node, one per type, each with its own element."""
    return [{"node_id": node_id, "check_type": check_type, "element": f"عنصر {number}",
             "steps": [{"action": "أ", "expected": "ب"}]} for number, check_type in enumerate(types, start=1)]


def _checks_of(build, place):
    """Return the codes of the place's checks, as `read_tree` lists them."""
    tree = call_tool(AGENT, "read_tree", {"project": build.slug, "place": place}).structured_content
    return [check["code"] for check in tree["checks"]]


def test_an_agent_writes_a_batch_of_checks(build):
    branch = build.branch(build.section().id).id
    answer = call_tool(AGENT, "write_checks", {"project": build.slug, "checks": _checks(branch, *["boundary"] * 3)})
    assert not answer.is_error, answer.content
    assert [check["code"] for check in answer.structured_content["result"]] == ["USR-001", "USR-002", "USR-003"]
    assert _checks_of(build, branch) == ["USR-001", "USR-002", "USR-003"]


def test_writing_checks_through_the_mcp_door_updates_the_running_round(build, client):
    section = build.section(checks=("Existing check",))
    rnd = build.round()

    answer = call_tool(AGENT, "write_checks", {"project": build.slug, "checks": _checks(section.id, "boundary")})

    assert not answer.is_error, answer.content
    rounds = _page(client, build, "/rounds")["rounds"]
    assert [(row["id"], row["counts"]["total"]) for row in rounds] == [(rnd.id, 2)]


def test_a_batch_with_a_check_missing_its_steps_is_refused(build):
    branch = build.branch(build.section().id).id
    no_steps = _checks(branch, *["boundary"] * 3)
    del no_steps[1]["steps"]
    shape = call_tool(AGENT, "write_checks", {"project": build.slug, "checks": no_steps})
    assert shape.is_error and "steps" in shape.content[0].text


def test_a_refused_batch_names_its_check(build):
    branch = build.branch(build.section().id).id
    refused = call_tool(AGENT, "write_checks", {"project": build.slug,
                                                "checks": _checks(branch, "boundary", "nope", "boundary")})
    text = refused.content[0].text
    assert refused.is_error and text.endswith("(code: CHECK_BATCH_REFUSED)") and "Check 2" in text, text
    assert _checks_of(build, branch) == []


def test_a_batch_of_more_than_a_hundred_is_refused_with_its_field(build):
    branch = build.branch(build.section().id).id
    # a batch the tool's shape refuses says why, not the SDK's bare "Error executing tool"
    too_many = call_tool(AGENT, "write_checks", {"project": build.slug, "checks": _checks(branch, *["boundary"] * 101)})
    assert too_many.is_error and "checks: List should have at most 100 items" in too_many.content[0].text


def _unclear_check(build):
    """Write a check, start a round and record the check unclear; return its code."""
    code = build.check(build.section().id).code
    rnd = build.round()
    build.result(rnd.id, code, "unclear", note="أين أجد زر التعطيل؟")
    return code


def test_a_rewrite_with_a_blank_answer_is_refused(build):
    code = _unclear_check(build)
    new_steps = [{"action": "اضغط زر التعطيل أعلى الشاشة", "expected": "يتعطل"}]
    blank = call_tool(AGENT, "rewrite_check", {"project": build.slug, "code": code, "answer": " ", "steps": new_steps})
    assert blank.is_error and "answer" in blank.content[0].text


def test_a_rewrite_that_changes_no_text_is_refused(build):
    code = _unclear_check(build)
    same = call_tool(AGENT, "rewrite_check", {"project": build.slug, "code": code, "answer": "في أعلى الشاشة",
                                              "steps": [{"action": "اكتب 3 أحرف", "expected": "رسالة رفض"}]})
    assert same.is_error and same.content[0].text.endswith("(code: CHECK_TEXT_UNCHANGED)"), same.content
    assert [row["code"] for row in call_tool(AGENT, "unclear_checks",
                                             {"project": build.slug}).structured_content["result"]] == [code]


def test_an_agent_rewrites_an_unclear_check(build):
    code = _unclear_check(build)
    new_steps = [{"action": "اضغط زر التعطيل أعلى الشاشة", "expected": "يتعطل"}]
    answer = call_tool(AGENT, "rewrite_check", {"project": build.slug, "code": code, "answer": "في أعلى الشاشة",
                                                "steps": new_steps})
    assert not answer.is_error, answer.content
    check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code}).structured_content
    current = check["current"]
    assert (current["version"], current["change_reason"], current["change_note"]) == (2, "unclear", "في أعلى الشاشة")
    assert call_tool(AGENT, "unclear_checks", {"project": build.slug}).structured_content["result"] == []


def test_an_agent_adds_a_branch(build):
    section = build.section().id
    place = call_tool(AGENT, "add_place", {"project": build.slug, "title": "شاشة الدخول", "parent_id": section})
    assert not place.is_error, place.content
    branch = place.structured_content
    assert (branch["parent_id"], branch["code_prefix"]) == (section, "USR")
    long = call_tool(AGENT, "add_place", {"project": build.slug, "title": "x" * 121, "parent_id": section})
    assert long.is_error and "title: String should have at most 120 characters" in long.content[0].text


def test_an_agent_adds_a_prerequisite_to_a_place(build):
    section = build.section().id
    branch = call_tool(AGENT, "add_place", {"project": build.slug, "title": "شاشة الدخول",
                                            "parent_id": section}).structured_content
    prerequisite = call_tool(AGENT, "add_prerequisite", {"project": build.slug, "place_id": branch["id"],
                                                         "title": "حساب مفعَّل", "location": "الإعدادات"})
    assert not prerequisite.is_error, prerequisite.content
    tree = call_tool(AGENT, "read_tree", {"project": build.slug}).structured_content
    assert [node["prerequisites"] for node in tree["nodes"] if node["id"] == branch["id"]] == [1]


def test_a_parent_in_another_project_answers_as_one_that_does_not_exist(build):
    # the twin: a parent in another project answers as one that does not exist
    beta = build.project("beta", "Beta", alone=True)
    other = beta.section("Beta", "BET", who="owner").id
    refused = call_tool(AGENT, "add_place", {"project": build.slug, "title": "x", "parent_id": other})
    assert refused.is_error and refused.content[0].text.endswith("(code: NODE_PARENT_NOT_FOUND)")


@pytest.fixture
def tester_agent(build):
    """Make the agent a tester beside a developer in the project; its owner takes the developer role first.

    An agent holds no role its owner lacks (`AGENT_ROLE_ABOVE_OWNER`), and the owner of PEOPLE holds owner and tester.
    """
    build.person("owner", "developer")
    build.roles(AGENT_KEY, "developer", "tester")


def _record(build, round_id, code, **result):
    """Take the check, then record its result through the door as the agent, and return the SDK's result.

    A check is recorded on once it is taken: an agent takes it with `take_part` first.
    """
    call_tool(AGENT, "take_part", {"project": build.slug, "round_id": round_id, "part": {"check_code": code}})
    return call_tool(AGENT, "record_result", {"project": build.slug, "round_id": round_id, "code": code,
                                              "result": result})


def test_an_agent_tester_starts_a_round(build, tester_agent):
    build.check(build.section().id)
    started = call_tool(AGENT, "start_round", {"project": build.slug, "round": {"scope": {"kind": "tree"}}})
    assert not started.is_error, started.content
    (rnd,) = started.structured_content["result"]
    listed = call_tool(AGENT, "rounds", {"project": build.slug}).structured_content["rounds"]
    assert [(row["id"], row["status"]) for row in listed] == [(rnd["id"], "running")]


def test_an_agent_tester_records_a_pass(build, tester_agent):
    code = build.check(build.section().id).code
    rnd = build.round(who=AGENT_KEY)  # the round the agent started, as it started it through `start_round`
    answer = _record(build, rnd.id, code, result="pass")
    assert not answer.is_error, answer.content
    assert answer.structured_content["result"]["result"] == "pass"
    check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code}, lang="ar").structured_content
    assert (check["current_result"]["result"], check["current_result"]["tested"]["by"]) == (
        "pass", "المطوّر (وكيل ليث)")


def test_an_agents_fail_opens_its_bug(build, tester_agent):
    code = build.check(build.section().id).code
    rnd = build.round()
    answer = _record(build, rnd.id, code, result="fail", note="لا يرفض", severity="major")
    assert not answer.is_error, answer.content
    assert answer.structured_content["ticket_changes"][0]["code"] == "BUG-001"
    ticket = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": "BUG-001"}, lang="ar").structured_content
    # the agent opened it, and its pool is its owner's
    assert (ticket["created"]["by"], ticket["held_by"]["pool_of"]) == ("المطوّر (وكيل ليث)", "ليث")


def test_an_agent_joins_a_step_to_an_earlier_steps_ticket(build, tester_agent):
    code = build.check(build.section().id, check_kind="scenario", check_type="scenario",
                       steps=tuple(StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in (1, 2, 3))).code
    rnd = build.round()
    answer = _record(build, rnd.id, code, result="fail", steps=[
        {"step_no": 1, "result": "fail", "note": "لا يحفظ", "severity": "major"},
        {"step_no": 3, "result": "fail", "note": "لا يظهر", "with_step": 1}])
    assert not answer.is_error, answer.content
    assert [c["code"] for c in answer.structured_content["ticket_changes"]] == ["BUG-001"]
    ticket = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": "BUG-001"}).structured_content
    assert (ticket["step_no"], ticket["joined_steps"]) == (1, [3])


def test_an_agent_takes_a_part_for_its_owner(build, client, tester_agent):
    build.check(build.section().id)
    rnd = build.round()
    sections = f"/rounds/{rnd.id}/sections"
    # the round starts in its pool: no section has a holder
    assert {holder["name"] for row in _page(client, build, sections)["rows"] for holder in row["holders"]} == {None}
    answer = call_tool(AGENT, "take_part", {"project": build.slug, "round_id": rnd.id, "part": {}})
    assert not answer.is_error, answer.content
    # the agent's take is its owner's, never the agent's
    assert {holder["name"] for row in _page(client, build, sections)["rows"] for holder in row["holders"]} == {
        "ليث"}


def test_an_agent_ticks_a_prerequisite(build, tester_agent):
    section = build.section().id
    code = build.check(section).code
    prerequisite = build.prerequisite(section)
    rnd = build.round()
    entered = call_tool(AGENT, "enter_round", {"project": build.slug, "round_id": rnd.id})
    assert not entered.is_error, entered.content

    def ticks():
        check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code}).structured_content
        return [(p["id"], p["ticked"]) for group in check["prerequisites"] for p in group["prerequisites"]]
    assert ticks() == [(prerequisite, False)]
    answer = call_tool(AGENT, "tick_prerequisite", {"project": build.slug, "round_id": rnd.id,
                                                    "prerequisite_id": prerequisite})
    assert not answer.is_error, answer.content
    assert ticks() == [(prerequisite, True)]


# Mutations: `read_check` calls `commands_views.check_page`; `_page` keeps no lanes; `check_read` drops the round's
# counts. Each answer or twin fails.
def test_the_agents_reads_carry_no_pages_strip(build, client, tester_agent):
    section = build.section().id
    code = build.check(section).code
    ticket = build.ticket(node=section)
    rnd = build.round()
    entered = call_tool(AGENT, "enter_round", {"project": build.slug, "round_id": rnd.id})
    assert not entered.is_error, entered.content
    check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code}).structured_content
    assert (check["code"], check["strip"], check["strip_line"], check["round_counts"] is not None) == (code, [], None, True)
    read = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": ticket}).structured_content
    assert (read["code"], read["lanes"]) == (ticket, [])
    # the twin: the pages keep their strips
    page = _page(client, build, f"/checks/{code}")
    assert page["strip"] != [] and page["strip_line"]["tiles"] != []
    assert _page(client, build, f"/tickets/{ticket}")["lanes"] != []


def _built(*args, **kwargs):
    """Stand in for a part of a page's strip: an agent's read that builds one fails."""
    raise AssertionError("an agent's read built a page's strip")


# Mutations: `check_read` returns `check_page(ctx, code)`; `ticket_detail` builds `lanes` again. Each tool
# answers an error.
def test_the_agents_reads_build_no_pages_strip(build, tester_agent, monkeypatch):
    section = build.section().id
    code = build.check(section).code
    ticket = build.ticket(node=section)
    rnd = build.round()
    entered = call_tool(AGENT, "enter_round", {"project": build.slug, "round_id": rnd.id})
    assert not entered.is_error, entered.content
    with monkeypatch.context() as patched:
        patched.setattr(tickets_engine, "lanes", _built)
        patched.setattr(round_page_engine, "map_places", _built)
        patched.setattr(round_page_engine, "tile_page", _built)
        check = call_tool(AGENT, "read_check", {"project": build.slug, "code": code})
        read = call_tool(AGENT, "read_ticket", {"project": build.slug, "code": ticket})
    assert not check.is_error, check.content
    assert not read.is_error, read.content
    assert (check.structured_content["code"], read.structured_content["code"]) == (code, ticket)


# The twins of the tests above: the agent is a developer alone.
def test_an_agent_with_no_tester_role_starts_no_round(build, client):
    started = call_tool(AGENT, "start_round", {"project": build.slug, "round": {}})
    assert started.is_error and started.content[0].text.endswith("(code: PERMISSION_DENIED)"), started.content
    assert _page(client, build, "/rounds")["rounds"] == []


def test_an_agent_with_no_tester_role_records_no_result(build, client):
    code = build.check(build.section().id).code
    rnd = build.round()
    refused = _record(build, rnd.id, code, result="pass")
    assert refused.is_error and refused.content[0].text.endswith("(code: PERMISSION_DENIED)"), refused.content
    assert _page(client, build, f"/checks/{code}")["current_result"] is None


def test_an_agent_with_no_tester_role_takes_no_part(build):
    build.check(build.section().id)
    rnd = build.round()
    taken = call_tool(AGENT, "take_part", {"project": build.slug, "round_id": rnd.id, "part": {}})
    assert taken.is_error and taken.content[0].text.endswith("(code: PERMISSION_DENIED)"), taken.content


def test_an_agent_with_no_tester_role_ticks_no_prerequisite(build, client):
    section = build.section().id
    code = build.check(section).code
    prerequisite = build.prerequisite(section)
    rnd = build.round()
    ticked = call_tool(AGENT, "tick_prerequisite", {"project": build.slug, "round_id": rnd.id,
                                                    "prerequisite_id": prerequisite})
    assert ticked.is_error and ticked.content[0].text.endswith("(code: PERMISSION_DENIED)"), ticked.content
    assert [p["ticked"] for group in _page(client, build, f"/checks/{code}")["prerequisites"]
            for p in group["prerequisites"]] == [False]


def _ticket_call(tool, build, code, /, **arguments):
    """Call a ticket's tool as the agent on this ticket, and return the SDK's result.

    Positional-only: `retest_verdict` takes an argument named `build`, the build retested.
    """
    return call_tool(AGENT, tool, {"project": build.slug, "code": code, **arguments})


def _ready_by_owner(build, code):
    """Take, start and mark the ticket ready as the owner, who holds the developer role for it."""
    build.person("owner", "developer")
    build.act(code, "take", who="owner")
    build.act(code, "start_fix", who="owner")
    build.act(code, "ready_for_retest", who="owner", commit_ref="f00d")


def test_an_agent_fixes_a_ticket(build):
    code = build.ticket(node=build.section().id)
    # each call needs the one before, so the four are one Act, not rows of a table
    answers = [_ticket_call(tool, build, code, **arguments) for tool, arguments in (
        ("take_ticket", {}), ("start_ticket", {"text": "فهمت الخلل وخطتي الإصلاح"}), ("read_ticket", {}),
        ("mark_ready", {"commit": "a1b2c3d", "note": "أُصلح الحفظ"}))]
    assert [answer.is_error for answer in answers] == [False] * 4, [answer.content for answer in answers]
    answer = answers[-1]
    assert answer.structured_content["status"] == "awaiting_retest"
    ticket = _ticket_call("read_ticket", build, code).structured_content
    assert (ticket["status"], ticket["commit_ref"]) == ("awaiting_retest", "a1b2c3d")
    assert [(e["event_type"], e["done_by_kind"]) for e in ticket["events"][1:]] == [
        ("taken", "agent"), ("start_fix", "agent"), ("ready_for_retest", "agent")]


def test_rest_and_mcp_refuse_taking_the_same_available_holders_ticket(build, client):
    code = build.ticket(node=build.section().id)
    build.person("owner", "developer")
    accepted = build.act(code, "take", who="dev")
    before = _page(client, build, f"/tickets/{code}")
    refused = client.post(f"/api/p/{build.slug}/tickets/{code}/actions", json={"action": "take"}, headers=OWNER)
    assert (refused.status_code, refused.json()["code"]) == (409, "HELD_BY_ANOTHER")
    agent_refused = _ticket_call("take_ticket", build, code)
    assert agent_refused.is_error
    assert agent_refused.content[0].text.endswith("(code: HELD_BY_ANOTHER)")
    after = _page(client, build, f"/tickets/{code}")
    assert after["assignee_id"] == accepted.assignee_id
    assert after["events"] == before["events"]


def test_an_agent_pauses_through_mcp(build, client):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    paused = _ticket_call("pause_ticket", build, code, reason="أنتظر جواب المالك", reached="الخطوة 2")
    assert not paused.is_error, paused.content
    page = _page(client, build, f"/tickets/{code}")
    assert (page["status"], page["pause"]["by"], page["pause"]["by_kind"], page["pause"]["reached"]) == (
        "in_progress", "المطوّر", "agent", "الخطوة 2")


def test_an_agent_resumes_through_mcp(build, client):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    _ticket_call("pause_ticket", build, code, reason="أنتظر جواب المالك", reached="الخطوة 2")
    resumed = _ticket_call("resume_ticket", build, code)
    assert not resumed.is_error and _page(client, build, f"/tickets/{code}")["pause"] is None


def test_read_ticket_notes_the_agents_read(build, client):
    # An agent's ready waits for its read of what others wrote since.
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    _ticket_call("read_ticket", build, code)
    build.act(code, "comment", who="owner", body="صحّح الخطة")
    refused = _ticket_call("mark_ready", build, code, commit="a1b2c3d", note="تم")
    assert refused.is_error and "TICKET_UNREAD_EVENTS" in refused.content[0].text and "1 new" in refused.content[0].text
    assert _page(client, build, f"/tickets/{code}")["status"] == "in_progress"
    _ticket_call("read_ticket", build, code)
    assert not _ticket_call("mark_ready", build, code, commit="a1b2c3d", note="تم").is_error


# Proven by mutation: in `lifecycle._read_since`, count every event, the agent's own included; this test goes red.
def test_the_agents_own_comment_needs_no_read(build):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    _ticket_call("read_ticket", build, code)
    assert not call_tool(AGENT, "comment", {"project": build.slug, "code": code, "text": "أعمل عليه"}).is_error
    assert not _ticket_call("mark_ready", build, code, commit="a1b2c3d", note="تم").is_error


def test_an_agents_start_needs_a_text(build):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    started = _ticket_call("start_ticket", build, code, text="   ")
    assert started.is_error and "AGENT_TEXT_REQUIRED" in started.content[0].text


def test_an_agents_ready_needs_a_text(build):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    _ticket_call("read_ticket", build, code)
    readied = _ticket_call("mark_ready", build, code, commit="a1b2c3d", note="  ")
    assert readied.is_error and "AGENT_TEXT_REQUIRED" in readied.content[0].text


def test_ready_without_a_commit_is_refused_by_the_tools_shape(build, client):
    code = build.ticket(node=build.section().id)
    _ticket_call("take_ticket", build, code)
    _ticket_call("start_ticket", build, code, text="خطتي")
    refused = _ticket_call("mark_ready", build, code)
    # the SDK's own refusal, before any command: the lifecycle's would end "(code: TICKET_COMMIT_REQUIRED)"
    assert refused.is_error and "commit\n  Field required" in refused.content[0].text, refused.content
    assert "(code:" not in refused.content[0].text
    assert _page(client, build, f"/tickets/{code}")["status"] == "in_progress"


def test_an_agent_tester_judges_a_bug_fixed(build, client, tester_agent):
    bug = build.ticket(node=build.section().id)
    _ready_by_owner(build, bug)
    # a build longer than the field's limit is refused with the field's name, not the SDK's bare error
    refused = _ticket_call("retest_verdict", build, bug, fixed=True, build="2" * 41)
    assert refused.is_error and refused.content[0].text.startswith("Error executing tool retest_verdict: build:"), (
        refused.content)
    answer = _ticket_call("retest_verdict", build, bug, fixed=True, build="2.4.1")
    assert not answer.is_error, answer.content
    ticket = _page(client, build, f"/tickets/{bug}")
    assert (ticket["status"], ticket["close_reason"]) == ("closed", "fixed")
    assert (ticket["events"][-1]["event_type"], ticket["events"][-1]["build"]) == ("fixed", "2.4.1")


def test_an_agent_tester_judges_a_feature_not_done(build, client, tester_agent):
    feature = build.ticket(kind="feature", node=build.section().id)
    _ready_by_owner(build, feature)
    refused = _ticket_call("retest_verdict", build, feature, fixed=False, build="2.4.1")
    assert refused.is_error and refused.content[0].text.endswith("(code: TICKET_BODY_REQUIRED)"), refused.content
    assert _page(client, build, f"/tickets/{feature}")["status"] == "awaiting_retest"
    answer = _ticket_call("retest_verdict", build, feature, fixed=False, build="2.4.1", note="the button is still grey")
    assert not answer.is_error, answer.content
    ticket = _page(client, build, f"/tickets/{feature}")
    assert ticket["status"] == "reopened"
    assert (ticket["events"][-1]["event_type"], ticket["events"][-1]["body"]) == ("not_done", "the button is still grey")


def test_an_agent_opens_a_ticket(build):
    section = build.section().id
    opened = call_tool(AGENT, "open_ticket", {"project": build.slug, "ticket": {
        "kind": "feature", "title": "تصدير", "severity": "minor", "node_id": section}})
    assert not opened.is_error, opened.content
    assert opened.structured_content["code"] == "FEA-001"
    pool = call_tool(AGENT, "ticket_pool", {"project": build.slug}).structured_content
    assert [row["code"] for row in pool["feature"]["rows"]] == ["FEA-001"]


def test_an_agent_asks_for_information(build):
    bug = build.ticket(node=build.section().id)
    asked = _ticket_call("ask_for_information", build, bug, question="أي متصفح؟")
    assert not asked.is_error, asked.content
    assert asked.structured_content["status"] == "needs_info"


def test_an_agent_comments_on_a_ticket(build, client):
    bug = build.ticket(node=build.section().id)
    _ticket_call("ask_for_information", build, bug, question="أي متصفح؟")
    events = len(_page(client, build, f"/tickets/{bug}")["events"])
    commented = _ticket_call("comment", build, bug, text="أنتظر الجواب")
    assert not commented.is_error, commented.content
    assert len(_page(client, build, f"/tickets/{bug}")["events"]) == events + 1


def test_an_agent_corrects_a_severity(build, client):
    code = build.ticket(node=build.section().id)
    answer = _ticket_call("set_severity", build, code, severity="blocker")
    assert not answer.is_error, answer.content
    ticket = _page(client, build, f"/tickets/{code}")
    assert (ticket["severity"], ticket["events"][-1]["event_type"], ticket["events"][-1]["done_by_kind"]) == (
        "blocker", "severity_changed", "agent")
    refused = _ticket_call("set_severity", build, code, severity="huge")
    assert refused.is_error and refused.content[0].text.endswith("(code: SEVERITY_UNKNOWN)"), refused.content
    assert _page(client, build, f"/tickets/{code}")["severity"] == "blocker"


# Its positive twin is test_an_agent_tester_judges_a_bug_fixed.
def test_an_agent_with_no_tester_role_gives_no_verdict(build, client):
    readied = build.ticket(node=build.section().id)
    _ready_by_owner(build, readied)
    refused = _ticket_call("retest_verdict", build, readied, fixed=True, build="2.4.1")
    assert refused.is_error and refused.content[0].text.endswith("(code: PERMISSION_DENIED)"), refused.content
    assert _page(client, build, f"/tickets/{readied}")["status"] == "awaiting_retest"


# Its positive twin is test_an_agent_fixes_a_ticket.
def test_an_agent_with_no_developer_role_takes_nothing(build, client):
    waiting = build.ticket(node=build.section().id)
    build.roles(AGENT_KEY, "tester")
    refused = _ticket_call("take_ticket", build, waiting)
    assert refused.is_error and refused.content[0].text.endswith("(code: PERMISSION_DENIED)"), refused.content
    assert _page(client, build, f"/tickets/{waiting}")["status"] == "new"


def test_no_tool_decides_for_the_owner(build):
    async def tool_names(client):
        return [tool.name for tool in (await client.list_tools()).tools]

    names = connected(AGENT, tool_names)
    assert len(names) == len(TOOL_ORDER)
    owners = ("assign", "give_back", "close", "defer", "reopen", "set_priority", "close_round", "assign_part",
              "give_back_part", "create_release", "give_verdict", "mark_released", "invite", "change_roles")
    # a name that begins with an owner's act (close_ticket) is that act too
    assert [name for name in names if name.startswith(owners)] == []


@pytest.fixture
def two_agents(build):
    """Two agents of the owner, a tester and a developer, each with its own token, members of the project.

    Two agents, not one with both roles: a tool that works only because the agent held the other role would pass.
    """
    build.person("owner", "developer")
    return {"tester": Identity(build.agent("owner", "tester", name="Tester-bot")),
            "developer": Identity(build.agent("owner", "developer", name="Fixer-bot"))}


def _done(identity, tool, arguments=None):
    """Call a tool as this agent, assert it answered with no error, and return what it answered."""
    answer = call_tool(identity, tool, arguments)
    assert not answer.is_error, (tool, answer.content)
    return answer.structured_content


def test_two_agents_complete_the_loop_through_mcp_alone(build, two_agents):
    # An agent of any vendor works with the tools alone. Every id and code below is read from a tool's answer.
    tester, developer = two_agents["tester"], two_agents["developer"]
    (project,) = _done(tester, "my_projects")["result"]
    slug = project["slug"]
    # the humans' part: the project's settings are the owner's
    build.section("Checkout", "CHK")
    build.environment("Chrome")

    tree = _done(tester, "read_tree", {"project": slug})
    (section,) = [node["id"] for node in tree["nodes"] if node["title"] == "Checkout"]
    branch = _done(tester, "add_place", {"project": slug, "title": "Pay", "parent_id": section})["id"]
    written = _done(tester, "write_checks", {"project": slug, "checks": _checks(branch, "boundary", "boundary")})
    passing, failing = [check["code"] for check in written["result"]]
    settings = _done(tester, "project_settings", {"project": slug})
    (chrome,) = [env["id"] for env in settings["environments"] if env["name"] == "Chrome"]
    (rnd,) = _done(tester, "start_round", {"project": slug, "round": {"build": "1.0", "environment_ids": [chrome]}})[
        "result"]
    _done(tester, "take_part", {"project": slug, "round_id": rnd["id"], "part": {}})  # taken first
    _done(tester, "record_result", {"project": slug, "round_id": rnd["id"], "code": passing,
                                    "result": {"result": "pass"}})
    failed = _done(tester, "record_result", {"project": slug, "round_id": rnd["id"], "code": failing,
                                             "result": {"result": "fail", "note": "Pay stays grey",
                                                        "severity": "major"}})
    bug = failed["ticket_changes"][0]["code"]

    # A ticket in a pool is no one's queue: the bug waits in its owner's lane "assign", which refuses an agent, and so do
    # the round's checks; the developer agent finds the bug with `ticket_pool`.
    assert _done(developer, "my_tasks")["summary"] == "Nothing waits for you."
    pool = _done(developer, "ticket_pool", {"project": slug})
    assert [row["code"] for row in pool["bug"]["rows"]] == [bug]
    ticket = _done(developer, "read_ticket", {"project": slug, "code": bug})
    assert (ticket["check_code"], ticket["step_no"]) == (failing, None)
    _done(developer, "take_ticket", {"project": slug, "code": bug})
    assert _done(developer, "start_ticket", {"project": slug, "code": bug, "text": "Reproduced; the cause is the save."})[
        "status"] == "in_progress"
    _done(developer, "read_ticket", {"project": slug, "code": bug})  # the read before ready
    assert _done(developer, "mark_ready", {"project": slug, "code": bug, "commit": "f00dbabe", "note": "Saves again."})[
        "status"] == "awaiting_retest"

    (waiting,) = _done(tester, "my_tasks")["projects"]
    assert [row["code"] for row in waiting["retests"]] == [bug]
    verdict = _done(tester, "retest_verdict", {"project": slug, "code": bug, "fixed": True, "build": "1.0"})
    assert (verdict["status"], verdict["close_reason"]) == ("closed", "fixed")
    events = _done(developer, "read_ticket", {"project": slug, "code": bug})["events"]
    assert [(e["event_type"], e["done_by_kind"], e["done_by_name"].split(" ")[0]) for e in events] == [
        ("opened", "agent", "Tester-bot"), ("taken", "agent", "Fixer-bot"), ("start_fix", "agent", "Fixer-bot"),
        ("ready_for_retest", "agent", "Fixer-bot"), ("fixed", "agent", "Tester-bot")]


# The twin of step 11 of the loop above.
def test_a_tester_agent_cannot_fix(build, client, two_agents):
    waiting = build.ticket(node=build.section().id)
    refused = call_tool(two_agents["tester"], "take_ticket", {"project": build.slug, "code": waiting})
    assert refused.is_error and refused.content[0].text.endswith("(code: PERMISSION_DENIED)"), refused.content
    assert _page(client, build, f"/tickets/{waiting}")["status"] == "new"


# The twin of step 14 of the loop above.
def test_a_developer_agent_cannot_judge(build, client, two_agents):
    readied = build.ticket(node=build.section().id)
    _ready_by_owner(build, readied)
    refused = call_tool(two_agents["developer"], "retest_verdict",
                        {"project": build.slug, "code": readied, "fixed": True, "build": "1.0"})
    assert refused.is_error and refused.content[0].text.endswith("(code: PERMISSION_DENIED)"), refused.content
    assert _page(client, build, f"/tickets/{readied}")["status"] == "awaiting_retest"


def test_the_agents_rounds_carry_the_running_and_the_newest_ten(build, tester_agent):
    # The agent's `rounds` put every round of the project in its context. Mutation: `round_list`
    # carries every round as before; this test fails, and the budget's `agent rounds` goes over by name.
    build.check(build.section().id)
    closed = []
    for _ in range(12):
        rnd = build.round()
        build.close(rnd.id)
        closed.append(rnd.number)
    running = build.round()
    first = call_tool(AGENT, "rounds", {"project": build.slug}).structured_content
    assert [r["number"] for r in first["rounds"]] == [running.number, *closed[:1:-1]]
    assert (first["total"], first["offset"]) == (12, 0)
    nxt = call_tool(AGENT, "rounds", {"project": build.slug, "offset": 10}).structured_content
    assert [r["number"] for r in nxt["rounds"]] == [running.number, closed[1], closed[0]]


def test_a_new_app_makes_no_tool_again(monkeypatch):
    # Mutation: drop `@cache` from `mcp_entry._tools`; every app makes its tools again and this goes red.
    first = anyio.run(create_app(serve_web=False).state.mcp.list_tools)
    made = []
    from_function = Tool.from_function
    monkeypatch.setattr(Tool, "from_function", lambda *args, **kwargs: made.append(1) or from_function(*args, **kwargs))
    second = anyio.run(create_app(serve_web=False).state.mcp.list_tools)
    assert len(first) == len(TOOL_ORDER), "the guard did not read the door's tools"
    assert [tool.name for tool in second] == [tool.name for tool in first]
    assert made == []
