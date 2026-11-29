"""The FastAPI app.

Upgrades the database to the latest migration on start, makes the first run's setup code while no account exists,
answers every refusal, a DomainError, a wrong input and the web framework's own, in one response shape, and serves the
built React UI (web/dist) from the same port, so one command runs the tool.
"""
import asyncio
import logging
import time
from collections.abc import Callable
from contextlib import asynccontextmanager, suppress
from typing import Literal

import anyio
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException

from app import composition as composition  # first: it seals the tables the files below read
from app import mcp_entry
from app.body_limit import BodyLimit
from app.infrastructure.catalog import MESSAGE_SCAN_SECONDS, STALL_SCAN_SECONDS, TOOL_NAME, TOOL_VERSION
from app.infrastructure import commands as commands_infrastructure
from app.identity import commands as commands_identity
from app.identity import routes as routes_identity
from app.projects import routes as routes_projects
from app.releases import routes as routes_releases
from app.checks import routes as routes_checks
from app.rounds import routes as routes_rounds
from app.tickets import routes as routes_tickets
from app.views import routes as routes_views
from app.reports import routes as routes_reports
from app.admin import routes as routes_admin
from app.workflows import routes as routes_workflows
from app.admin import commands as commands_admin
from app.infrastructure.config import WEB_DIST_DIR
from app.infrastructure.db import dispose_engines, limit_statements, new_session, utcnow
from app.deps import PASSWORD_SLOTS, limit_by_address, no_agent_token
from app.infrastructure.errors import ERROR_CATALOG, DomainError
from app.infrastructure.migrate import migrate
from app.infrastructure.request_limit import RequestLimit
from app.infrastructure.shapes import Model
from app.tickets import commands as commands_tickets
from app.workflows import mail as workflows_mail


# How often the security log's retention runs after its run at start: once a day.
RETENTION_INTERVAL_SECONDS = 24 * 60 * 60

logger = logging.getLogger("app.jobs")
requests_logger = logging.getLogger("app.requests")

# A request slower than a page may be: its line is a warning.
SLOW_REQUEST_MS = 1500

# What every answer tells the browser: to take the type it was sent, never to draw the tool inside another
# site's frame, to send the tool's address to no other site, and to load and call nothing from anywhere but the tool.
# Styles may be inline: the toasts add a <style> element. HTTPS's own header is the proxy's.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
                                "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"),
}

# The server's jobs, by the name its log and its health check give them, in three tables by how often they
# repeat. Each looks its command up when it runs, so a test's patch of the module reaches it.
DAILY_JOBS = {
    "security_log_retention": lambda: commands_infrastructure.delete_expired_events(),
    "abandoned_attachments": lambda: commands_admin.remove_abandoned_attachments(),
    "expired_repeat_keys": lambda: commands_infrastructure.delete_expired_repeat_keys(),
    "failed_messages": lambda: commands_identity.delete_old_failures(),
    "ended_sessions": lambda: commands_identity.delete_ended_sessions(),
}
STALL_SCAN_JOBS = {"stall_scan": lambda: commands_tickets.tell_agent_stalls()}
# In this order: one run writes the notifications messages, then sends them.
MESSAGE_JOBS = {"compose_notification_messages": lambda: workflows_mail.compose_notification_messages(),
                "send_messages": lambda: workflows_mail.send_messages()}
# Every job. The server's start runs all but the message jobs, in this order.
JOBS = DAILY_JOBS | STALL_SCAN_JOBS | MESSAGE_JOBS

# Each job's last success and last failure, by its name: the app's record, which the health check shows.
JobsState = dict[str, dict[str, str | None]]


def _do_job(jobs: JobsState, name: str) -> None:
    """Run one job; log a failure with its name, its duration and its traceback, and never raise.

    A job is housekeeping: it never stops the server from starting, or stops the task that repeats it. `jobs` is the
    app's record of each job's last success and last failure, which the health check shows.
    """
    started = time.perf_counter()
    try:
        JOBS[name]()
    except Exception:
        jobs[name]["last_failure"] = utcnow().isoformat()
        logger.exception("[relayqa] job=%s failed after %dms", name, (time.perf_counter() - started) * 1000)
        return
    jobs[name]["last_ok"] = utcnow().isoformat()


def _log_request(request: Request, status: int, started: float, *, failed: bool = False) -> None:
    """Log one request's line: an error with its traceback when it broke, a warning when it was busy or slow."""
    route = request.scope.get("route")
    template = getattr(route, "path", "(no route)")
    slug = request.path_params.get("slug", "-")
    ms = (time.perf_counter() - started) * 1000
    log = requests_logger.exception if failed else requests_logger.warning
    log("[relayqa] request %s %s project=%s status=%d after %dms", request.method, template, slug, status, ms)


async def _log_failures(request: Request, call_next):
    """Log a request that breaks (500), finds the server busy (503) or takes over SLOW_REQUEST_MS.

    Its line holds the method, the route's template (never the raw path, which can carry an invitation's or a reset
    link's secret), the project, the status and the duration.
    """
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        _log_request(request, 500, started, failed=True)
        raise
    if response.status_code >= 500 or (time.perf_counter() - started) * 1000 > SLOW_REQUEST_MS:
        _log_request(request, response.status_code, started)
    return response


async def _secure(request: Request, call_next):
    """Add SECURITY_HEADERS to every answer: the UI's page and files, the API, the attachments and the agent's door."""
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


async def _repeat(jobs: JobsState, group: dict, every: Callable[[], float]) -> None:
    """Do the jobs of `group` every `every()` seconds, until the server stops.

    The interval is read at each turn, so a test's patch of the module's constant reaches it.
    """
    while True:
        await asyncio.sleep(every())
        for name in group:
            await asyncio.to_thread(_do_job, jobs, name)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Migrate, make the setup code, run retention and scan agent stalls on start.

    The retention then runs once a day, the scan every 15 minutes, and the messages every minute, first a minute after
    the start, until the server stops and the engines close.
    """
    _app.state.jobs = {name: {"last_ok": None, "last_failure": None} for name in JOBS}
    migrate()
    commands_identity.make_setup_code()
    # The message jobs wait for their task: a mail server down would hold the start up to 50 × 10 seconds.
    for name in DAILY_JOBS | STALL_SCAN_JOBS:
        _do_job(_app.state.jobs, name)
    _app.state.password_slots = anyio.CapacityLimiter(PASSWORD_SLOTS)
    tasks = [asyncio.create_task(_repeat(_app.state.jobs, DAILY_JOBS, lambda: RETENTION_INTERVAL_SECONDS)),
             asyncio.create_task(_repeat(_app.state.jobs, STALL_SCAN_JOBS, lambda: STALL_SCAN_SECONDS)),
             asyncio.create_task(_repeat(_app.state.jobs, MESSAGE_JOBS, lambda: MESSAGE_SCAN_SECONDS))]
    async with _app.state.mcp.session_manager.run():
        yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
    dispose_engines()


# Sorted, so a row that moves from one file to another never changes the wire.
ErrorCode = Literal[tuple(sorted(ERROR_CATALOG))]


# The web framework's own refusals, by their status, each as its catalog code. Another status it raises (a built file
# the server may not read) is a fault of the server, which answers 500.
FRAMEWORK_REFUSALS = {400: "REQUEST_UNREADABLE", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


class Refusal(Model):
    """A named rejection, in the one shape the server answers every one with (`app.main`, `domain_error`).

    The text is in the request's language; the code and the params never change with it.
    """
    code: ErrorCode
    message: str
    params: dict


def create_app(serve_web: bool = True) -> FastAPI:
    """Build the app, serving the UI folder only when asked to.

    Raises:
        DomainError: NOT_FOUND, from the UI's route, for an address under `api/` that no route serves.
    """
    limit_statements()
    # every route may answer a named rejection; the description says its shape once, so the UI types its codes.
    # An agent token is refused on every route of the app: an agent's door is MCP; the door's route is
    # Starlette's, so this never runs on it
    app = FastAPI(title=TOOL_NAME, version=TOOL_VERSION, lifespan=lifespan, dependencies=[Depends(no_agent_token)],
                  responses={"4XX": {"model": Refusal, "description": "A named rejection"}})
    # the body limit, inside every middleware below, so its refusal carries the headers `_secure` adds; none of them
    # reads a body, so nothing reads one before it
    app.add_middleware(BodyLimit)
    # every answer over 1,000 bytes travels compressed: the round's 1,418KB on a large project is 36KB. The
    # agent's door streams `text/event-stream`, which the middleware leaves alone.
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    # the app's counts of the request limit, one per process, so each test's app counts from nothing
    app.state.request_limit = RequestLimit()

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        """Answer every named rejection in the same shape, with its text in the request's language."""
        return JSONResponse(**exc.answer(request.headers.get("accept-language")))

    @app.exception_handler(RequestValidationError)
    async def wrong_input(request: Request, exc: RequestValidationError):
        """Answer a request that is not of its shape by the fields refused, and never by a value sent.

        A field is the last part of an error's place: `body` for a missing body, a number for a list's item.
        """
        fields = list(dict.fromkeys(error["loc"][-1] for error in exc.errors()))
        return await domain_error(request, DomainError("INPUT_INVALID", fields=fields))

    @app.exception_handler(HTTPException)
    async def framework_refusal(request: Request, exc: HTTPException):
        """Answer the web framework's own refusal as its catalog code, with its headers (a 405's `Allow`)."""
        answer = await domain_error(request, DomainError(FRAMEWORK_REFUSALS[exc.status_code]))
        answer.headers.update(exc.headers or {})
        return answer

    app.middleware("http")(_log_failures)
    app.middleware("http")(_secure)

    # the agent's door: its route sits before the UI's catch-all, which would answer POST /mcp with 405
    door = mcp_entry.build()
    app.state.mcp = door
    app.router.routes.extend(mcp_entry.routes(door))

    app.include_router(routes_identity.open_router)
    app.include_router(routes_identity.accounts_router)
    app.include_router(routes_projects.open_router)
    app.include_router(routes_projects.accounts_router)
    app.include_router(routes_projects.router)
    app.include_router(routes_releases.router)
    app.include_router(routes_checks.router)
    app.include_router(routes_rounds.router)
    app.include_router(routes_tickets.router)
    app.include_router(routes_views.accounts_router)
    app.include_router(routes_views.notifications_router)
    app.include_router(routes_views.projects_router)
    app.include_router(routes_views.router)
    app.include_router(routes_reports.router)
    app.include_router(routes_admin.router)
    app.include_router(routes_workflows.open_router)
    app.include_router(routes_workflows.accounts_router)
    app.include_router(routes_workflows.notifications_router)
    app.include_router(routes_workflows.projects_router)
    app.include_router(routes_workflows.router)

    @app.get("/api/health", include_in_schema=False, dependencies=[Depends(limit_by_address)])
    def health(request: Request):
        """Answer whether the server is up and reaches its database, with each job's last success and failure.

        A job late or failed never makes it unhealthy, since a restore waits for healthy
        (`relayqa.sh` and `relayqa.ps1` restore start `app` with `up -d --wait` before they verify).

        Returns {"status": "ok", "version": the tool version, "jobs": {...}, "messages": {"waiting": n, "failed": n}},
        or 503 with {"status": "db_unreachable"}.
        """
        try:
            with new_session() as session:
                session.execute(text("SELECT 1"))
            messages = commands_identity.message_health()
        except Exception:
            return JSONResponse(status_code=503, content={"status": "db_unreachable"})
        return {"status": "ok", "version": TOOL_VERSION, "jobs": request.app.state.jobs, "messages": messages}

    if serve_web and WEB_DIST_DIR.exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIST_DIR / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            """Return index.html for any path outside the API, for the React router to handle."""
            if path.startswith("api/"):
                raise DomainError("NOT_FOUND")
            candidate = WEB_DIST_DIR / path
            if path and candidate.is_file() and WEB_DIST_DIR in candidate.resolve().parents:
                return FileResponse(candidate)
            return FileResponse(WEB_DIST_DIR / "index.html")

    return app


app = create_app()
