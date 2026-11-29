"""A write checks the roles its project holds once the write lock is held: a removal or a role change committed while
the write waited refuses it, and one that waits for the write lets it finish."""
import pytest
from sqlalchemy import select

from app.infrastructure.errors import DomainError
from app.projects import memberships
from app.projects.shapes import RolesIn
from app.releases.models import Release
from app.rounds import results
from app.rounds.models import Result
from app.rounds.shapes import ResultIn
from app.workflows import members as workflows_members
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from tests.build import person_id
from tests.commands.conftest import while_the_first_is_held


@pytest.fixture
def held_check(build):
    """Return a running round and its one check, held by the tester `tester-a`."""
    build.person("tester-a", "tester")
    build.section(checks=("Synthetic check",))
    round_id = build.round().id
    build.assign(round_id, person_id("tester-a"), "USR-001")
    return round_id, "USR-001"


def _remove(ctx):
    """Remove the tester `tester-a` from the project, as the world's person."""
    return workflows_members.remove_member(ctx, person_id("tester-a"))


def _results(world):
    """Return how many results the project holds."""
    with world() as ctx:
        return len(ctx.session.scalars(select(Result.id)).all())


def test_a_member_removed_while_their_save_waits_is_refused(world, monkeypatch, held_check):
    # Mutation: `hold_write_lock` keeps the session's roles across its wait (no `_KEPT_ROLES` forgotten); the test fails.
    # Before the fix the removal's give-back already refused this save (CHECK_NOT_TAKEN); the code is what tells them.
    round_id, code = held_check
    save = (lambda ctx: workflows_record_result.record_result(ctx, round_id, code, ResultIn(result="pass")))
    removed, saved = while_the_first_is_held(world, monkeypatch, memberships, "member_to_remove",
                                             ("owner", _remove), ("tester-a", save))
    assert removed is None
    assert isinstance(saved, DomainError) and saved.code == "PROJECT_NOT_FOUND"
    assert _results(world) == 0


def test_a_save_that_took_the_lock_first_finishes_and_the_removal_waits_for_it(world, monkeypatch, held_check):
    round_id, code = held_check
    save = (lambda ctx: workflows_record_result.record_result(ctx, round_id, code, ResultIn(result="pass")))
    saved, removed = while_the_first_is_held(world, monkeypatch, results, "check_save",
                                             ("tester-a", save), ("owner", _remove))
    assert saved.result.result == "pass"
    assert removed is None
    assert _results(world) == 1
    with world() as ctx:
        assert memberships.roles_of(ctx.session, ctx.project_id, person_id("tester-a")) == set()


def test_an_owner_role_taken_away_while_a_release_mark_waits_refuses_the_mark(build, world, monkeypatch):
    # Mutation: `hold_write_lock` keeps the session's roles across its wait (no `_KEPT_ROLES` forgotten); the test fails.
    build.person("owner-b", "owner", "tester")
    release = build.release()
    build.verdict(release)
    drop = (lambda ctx: workflows_members.change_roles(ctx, person_id("owner-b"), RolesIn(roles=["tester"])))
    mark = (lambda ctx: workflows_releases.mark_released(ctx, release))
    dropped, marked = while_the_first_is_held(world, monkeypatch, memberships, "check_role_change",
                                              ("owner-b", drop), ("owner-b", mark))
    assert dropped is None
    assert isinstance(marked, DomainError) and marked.code == "PERMISSION_DENIED"
    with world() as ctx:
        assert ctx.session.get(Release, release).status == "open"
