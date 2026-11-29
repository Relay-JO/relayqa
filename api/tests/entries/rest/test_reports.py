"""What the reports' routes add: the address read as the report's filters, the report and its file served."""
from datetime import datetime
from zoneinfo import ZoneInfo

from tests.build import CHECK_ELEMENT, PEOPLE
from tests.entries.conftest import DEV, OWNER
from tests.workbook import open_workbook, sheet_lines


def _read(client, build, path, expect=200, headers=OWNER):
    """Send the GET as the person and answer its body; assert the status first."""
    r = client.get(f"/api/p/{build.slug}{path}", headers=headers)
    assert r.status_code == expect, r.text
    return r.json()


def test_the_round_report_is_served_on_its_route(build, client):
    build.section(checks=(CHECK_ELEMENT,))
    chrome = build.environment("Chrome")
    first = build.round(environments=(chrome,))
    build.close(first.id)
    second = build.round(environments=(chrome,))
    build.result(second.id, "USR-001", "fail", severity="major")
    wire = _read(client, build, f"/rounds/{second.id}/report")
    assert [r["code"] for r in wire["failed"]] == ["USR-001"]
    assert wire["previous"]["id"] == first.id


# The page sends its filters in the address, as text: the route reads "16" as 16, and refuses a count it does not offer.
# Mutation: type the route's `rounds` as `Literal[8, 16, 24]`; every count is refused, as the page showed it.
def test_the_quality_route_reads_the_rounds_and_the_filters_from_the_address(build, client):
    chrome = build.environment("Chrome")
    made = []
    for _ in range(9):
        rnd = build.round(environments=(chrome,))
        build.close(rnd.id)
        made.append(rnd.id)
    assert [r["id"] for r in _read(client, build, "/reports/quality?rounds=16")["rounds"]] == made
    assert [r["id"] for r in _read(client, build, f"/reports/quality?rounds=8&environment_id={chrome}")["rounds"]] == (
        made[1:])
    _read(client, build, "/reports/quality?rounds=9", expect=422)


def test_the_flow_route_reads_the_period_and_the_filters_from_the_address(build, client, clock):
    # A query's value is text: a period typed as a literal of numbers refuses "30".
    with clock(960):
        code = build.ticket(node=build.section().id)
        build.act(code, "start_fix")
        build.act(code, "ready_for_retest", commit_ref="a1b2c3d")
        build.act(code, "fixed", who="owner", build="2.4.1")
    environment = build.environment("Staging")
    assert (_read(client, build, "/reports/flow")["judged"], _read(client, build, "/reports/flow?days=30")["judged"]) == (
        1, 0)
    assert _read(client, build, "/reports/flow?days=365")["judged"] == 1
    assert _read(client, build, f"/reports/flow?days=90&environment_id={environment}")["judged"] == 0
    _read(client, build, "/reports/flow?days=31", expect=422)


def test_the_file_route_answers_an_xlsx_attachment(build, client):
    build.profile("owner", name=PEOPLE[0][1], lang="en", stall_days=7, time_zone="Asia/Amman")
    r = client.get(f"/api/p/{build.slug}/reports/hot-spots/file?days=30", headers=OWNER)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    today = datetime.now(ZoneInfo("Asia/Amman")).date().isoformat()
    assert r.headers["content-disposition"] == f'attachment; filename="{build.slug}-hot-spots-{today}.xlsx"'
    assert dict(sheet_lines(open_workbook(r.content)["Summary"]))["Last days"] == 30


def test_the_file_route_refuses_a_report_it_does_not_know(build, client):
    assert client.get(f"/api/p/{build.slug}/reports/nothing/file", headers=OWNER).status_code == 422


def test_the_file_route_refuses_a_member_the_teams_file(build, client):
    assert client.get(f"/api/p/{build.slug}/reports/team/file", headers=DEV).status_code == 403
