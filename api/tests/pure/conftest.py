"""The pure tests' fixtures: the database refused by name."""
import pytest

REFUSAL = "a test in pure/ needs no database: move it to its layer's folder"


@pytest.fixture
def database():
    """Refuse the database: a test in pure/ computes a rule from values."""
    pytest.fail(REFUSAL, pytrace=False)


@pytest.fixture
def make_database():
    """Refuse a database made by hand, for the same reason."""
    pytest.fail(REFUSAL, pytrace=False)
