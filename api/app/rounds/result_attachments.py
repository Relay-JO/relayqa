"""A result's attachments: the links the result owns, and the images a result and its later saves carry."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models import Attachment
from app.rounds.models import Result, ResultAttachment
from app.infrastructure.shapes import AttachmentOut
from app.infrastructure.attachments import attachment_out, attachments_by, require_attachments
from app.rounds.counted import saves_since


def link_to_result(session: Session, result_id: int, ids: list[int]) -> None:
    """Link attachments to a check's result row the save has just written, which has no link yet.

    The caller names each attachment once (`results.write_result` joins the carried ones and the request's).
    """
    require_attachments(session, ids)
    for attachment_id in ids:
        session.add(ResultAttachment(result_id=result_id, attachment_id=attachment_id))


def attachments_for_results(session: Session, result_ids: list[int]) -> dict[int, list[AttachmentOut]]:
    """Return the attachments of several results in one query, as {result_id: [AttachmentOut]}."""
    return attachments_by(session, ResultAttachment.result_id, result_ids)


def attachments_since_result(session: Session, result_id: int) -> list[AttachmentOut]:
    """Return the attachments of a result's row and of every row saved after it, each once, in one query.

    An image added on a later save lands on that row, not on the first, which a ticket keeps as `opened_by_result_id`.
    """
    stmt = (select(Attachment).distinct()
            .join(ResultAttachment, ResultAttachment.attachment_id == Attachment.id)
            .join(Result, Result.id == ResultAttachment.result_id)
            .where(saves_since(result_id)).order_by(Attachment.id))
    return [attachment_out(a) for a in session.scalars(stmt)]
