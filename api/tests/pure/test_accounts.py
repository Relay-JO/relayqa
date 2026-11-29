"""The catalog, model, baseline migration and UI agree on the stall-days range."""
from pathlib import Path

from app.identity import accounts
from app.identity.models import Account


def test_the_stall_range_is_written_once():
    # The range is in four places: the catalog, the model's check, the baseline's and the UI's field.
    low, high = accounts.STALL_DAYS_MIN, accounts.STALL_DAYS_MAX
    check = next(c for c in Account.__table__.constraints if c.name == "ck_accounts_stall_days")
    assert str(check.sqltext) == f"stall_days BETWEEN {low} AND {high}"
    root = Path(__file__).resolve().parents[3]
    baseline = (root / "api/alembic/versions/0001_baseline.sql").read_text(encoding="utf-8")
    assert f"CHECK (((stall_days >= {low}) AND (stall_days <= {high})))" in baseline
    page = (root / "web/src/modules/identity/pages/AccountPage.tsx").read_text(encoding="utf-8")
    assert f"const STALL_DAYS = {{ min: {low}, max: {high} }}" in page
