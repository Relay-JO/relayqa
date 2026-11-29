"""An agent's start and ready carry a text; a human's start needs none."""


def test_a_humans_start_without_a_text_is_accepted(build):
    code = build.ticket(node=build.section().id)
    build.person("owner", "developer")
    build.act(code, "take", who="owner")
    assert build.act(code, "start_fix", who="owner").status == "in_progress"
