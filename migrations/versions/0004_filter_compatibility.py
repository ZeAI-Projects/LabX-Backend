"""Check the configured filter read dependencies; no application DDL.

Revision ID: 0004_filter_compatibility
Revises: 0003_leaderboard_compatibility
"""

import sqlalchemy as sa
from alembic import context, op

from config import get_settings

revision = "0004_filter_compatibility"
down_revision = "0003_leaderboard_compatibility"
branch_labels = None
depends_on = None


def upgrade():
    """Report missing catalog/access columns before the new endpoint is deployed."""
    if context.is_offline_mode():
        return
    inspector = sa.inspect(op.get_bind())
    required = {
        "member_types": {"id", "member_type_name", "is_active"},
        "roadmap_members": {"id", "roadmap_id", "user_id", "member_type_id", "is_active"},
        "event_categories": {"id", "category_name", "display_order", "is_active"},
        "event_formats": {"id", "format_name", "display_order", "is_active"},
        "events": {"id", "event_category_id", "event_format_id", "guild_id", "venue", "event_status", "is_active"},
        "guilds": {"id", "visibility", "is_active"},
        "guild_users": {"guild_id", "user_id", "membership_status", "is_removed", "is_active"},
    }
    schema_mode = get_settings().filter_event_schema
    if schema_mode == "legacy":
        required.pop("event_categories")
        required.pop("event_formats")
        required["events"] = {"event_category", "guild_id", "venue", "event_status", "is_active"}
    problems = []
    for table, fields in required.items():
        if not inspector.has_table(table):
            problems.append(f"missing table {table}")
            continue
        columns = {column["name"] for column in inspector.get_columns(table)}
        problems.extend(f"missing column {table}.{column}" for column in fields - columns)
    if problems:
        raise RuntimeError(f"Missing filter dependencies ({schema_mode}): " + "; ".join(sorted(problems)))


def downgrade():
    """Keep the ER tables and all application data unchanged."""
    pass
