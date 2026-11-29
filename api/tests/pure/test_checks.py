"""A check batch's request checked as values, with no database."""
import pytest
from pydantic import ValidationError

from app.checks.shapes import CheckBatch, CheckCreate, StepIn


def test_a_batch_of_more_than_100_is_refused_by_its_shape():
    one = CheckCreate(node_id=1, check_type="boundary", element="x", steps=[StepIn(action="أ", expected="ب")])
    with pytest.raises(ValidationError):
        CheckBatch(checks=[one] * 101)
    assert len(CheckBatch(checks=[one] * 100).checks) == 100
