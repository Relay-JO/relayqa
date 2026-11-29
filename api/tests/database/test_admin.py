"""What the database holds for the admin's links: only the hash of a link's token."""
from sqlalchemy import text

from app.workflows import accounts as workflows_accounts


def test_only_the_hash_of_a_reset_link_token_is_stored(build, raw_db):
    admin_key = workflows_accounts.me(build.admin()).key
    sara = build.person("sara")
    build.account("sara")
    link = build.reset_link(sara, who=admin_key)
    stored = raw_db.execute(text("SELECT token_hash FROM reset_links")).scalars().all()
    assert len(stored) == 1 and link.token not in stored and len(stored[0]) == 64


def test_only_the_hash_of_a_sign_up_link_token_is_stored(build, raw_db):
    made = build.sign_up_link(who=workflows_accounts.me(build.admin()).key)
    stored = raw_db.execute(text("SELECT token_hash FROM sign_up_links")).scalars().all()
    assert len(stored) == 1 and made.token not in stored and len(stored[0]) == 64
