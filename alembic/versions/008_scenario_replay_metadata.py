"""Add replay lineage to scenario run records.

Revision ID: 008_scenario_replay_metadata
Revises: 007_scenario_evidence
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "008_scenario_replay_metadata"
down_revision: Union[str, Sequence[str], None] = "007_scenario_evidence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("scenario_runs", sa.Column("replay_of_run_id", sa.String(36), nullable=True))
    op.create_foreign_key(
        "fk_scenario_runs_replay_of_run", "scenario_runs", "scenario_runs",
        ["replay_of_run_id"], ["run_id"], ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_scenario_runs_not_self_replay", "scenario_runs",
        "replay_of_run_id IS NULL OR replay_of_run_id <> run_id",
    )
    op.create_index("ix_scenario_runs_replay_of_run_id", "scenario_runs", ["replay_of_run_id"])


def downgrade() -> None:
    op.drop_index("ix_scenario_runs_replay_of_run_id", table_name="scenario_runs")
    op.drop_constraint("ck_scenario_runs_not_self_replay", "scenario_runs", type_="check")
    op.drop_constraint("fk_scenario_runs_replay_of_run", "scenario_runs", type_="foreignkey")
    op.drop_column("scenario_runs", "replay_of_run_id")
