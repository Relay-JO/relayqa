"""What REST adds to the attachments: the multipart upload, the served file, the size cap and the held save.

Where a file is stored, what it takes and what a ticket shows of it are in `tests/commands/test_attachments.py`.
"""
import threading

from starlette.datastructures import UploadFile  # the class FastAPI hands the route

from app.infrastructure.config import MAX_ATTACHMENT_BYTES, project_attachments_dir
from app.infrastructure import attachments as engine
from tests.build import PNG
from tests.entries.conftest import OWNER


def _post(client, build, content, name="shot.png", mime_type="image/png"):
    """Upload the file as the owner over REST, as a browser sends it: one multipart part."""
    return client.post(f"/api/p/{build.slug}/attachments", files={"file": (name, content, mime_type)}, headers=OWNER)


def test_an_upload_is_stored_and_served_back(client, build):
    made = _post(client, build, PNG)
    assert made.status_code == 201, made.text
    stored = list(project_attachments_dir(build.slug).iterdir())
    assert len(stored) == 1 and stored[0].read_bytes() == PNG
    served = client.get(f"/api/p/{build.slug}/attachments/{made.json()['id']}", headers=OWNER)
    assert served.status_code == 200 and served.content == PNG


def test_the_type_the_upload_declares_is_the_one_the_route_hands_the_command(client, build):
    # Mutation: the route passes a fixed "image/png" in place of `file.content_type`; this goes red. The bytes are a
    # valid PNG, so the declared type is the one mechanism that refuses.
    refused = _post(client, build, PNG, "x.png", "text/plain")
    assert refused.status_code == 415 and refused.json()["code"] == "ATTACHMENT_TYPE"


# Mutation: `config.MAX_BODY_BYTES` takes no margin past the cap; the form's own headers pass it, and this goes red.
def test_an_upload_at_the_cap_is_stored(client, build):
    made = _post(client, build, PNG + b"\0" * (MAX_ATTACHMENT_BYTES - len(PNG)))
    assert made.status_code == 201, made.text


def test_an_upload_over_the_cap_is_refused_after_reading_one_byte_past_it(client, build, monkeypatch):
    # The route read the whole upload into memory before the cap was checked: a 2 GB video dragged in by mistake could
    # take the server down. It now asks the upload for one byte past the cap, and that byte is the refusal.
    asked = []
    read = UploadFile.read

    async def spy(self, size=-1):
        asked.append(size)
        return await read(self, size)

    monkeypatch.setattr(UploadFile, "read", spy)
    big = PNG + b"\0" * (MAX_ATTACHMENT_BYTES + 1 - len(PNG) + 1)
    refused = _post(client, build, big, "big.png")
    assert refused.status_code == 413 and refused.json()["code"] == "ATTACHMENT_TOO_LARGE"
    assert asked == [MAX_ATTACHMENT_BYTES + 1]


def test_an_upload_held_in_its_save_lets_another_request_answer(client, build, monkeypatch):
    # Mutation: the route calls its command with no `in_a_thread`: the health check waits for the held save,
    # which gives up after 5 seconds, and this test fails by name.
    inside, release, answers = threading.Event(), threading.Event(), {}
    store = engine.store_attachment

    def held(*args, **kwargs):
        inside.set()
        assert release.wait(5), "the test did not release the upload"
        return store(*args, **kwargs)

    monkeypatch.setattr(engine, "store_attachment", held)
    uploading = threading.Thread(target=lambda: answers.update(upload=_post(client, build, PNG, "a.png")))
    uploading.start()
    try:
        assert inside.wait(10), "the upload never reached its save"
        assert client.get("/api/health").status_code == 200
        assert uploading.is_alive(), "the health check answered only after the upload ended"
    finally:
        release.set()
        uploading.join(10)
    assert answers["upload"].status_code == 201, answers["upload"].text
