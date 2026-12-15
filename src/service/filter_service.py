"""Assemble permitted filter choices without changing application data."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from src.models.filter_schemas import (
    AchievementFilterOptions,
    DomainFilterOption,
    EventFilterOptions,
    FilterOptionsData,
    FilterQuery,
    FilterStatusOption,
    FounderFilterOption,
    LeaderboardDomainFilterOption,
    LeaderboardFilterOptions,
    LeaderboardLevelFilterOption,
    LevelFilterOption,
    ProfileFilterOptions,
    ProjectFilterOption,
    RoadmapFilterOption,
    RoleFilterOption,
    StageFilterOption,
)
from src.repository import filter_repository as repository
from src.repository.founder_repository import FounderRepository
from src.service import filter_options as choices


class FounderNotFound(Exception):
    """The verified account is not an active founder."""


class InvalidFilterQuery(Exception):
    """A validly parsed query does not refer to the caller's permitted choices."""

    def __init__(self, field: str, reason: str):
        super().__init__(reason)
        self.field = field
        self.reason = reason


async def get_filter_options(
    database: AsyncSession, user_id: UUID, query: FilterQuery,
) -> FilterOptionsData:
    """Apply query restrictions only to leaderboard level options."""
    if query.user_uuid is not None and query.user_uuid != user_id:
        raise InvalidFilterQuery("user_uuid", "Must match the authenticated founder.")
    user = await FounderRepository(database).get_user(user_id)
    if user is None or not user.is_active or user.role != "FOUNDER":
        raise FounderNotFound

    roadmaps = await repository.get_roadmaps(database, user_id)
    domain_names = {row.domain_id: row.domain_name for row in roadmaps}
    eligible_domains = {
        row.domain_id for row in roadmaps
        if row.owner_id == user_id and user.assessment_completed
    }
    if query.domain and not set(query.domain).issubset(eligible_domains):
        raise InvalidFilterQuery("domain", "Select only eligible assessed-roadmap domains.")
    selected_domains = query.domain
    if selected_domains is None and query.leaderboard_scope == "domain":
        selected_domains = sorted(eligible_domains)

    roles = await repository.get_roles(database)
    stages = await repository.get_stages(database)
    levels = await repository.get_levels(database)
    leaderboard_levels = await repository.get_leaderboard_levels(database, selected_domains, query.stage)
    if get_settings().filter_event_schema == "legacy":
        event_options = await repository.get_legacy_event_options(database, user_id)
        categories, locations = event_options.categories, event_options.locations
        formats = choices.LEGACY_EVENT_FORMATS
    else:
        categories = await repository.get_event_categories(database)
        formats = await repository.get_event_formats(database)
        locations = await repository.get_event_locations(database, user_id)
    founders = {row.owner_id: row.owner_name for row in roadmaps}
    ordered_domains = sorted(domain_names, key=lambda key: (domain_names[key].casefold(), key))
    active_stage_names = {stage.stage_name for stage in stages}

    return FilterOptionsData(
        roadmap=[RoadmapFilterOption(roadmap_uuid=row.id, roadmap_name=row.name) for row in roadmaps],
        my_roadmap_status=choices.roadmap_statuses(),
        domains=[DomainFilterOption(id=key, domain_name=domain_names[key]) for key in ordered_domains],
        joined_member_status=[FilterStatusOption(id="member-status-approved", status="Approved")]
        if any(row.is_member for row in roadmaps) else [],
        projects=[ProjectFilterOption(uuid=row.id, roadmap_name=row.name) for row in roadmaps],
        role=[RoleFilterOption(uuid=role.id, role=role.member_type_name) for role in roles],
        founders=[
            FounderFilterOption(uuid=key, full_name=founders[key])
            for key in sorted(founders, key=lambda key: (founders[key].casefold(), key))
        ],
        # ER 1.13 contains no sent join-request relation. No synthetic requests/statuses.
        sent_request_status=[],
        stages=[StageFilterOption(stage_uuid=stage.id, stage=stage.stage_name) for stage in stages],
        levels=[LevelFilterOption(level_uuid=level.id, level=f"Level {level.level_order}") for level in levels],
        events=EventFilterOptions(
            categories=choices.label_options(categories), formats=choices.label_options(formats),
            locations=choices.label_options(locations), sort_options=choices.options(choices.EVENT_SORTS),
            eligibility=choices.options((("eligible_for_my_role", "Eligible for my role"),)),
            fee=choices.label_options(("Free", "Paid")),
            prizes_and_benefits=choices.options((("with_prizes_or_benefits", "With prizes or benefits"),)),
            sponsorship=choices.options((("sponsored", "Sponsored only"), ("not_sponsored", "Not sponsored"))),
        ),
        achievements=AchievementFilterOptions(
            statuses=choices.label_options(("Unearned", "Earned")),
            categories=choices.label_options(choices.ACHIEVEMENT_CATEGORIES),
            sort_options=choices.options(choices.ACHIEVEMENT_SORTS),
        ),
        profile=ProfileFilterOptions(
            collaboration_availability=choices.options(choices.COLLABORATION_AVAILABILITY),
            fundraising_status=choices.options(choices.FUNDRAISING_STATUS),
        ),
        leaderboard=LeaderboardFilterOptions(
            types=choices.options((("labx", "LabX"), ("labx_pulse", "LabX Pulse"))),
            scopes=choices.options((("global", "Global"), ("domain", "Domain"))),
            domains=[
                LeaderboardDomainFilterOption(value=key, label=domain_names[key])
                for key in ordered_domains if key in eligible_domains
            ],
            stages=choices.label_options(name for name in choices.LEADERBOARD_STAGES if name in active_stage_names),
            levels=[LeaderboardLevelFilterOption(value=value, label=f"Level {value}") for value in leaderboard_levels],
        ),
    )
