"""A check's languages: which of the product's languages it is checked in, and how many checks each language has."""
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.checks.models import Check, CheckLanguage
from app.projects.models import ProductLanguage


def check_counts(session: Session) -> dict[int, int]:
    """Return, for each product language, how many active checks are checked in it. Two queries however many.

    A check with all languages counts once for every active language; a check with some counts in each language it
    names, whatever that language's state; a check with no specific language counts in none.
    """
    all_count = session.scalar(select(func.count()).select_from(Check).where(
        Check.is_active.is_(True), Check.languages == "all")) or 0
    named = (select(func.count(CheckLanguage.id)).join(Check, Check.id == CheckLanguage.check_id)
             .where(CheckLanguage.product_language_id == ProductLanguage.id, Check.is_active.is_(True))
             .correlate(ProductLanguage).scalar_subquery())
    rows = session.execute(select(ProductLanguage.id, ProductLanguage.is_active, named))
    return {pid: (all_count if active else 0) + own for pid, active, own in rows}


def set_check_languages(session: Session, check: Check, languages: str, product_language_ids: list[int]) -> None:
    """Say which product languages the check is checked in: none in particular, all of the round's, or the ones named.

    With "none" or "all" the check's rows are deleted, so no stale list is left to be read. This file is the one writer
    of `CheckLanguage`. The check write publishes `ChecksChanged` once at its end.
    """
    ids = require_languages(session, languages, product_language_ids)
    check.languages = languages
    session.execute(delete(CheckLanguage).where(CheckLanguage.check_id == check.id))
    session.add_all(CheckLanguage(check_id=check.id, product_language_id=each) for each in ids)
    session.flush()


def add_new_check_languages(session: Session, checks: list[tuple[Check, list[int]]]) -> None:
    """Write the language rows of new checks, each with its validated ids, in one statement; the checks are flushed."""
    session.add_all(CheckLanguage(check_id=check.id, product_language_id=each) for check, ids in checks for each in ids)
    session.flush()


def languages_of_check(session: Session, check_ids: list[int]) -> dict[int, list[int]]:
    """Return, for each of these checks that names its languages, their ids in the languages' order. One query.

    A check with "none" or "all" has no entry.
    """
    rows = session.execute(
        select(CheckLanguage.check_id, CheckLanguage.product_language_id)
        .join(ProductLanguage, ProductLanguage.id == CheckLanguage.product_language_id)
        .where(CheckLanguage.check_id.in_(check_ids))
        .order_by(ProductLanguage.sort_order, ProductLanguage.id))
    named: dict[int, list[int]] = {}
    for check_id, product_language_id in rows:
        named.setdefault(check_id, []).append(product_language_id)
    return named


def chosen_languages(session: Session, check: Check) -> tuple[str, list[int]]:
    """Return the check's choice of languages and, for "some", the ids of the ones it names, in the languages' order.

    One query for "some"; "none" and "all" name no row, so nothing is read.
    """
    if check.languages != "some":
        return check.languages, []
    return check.languages, languages_of_check(session, [check.id]).get(check.id, [])


def require_languages(session: Session, languages: str, product_language_ids: list[int],
                      found: dict[int, ProductLanguage] | None = None) -> list[int]:
    """Validate and deduplicate named languages; a batch may supply its references in one read.

    Raises:
        DomainError: CHECK_LANGUAGES_EMPTY, PRODUCT_LANGUAGE_NOT_FOUND, PRODUCT_LANGUAGE_INACTIVE.
    """
    ids = list(dict.fromkeys(product_language_ids)) if languages == "some" else []
    if languages == "some" and not ids:
        raise DomainError("CHECK_LANGUAGES_EMPTY")
    if found is None:
        found = ({p.id: p for p in session.scalars(select(ProductLanguage).where(ProductLanguage.id.in_(ids)))}
                 if ids else {})
    for product_language_id in ids:
        if product_language_id not in found:
            raise DomainError("PRODUCT_LANGUAGE_NOT_FOUND", product_language_id=product_language_id)
        if not found[product_language_id].is_active:
            raise DomainError("PRODUCT_LANGUAGE_INACTIVE", name=found[product_language_id].name)
    return ids


def languages_in_a_new_round(session: Session, check: Check, named: list[int]) -> list[ProductLanguage | None]:
    """Return the product languages the check would take in a round started now, in the languages' order.

    `named` are the languages the check names, for "some" (`chosen_languages`). [None] for one result with no language:
    a check with no language of its own, or a project with no active language. A round that exists says it by its own
    languages (`counted.takes_in_round`), never by this. One query.
    """
    active = list(session.scalars(select(ProductLanguage).where(ProductLanguage.is_active.is_(True))
                                  .order_by(ProductLanguage.sort_order, ProductLanguage.id)))
    if check.languages == "none" or not active:
        return [None]
    return [p for p in active if check.languages == "all" or p.id in named]
