VALID_STATUSES = {"Unearned", "Earned"}
VALID_CATEGORIES = {
    "Consistency",
    "Events",
    "General",
    "Missions",
    "Roadmap",
    "Social Interaction",
}
VALID_SORT_OPTIONS = {
    "highest_progress",
    "name_asc",
    "recently_earned",
    "name_desc",
}


def validate_achievement_list_params(
    achievement_status: str | None,
    category: str | None,
    sort: str | None,
    page: int,
    limit: int,
) -> str | None:
    """Validate achievement list query parameters."""
    if page < 1:
        return "Page must be greater than or equal to 1"

    if limit < 1:
        return "Limit must be greater than or equal to 1"

    if achievement_status and achievement_status not in VALID_STATUSES:
        return "Invalid achievement status"

    if category and category not in VALID_CATEGORIES:
        return "Invalid achievement category"

    if sort and sort not in VALID_SORT_OPTIONS:
        return "Invalid achievement sort option"

    return None
