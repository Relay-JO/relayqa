"""A round's requests checked as values, with no database."""
import pytest
from pydantic import ValidationError

from app.rounds.shapes import RoundUpdate


def test_a_correction_that_leaves_out_a_field_is_not_a_request():
    # a name or a build left out must not wipe the one the round has
    with pytest.raises(ValidationError):
        RoundUpdate(release_id=None, build="1.0")
    with pytest.raises(ValidationError):
        RoundUpdate(release_id=None, name="x")
