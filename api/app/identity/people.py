"""A person's name: how every answer names a human or an agent, and the name a person is given.

An agent is named with its owner, a retired agent with its mark, in the language of whoever reads.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import RETIRED_LETTERS, text


def people_by_id(session: Session) -> dict[int, Person]:
    """Return every person in a dict.

    A small table read once per request instead of joined in every query.
    """
    return {p.id: p for p in session.scalars(select(Person))}


def own_name(person: Person, lang: str) -> str:
    """Return a person's own name, with no owner: a retired agent's with its mark, anyone else's as it is.

    "Claude-R-261023", "Claude-R-261023A" for the second its owner retired that day; in Arabic, mim in place of R.
    """
    if person.retired_at is None:
        return person.name
    seq = RETIRED_LETTERS[lang][person.retired_seq - 1] if person.retired_seq else ""
    return text("AGENT_RETIRED_NAME", lang, name=person.name, day=person.retired_at.strftime("%y%m%d"), seq=seq)


def display_name(person: Person, lang: str) -> str:
    """Return the name every answer shows a person by: a human's own, an agent's with its owner's.

    The one place an agent is named: "Claude (Laith's agent)", or its Arabic form; a retired agent with its mark.
    The owner is read from the session's people when they are loaded, so a page of names costs no query of its own.
    """
    if person.kind != "agent":
        return person.name
    return text("AGENT_NAME", lang, name=own_name(person, lang), owner=person.owner.name)


def names_by_id(session: Session, lang: str) -> dict[int, str]:
    """Return every person's display name by their id, in a language. One query."""
    return names_of(people_by_id(session), lang)


def names_of(people: dict[int, Person], lang: str) -> dict[int, str]:
    """Return the display name of each of these people (`people_by_id`) by their id, in a language; no query."""
    return {person_id: display_name(person, lang) for person_id, person in people.items()}


def clean_name(name: str) -> str:
    """Return a person's name trimmed.

    Raises:
        DomainError: PERSON_NAME_REQUIRED.
    """
    cleaned = name.strip()
    if not cleaned:
        raise DomainError("PERSON_NAME_REQUIRED")
    return cleaned
