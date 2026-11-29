"""What the database refuses of agents by itself: an agent with no owner, a human with one, a second active token; and
what it keeps of a token: its hash, never the token."""
import hashlib

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.build import AGENT_KEY, person_id

INSERT_PERSON = text("INSERT INTO people (key, name, kind, owner_id, is_admin, is_active, created_at) "
                     "VALUES (:k, 'x', :kind, :o, false, true, now())")
INSERT_TOKEN = "INSERT INTO agent_tokens (agent_id, token_hash, created_at, revoked_at) VALUES (:a, :h, now(), {})"


@pytest.mark.parametrize("kind, owned", [
    pytest.param("agent", False, id="an-agent-with-no-owner"),
    pytest.param("human", True, id="a-human-with-an-owner"),
])
def test_the_database_refuses_an_agent_without_an_owner_and_a_human_with_one(build, raw_db, kind, owned):
    owner = person_id("owner")
    with pytest.raises(IntegrityError, match="ck_people_agent_has_owner"):
        raw_db.execute(INSERT_PERSON, {"k": "refused", "kind": kind, "o": owner if owned else None})
    raw_db.rollback()
    # the positive twin: the same row with the owner where it belongs
    raw_db.execute(INSERT_PERSON, {"k": "twin", "kind": kind, "o": None if owned else owner})


def test_the_database_refuses_a_second_active_token(build, raw_db):
    build.token()
    with pytest.raises(IntegrityError, match="uq_agent_tokens_one_active"):
        raw_db.execute(text(INSERT_TOKEN.format("NULL")), {"a": person_id(AGENT_KEY), "h": "a" * 64})
    raw_db.rollback()
    # the positive twin: a second row of the same agent that is revoked
    raw_db.execute(text(INSERT_TOKEN.format("now()")), {"a": person_id(AGENT_KEY), "h": "a" * 64})


def test_a_token_is_stored_hashed_and_no_security_event_holds_it(build, raw_db):
    token = build.token()
    # the table holds its hash alone, and no column of any security event holds the token
    assert raw_db.execute(text("SELECT token_hash FROM agent_tokens")).scalars().all() == [
        hashlib.sha256(token.encode()).hexdigest()]
    dump = raw_db.execute(text("SELECT string_agg(e::text, ' ') FROM security_events e")).scalar_one()
    assert "token_issued" in dump and token not in dump
