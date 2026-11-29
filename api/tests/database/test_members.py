"""What the database keeps of an invitation link: its hash, never the link."""
from sqlalchemy import text

from app.projects.world import in_project
from tests.build import proven
from app.projects import commands as commands_projects


def test_the_link_is_stored_as_a_hash(build, raw_db):
    link = build.invite_link()
    with in_project(build.slug, proven("owner")) as ctx:
        later = commands_projects.pending_invitations(ctx)
    stored = raw_db.execute(text("SELECT token_hash FROM invitations")).scalar_one()
    assert (len(stored), link.token in stored) == (64, False)
    assert "token" not in later[0].model_dump()  # no later answer carries it
