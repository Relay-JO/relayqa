"""What REST adds to the rounds: the comparison route's query parameters.

What a comparison holds is in `tests/commands/test_rounds.py`.
"""
from tests.entries.conftest import OWNER


def test_the_comparison_route_passes_all_to_the_command(client, build):
    # Mutation: `compare_rounds` passes `False` for `all` to `commands_views.compare`; the first read goes red.
    build.section(checks=("أ",))
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "pass")
    compare = f"/api/p/{build.slug}/rounds/compare"
    everything = client.get(compare, params={"a": first.id, "b": second.id, "all": "true"}, headers=OWNER)
    assert [(r["code"], r["change"]) for r in everything.json()["rows"]] == [("USR-001", "same")]
    plain = client.get(compare, params={"a": first.id, "b": second.id}, headers=OWNER)  # the twin: no `all`
    assert plain.json()["rows"] == []
