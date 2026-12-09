"""Validate the existing LabX ER without adding profile tables.

The revision identifier is retained for databases that recorded the earlier
profile extension. Existing extension tables and their data are left untouched.

Revision ID: 0001_profile_details
Revises: None
"""

import sqlalchemy as sa
from alembic import context, op

revision = "0001_profile_details"
down_revision = None
branch_labels = None
depends_on = None

REQUIRED_COLUMNS = {
    "users": {
        "id",
        "name",
        "username",
        "email",
        "role",
        "avatar_url",
        "admin_id",
        "verification_status",
        "verified_at",
        "has_founder_passport",
        "labx_points",
        "assessment_completed",
    },
    "domains": {"id", "domain_name"},
    "roadmaps": {"id", "user_id", "domain_id", "roadmap_name", "roadmap_description", "roadmap_type"},
    "founder_passports": {
        "id",
        "user_id",
        "admin_id",
        "application_number",
        "application_details",
        "document_urls",
        "application_status",
        "review_feedback",
        "interview_at",
        "interview_held_at",
        "interview_status",
        "issued_at",
        "is_issued",
    },
    "achievements": {"id", "achievement_name", "description", "badge_icon_url", "criteria", "reward_points"},
    "user_achievements": {"id", "user_id", "achievement_id", "awarded_at"},
    "mission_submissions": {"id", "user_id", "ai_assessment_status", "is_active"},
}


def upgrade():
    """Validate the ER foundation without creating or altering application tables."""
    if not context.is_offline_mode():
        inspector = sa.inspect(op.get_bind())
        problems = []
        for table, required in REQUIRED_COLUMNS.items():
            if not inspector.has_table(table):
                problems.append(f"missing table {table}")
                continue
            if table != "mission_submissions":
                required = required | {"is_active", "created_at", "created_by", "modified_at", "modified_by"}
            columns = {column["name"] for column in inspector.get_columns(table)}
            problems.extend(f"missing column {table}.{name}" for name in sorted(required - columns))
        if problems:
            raise RuntimeError("Install the supplied LabX ER schema first: " + "; ".join(problems))


def downgrade():
    """Keep all existing ER and legacy extension data intact."""
    pass
