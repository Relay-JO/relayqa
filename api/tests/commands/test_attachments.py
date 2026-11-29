"""The attachments' commands: where an upload is stored, what it takes, its file's fate, and what a ticket shows of it.

What REST adds (the multipart upload, the cap, the served file, the held save) is in `entries/rest/test_attachments.py`.
"""
from pathlib import Path

import pytest
from sqlalchemy import select

from app.projects import commands as commands_projects
from app.projects.world import in_project
from app.infrastructure import permissions
from app.workflows import record_result as workflows_record_result
from app.infrastructure.errors import DomainError
from app.rounds.shapes import ResultIn
from tests.build import PNG, attachment_files, proven
from tests.commands.conftest import read_ticket, refused

JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 16
ELEMENTS = ("أ", "ب", "ج")


def _file(slug, attachment_id):
    """Return where the attachment's file is and its type, asked in the project `slug` as its owner."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_projects.attachment_file(ctx, attachment_id)


def test_an_attachment_is_stored_in_its_projects_folder(build, isolated_data_dir):
    beta = build.project("beta", "مشروع بيتا")
    in_alpha, in_beta = build.attachment("a.png"), beta.attachment("b.png")
    alpha_path, alpha_type = _file(build.slug, in_alpha)
    beta_path, beta_type = _file(beta.slug, in_beta)
    assert alpha_path.parent == isolated_data_dir / "projects" / "alpha" / "attachments"
    assert beta_path.parent == isolated_data_dir / "projects" / "beta" / "attachments"
    assert [p.name for p in alpha_path.parent.iterdir()] == [alpha_path.name]
    assert [p.name for p in beta_path.parent.iterdir()] == [beta_path.name]
    assert alpha_path.read_bytes() == beta_path.read_bytes() == PNG
    assert (alpha_type, beta_type) == ("image/png", "image/png")


def test_an_upload_answers_its_name_and_its_url(world):
    with world() as ctx:
        made = commands_projects.upload(ctx, PNG, "image/png", "a.png")
    assert (made.original_name, made.url) == ("a.png", f"attachments/{made.id}")


def test_an_attachment_of_another_project_is_not_found(build):
    in_beta = build.project("beta", "مشروع بيتا").attachment("b.png")
    assert refused(_file, build.slug, in_beta).code == "ATTACHMENT_NOT_FOUND"


def test_the_policy_is_asked_with_the_person_before_an_upload(build, monkeypatch):
    asked = []
    monkeypatch.setattr(permissions, "require", lambda person, roles, command: asked.append((person.key, command)))
    build.attachment("a.png")
    assert asked == [("owner", "upload")]


def test_a_failed_save_leaves_no_file(build, world):
    with pytest.raises(RuntimeError, match="rolled back"):
        with world() as ctx:
            commands_projects.upload(ctx, PNG, "image/png", "a.png")
            raise RuntimeError("rolled back")
    assert attachment_files(build.slug) == []
    build.attachment("b.png")  # the twin: a save that commits keeps its file
    assert len(attachment_files(build.slug)) == 1


def test_a_rollback_after_the_commit_keeps_the_file(build, world):
    with world() as ctx:
        commands_projects.upload(ctx, PNG, "image/png", "a.png")
        ctx.session.commit()
        ctx.session.execute(select(1))  # a read after the commit begins a new transaction ...
        ctx.session.rollback()  # ... whose rollback must not reach the committed file
    assert len(attachment_files(build.slug)) == 1


def test_a_failed_partial_write_leaves_no_file(build, monkeypatch):
    original = Path.write_bytes

    def write_part_then_fail(path, content):
        original(path, content[:4])
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_bytes", write_part_then_fail)
        with pytest.raises(OSError, match="disk full"):
            build.attachment("partial.png")
    assert attachment_files(build.slug) == []
    build.attachment("whole.png")
    assert len(attachment_files(build.slug)) == 1


@pytest.mark.parametrize("mime_type, content", [
    ("image/png", PNG), ("image/jpeg", JPEG), ("image/gif", b"GIF89a" + b"\0" * 16),
    ("image/webp", b"RIFF\0\0\0\0WEBPVP8 " + b"\0" * 16)])
def test_each_image_type_is_taken_by_its_own_bytes(world, mime_type, content):
    with world() as ctx:
        assert commands_projects.upload(ctx, content, mime_type, "shot").mime_type == mime_type


def test_a_file_of_a_type_not_allowed_is_refused(world):
    with pytest.raises(DomainError) as refusal:
        with world() as ctx:
            commands_projects.upload(ctx, b"hi", "text/plain", "x.txt")
    assert refusal.value.code == "ATTACHMENT_TYPE"


def test_a_file_whose_bytes_are_not_its_image_type_is_refused(build, world):
    # Mutation: `store_attachment` skips `_is_image_of`; this test fails by name.
    page = b"<html><script>alert(1)</script></html>"
    with pytest.raises(DomainError) as refusal:
        with world() as ctx:
            commands_projects.upload(ctx, page, "image/png", "shot.png")
    assert refusal.value.code == "ATTACHMENT_TYPE"
    assert attachment_files(build.slug) == []


def test_an_unknown_attachment_is_refused_on_a_result(build, world):
    build.section(checks=ELEMENTS)
    first = build.round()
    build.take(first.id, "USR-001")
    with pytest.raises(DomainError) as unknown:  # outside the world, so its refusal rolls the save back
        with world() as ctx:
            workflows_record_result.record_result(ctx, first.id, "USR-001", ResultIn(result="pass", attachment_ids=[999]))
    assert unknown.value.code == "ATTACHMENT_NOT_FOUND"


def test_a_ticket_from_a_result_shows_the_results_images(build, world):
    section = build.section(checks=ELEMENTS)
    image = build.attachment("shot.png")
    started = build.round()
    build.result(started.id, "USR-001", "fail", severity="major", attachment_ids=[image])
    opened = read_ticket(world, "BUG-001").events[0]
    assert (opened.event_type, [a.id for a in opened.attachments]) == ("opened", [image])
    # an image added on a second save of the result reaches the ticket; another check's image does not
    later, other = build.attachment("shot.png"), build.attachment("shot.png")
    build.result(started.id, "USR-001", "fail", severity="major", attachment_ids=[later])
    build.result(started.id, "USR-002", "fail", severity="major", attachment_ids=[other])
    opened = read_ticket(world, "BUG-001").events[0]
    assert [a.id for a in opened.attachments] == [image, later]
    # the twin: a bug opened by hand with no image shows none on its "opened" line
    by_hand = build.ticket(node=section.id)
    assert read_ticket(world, by_hand).events[0].attachments == []


def test_an_upload_is_linked_to_a_comment_on_a_ticket(build, world):
    build.section(checks=ELEMENTS)
    image = build.attachment("shot.png")
    started = build.round()
    build.result(started.id, "USR-001", "fail", severity="major")
    build.act("BUG-001", "comment", body="انظر", attachment_ids=[image])
    assert [a.id for a in read_ticket(world, "BUG-001").events[-1].attachments] == [image]
