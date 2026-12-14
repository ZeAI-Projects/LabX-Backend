"""Pure mapping of ER-backed profile data to the unified API contract."""

from src.models.profile_model import User
from src.models.profile_schemas import ProfileReadData
from src.utils.dates import as_utc


def profile_view(
    user: User,
    current: bool,
    projects: list[dict],
    achievements: list,
    completed_missions: int,
    progress: dict,
) -> ProfileReadData:
    """Unsupported ER fields retain null/empty defaults; public views redact private data."""
    details = {
        "user_uuid": user.id,
        "display_name": user.name,
        "role": user.role.title(),
        "user_name": user.username,
        "avatar_url": user.avatar_url,
        "has_founder_passport": user.has_founder_passport,
        "email": user.email if current else None,
    }
    overview = {}
    if current:
        earned = [
            {
                "achievement_id": achievement.id,
                "achievement_name": achievement.achievement_name,
                "description": achievement.description or "",
                "icon_url": achievement.badge_icon_url,
                "earned_at": as_utc(awarded_at),
            }
            for achievement, awarded_at in achievements
        ]
        # Progress is keyed by UUID in the repository.
        by_id = {str(key): value for key, value in progress.items()}
        overview = {
            "kpi": {
                "projects_count": len(projects),
                "completed_missions": completed_missions,
                "earned_badges": len(earned),
                "labx_points": user.labx_points,
            },
            "project_progression": [
                {
                    "project_uuid": project["project_uuid"],
                    "name": project["project_name"],
                    "domain": project["domain"] or "",
                    **by_id[project["project_uuid"]],
                }
                for project in projects[:2]
            ],
            "achievements": {"total_achievements": len(earned), "earned_achievements": earned},
        }
    return ProfileReadData(
        profileType="SELF" if current else "OTHER", profile_details=details, overview=overview
    )
