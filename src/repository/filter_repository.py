"""Read-only filter queries with explicit ER 1.13 and legacy event projections."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import (
    Boolean,
    SQLColumnExpression,
    String,
    Text,
    Uuid,
    column,
    exists,
    func,
    or_,
    select,
    table,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from src.models.filter_model import (
    Event,
    EventCategory,
    EventFormat,
    Guild,
    GuildUser,
    MemberType,
    RoadmapMember,
)
from src.models.profile_model import User
from src.models.roadmap_model import Domain, Level, LevelProgress, Roadmap, Stage


@dataclass(frozen=True)
class AccessibleRoadmap:
    id: UUID
    name: str
    owner_id: UUID
    owner_name: str
    is_member: bool


@dataclass(frozen=True)
class LegacyEventOptions:
    categories: list[str]
    locations: list[str]


# A separate Core projection avoids adding legacy-only columns to the ER ORM.
_LEGACY_EVENTS = table(
    "events", column("guild_id", Uuid), column("event_category", String),
    column("venue", Text), column("event_status", String), column("is_active", Boolean),
)


async def get_roadmaps(database: AsyncSession, user_id: UUID | None = None) -> list[AccessibleRoadmap]:
    """Read owned/joined roadmaps only when a user is explicitly selected."""
    if user_id is None:
        return []
    membership = exists().where(
        RoadmapMember.roadmap_id == Roadmap.id,
        RoadmapMember.user_id == user_id,
        RoadmapMember.is_active.is_(True),
    )
    rows = await database.execute(
        select(
            Roadmap.id, Roadmap.roadmap_name.label("name"),
            User.id.label("owner_id"), User.name.label("owner_name"),
            membership.label("is_member"),
        )
        .join(Domain, Domain.id == Roadmap.domain_id)
        .join(User, User.id == Roadmap.user_id)
        .where(
            Roadmap.is_active.is_(True), Domain.is_active.is_(True),
            User.is_active.is_(True), User.role == "FOUNDER",
            or_(Roadmap.user_id == user_id, membership),
        )
        .order_by(func.lower(Roadmap.roadmap_name), Roadmap.id)
    )
    return [AccessibleRoadmap(**row) for row in rows.mappings()]


async def get_domains(database: AsyncSession) -> list[Domain]:
    """Return all active domains independently of users and roadmap ownership."""
    return list(await database.scalars(
        select(Domain).where(Domain.is_active.is_(True))
        .order_by(func.lower(Domain.domain_name), Domain.id)
    ))


async def get_roles(database: AsyncSession) -> list[MemberType]:
    """Return active member roles, distinct from account registration roles."""
    return list(await database.scalars(
        select(MemberType).where(MemberType.is_active.is_(True))
        .order_by(func.lower(MemberType.member_type_name), MemberType.id)
    ))


async def get_stages(database: AsyncSession) -> list[Stage]:
    """Return the complete active stage catalog in progression order."""
    return list(await database.scalars(
        select(Stage).where(Stage.is_active.is_(True))
        .order_by(Stage.stage_order, Stage.id)
    ))


async def get_levels(database: AsyncSession) -> list[Level]:
    """Keep level UUIDs distinct across stages and exclude inactive parents."""
    return list(await database.scalars(
        select(Level).join(Stage, Stage.id == Level.stage_id)
        .where(Level.is_active.is_(True), Stage.is_active.is_(True), Level.level_order > 0)
        .order_by(Stage.stage_order, Level.level_order, Level.id)
    ))


async def get_leaderboard_levels(
    database: AsyncSession, domains: list[UUID] | None, stage: str | None,
) -> list[int]:
    """Return levels that can match a leaderboard query in this population.

    Resolve each roadmap's current progress before applying stage/domain filters,
    matching the leaderboard's in-progress-before-completed rule. Include every
    matching roadmap: choosing a level can change a founder's displayed roadmap.
    """
    if domains == []:
        return []
    progress = (
        select(
            LevelProgress.roadmap_id, Stage.stage_name, Level.level_order,
            func.row_number().over(
                partition_by=LevelProgress.roadmap_id,
                order_by=(
                    (LevelProgress.progress_status == "IN_PROGRESS").desc(),
                    Stage.stage_order.desc(), Level.level_order.desc(),
                ),
            ).label("position"),
        )
        .join(Level, Level.id == LevelProgress.level_id)
        .join(Stage, Stage.id == Level.stage_id)
        .where(
            LevelProgress.is_active.is_(True), Level.is_active.is_(True),
            Stage.is_active.is_(True),
            LevelProgress.progress_status.in_(("IN_PROGRESS", "COMPLETED")),
        ).subquery()
    )
    query = (
        select(progress.c.level_order).distinct()
        .join(Roadmap, Roadmap.id == progress.c.roadmap_id)
        .join(Domain, Domain.id == Roadmap.domain_id)
        .join(User, User.id == Roadmap.user_id)
        .where(
            progress.c.position == 1, progress.c.level_order > 0,
            Roadmap.is_active.is_(True), Domain.is_active.is_(True),
            User.is_active.is_(True), User.role == "FOUNDER",
        ).order_by(progress.c.level_order)
    )
    if domains is not None:
        query = query.where(Roadmap.domain_id.in_(domains))
    if stage is not None:
        query = query.where(progress.c.stage_name == stage)
    return list(await database.scalars(query))


async def get_event_categories(database: AsyncSession) -> list[str]:
    """Read the complete configured catalog rather than screenshot samples."""
    return list(await database.scalars(
        select(EventCategory.category_name).where(EventCategory.is_active.is_(True))
        .order_by(EventCategory.display_order, EventCategory.category_name)
    ))


async def get_event_formats(database: AsyncSession) -> list[str]:
    """Read active event formats in their configured display order."""
    return list(await database.scalars(
        select(EventFormat.format_name).where(EventFormat.is_active.is_(True))
        .order_by(EventFormat.display_order, EventFormat.format_name)
    ))


def _event_visibility(user_id: UUID, guild_id: SQLColumnExpression[UUID | None]) -> ColumnElement[bool]:
    """Apply identical guild access rules to both supported event schemas."""
    membership = exists().where(
        GuildUser.guild_id == Guild.id, GuildUser.user_id == user_id,
        GuildUser.is_active.is_(True), GuildUser.is_removed.is_(False),
        GuildUser.membership_status == "APPROVED",
    )
    visible_guild = exists().where(
        Guild.id == guild_id, Guild.is_active.is_(True),
        or_(Guild.visibility == "PUBLIC", membership),
    )
    return or_(guild_id.is_(None), visible_guild)


async def get_event_locations(database: AsyncSession, user_id: UUID) -> list[str]:
    """Use exact ER venue values from visible published events, never parse cities."""
    rows = await database.scalars(
        select(Event.venue).distinct()
        .join(EventCategory, EventCategory.id == Event.event_category_id)
        .outerjoin(EventFormat, EventFormat.id == Event.event_format_id)
        .where(
            Event.is_active.is_(True), Event.event_status == "PUBLISHED",
            EventCategory.is_active.is_(True),
            or_(Event.event_format_id.is_(None), EventFormat.is_active.is_(True)),
            Event.venue.is_not(None), func.trim(Event.venue) != "",
            _event_visibility(user_id, Event.guild_id),
        ).order_by(Event.venue)
    )
    return list(rows)


async def get_legacy_event_options(database: AsyncSession, user_id: UUID) -> LegacyEventOptions:
    """Read actual visible legacy values without querying absent catalog tables."""
    events = _LEGACY_EVENTS.c
    rows = await database.execute(
        select(events.event_category, events.venue).distinct().where(
            events.is_active.is_(True), events.event_status == "PUBLISHED",
            _event_visibility(user_id, events.guild_id),
        )
    )
    categories, locations = set(), set()
    for category, venue in rows:
        if category and category.strip():
            categories.add(category)
        if venue and venue.strip():
            locations.add(venue)
    return LegacyEventOptions(
        categories=sorted(categories, key=lambda value: (value.casefold(), value)),
        locations=sorted(locations, key=lambda value: (value.casefold(), value)),
    )
