"""The one-writer check: during the whole suite, a write to a table by a package that does not own it fails at the write.

A table's owner is the package whose `models.py` declares it: no list of owners is written. A write is a row
built (`init`), a statement (`do_orm_execute`: an insert, an update or a delete), a column set on a loaded row (`set`),
or a loaded row deleted (`Session.delete`, which no SQLAlchemy hook sees at its call). The writer is the newest frame
whose file is under `api/app`, so a row a test builds itself is not judged.

A copy of rows with no decision is not a write by another module: the archive import, `transfer.import_project`
and every function it calls. The migrations need no line: a revision writes through Alembic's `op`, a Core connection
that no ORM hook sees.

`tests/conftest.py` installs it once, before any test runs.
"""
import os
import sys
from importlib import import_module
from pathlib import Path

from sqlalchemy import event, inspect
from sqlalchemy.orm import ORMExecuteState, Session

from tests.app_source import APP, module_name

_APP_FOLDER = os.path.normcase(str(APP)) + os.sep
# The archive import: its frame on the stack makes every write below it a copy.
_COPY = (os.path.normcase(str(APP / "transfer" / "transfer.py")), "import_project")


class ForeignWriteError(AssertionError):
    """A package wrote a table another package owns: the test that made the write fails by its name."""


def _package(file: str) -> str:
    """Return the package of a file under api/app, or `app` for a file at its top."""
    parts = file[len(_APP_FOLDER):].split(os.sep)
    return parts[0] if len(parts) > 1 else "app"


def _writer() -> tuple[str, str] | None:
    """Return the package and the function of the newest api/app frame, or None: no app frame, or the archive import."""
    newest = None
    frame = sys._getframe(2)
    while frame is not None:
        code = frame.f_code
        file = os.path.normcase(code.co_filename)
        if file.startswith(_APP_FOLDER):
            if (file, code.co_name) == _COPY:
                return None
            if newest is None:
                newest = (_package(file), f"{module_name(Path(code.co_filename))[4:]}.{code.co_name}")
        frame = frame.f_back
    return newest


def _owners() -> dict[str, str]:
    """Return each table's owner: the package whose `models.py` declares it, every `models.py` imported first."""
    from app.infrastructure.db import Base

    for path in APP.glob("*/models.py"):
        import_module(module_name(path))
    return {mapper.local_table.name: mapper.class_.__module__.split(".")[1] for mapper in Base.registry.mappers}


# Each table's owner, read once by `install`.
_OWNERS: dict[str, str] = {}
# What `Session.delete` was before `install` wrapped it.
_DELETE = Session.delete


def _judge(table: str, kind: str) -> None:
    """Raise when the newest api/app frame is in a package that does not own the table.

    Raises:
        ForeignWriteError: naming the table, its owner, the writing package and function, and the kind.
    """
    owner = _OWNERS.get(table)
    found = _writer()
    if owner is not None and found is not None and found[0] != owner:
        package, function = found
        raise ForeignWriteError(f"{table} (owner {owner}) written by {package} in {function}: {kind}")


def _built(target, _args, _kwargs) -> None:
    """Judge a row built."""
    _judge(type(target).__table__.name, "a row built")


def _executed(state: ORMExecuteState) -> None:
    """Judge an insert, an update or a delete statement."""
    kind = ("an insert statement" if state.is_insert else "an update statement" if state.is_update
            else "a delete statement" if state.is_delete else None)
    if kind is not None:
        _judge(state.statement.table.name, kind)


def _column_set(name: str):
    """Return the listener that judges a set of this column on a loaded row; a row being built was judged when built."""
    def on_set(target, _value, _old, _initiator) -> None:
        if inspect(target).key is not None:
            _judge(type(target).__table__.name, f"{name} set")
    return on_set


def _deleted(session: Session, instance) -> None:
    """Judge a loaded row deleted, then delete it."""
    _judge(type(instance).__table__.name, "a row deleted")
    _DELETE(session, instance)


def install() -> None:
    """Listen to every write the ORM makes, and fail the one a package makes to a table it does not own.

    The files Python runs `app` from must be the ones `APP` names, or no frame would match and the check would be off.
    """
    import app
    from app.infrastructure.db import Base

    assert os.path.normcase(app.__file__).startswith(_APP_FOLDER), f"app runs from {app.__file__}, not {APP}"

    _OWNERS.update(_owners())
    event.listen(Base, "init", _built, propagate=True)
    event.listen(Session, "do_orm_execute", _executed)
    for mapper in Base.registry.mappers:
        for column in mapper.column_attrs:
            event.listen(getattr(mapper.class_, column.key), "set", _column_set(column.key))
    Session.delete = _deleted
