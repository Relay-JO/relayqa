"""The demo project: `python -m app.cli demo` fills a fresh tool with one project, two humans and two
agents, and refuses a tool that holds a project."""
import re

import pytest

from app import cli
from app.views import commands as commands_views
from app.rounds import commands as commands_rounds
from app.projects.world import in_project
from app.identity.proven import person_of_session
from app.infrastructure.errors import DomainError
from app.identity.shapes import SignIn
from tests.build import Build
from app.workflows import accounts as workflows_accounts


def _passwords(printed: str) -> list[tuple[str, str]]:
    """Return the (email, password) of each person the demo printed."""
    return re.findall(r"(\S+@demo\.local)  password (\S+)", printed)


def _the_demo_owner(printed: str):
    """Return the demo's owner as the proven person of a session opened with the password the demo printed."""
    (email, password), *_others = _passwords(printed)
    return person_of_session(workflows_accounts.sign_in(SignIn(email=email, password=password)).token, ip=None,
                             lang="en")


def test_the_demo_fills_a_fresh_tool_and_prints_the_passwords_that_sign_in(run_cli):
    code, printed = run_cli("demo")
    passwords = _passwords(printed)
    assert code == 0
    assert len(passwords) == 2
    assert [workflows_accounts.sign_in(SignIn(email=email, password=password)).me.email
            for email, password in passwords] == [email for email, _password in passwords]


def test_the_demo_project_holds_its_eight_checks(run_cli):
    _code, printed = run_cli("demo")
    owner = _the_demo_owner(printed)
    assert [p.slug for p in commands_views.my_projects(owner).projects] == ["demo-shop"]
    with in_project("demo-shop", owner) as ctx:
        assert commands_views.bootstrap(ctx).project.check_count == 8


def test_creating_the_demo_checks_through_the_cli_updates_the_running_round(run_cli, monkeypatch):
    add_environment = cli.workflows_settings.add_environment

    def start_round_before_checks(ctx, data):
        # before the demo's world holds the project's write lock, which a round's start waits for
        Build(ctx.slug).round(who=ctx.person.key)
        return add_environment(ctx, data)

    monkeypatch.setattr(cli.workflows_settings, "add_environment", start_round_before_checks)
    # the demo's own round would be a second one: this test is about the round that starts before the checks
    monkeypatch.setattr(cli, "_demo_work", lambda ctx, environment_id: None)

    code, printed = run_cli("demo")

    assert code == 0
    with in_project("demo-shop", _the_demo_owner(printed)) as ctx:
        assert [rnd.counts.total for rnd in commands_rounds.round_list(ctx).rounds] == [8]


def test_the_demo_project_holds_two_humans_and_two_agents(run_cli):
    _code, printed = run_cli("demo")
    owner = _the_demo_owner(printed)
    with in_project("demo-shop", owner) as ctx:
        assert sorted(m.kind for m in commands_views.member_list(ctx).members) == ["agent", "agent", "human", "human"]


def test_the_demo_refuses_a_tool_with_projects(build, run_cli):
    code, printed = run_cli("demo")
    assert code == 1
    assert "This database holds projects: the demo is built in a fresh tool" in printed


def test_a_demo_that_stops_halfway_says_how_to_start_again(run_cli, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise DomainError("RELEASE_NAME_TAKEN", name="1.0")

    monkeypatch.setattr(cli.workflows_releases, "create_release", refuse)
    code, printed = run_cli("demo")
    assert code == 1
    assert "the demo stopped half built: start demo-db again from nothing (CONTRIBUTING.md § Set up for development)" in printed
    assert "token" not in printed
