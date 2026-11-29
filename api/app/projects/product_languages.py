"""The project's product languages: the list its owners keep."""
from psycopg.errors import ForeignKeyViolation
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.identity.models import Person
from app.projects.models import ProductLanguage
from app.projects.shapes import Ref
from app.projects.write_lock import hold_write_lock


def list_product_languages(session: Session) -> list[ProductLanguage]:
    """Return the project's product languages, active and disabled, in their order."""
    return list(session.scalars(select(ProductLanguage).order_by(ProductLanguage.sort_order, ProductLanguage.id)))


def active_product_languages(session: Session) -> list[Ref]:
    """Return the project's active product languages in their order, by id and name: one query (the frame's).

    The frame offers them where a round starts or takes a language and where a check picks its languages; no count
    reads them (a round counts by its own languages).
    """
    rows = session.execute(select(ProductLanguage.id, ProductLanguage.name).where(ProductLanguage.is_active.is_(True))
                           .order_by(ProductLanguage.sort_order, ProductLanguage.id)).all()
    return [Ref(id=row_id, name=name) for row_id, name in rows]


def get_product_language(session: Session, product_language_id: int) -> ProductLanguage:
    """Return the product language with this id.

    Raises:
        DomainError: PRODUCT_LANGUAGE_NOT_FOUND when the project has no product language with that id.
    """
    product_language = session.get(ProductLanguage, product_language_id)
    if product_language is None:
        raise DomainError("PRODUCT_LANGUAGE_NOT_FOUND", product_language_id=product_language_id)
    return product_language


def _checked_name(session: Session, name: str, exclude_id: int | None) -> str:
    """Return the name trimmed, once it is known to be there and free in the project, whatever its letter case.

    The database compares `lower(name)` (the unique index), so the check compares the same.

    Raises:
        DomainError: PRODUCT_LANGUAGE_NAME_REQUIRED, PRODUCT_LANGUAGE_NAME_TAKEN by another product language than
            `exclude_id`.
    """
    trimmed = name.strip()
    if not trimmed:
        raise DomainError("PRODUCT_LANGUAGE_NAME_REQUIRED")
    taken = select(ProductLanguage.id).where(func.lower(ProductLanguage.name) == func.lower(trimmed))
    if exclude_id is not None:
        taken = taken.where(ProductLanguage.id != exclude_id)
    if session.scalar(taken.limit(1)) is not None:
        raise DomainError("PRODUCT_LANGUAGE_NAME_TAKEN", name=trimmed)
    return trimmed


def add_product_language(session: Session, done_by: Person, name: str) -> ProductLanguage:
    """Add a product language at the end of the list."""
    trimmed = _checked_name(session, name, None)
    last = session.scalar(select(func.max(ProductLanguage.sort_order))) or 0
    product_language = ProductLanguage(name=trimmed, sort_order=last + 1, created_by=done_by.id)
    session.add(product_language)
    session.flush()
    return product_language


def rename_product_language(session: Session, product_language_id: int, name: str) -> ProductLanguage:
    """Give the product language another name."""
    product_language = get_product_language(session, product_language_id)
    product_language.name = _checked_name(session, name, product_language.id)
    session.flush()
    return product_language


def move_product_language(session: Session, product_language_id: int, before_id: int | None) -> list[ProductLanguage]:
    """Put the product language before another one (at the end for None), renumber the list 1, 2, 3… and return it."""
    product_language = get_product_language(session, product_language_id)
    if before_id is not None:
        get_product_language(session, before_id)
    everyone = list_product_languages(session)
    others = [p for p in everyone if p.id != product_language.id]
    if before_id is None:
        index = len(others)
    elif before_id == product_language.id:
        index = everyone.index(product_language)  # before itself: it stays where it is
    else:
        index = [p.id for p in others].index(before_id)
    others.insert(index, product_language)
    for order, each in enumerate(others, start=1):
        each.sort_order = order
    session.flush()
    return others


def set_product_language_active(session: Session, product_language_id: int, active: bool) -> ProductLanguage:
    """Disable the product language or enable it again."""
    product_language = get_product_language(session, product_language_id)
    product_language.is_active = active
    session.flush()
    return product_language


def delete_product_language(session: Session, product_language_id: int) -> None:
    """Delete the product language's row. The others keep their numbers: the order is by `sort_order`, gaps and all.

    Raises:
        DomainError: PRODUCT_LANGUAGE_IN_USE when a row refers to the product language.
    """
    hold_write_lock(session)
    product_language = get_product_language(session, product_language_id)
    savepoint = session.begin_nested()
    try:
        with savepoint:
            session.delete(product_language)
            session.flush()
    except IntegrityError as error:
        if not isinstance(error.orig, ForeignKeyViolation):
            raise
        raise DomainError("PRODUCT_LANGUAGE_IN_USE") from error
