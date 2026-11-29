"""The language a refusal is worded in: REST reads `Accept-Language` and words the message, and the code and the params
never change with the language, so a caller that reads the code is unaffected."""
from app.checks.shapes import StepIn
from tests.build import CHECK_ELEMENT
from tests.entries.conftest import OWNER

AR = {"Accept-Language": "ar"}


def test_the_same_rejection_in_english_and_arabic(build, client):
    # Mutation: set `lang = "en"` in `create_app`'s error handler in place of `parse_lang(...)`; the Arabic text fails.
    bug = build.ticket(node=build.section().id)
    refuse = {"action": "defer", "body": "x"}
    en = client.post(f"/api/p/{build.slug}/tickets/{bug}/actions", json=refuse, headers=OWNER)
    ar = client.post(f"/api/p/{build.slug}/tickets/{bug}/actions", json=refuse, headers={**OWNER, **AR})
    assert (en.status_code, ar.status_code) == (409, 409)
    assert en.json()["message"] == '"defer" does not apply to kind "Bug"'
    assert ar.json()["message"] == "«التأجيل» لا يناسب خلل"
    # the language changes the text only: a caller reading code and params sees the same answer
    assert (en.json()["code"], en.json()["params"]) == (ar.json()["code"], ar.json()["params"]) == (
        "TICKET_ACTION_KIND", {"action": "defer", "kind": "bug"})


def test_the_request_language_reaches_the_text_a_write_leaves_in_the_timeline(build, client):
    # Mutation: set `language = "en"` in `deps._prove` in place of `parse_lang(...)`; the close reason is written in English.
    bug = build.ticket(node=build.section().id)
    closed = client.post(f"/api/p/{build.slug}/tickets/{bug}/actions", headers={**OWNER, **AR},
                         json={"action": "close", "close_reason": "cannot_reproduce", "resolution": "note"})
    assert closed.status_code == 200, closed.text
    read = client.get(f"/api/p/{build.slug}/tickets/{bug}", headers=OWNER)
    assert read.json()["events"][-1]["body"] == "لا يتكرر\nnote"


def test_a_list_param_is_joined_in_the_request_language(build, client):
    section = build.section()
    build.check(section.id, CHECK_ELEMENT, check_kind="scenario", check_type="scenario", steps=[
        StepIn(action="a", expected="b")] * 3)
    rnd = build.round()
    build.take(rnd.id, "USR-001")
    url = f"/api/p/{build.slug}/rounds/{rnd.id}/results/USR-001"
    body = {"result": "pass", "steps": [{"step_no": 2, "result": "pass"}]}
    en = client.put(url, json=body, headers=OWNER)
    ar = client.put(url, json=body, headers={**OWNER, **AR})
    assert (en.status_code, ar.status_code) == (422, 422)
    assert en.json()["params"] == ar.json()["params"] == {"missing": [1, 3]}
    assert en.json()["message"].endswith("(missing: 1, 3)") and ar.json()["message"].endswith("بلا نتيجة: 1، 3")
