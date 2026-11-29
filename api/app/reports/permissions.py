"""The reports' permission rows: a round's report, the five reports of a project and their files.

The composition root hands these rows to the assembled table before sealing it.
"""
from app.infrastructure.catalog import OWNER_ROLE
from app.infrastructure.permissions import PROJECT, READ_A_PROJECT, Permission

PERMISSIONS: dict[str, Permission] = {
    "round_report": READ_A_PROJECT,
    "report_quality": READ_A_PROJECT,
    "report_flow": READ_A_PROJECT,
    "report_stability": READ_A_PROJECT,
    "report_hot_spots": READ_A_PROJECT,
    "report_my_performance": READ_A_PROJECT,
    "report_file": READ_A_PROJECT,
    "report_team": Permission(PROJECT, (OWNER_ROLE,)),
}
