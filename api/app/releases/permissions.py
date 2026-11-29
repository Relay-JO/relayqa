"""Releases' permission row: who may run `release_names`.

A row lives with the module that owns the decision it states. The composition root hands it to the assembled
`PERMISSIONS`; this file imports infrastructure alone, so it can be read before the table is sealed. The rows of the
releases' workflows (create, correct, give a verdict, mark released) stay in `infrastructure/permissions.py` until
their workflows move.
"""
from app.infrastructure.catalog import ROLE_CODES
from app.infrastructure.permissions import IF_ROLE, PROJECT, Permission

PERMISSIONS: dict[str, Permission] = {
    # reading a project's release names is every member's, an agent's too
    "release_names": Permission(PROJECT, ROLE_CODES, IF_ROLE),
}
