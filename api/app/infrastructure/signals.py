"""Run signal handlers in the publisher's transaction."""
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

# The server's assembly fills this table before its entries run.
handlers: dict[type, tuple[Callable[[Session, Any], None], ...]] = {}


def publish(session: Session, signal: object) -> None:
    """Run the signal's handlers in their listed order in this session."""
    for handler in handlers.get(type(signal), ()):
        handler(session, signal)
