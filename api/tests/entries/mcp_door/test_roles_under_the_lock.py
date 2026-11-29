"""An agent's write through the door checks the roles its project holds once the write lock is held, as a person's."""
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from sqlalchemy import select, text

from app import mcp_tools
from app.projects import _members as members_engine
from app.projects import commands as commands_projects
from app.projects.world import in_project
from app.rounds.models import Result
from tests.build import person_id, proven
from tests.commands.conftest import until, wait_for_contender
from tests.entries.conftest import Identity
from tests.entries.mcp_door.conftest import call_tool


def test_an_agent_removed_while_its_save_waits_is_refused(build, project, monkeypatch):
    # Mutation: `hold_write_lock` keeps the session's roles across its wait (no `_KEPT_ROLES` forgotten); the test fails.
    agent = build.agent("owner", "tester", name="Tester-bot")
    build.section(checks=("Synthetic check",))
    round_id = build.round().id
    build.assign(round_id, person_id("owner"), "USR-001")
    reached, release, known, backend = threading.Event(), threading.Event(), threading.Event(), []
    real_remove, real_world = members_engine.remove_agent, mcp_tools.in_project

    def held_remove(*args, **kwargs):
        answer = real_remove(*args, **kwargs)
        reached.set()
        assert release.wait(15), "the test did not release the removal"
        return answer

    @contextmanager
    def recorded_world(*args, **kwargs):
        with real_world(*args, **kwargs) as world:
            world.session.execute(text("SET LOCAL statement_timeout = '10s'"))
            backend.append(world.session.scalar(text("SELECT pg_backend_pid()")))
            known.set()
            yield world

    def remove():
        with in_project(project, proven("owner")) as ctx:
            commands_projects.remove_my_agent(ctx, person_id(agent))

    monkeypatch.setattr(members_engine, "remove_agent", held_remove)
    monkeypatch.setattr(mcp_tools, "in_project", recorded_world)
    with ThreadPoolExecutor(max_workers=2) as pool:
        removal = pool.submit(remove)
        try:
            until(reached, removal, "the removal never reached its stand-in")
            save = pool.submit(call_tool, Identity(agent), "record_result",
                               {"project": project, "round_id": round_id, "code": "USR-001", "result": {"result": "pass"}})
            until(known, save, "the save never opened its world")
            wait_for_contender(backend[0], save)
        finally:
            release.set()
        removal.result(timeout=15)
        saved = save.result(timeout=15)
    assert saved.is_error and "PROJECT_NOT_FOUND" in str(saved.content)
    with in_project(project, proven("owner")) as ctx:
        assert ctx.session.scalars(select(Result.id)).all() == []
