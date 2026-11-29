"""What REST answers when a request is refused before any command reads it: a wrong input, and the web framework's own
refusals, each in the one refusal shape."""
import pytest

from tests.entries.conftest import OWNER

SECRET = "Synthetic-secret-8135"


@pytest.mark.parametrize(("language", "message"), [
    ("en", "Invalid input: email, password"),
    ("ar", "مدخلات غير صالحة: email، password")])
def test_a_wrong_input_is_refused_by_its_fields_in_the_requests_language(client, language, message):
    refused = client.post("/api/sign-in", json={"email": 1, "password": 2}, headers={"Accept-Language": language})
    assert (refused.status_code, refused.json()) == (
        422, {"code": "INPUT_INVALID", "message": message, "params": {"fields": ["email", "password"]}})


def test_a_field_wrong_twice_is_named_once(build, client):
    steps = [{"action": 1, "expected": "b"}, {"action": 2, "expected": "b"}]
    refused = client.post(f"/api/p/{build.slug}/checks", headers=OWNER, json={
        "node_id": build.section().id, "element": "Synthetic", "check_type": "scenario", "steps": steps})
    assert (refused.status_code, refused.json()["params"]) == (422, {"fields": ["action"]})


def test_the_refusal_of_a_wrong_input_holds_no_value_sent(client):
    refused = client.post("/api/sign-in", json={"email": "sara@example.com", "password": [SECRET]})
    assert (refused.json()["params"], SECRET in refused.text) == ({"fields": ["password"]}, False)


@pytest.mark.parametrize(("method", "path", "headers", "status", "code"), [
    ("POST", "/api/p/demo/attachments", {"Content-Type": "multipart/form-data"}, 400, "REQUEST_UNREADABLE"),
    ("DELETE", "/api/sign-in", {}, 405, "METHOD_NOT_ALLOWED"),
    # the client's app serves no UI folder, so no route takes an unknown address
    ("GET", "/api/no-such-route", {}, 404, "NOT_FOUND")],
    ids=["a body that cannot be parsed", "a method the address does not serve", "an unknown address"])
def test_a_refusal_of_the_web_framework_takes_the_one_shape(client, method, path, headers, status, code):
    refused = client.request(method, path, headers=headers, content=b"synthetic")
    assert (refused.status_code, sorted(refused.json()), refused.json()["code"]) == (
        status, ["code", "message", "params"], code)


def test_a_refused_method_names_the_methods_the_address_serves(client):
    assert client.delete("/api/sign-in").headers["allow"] == "POST"
