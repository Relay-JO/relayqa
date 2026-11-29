"""What the checks' routes add: a check's write answers its page."""
from tests.build import SECTION_TITLE
from tests.entries.conftest import DEV, OWNER


def test_a_check_write_answers_with_the_strip(build, client):
    # The result's own write answers `ResultSaved` (the result and where "save and next" goes); the check's writes answer
    # the page through `check_page`, so their answer keeps the strip, the saved result in it.
    section = build.section(SECTION_TITLE, "USR")
    screen = build.branch(section.id, "مستخدمو المحطة")
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001")
    answer = client.patch(f"/api/p/{build.slug}/checks/USR-001", headers=DEV,
                          json={"element": "كلمة السر", "change_reason": "wrong_steps"})
    assert answer.status_code == 200, answer.text
    tiles = answer.json()["strip_line"]["tiles"]
    assert [(t["code"], t["title"], t["result"]) for t in tiles] == [("USR-001", "كلمة السر", "pass")]


def test_deactivating_a_check_through_rest_updates_the_running_round(build, client):
    build.section(checks=("Existing check",))
    rnd = build.round()

    answer = client.post(f"/api/p/{build.slug}/checks/USR-001/deactivate", headers=DEV)

    assert answer.status_code == 200, answer.text
    page = client.get(f"/api/p/{build.slug}/rounds", headers=OWNER)
    assert page.status_code == 200, page.text
    assert [(row["id"], row["counts"]["total"]) for row in page.json()["rounds"]] == [(rnd.id, 0)]
