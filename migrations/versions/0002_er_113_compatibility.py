"""Validate the additional ER projections used by the unified Profile contract.

Revision ID: 0002_er_113_compatibility
Revises: 0001_profile_details
No application tables, columns, or data are changed.
"""

import sqlalchemy as sa
from alembic import context, op

from src.models.roadmap_model import Level, LevelProgress, MissionSubmission, RoadmapDetail, Stage

revision = "0002_er_113_compatibility"
down_revision = "0001_profile_details"
branch_labels = None
depends_on = None


def upgrade():
    """Fail clearly if the existing database lacks a required ER column."""
    if context.is_offline_mode():
        return
    inspector = sa.inspect(op.get_bind())
    problems = []
    for model in (Stage, Level, LevelProgress, RoadmapDetail, MissionSubmission):
        table = model.__table__
        if not inspector.has_table(table.name):
            problems.append(f"missing table {table.name}")
            continue
        columns = {column["name"] for column in inspector.get_columns(table.name)}
        problems.extend(
            f"missing column {table.name}.{column}" for column in set(table.columns.keys()) - columns
        )
    if problems:
        raise RuntimeError("Install ER 1.13 first: " + "; ".join(sorted(problems)))


def downgrade():
    """Keep the ER and application data unchanged."""
    pass
