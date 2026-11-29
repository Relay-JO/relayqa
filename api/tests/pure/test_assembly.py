"""The assembled table: a shared table that modules hold in shares, read only once it is sealed."""
import pytest

from app.infrastructure.assembly import Assembled


def _table() -> Assembled:
    """Return a table of its own holding one row of infrastructure's."""
    return Assembled("COLOURS", {"red": 1})


def test_a_share_repeating_a_key_is_refused_naming_the_key_the_table_and_both_sources():
    """Mutation: `add` overwrites the row instead of refusing it, and this test goes red."""
    table = _table()
    table.add("identity", {"green": 2})
    with pytest.raises(KeyError) as refused:
        table.add("projects", {"green": 3})
    assert str(refused.value.args[0]) == "COLOURS: green is written by identity and projects"
    with pytest.raises(KeyError) as refused:
        table.add("identity", {"red": 9})
    assert str(refused.value.args[0]) == "COLOURS: red is written by infrastructure and identity"


def test_a_read_before_the_seal_is_refused_naming_the_table_and_after_it_the_table_answers():
    """Mutation: the read ignores the seal, and this test goes red."""
    table = _table()
    table.add("identity", {"green": 2})
    for read in (lambda: table["red"], lambda: list(table), lambda: len(table), lambda: "red" in table,
                 lambda: table.get("red"), lambda: list(table.items())):
        with pytest.raises(RuntimeError, match="COLOURS is read before the composition root sealed it"):
            read()
    table.seal()
    assert table["red"] == 1 and table["green"] == 2
    assert list(table) == ["red", "green"]
    assert dict(table.items()) == {"red": 1, "green": 2}


def test_a_sealed_table_takes_no_share():
    """A share handed in after the seal would change what was read, so it is refused."""
    table = _table()
    table.seal()
    with pytest.raises(RuntimeError, match="COLOURS is sealed: it takes no share"):
        table.add("identity", {"green": 2})
