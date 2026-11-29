"""Verify the production entries load the signal list before any check or membership writes."""
import subprocess
import sys

import pytest

_CHECK_STARTUP = """
from importlib import import_module
import sys

import_module(sys.argv[1])

from app.infrastructure import signals
from app.checks.checks import ChecksChanged
from app.checks.draft_cleanup import on_membership_changed as forget_drafts
from app.projects.memberships import MembershipChanged
from app.rounds.state import on_checks_changed, on_membership_changed

assert signals.handlers.get(ChecksChanged) == (on_checks_changed,), sys.argv[1]
assert signals.handlers.get(MembershipChanged) == (forget_drafts, on_membership_changed), sys.argv[1]
"""


@pytest.mark.parametrize("entry", ["app.main", "app.cli"])
def test_the_production_entry_loads_the_signals_in_a_fresh_process(entry):
    # Pytest has its own assembly import. Only a fresh interpreter exercises each entry's own import.
    completed = subprocess.run([sys.executable, "-c", _CHECK_STARTUP, entry],
                               capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr
