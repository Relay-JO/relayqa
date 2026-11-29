"""The attachments' rules computed from values: what an image's first bytes must be."""
from app.infrastructure.config import ALLOWED_ATTACHMENT_TYPES
from app.infrastructure.attachments import _is_image_of


def test_every_allowed_type_has_its_bytes_checked():
    # A type added to ALLOWED_ATTACHMENT_TYPES with no signature fails here by KeyError, not in a person's upload.
    assert len(ALLOWED_ATTACHMENT_TYPES) >= 4, "the guard read too few types"
    assert {mime_type: _is_image_of(mime_type, b"") for mime_type in ALLOWED_ATTACHMENT_TYPES} == {
        mime_type: False for mime_type in ALLOWED_ATTACHMENT_TYPES}
