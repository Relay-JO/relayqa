"""The project's environments, called in-process: no HTTP between the test and the command.
What the database refuses by itself is in `tests/database/test_environments.py`."""
import pytest

from app.projects import commands as commands_projects
from app.views import commands as commands_views
from app.projects.world import in_project
from app.projects.shapes import EnvironmentIn, EnvironmentMove
from app.views.shapes import EnvironmentOut
from tests.build import AGENT_KEY, proven
from tests.commands.conftest import refused
from app.workflows import settings as workflows_settings


def _listed(world, who="owner"):
    """Return the project's environments as the person reads them in the settings."""
    with world(who) as ctx:
        return commands_views.project_settings(ctx).environments


def _names(listed):
    """Return the names of the environments, in order."""
    return [e.name for e in listed]


def test_an_owner_adds_an_environment(world):
    with world("owner") as ctx:
        added = workflows_settings.add_environment(ctx, EnvironmentIn(name="Chrome"))
    assert added == EnvironmentOut(id=added.id, name="Chrome", is_active=True, round_count=0)
    assert _listed(world) == [added]


def test_an_owner_renames_an_environment(world, build):
    chrome = build.environment("Chrome")
    with world("owner") as ctx:
        renamed = workflows_settings.rename_environment(ctx, chrome, EnvironmentIn(name="Chrome 130"))
    assert renamed == EnvironmentOut(id=chrome, name="Chrome 130", is_active=True, round_count=0)
    assert _listed(world) == [renamed]


def test_a_disabled_environment_stays_in_the_list(world, build):
    chrome = build.environment("Chrome")
    with world("owner") as ctx:
        disabled = workflows_settings.set_environment_active(ctx, chrome, False)
    assert disabled == EnvironmentOut(id=chrome, name="Chrome", is_active=False, round_count=0)
    assert _listed(world) == [disabled]
    with world("owner") as ctx:  # and is enabled again
        assert workflows_settings.set_environment_active(ctx, chrome, True).is_active is True


def test_a_deleted_environment_is_not_found(world, build):
    chrome = build.environment("Chrome")
    with world("owner") as ctx:
        assert commands_projects.delete_environment(ctx, chrome) is None
        gone = refused(workflows_settings.rename_environment, ctx, chrome, EnvironmentIn(name="x"))
    assert (gone.code, gone.params) == ("ENVIRONMENT_NOT_FOUND", {"environment_id": chrome})
    assert _listed(world) == []


def test_an_environment_name_is_trimmed(world):
    with world("owner") as ctx:
        added = workflows_settings.add_environment(ctx, EnvironmentIn(name="  Windows 11 \n"))
        renamed = workflows_settings.rename_environment(ctx, added.id, EnvironmentIn(name=" Windows 10 "))
    assert (added.name, renamed.name) == ("Windows 11", "Windows 10")
    assert _names(_listed(world)) == ["Windows 10"]


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx, chrome, data: workflows_settings.add_environment(ctx, data), id="add"),
    pytest.param(lambda ctx, chrome, data: workflows_settings.rename_environment(ctx, chrome, data), id="rename"),
])
def test_a_blank_environment_name_is_refused(world, build, blank, act):
    chrome = build.environment("Chrome")
    with world("owner") as ctx:
        assert refused(act, ctx, chrome, EnvironmentIn(name=blank)).code == "ENVIRONMENT_NAME_REQUIRED"
    assert _names(_listed(world)) == ["Chrome"]


@pytest.mark.parametrize("same", ["chrome", "CHROME", " Chrome "])
def test_two_environments_of_a_project_cannot_share_a_name_in_any_case(world, build, same):
    build.environment("Chrome")
    with world("owner") as ctx:
        taken = refused(workflows_settings.add_environment, ctx, EnvironmentIn(name=same))
    assert (taken.code, taken.params) == ("ENVIRONMENT_NAME_TAKEN", {"name": same.strip()})
    assert _names(_listed(world)) == ["Chrome"]


def test_an_environment_renamed_to_another_ones_name_is_refused(world, build):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    with world("owner") as ctx:
        taken = refused(workflows_settings.rename_environment, ctx, firefox, EnvironmentIn(name="cHrOmE"))
        assert taken.code == "ENVIRONMENT_NAME_TAKEN"
        # the twin: an environment keeps its own name whatever its case, and a free name is accepted
        assert workflows_settings.rename_environment(ctx, chrome, EnvironmentIn(name="CHROME")).name == "CHROME"
        assert workflows_settings.rename_environment(ctx, firefox, EnvironmentIn(name="Safari")).name == "Safari"
    assert _names(_listed(world)) == ["CHROME", "Safari"]


def test_the_same_name_lives_in_two_projects(world, build):
    build.project("beta", "Beta")
    build.environment("Chrome")
    with in_project("beta", proven("owner")) as ctx:
        added = workflows_settings.add_environment(ctx, EnvironmentIn(name="chrome"))
        assert _names(commands_views.project_settings(ctx).environments) == ["chrome"]
    assert added.name == "chrome"
    assert _names(_listed(world)) == ["Chrome"]  # alpha keeps its own


def test_the_list_comes_in_the_order_added(world, build):
    build.environment("Chrome")
    firefox = build.environment("Firefox")
    build.environment("Safari")
    assert _names(_listed(world)) == ["Chrome", "Firefox", "Safari"]
    with world("owner") as ctx:
        commands_projects.delete_environment(ctx, firefox)
    build.environment("Edge")
    # a gap left by a delete does not bring an old place back
    assert _names(_listed(world)) == ["Chrome", "Safari", "Edge"]


def test_an_environment_moved_before_another_takes_its_place(world, build):
    chrome, _firefox, safari = (build.environment(name) for name in ("Chrome", "Firefox", "Safari"))
    with world("owner") as ctx:
        moved = workflows_settings.move_environment(ctx, safari, EnvironmentMove(before_id=chrome))
        assert _names(moved) == ["Safari", "Chrome", "Firefox"]
        assert commands_views.project_settings(ctx).environments == moved
        moved = workflows_settings.move_environment(ctx, safari, EnvironmentMove(before_id=None))
        assert _names(moved) == ["Chrome", "Firefox", "Safari"]
        moved = workflows_settings.move_environment(ctx, chrome, EnvironmentMove(before_id=safari))
        assert _names(moved) == ["Firefox", "Chrome", "Safari"]
        # before itself it stays where it is
        moved = workflows_settings.move_environment(ctx, chrome, EnvironmentMove(before_id=chrome))
        assert _names(moved) == ["Firefox", "Chrome", "Safari"]
    assert _names(_listed(world)) == ["Firefox", "Chrome", "Safari"]


def test_an_environment_moved_before_one_that_does_not_exist_is_refused(world, build):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    with world("owner") as ctx:
        gone = refused(workflows_settings.move_environment, ctx, chrome, EnvironmentMove(before_id=firefox + 999))
    assert gone.code == "ENVIRONMENT_NOT_FOUND"
    assert _names(_listed(world)) == ["Chrome", "Firefox"]


@pytest.mark.parametrize("who, may", [
    pytest.param("owner", True, id="owner"),
    pytest.param("tester", False, id="tester"),
    pytest.param("dev", False, id="developer"),
    pytest.param(AGENT_KEY, False, id="agent"),
])
def test_the_settings_say_whether_the_person_may_change_them(world, build, who, may):
    build.person("tester", "tester")
    build.environment("Chrome")
    with world(who) as ctx:
        settings = commands_views.project_settings(ctx)
        allowed = "add_environment" in commands_views.bootstrap(ctx).allowed_commands
    assert (_names(settings.environments), allowed) == (["Chrome"], may)


# What an environment write a tester and a developer may not send leaves behind (the permission table proves the
# refusal of each, `pure/test_permissions.py`).
_WRITES = {
    "add": lambda ctx, chrome: workflows_settings.add_environment(ctx, EnvironmentIn(name="Safari")),
    "rename": lambda ctx, chrome: workflows_settings.rename_environment(ctx, chrome, EnvironmentIn(name="Chrome 130")),
    "move": lambda ctx, chrome: workflows_settings.move_environment(ctx, chrome, EnvironmentMove(before_id=None)),
    "deactivate": lambda ctx, chrome: workflows_settings.set_environment_active(ctx, chrome, False),
    "delete": lambda ctx, chrome: commands_projects.delete_environment(ctx, chrome),
}


@pytest.mark.parametrize("write", _WRITES.values(), ids=_WRITES)
def test_a_refused_environment_write_changes_nothing(world, build, write):
    build.person("tester", "tester")
    chrome = build.environment("Chrome")
    build.environment("Firefox")
    before = _listed(world)
    codes = []
    for who in ("tester", "dev"):
        with world(who) as ctx:
            codes.append(refused(write, ctx, chrome).code)
    assert (codes, _listed(world)) == (["PERMISSION_DENIED"] * 2, before)


def test_an_environment_a_round_used_is_stopped_not_deleted(world, build):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    build.round(environments=[chrome])
    with world("owner") as ctx:
        assert refused(commands_projects.delete_environment, ctx, chrome).code == "ENVIRONMENT_IN_USE"
        # stopping it is the way out, and the list says how many rounds used each
        workflows_settings.set_environment_active(ctx, chrome, False)
        counts = {e.name: (e.is_active, e.round_count) for e in commands_views.project_settings(ctx).environments}
        assert counts == {"Chrome": (False, 1), "Firefox": (True, 0)}
        # the twin: one no round used is deleted
        assert commands_projects.delete_environment(ctx, firefox) is None
    assert _names(_listed(world)) == ["Chrome"]
