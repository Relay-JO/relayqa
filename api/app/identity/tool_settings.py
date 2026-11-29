"""The tool's own settings, which the admin changes: today, open sign-up alone.

A setting is a row of `settings`, a key and its value. A missing row reads as the default, so a database that never
held the row is a tool with sign-up closed.
"""
from sqlalchemy.orm import Session

from app.identity.models import Setting

# The key of the setting that lets anyone who reaches the tool create an account; off unless the admin turns it on.
OPEN_SIGN_UP = "open_sign_up"

# The two values of a setting that is on or off.
ON, OFF = "on", "off"


def open_sign_up(session: Session) -> bool:
    """Return whether anyone who reaches the tool may create an account; off unless the admin turned it on."""
    setting = session.get(Setting, OPEN_SIGN_UP)
    return setting is not None and setting.value == ON


def set_open_sign_up(session: Session, is_open: bool) -> None:
    """Open or close sign-up."""
    setting = session.get(Setting, OPEN_SIGN_UP)
    if setting is None:
        setting = Setting(key=OPEN_SIGN_UP, value=OFF)
        session.add(setting)
    setting.value = ON if is_open else OFF
