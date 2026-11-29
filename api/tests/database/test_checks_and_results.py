"""What the database refuses or keeps of a check's versions and results by itself."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError



def test_fail_without_severity_is_also_refused_by_the_database(build, raw_db):
    section = build.section()
    build.check(section.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001")
    with pytest.raises(IntegrityError):
        raw_db.execute(text("UPDATE results SET result = 'fail', severity = NULL"))
