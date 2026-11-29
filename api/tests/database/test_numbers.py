"""What the database lets a project's rounds be: two of them running at once."""
from sqlalchemy import text


def test_the_database_lets_two_rounds_of_a_project_be_running(build, raw_db):
    build.round()
    project = raw_db.execute(text("SELECT id FROM projects WHERE slug = 'alpha'")).scalar_one()
    raw_db.execute(text("INSERT INTO rounds (project_id, number, status, scope, started_by, started_at) "
                        "VALUES (:p, 9, 'running', 'tree', (SELECT id FROM people LIMIT 1), now())"), {"p": project})
    assert raw_db.execute(text("SELECT count(*) FROM rounds WHERE status = 'running'")).scalar_one() == 2
