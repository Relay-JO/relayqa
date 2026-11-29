"""The labels and tones the baseline seeds, held to the catalog: the baseline freezes its own copy, and a value either
names would drift without these."""
import pytest
from sqlalchemy import text

from app.infrastructure import catalog

# Each seeded table and the catalog rows the baseline's frozen copy must equal.
LABELLED = {"check_types": catalog.CHECK_TYPES, "result_values": catalog.RESULT_VALUES,
            "severities": catalog.SEVERITIES, "ticket_kinds": catalog.TICKET_KINDS,
            "priorities": catalog.PRIORITIES, "close_reasons": catalog.CLOSE_REASONS,
            "ticket_statuses": catalog.TICKET_STATUSES, "change_reasons": catalog.CHANGE_REASONS}

# The seeded tables that carry a colour.
TONED = ("result_values", "severities", "ticket_kinds", "priorities", "close_reasons", "ticket_statuses")


@pytest.mark.parametrize(("table", "rows"), LABELLED.items(), ids=LABELLED)
def test_the_seeded_labels_match_the_catalog(raw_db, table, rows):
    # the baseline freezes its own copy of the English names; this keeps that copy and catalog.py from drifting apart
    # for any value either of them names
    seeded = {c: (ar, en) for c, ar, en in raw_db.execute(text(f"SELECT code, label_ar, label_en FROM {table}"))}
    assert seeded == {row[0]: (row[1], row[2]) for row in rows}


def test_every_seeded_colour_is_one_of_the_tones(raw_db):
    # an answer carries a colour as one of catalog.TONES (schemas.ToneCode), so a seeded colour outside them would make
    # the frame refuse to answer; this holds the baseline's frozen copy to the list
    seeded = {table: set(raw_db.execute(text(f"SELECT DISTINCT tone FROM {table}")).scalars()) for table in TONED}
    assert set().union(*seeded.values())
    assert {table: sorted(tones - set(catalog.TONES)) for table, tones in seeded.items()} == {t: [] for t in TONED}
