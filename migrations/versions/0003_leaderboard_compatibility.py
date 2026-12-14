"""Check existing ER activity columns used by LabX Pulse; no application DDL.

Revision ID: 0003_leaderboard_compatibility
Revises: 0002_er_113_compatibility
"""

import sqlalchemy as sa
from alembic import context, op

revision = "0003_leaderboard_compatibility"
down_revision = "0002_er_113_compatibility"
branch_labels = None
depends_on = None


def upgrade():
    """Validate new read dependencies even when earlier revisions were already applied."""
    if context.is_offline_mode():
        return
    inspector = sa.inspect(op.get_bind())
    required = {
        "mission_submissions": {"user_id", "submitted_at", "ai_assessed_at", "ai_assessment_status", "is_active"},
        "user_quests": {"user_uuid", "user_quest_description", "created_at", "is_active"},
    }
    problems = []
    for table, fields in required.items():
        if not inspector.has_table(table):
            problems.append(f"missing table {table}")
            continue
        columns = {column["name"] for column in inspector.get_columns(table)}
        problems.extend(f"missing column {table}.{column}" for column in fields - columns)
    if problems:
        raise RuntimeError("Install ER 1.13 first: " + "; ".join(sorted(problems)))


def downgrade():
    """Keep the ER and all application data unchanged."""
    pass
