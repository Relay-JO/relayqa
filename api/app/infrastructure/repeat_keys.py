"""A repeat key's one rule: a write sent again with its key gets its first answer and is not made twice.

The key's row is written first in the write's own transaction. A second send of the same key waits on that row until
the first commits, then reads its answer; a first send refused rolls its row back, so the next send runs again.
"""
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any, TypeVar

from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.infrastructure.models import RepeatKey

# How long a key is answered for, at least: the daily retention deletes the older ones.
KEPT = timedelta(hours=24)

Answer = TypeVar("Answer")


def fingerprint(command: str, given: tuple[Any, ...]) -> str:
    """Return the hash of a command's name and what it was given, in one stable JSON form."""
    text = json.dumps([command, to_jsonable_python(given)], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def answer_once(session: Session, person_id: int, key: str, command: str, given: tuple[Any, ...],
                answer_type: Any, perform: Callable[[], Answer], now: datetime) -> Answer:
    """Run the write once for this person's key, and answer every later send of the key with its first answer.

    Raises:
        DomainError: REPEAT_KEY_REUSED when the key was sent before with another command or another content.
    """
    adapter = TypeAdapter(answer_type)
    print_ = fingerprint(command, given)
    claimed = session.execute(
        insert(RepeatKey).values(person_id=person_id, key=key, command=command, fingerprint=print_, created_at=now)
        .on_conflict_do_nothing().returning(RepeatKey.key)).first()
    if claimed is None:
        first = session.execute(select(RepeatKey.command, RepeatKey.fingerprint, RepeatKey.answer)
                                .where(RepeatKey.person_id == person_id, RepeatKey.key == key)).one()
        if (first.command, first.fingerprint) != (command, print_):
            raise DomainError("REPEAT_KEY_REUSED")
        return adapter.validate_python(first.answer)
    answer = perform()
    session.execute(update(RepeatKey).where(RepeatKey.person_id == person_id, RepeatKey.key == key)
                    .values(answer=adapter.dump_python(answer, mode="json")))
    return answer


def delete_expired(session: Session, now: datetime) -> int:
    """Delete the keys older than `KEPT` and return how many went."""
    return session.execute(delete(RepeatKey).where(RepeatKey.created_at < now - KEPT)).rowcount

