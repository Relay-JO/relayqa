"""Pasted attachments.

Each is saved as a file in the project's attachments folder under a random name, and the database keeps its name and
type. The links to a result or an event are two small tables, and attachments are fetched in one batch for all rows (no
query per row).
"""
import uuid
from datetime import datetime, timedelta
from itertools import groupby
from pathlib import Path
from typing import NamedTuple

from sqlalchemy import delete, event, select, text
from sqlalchemy.orm import Session

from app.infrastructure.config import ALLOWED_ATTACHMENT_TYPES, MAX_ATTACHMENT_BYTES, MAX_ATTACHMENT_MEGABYTES
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.models import Attachment
from app.infrastructure.shapes import AttachmentOut
from app.infrastructure import security_log


# The first bytes of each allowed type but WEBP, whose mark is at byte 8 (`_is_image_of`).
SIGNATURES = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff", "image/gif": (b"GIF87a", b"GIF89a")}


def _is_image_of(mime_type: str, content: bytes) -> bool:
    """Return whether the file's first bytes are its type's: the client names the type, the bytes prove it."""
    if mime_type == "image/webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return content.startswith(SIGNATURES[mime_type])


# The disk is not part of the transaction: keep its files on commit, remove them on rollback.
WRITTEN = "attachment_files_written"


@event.listens_for(Session, "after_commit")
def _keep_written(session: Session) -> None:
    """Keep committed files beyond a later transaction's rollback on this session."""
    session.info.pop(WRITTEN, None)


@event.listens_for(Session, "after_rollback")
def _remove_written(session: Session) -> None:
    """Remove files created by the transaction that rolled back, including a failed partial write."""
    for path in session.info.pop(WRITTEN, ()):
        path.unlink(missing_ok=True)


def store_attachment(session: Session, done_by: int, folder: Path, content: bytes, mime_type: str,
                     original_name: str | None) -> Attachment:
    """Save an attachment's file and write its row; a rollback of the transaction removes the file.

    Raises:
        DomainError: ATTACHMENT_TYPE for a type that is not allowed, or bytes that are not that type's;
            ATTACHMENT_TOO_LARGE for a file over the size cap; ATTACHMENT_EMPTY for an empty file.
    """
    if mime_type not in ALLOWED_ATTACHMENT_TYPES:
        raise DomainError("ATTACHMENT_TYPE")
    if not content:
        raise DomainError("ATTACHMENT_EMPTY")
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise DomainError("ATTACHMENT_TOO_LARGE", megabytes=MAX_ATTACHMENT_MEGABYTES)
    if not _is_image_of(mime_type, content):
        raise DomainError("ATTACHMENT_TYPE")
    folder.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ALLOWED_ATTACHMENT_TYPES[mime_type]}"
    path = folder / stored
    # A write can create part of a file before it fails, so rollback must already know its path.
    session.info.setdefault(WRITTEN, []).append(path)
    path.write_bytes(content)
    attachment = Attachment(stored_name=stored, original_name=(original_name or None) and original_name[:200],
                      mime_type=mime_type, size_bytes=len(content), created_by=done_by, created_at=utcnow())
    session.add(attachment)
    session.flush()
    return attachment


def get_attachment(session: Session, attachment_id: int) -> Attachment:
    """Return the attachment with this id.

    Raises:
        DomainError: ATTACHMENT_NOT_FOUND when no attachment has that id.
    """
    attachment = session.get(Attachment, attachment_id)
    if attachment is None:
        raise DomainError("ATTACHMENT_NOT_FOUND", attachment_id=attachment_id)
    return attachment


def require_attachments(session: Session, ids: list[int]) -> None:
    """Check that every id names an existing attachment.

    Raises:
        DomainError: ATTACHMENT_NOT_FOUND when an id is unknown.
    """
    if not ids:
        return
    found = set(session.scalars(select(Attachment.id).where(Attachment.id.in_(ids))))
    for attachment_id in ids:
        if attachment_id not in found:
            raise DomainError("ATTACHMENT_NOT_FOUND", attachment_id=attachment_id)


def attachment_out(attachment: Attachment) -> AttachmentOut:
    """Build an attachment's wire shape; its url is relative inside the project."""
    return AttachmentOut(id=attachment.id, url=f"attachments/{attachment.id}", original_name=attachment.original_name,
                         mime_type=attachment.mime_type, size_bytes=attachment.size_bytes)


def attachments_by(session: Session, owner_id, ids: list[int]) -> dict[int, list[AttachmentOut]]:
    """Return the attachments of several rows in one query, as {row id: [AttachmentOut]}.

    `owner_id` is the link table's column that names the row, such as `ResultAttachment.result_id`.
    """
    if not ids:
        return {}
    link = owner_id.class_
    stmt = (select(owner_id, Attachment).join(Attachment, Attachment.id == link.attachment_id)
            .where(owner_id.in_(ids)).order_by(Attachment.id))
    out: dict[int, list[AttachmentOut]] = {}
    for row_id, attachment in session.execute(stmt):
        out.setdefault(row_id, []).append(attachment_out(attachment))
    return out


# An attachment no result and no event links this long after its upload is abandoned.
# Long enough for a reply left open with its image pasted.
ABANDONED_AFTER = timedelta(days=7)


class Abandoned(NamedTuple):
    """An abandoned attachment, as the removal and the owner's list read it."""
    project_id: int
    project_slug: str
    id: int
    stored_name: str
    original_name: str | None
    size_bytes: int
    created_at: datetime


# The removal's advisory lock: a second process waits for the first's commit, then finds nothing to remove.
REMOVAL_LOCK = 72510005


def hold_removal(session: Session) -> None:
    """Take the removal's lock for the caller's transaction, before it reads what is abandoned."""
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": REMOVAL_LOCK})


def remove(session: Session, found: list[Abandoned], now: datetime) -> None:
    """Delete the rows of these abandoned attachments, and record one event a project in the security log.

    The models' one delete of an attachment (`tickets/models.py`'s list): only a row nothing links. Its file is the caller's to
    remove after the commit, so a failed commit leaves files, never a row without its file.
    """
    if not found:
        return
    session.execute(delete(Attachment).where(Attachment.id.in_([a.id for a in found])))
    for project_id, rows in groupby(found, key=lambda a: a.project_id):
        security_log.record(session, "attachments_removed", project_id=project_id,
                            detail=",".join(str(a.id) for a in rows)[:300], at=now)
