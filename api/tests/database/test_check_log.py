"""What the database refuses of the check log by itself: it is append-only, and every line names who did it."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest.mark.parametrize("statement", [
    "UPDATE check_events SET kind = 'x'", "DELETE FROM check_events", "TRUNCATE check_events CASCADE",
    "UPDATE check_event_languages SET product_language_id = 0", "DELETE FROM check_event_languages",
    "TRUNCATE check_event_languages CASCADE"])
def test_the_log_is_append_only_inside_the_database(build, raw_db, statement):
    # Mutation: drop one trigger from the baseline; its statement is accepted and this case fails.
    language = build.product_language("Deutsch")
    build.check(build.section().id, languages="some", product_language_ids=[language])  # a row in each table
    with pytest.raises(IntegrityError, match="append-only"):
        raw_db.execute(text(statement))


@pytest.mark.parametrize("kind", ["created", "log_began"])
def test_a_line_with_no_person_is_refused(build, raw_db, kind):
    # Mutation: write the constraint `ck_check_events_done_by` as `kind = 'log_began' OR done_by IS NOT NULL`; the
    # `log_began` case is accepted and fails.
    build.check(build.section().id)
    with pytest.raises(IntegrityError, match="ck_check_events_done_by"):
        raw_db.execute(text(
            "INSERT INTO check_events (project_id, check_id, kind, is_active, languages, done_by, at) "
            "SELECT project_id, id, :kind, true, 'all', NULL, now() FROM checks LIMIT 1"), {"kind": kind})
