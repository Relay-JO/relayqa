"""The project settings' page: its environments and its product languages as the wire shows them."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.rounds.models import Round, RoundLanguage
from app.checks.models import CheckEventLanguage, CheckLanguage
from app.projects.models import Environment, ProductLanguage
from app.views.shapes import EnvironmentOut, ProductLanguageOut
from app.checks.check_languages import check_counts


def environments_out(session: Session, listed: list[Environment]) -> list[EnvironmentOut]:
    """Return the environments as the wire shows them, each with the rounds that checked in it: one grouped query."""
    counts = dict(session.execute(select(Round.environment_id, func.count())
                                  .where(Round.environment_id.in_([e.id for e in listed]))
                                  .group_by(Round.environment_id)).all())
    return [EnvironmentOut(id=e.id, name=e.name, is_active=e.is_active, round_count=counts.get(e.id, 0))
            for e in listed]


def in_use_ids(session: Session) -> set[int]:
    """Return the ids of the product languages a check names or once named, or a round has.

    Three queries. A language a line of the check log names stays, so the log keeps what it records.
    A result's language is one its round takes, as the save holds (`results._result_language`), so the rounds say it:
    the results are not read, 2 million rows for at most a few ids.
    """
    named = set(session.scalars(select(CheckLanguage.product_language_id).distinct()))
    named |= set(session.scalars(select(CheckEventLanguage.product_language_id).distinct()))
    return named | set(session.scalars(select(RoundLanguage.product_language_id).distinct()))


def languages_out(session: Session, product_languages: list[ProductLanguage]) -> list[ProductLanguageOut]:
    """Return the product languages with whether each is in use and how many checks take it. Five queries however many."""
    in_use, counts = in_use_ids(session), check_counts(session)
    return [ProductLanguageOut(id=p.id, name=p.name, is_active=p.is_active, in_use=p.id in in_use,
                               check_count=counts.get(p.id, 0)) for p in product_languages]
