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
from src.models.roadmap_model import Domain, Stage
from src.repository import filter_repository as repository
from src.repository import founder_repository
from src.utils import filter_utils as choices
from src.utils.api_errors import FounderNotFound
from src.validators.validator import validate_filter_domains


async def get_filter_options(
    database: AsyncSession,
    user_id: UUID,
    query: FilterQuery,
) -> FilterOptionsData:
    """Combine shared catalogs with explicitly requested founder roadmap options."""
    user = await founder_repository.get_user(database, user_id)
    if user is None or not user.is_active or user.role != "FOUNDER":
        raise FounderNotFound

    domains = await repository.get_domains(database)
    validate_filter_domains(query.domain, {domain.id for domain in domains})
    roadmaps = await repository.get_roadmaps(database, query.user_uuid)
    roles = await repository.get_roles(database)
    stages = await repository.get_stages(database)
    levels = await repository.get_levels(database)
    founders = {row.owner_id: row.owner_name for row in roadmaps}

    return FilterOptionsData(
        roadmap=[RoadmapFilterOption(roadmap_uuid=row.id, roadmap_name=row.name) for row in roadmaps],
        my_roadmap_status=choices.roadmap_statuses(),
        domains=[DomainFilterOption(id=domain.id, domain_name=domain.domain_name) for domain in domains],
        joined_member_status=[FilterStatusOption(id="member-status-approved", status="Approved")]
        if any(row.is_member for row in roadmaps)
        else [],
        projects=[ProjectFilterOption(uuid=row.id, roadmap_name=row.name) for row in roadmaps],
        role=[RoleFilterOption(uuid=role.id, role=role.member_type_name) for role in roles],
        founders=[
            FounderFilterOption(uuid=key, full_name=founders[key])
            for key in sorted(founders, key=lambda key: (founders[key].casefold(), key))
        ],
        # ER 1.13 contains no sent join-request relation. No synthetic requests/statuses.
        sent_request_status=[],
        stages=[StageFilterOption(stage_uuid=stage.id, stage=stage.stage_name) for stage in stages],
        levels=[
            LevelFilterOption(level_uuid=level.id, level=f"Level {level.level_order}") for level in levels
        ],
        events=await get_event_options(database, user_id),
        achievements=AchievementFilterOptions(
            statuses=choices.label_options(("Unearned", "Earned")),
            categories=choices.label_options(choices.ACHIEVEMENT_CATEGORIES),
            sort_options=choices.options(choices.ACHIEVEMENT_SORTS),
        ),
        profile=ProfileFilterOptions(
            collaboration_availability=choices.options(choices.COLLABORATION_AVAILABILITY),
            fundraising_status=choices.options(choices.FUNDRAISING_STATUS),
        ),
        leaderboard=await get_leaderboard_options(database, query, domains, stages),
    )


async def get_event_options(database: AsyncSession, user_id: UUID) -> EventFilterOptions:
    """Reuse one event option builder for both supported database schemas."""
    if get_settings().filter_event_schema == "legacy":
        event_options = await repository.get_legacy_event_options(database, user_id)
        categories, locations = event_options.categories, event_options.locations
        formats = choices.LEGACY_EVENT_FORMATS
    else:
        categories = await repository.get_event_categories(database)
        formats = await repository.get_event_formats(database)
        locations = await repository.get_event_locations(database, user_id)
    return EventFilterOptions(
        categories=choices.label_options(categories),
        formats=choices.label_options(formats),
        locations=choices.label_options(locations),
        sort_options=choices.options(choices.EVENT_SORTS),
        eligibility=choices.options((("eligible_for_my_role", "Eligible for my role"),)),
        fee=choices.label_options(("Free", "Paid")),
        prizes_and_benefits=choices.options((("with_prizes_or_benefits", "With prizes or benefits"),)),
        sponsorship=choices.options((("sponsored", "Sponsored only"), ("not_sponsored", "Not sponsored"))),
    )


async def get_leaderboard_options(
    database: AsyncSession,
    query: FilterQuery,
    domains: list[Domain],
    stages: list[Stage],
) -> LeaderboardFilterOptions:
    """Reuse loaded catalogs; only query current levels for the selected domains/stage."""
    selected_domains = query.domain
    if selected_domains is None and query.leaderboard_scope == "domain":
        selected_domains = [domain.id for domain in domains]
    levels = await repository.get_leaderboard_levels(database, selected_domains, query.stage)
    active_stage_names = {stage.stage_name for stage in stages}
    return LeaderboardFilterOptions(
        types=choices.options((("labx", "LabX"), ("labx_pulse", "LabX Pulse"))),
        scopes=choices.options((("global", "Global"), ("domain", "Domain"))),
        domains=[
            LeaderboardDomainFilterOption(value=domain.id, label=domain.domain_name) for domain in domains
        ],
        stages=choices.label_options(
            name for name in choices.LEADERBOARD_STAGES if name in active_stage_names
        ),
        levels=[LeaderboardLevelFilterOption(value=value, label=f"Level {value}") for value in levels],
    )
