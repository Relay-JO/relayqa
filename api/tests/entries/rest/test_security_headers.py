"""Every answer tells the browser what the tool allows."""
import pytest

from app import main
from tests.entries.conftest import OWNER


@pytest.mark.parametrize(("path", "status"), [
    ("/api/health", 200),  # an open answer
    ("/api/me", 401),  # a refusal
    ("/api/no-such-route", 404)])
def test_every_answer_carries_the_security_headers(client, path, status):
    # Mutation: `create_app` does not add `_secure`; this test fails by name.
    answer = client.get(path)
    assert answer.status_code == status
    assert {name: answer.headers.get(name) for name in main.SECURITY_HEADERS} == main.SECURITY_HEADERS


def test_an_attachment_is_served_as_the_type_it_was_saved_with_and_no_other(build, client):
    served = client.get(f"/api/p/{build.slug}/attachments/{build.attachment()}", headers=OWNER)
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"
    assert served.headers["x-content-type-options"] == "nosniff"
