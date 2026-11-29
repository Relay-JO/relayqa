"""A signal's handlers run in the transaction of the write that publishes it."""
from dataclasses import dataclass

import pytest

from app.workflows import settings as workflows_settings
from app.views.commands import project_settings
from app.infrastructure import signals
from app.projects.shapes import EnvironmentIn


@dataclass(frozen=True)
class _EnvironmentAdded:
    name: str


def test_the_handlers_writes_commit_with_the_publishers_in_order(world, monkeypatch):
    with world("owner") as ctx:
        def first(session, signal):
            assert session is ctx.session
            workflows_settings.add_environment(ctx, EnvironmentIn(name=signal.name))

        def second(session, signal):
            assert session is ctx.session
            workflows_settings.add_environment(ctx, EnvironmentIn(name="Second handler"))

        monkeypatch.setitem(signals.handlers, _EnvironmentAdded, (first, second))
        workflows_settings.add_environment(ctx, EnvironmentIn(name="Publisher"))
        signals.publish(ctx.session, _EnvironmentAdded("First handler"))

    with world("owner") as ctx:
        assert [row.name for row in project_settings(ctx).environments] == [
            "Publisher", "First handler", "Second handler"]


def test_a_handlers_failure_rolls_the_publishers_write_back(world, monkeypatch):
    with pytest.raises(RuntimeError, match="handler failed"), world("owner") as ctx:
        def failing(session, signal):
            assert session is ctx.session
            workflows_settings.add_environment(ctx, EnvironmentIn(name=signal.name))
            raise RuntimeError("handler failed")

        monkeypatch.setitem(signals.handlers, _EnvironmentAdded, (failing,))
        workflows_settings.add_environment(ctx, EnvironmentIn(name="Publisher"))
        signals.publish(ctx.session, _EnvironmentAdded("Handler"))

    with world("owner") as ctx:
        assert project_settings(ctx).environments == []
