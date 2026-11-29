"""The composition root: the one list of the modules' layers, and of what is assembled, in the order it must be.

First each module's share is handed to the shared table it belongs to, then every assembled table is sealed, then the
signal handlers are listed. Two files read a sealed table as they are imported: `views/shapes.py` builds its list of a
project's commands from `PERMISSIONS`, and `main.py` its refusal codes from `ERROR_CATALOG`. The handlers' imports come
after the seal, so a handler's module may reach either. The server (`main.py`), the CLI (`cli.py`) and the
tests (`tests/conftest.py`) import this file before any other file of `app`; a file that reads an assembled table
before it stops the run at its start and names the table.
"""
from app.identity import copy as identity_copy
from app.identity import permissions as identity_permissions
from app.projects import copy as projects_copy
from app.projects import permissions as projects_permissions
from app.releases import copy as releases_copy
from app.releases import permissions as releases_permissions
from app.checks import copy as checks_copy
from app.checks import permissions as checks_permissions
from app.rounds import copy as rounds_copy
from app.rounds import permissions as rounds_permissions
from app.tickets import copy as tickets_copy
from app.tickets import permissions as tickets_permissions
from app.views import copy as views_copy
from app.views import permissions as views_permissions
from app.reports import copy as reports_copy
from app.reports import permissions as reports_permissions
from app.admin import copy as admin_copy
from app.admin import permissions as admin_permissions
from app.workflows import copy as workflows_copy
from app.workflows import permissions as workflows_permissions
from app.infrastructure import errors, i18n, permissions, signals

INFRASTRUCTURE = "infrastructure"
IDENTITY = "identity"
PROJECTS = "projects"
RELEASES = "releases"
CHECKS = "checks"
ROUNDS = "rounds"
TICKETS = "tickets"
VIEWS = "views"
REPORTS = "reports"
ADMIN = "admin"
TRANSFER = "transfer"
WORKFLOWS = "workflows"

# The layers, lowest first: a package imports only from a lower layer, never from its own. The files at the top
# of `app/` and each package's `routes.py` and `tools.py` are the entry layer, above them all.
LAYERS = (frozenset({INFRASTRUCTURE}), frozenset({IDENTITY}), frozenset({PROJECTS}), frozenset({RELEASES}),
          frozenset({CHECKS}), frozenset({ROUNDS}), frozenset({TICKETS}), frozenset({VIEWS}),
          frozenset({REPORTS, ADMIN, TRANSFER}), frozenset({WORKFLOWS}))

# Every assembled table with the rows each module adds to it: the one list of what is assembled.
ASSEMBLED = (
    (permissions.PERMISSIONS, {IDENTITY: identity_permissions.PERMISSIONS,
                               PROJECTS: projects_permissions.PERMISSIONS,
                               RELEASES: releases_permissions.PERMISSIONS, CHECKS: checks_permissions.PERMISSIONS,
                               ROUNDS: rounds_permissions.PERMISSIONS,
                               TICKETS: tickets_permissions.PERMISSIONS, VIEWS: views_permissions.PERMISSIONS,
                               REPORTS: reports_permissions.PERMISSIONS, ADMIN: admin_permissions.PERMISSIONS,
                               WORKFLOWS: workflows_permissions.PERMISSIONS}),
    (errors.ERROR_CATALOG, {IDENTITY: identity_copy.ERROR_CATALOG, PROJECTS: projects_copy.ERROR_CATALOG,
                            RELEASES: releases_copy.ERROR_CATALOG, CHECKS: checks_copy.ERROR_CATALOG,
                            ROUNDS: rounds_copy.ERROR_CATALOG, TICKETS: tickets_copy.ERROR_CATALOG,
                            VIEWS: views_copy.ERROR_CATALOG, ADMIN: admin_copy.ERROR_CATALOG}),
    (errors.LABELLED_PARAMS, {PROJECTS: projects_copy.LABELLED_PARAMS, TICKETS: tickets_copy.LABELLED_PARAMS}),
    (i18n.ACTION_NAMES, {TICKETS: tickets_copy.ACTION_NAMES}),
    (i18n.COMMAND_NAMES, {IDENTITY: identity_copy.COMMAND_NAMES, PROJECTS: projects_copy.COMMAND_NAMES,
                          RELEASES: releases_copy.COMMAND_NAMES, CHECKS: checks_copy.COMMAND_NAMES,
                          ROUNDS: rounds_copy.COMMAND_NAMES,
                          TICKETS: tickets_copy.COMMAND_NAMES, VIEWS: views_copy.COMMAND_NAMES,
                          REPORTS: reports_copy.COMMAND_NAMES, ADMIN: admin_copy.COMMAND_NAMES,
                          WORKFLOWS: workflows_copy.COMMAND_NAMES}),
    (i18n.TEXTS, {IDENTITY: identity_copy.TEXTS, PROJECTS: projects_copy.TEXTS, ROUNDS: rounds_copy.TEXTS,
                  TICKETS: tickets_copy.TEXTS, VIEWS: views_copy.TEXTS, REPORTS: reports_copy.TEXTS}),
    (i18n.MESSAGE_TEXTS, {IDENTITY: identity_copy.MESSAGE_TEXTS, PROJECTS: projects_copy.MESSAGE_TEXTS,
                          ADMIN: admin_copy.MESSAGE_TEXTS}),
)

# ── the shares: each module's rows, handed to the table they belong to ──
for table, shares in ASSEMBLED:
    for module, rows in shares.items():
        table.add(module, rows)

# ── the seal: from here the tables are read, and take no share ──
for table, _shares in ASSEMBLED:
    table.seal()

# ── the signal handlers: after the seal, so their modules may reach a file that reads a sealed table ──
from app.projects import memberships  # noqa: E402
from app.rounds import state  # noqa: E402
from app.checks import checks, draft_cleanup  # noqa: E402

signals.handlers.update({
    checks.ChecksChanged: (state.on_checks_changed,),
    memberships.MembershipChanged: (draft_cleanup.on_membership_changed, state.on_membership_changed),
})
