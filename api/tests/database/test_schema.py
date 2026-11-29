"""The schema: the migrations build exactly the models, and the database itself refuses what no row may hold."""
import re

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.infrastructure import migrate
from app.infrastructure.catalog import OPEN_STATUSES
from app.infrastructure.db import Base
from app.infrastructure.migrate import head


def _project_id(raw_db, slug):
    return raw_db.execute(text("SELECT id FROM projects WHERE slug = :s"), {"s": slug}).scalar_one()


@pytest.fixture
def bug_from_a_fail_in_round_two(build):
    """Open a bug from a fail in the second of two rounds; return the two rounds' ids as (first, second)."""
    environments = [build.environment(name) for name in ("Windows", "macOS")]
    build.check(build.section().id)
    first, second = build.rounds(environments=environments)
    build.result(second.id, "USR-001", "fail", severity="major", note="x")
    return first.id, second.id


def test_the_migrations_build_exactly_the_models(raw_db):
    differences = compare_metadata(MigrationContext.configure(raw_db, opts={"compare_type": True}), Base.metadata)
    assert differences == []


def test_the_database_refuses_a_link_across_projects(build, raw_db):
    for project in (build, build.project("beta")):
        section = project.section()
        project.check(section.id)
        project.ticket(node=section.id)
    alpha_id, beta_id = _project_id(raw_db, "alpha"), _project_id(raw_db, "beta")
    check_of = text("SELECT id FROM checks WHERE project_id = :p")
    alpha_check = raw_db.execute(check_of, {"p": alpha_id}).scalar_one()
    beta_check = raw_db.execute(check_of, {"p": beta_id}).scalar_one()
    relink = text("UPDATE tickets SET check_id = :c WHERE code = 'BUG-001' AND project_id = :p")
    # the positive twin: the same update toward a check of its own project goes through
    assert raw_db.execute(relink, {"c": alpha_check, "p": alpha_id}).rowcount == 1
    with pytest.raises(IntegrityError):
        raw_db.execute(relink, {"c": beta_check, "p": alpha_id})


def test_migrating_twice_changes_nothing(database, raw_db):
    versions = text("SELECT version_num FROM alembic_version")
    before = raw_db.execute(versions).all()
    raw_db.rollback()
    migrate.upgrade_to_head(database)
    assert raw_db.execute(versions).all() == before == [(head(),)]


def test_a_ticket_cannot_name_a_round_its_result_is_not_in(raw_db, bug_from_a_fail_in_round_two):
    # The found round repeats the result's round, so the database holds them equal
    first, second = bug_from_a_fail_in_round_two
    assert raw_db.execute(text("SELECT found_round_id FROM tickets WHERE code = 'BUG-001'")).scalar_one() == second
    with pytest.raises(IntegrityError, match="fk_tickets_found_round_is_the_results"):
        raw_db.execute(text("UPDATE tickets SET found_round_id = :r WHERE code = 'BUG-001'"), {"r": first})


def test_a_ticket_cannot_lose_its_found_round_alone(raw_db, bug_from_a_fail_in_round_two):
    # A key with a NULL column is not checked (MATCH SIMPLE): the check refuses the round alone gone
    with pytest.raises(IntegrityError, match="ck_tickets_found_round_whole"):
        raw_db.execute(text("UPDATE tickets SET found_round_id = NULL WHERE code = 'BUG-001'"))


def test_the_open_tickets_index_holds_the_open_statuses(raw_db):
    # The baseline writes the open statuses as they stood; a status added to the catalog's open ones
    # must reach the index too, or the flow's "oldest open" walks every ticket again
    definition = raw_db.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_tickets_open_created'")).scalar_one()
    assert sorted(re.findall(r"'(\w+)'", definition)) == sorted(OPEN_STATUSES)


@pytest.mark.parametrize("statement", ["UPDATE round_parts SET act = 'left'", "DELETE FROM round_parts",
                                       "TRUNCATE round_parts CASCADE"])
def test_the_rounds_parts_are_append_only_inside_the_database(build, raw_db, statement):
    # Mutation: drop one trigger of `round_parts` from the baseline; its statement is accepted and this case fails.
    tester = build.person("tester", "tester")
    build.check(build.section().id)
    build.assign(build.round().id, tester, "USR-001")
    assert raw_db.execute(text("SELECT count(*) FROM round_parts")).scalar_one() > 0
    with pytest.raises(IntegrityError, match="append-only"):
        raw_db.execute(text(statement))
