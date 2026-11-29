"""The server compresses its answers."""
from tests.entries.conftest import OWNER


def test_an_answer_travels_compressed_when_the_client_takes_it(client):
    # Mutation: delete the add_middleware line in main.create_app; the first assertion fails. The twin: a client that
    # takes no compression gets the same answer as it is.
    compressed = client.get("/api/lookups", headers={**OWNER, "Accept-Encoding": "gzip"})
    assert compressed.status_code == 200 and compressed.headers.get("content-encoding") == "gzip"
    plain = client.get("/api/lookups", headers={**OWNER, "Accept-Encoding": "identity"})
    assert plain.status_code == 200 and "content-encoding" not in plain.headers
    assert compressed.json() == plain.json()
