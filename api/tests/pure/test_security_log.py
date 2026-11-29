"""The security log's event types, read as values."""
from app.infrastructure.catalog import SECURITY_EVENT_TYPES, SIGN_IN_EVENT_TYPES


def test_every_event_type_has_both_names():
    codes = [code for code, _, _ in SECURITY_EVENT_TYPES]
    assert len(codes) == len(set(codes)) >= 26
    assert [code for code, ar, en in SECURITY_EVENT_TYPES if not (ar and en)] == []
    assert [code for code in SIGN_IN_EVENT_TYPES if code not in codes] == []
