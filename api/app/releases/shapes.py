"""Releases' shapes: a release's request, a readiness verdict, and the stamp of who acted when.

Pydantic alone with no fastapi. A shape lives with the lowest module that takes it, so the modules above import the one
it shares (`Stamp`, which checks, tickets and reports carry too).
"""
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.infrastructure.shapes import Model


class Stamp(Model):
    """Who acted and when, for creation, editing and checking; `agent` marks an agent's act."""
    at: datetime
    by: str
    agent: bool = False


class ReleaseIn(Model):
    """A request to create a release or to correct an open one: its name and its target date, or none."""
    name: str = Field(max_length=40)
    target_date: date | None = None


class VerdictIn(Model):
    """A request to give a release its readiness verdict: ready, or not ready with the reason."""
    verdict: Literal["ready", "not_ready"]
    reason: str | None = Field(default=None, max_length=2000)


class VerdictOut(Model):
    """A readiness verdict: what the owner decided, why, and who gave it when."""
    verdict: Literal["ready", "not_ready"]
    reason: str | None
    given: Stamp
