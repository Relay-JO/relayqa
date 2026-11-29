"""A clean copy of the admin's account for tests that arrange the same first run."""
from types import SimpleNamespace

import pytest

from app.infrastructure.db import dispose_engines
from tests import pg
from tests.build import PASSWORD, Build

OMAR_EMAIL = "omar@example.com"


@pytest.fixture(scope="session")
def accounts_admin_snapshot(pg_admin, pg_template, tmp_path_factory):
    """Build the admin once per worker on the empty template, keeping their proven session."""
    name, url = pg.clone(pg_admin)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("RELAYQA_DATABASE_URL", url)
        patch.setenv("RELAYQA_DATA_DIR", str(tmp_path_factory.mktemp("accounts-admin")))
        build = Build("alpha")
        admin = build.admin("Omar", OMAR_EMAIL)
        token = build.sign_in(OMAR_EMAIL, PASSWORD).token
        dispose_engines()
    yield SimpleNamespace(name=name, admin=admin, token=token)
    pg.drop(pg_admin, name)


@pytest.fixture
def database_template(request):
    """Use the admin's snapshot when a test needs their account and no project's fixture."""
    if "accounts_admin" in request.fixturenames and "project" not in request.fixturenames:
        return request.getfixturevalue("accounts_admin_snapshot").name
    return None


@pytest.fixture
def accounts_admin(database, request):
    """Return the admin of this test's own copy, building them when the copy came with a project."""
    if "project" in request.fixturenames:
        return Build("alpha").admin("Omar", OMAR_EMAIL)
    return request.getfixturevalue("accounts_admin_snapshot").admin


@pytest.fixture
def accounts_admin_token(accounts_admin, request) -> str:
    """Present the same live admin session in each independent copy used by the REST tests."""
    if "project" in request.fixturenames:
        return Build("alpha").sign_in(OMAR_EMAIL, PASSWORD).token
    return request.getfixturevalue("accounts_admin_snapshot").token
