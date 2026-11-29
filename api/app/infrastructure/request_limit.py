"""The request limit: how many requests an agent, or an address that proves no one, may send in a minute.

It owns the limits, the window, the count and the refusal; each entry asks it with a key, an agent's person id or an
address, and knows neither the window nor the numbers. A request is counted when it arrives and leaves the count
WINDOW_SECONDS later; past a limit it is refused REQUEST_LIMIT_REACHED, naming the whole seconds until the oldest
counted request leaves, and a refused request is not counted, so a client that waits is let back in on time.

Each server process counts alone, in its memory: a team that runs two processes takes twice each limit, and a
restart forgets the counts. An address is counted only behind a trusted proxy (`config.trusted_proxy`): without one,
every person shows the same gateway's address.
"""
import math
import threading
import time
from collections import deque
from collections.abc import Callable

from app.infrastructure import config
from app.infrastructure.errors import DomainError

WINDOW_SECONDS = 60
# An agent's requests a minute: the highest of 65 to 120 at which one process at 30 people and 12 agents, the last step
# before its break, does not break with an agent calling in a loop. 65 is the floor: 60 calls a minute, three times
# the rate of the load's agent (one call every 3 s), and the 5 requests of Claude Code's connection. With two processes
# an agent takes twice it.
AGENT_LIMIT = 120
# An address's requests a minute: 50 people opening the sign-in page in the same minute. A signed-out browser sends 3
# that prove no one before its first page (`GET /api/me`, `GET /api/first-run`, `POST /api/sign-in`); 3 × 50.
ADDRESS_LIMIT = 150
# The refusals by which an entry's proof finds no one: a request so refused proves no one, and counts on its address.
# SERVER_BUSY is none of them: a proof that ran out of time says nothing of who the request is.
PROOF_REFUSALS = frozenset({"SIGN_IN_REQUIRED", "TOKEN_INVALID", "ORIGIN_MISMATCH"})


class RequestLimit:
    """The counts of one server process: each key's arrival times of the last minute.

    The app holds one (`main.create_app`), so each test's app counts from nothing. `clock` answers seconds; a test
    passes its own and moves it without waiting.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        """Start with no count."""
        self._clock = clock
        self._arrivals: dict[tuple[str, object], deque[float]] = {}
        self._lock = threading.Lock()
        self._swept = clock()

    def by_agent(self, person_id: int) -> None:
        """Count a request the agent's token proved.

        Raises:
            DomainError: REQUEST_LIMIT_REACHED past AGENT_LIMIT.
        """
        self._count(("agent", person_id), AGENT_LIMIT)

    def by_address(self, address: str | None) -> None:
        """Count a request that proves no one on its address, behind a trusted proxy alone.

        Raises:
            DomainError: REQUEST_LIMIT_REACHED past ADDRESS_LIMIT.
        """
        if address is not None and config.trusted_proxy():
            self._count(("address", address), ADDRESS_LIMIT)

    def by_refused_proof(self, address: str | None, refusal: DomainError) -> None:
        """Count a request its entry's proof refused on its address, when the refusal is one of PROOF_REFUSALS.

        Raises:
            DomainError: REQUEST_LIMIT_REACHED past ADDRESS_LIMIT, in place of the proof's refusal.
        """
        if refusal.code in PROOF_REFUSALS:
            self.by_address(address)

    def _count(self, key: tuple[str, object], limit: int) -> None:
        """Forget the key's arrivals older than the window, refuse past `limit`, else count this one.

        Raises:
            DomainError: REQUEST_LIMIT_REACHED, with the whole seconds until the oldest arrival leaves the window.
        """
        now = self._clock()
        with self._lock:
            self._sweep(now)
            arrivals = self._arrivals.setdefault(key, deque())
            while arrivals and arrivals[0] <= now - WINDOW_SECONDS:
                arrivals.popleft()
            if len(arrivals) >= limit:
                raise DomainError("REQUEST_LIMIT_REACHED",
                                  seconds=max(1, math.ceil(arrivals[0] + WINDOW_SECONDS - now)))
            arrivals.append(now)

    def _sweep(self, now: float) -> None:
        """Once a window, forget every key whose newest arrival left it, so the memory holds the last minute's keys."""
        if now - self._swept < WINDOW_SECONDS:
            return
        self._swept = now
        for key in [key for key, arrivals in self._arrivals.items() if not arrivals or arrivals[-1] <= now - WINDOW_SECONDS]:
            del self._arrivals[key]
