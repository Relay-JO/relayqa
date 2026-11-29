"""The headers the tool sends on every answer, read from their table."""
from app import main


def test_the_tool_is_drawn_in_no_frame():
    policy = main.SECURITY_HEADERS["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in policy and "script-src 'self';" in policy
    assert main.SECURITY_HEADERS["X-Frame-Options"] == "DENY"
