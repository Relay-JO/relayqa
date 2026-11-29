"""What the frame's routes add: each serves the answer of its command, as it is."""
import pytest

from app.views import commands as commands_views
from app.projects.world import in_project
from tests.build import proven
from tests.entries.conftest import OWNER


@pytest.mark.parametrize(("path", "command"), [("bootstrap", commands_views.bootstrap),
                                                ("counts", commands_views.counts),
                                                ("round", commands_views.round_page)])
def test_a_frame_route_serves_the_answer_of_its_command(build, client, path, command):
    # alpha with a section, a check and a running round, and a beta that only the owner belongs to
    build.section("باب", "AAA", checks=["عنصر"])
    build.round()
    build.project("beta", "Beta", alone=True)
    # first the route: opening the frame stamps the project as the last opened
    served = client.get(f"/api/p/alpha/{path}", headers=OWNER)
    with in_project(build.slug, proven("owner")) as ctx:
        answer = command(ctx)
    assert served.status_code == 200
    assert answer.model_dump(mode="json") == served.json()
