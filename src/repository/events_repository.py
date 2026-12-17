import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, func, inspect, or_, select, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, contains_eager

from src.models.event_model import (
    Event,
    EventCategory,
    EventFormat,
    EventOrganizer,
    EventRegistration,
    SavedEvent,
)
from src.models.events_schemas import EventsEventListRequest
from src.models.user_model import User


class SavedEventsTableUnavailable(RuntimeError):
    """Raised when saved-event storage is absent or its references are unverified."""


async def _saved_events_schema_supported(database: AsyncSession) -> bool:
    def schema_is_supported(sync_session: Session) -> bool:
        inspector = inspect(sync_session.connection())
        if not inspector.has_table("saved_events", schema="public"):
            return False

        foreign_keys = inspector.get_foreign_keys(
            "saved_events",
            schema="public",
        )
        confirmed = {
            (
                foreign_key["constrained_columns"][0],
                foreign_key["referred_schema"] or "public",
                foreign_key["referred_table"],
                foreign_key["referred_columns"][0],
            )
            for foreign_key in foreign_keys
            if len(foreign_key["constrained_columns"]) == 1
            and len(foreign_key["referred_columns"]) == 1
        }
        required = {
            ("event_id", "public", "events", "id"),
            ("user_id", "public", "users", "id"),
        }
        return required.issubset(confirmed)

    return await database.run_sync(schema_is_supported)


async def is_active_event_format(
    database: AsyncSession,
    format_name: str,
) -> bool:
    result = await database.execute(
        select(EventFormat.id).where(
            EventFormat.name == format_name,
            EventFormat.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none() is not None


async def list_events(
    database: AsyncSession,
    request: EventsEventListRequest,
    user_uuid: uuid.UUID,
) -> tuple[list[Event], int]:
    """Fetch supported event fields for the requested scope and page."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    filters = request.filters
    query = (
        select(Event)
        .outerjoin(EventCategory, Event.event_category_id == EventCategory.id)
        .outerjoin(EventFormat, Event.event_format_id == EventFormat.id)
        .options(
            contains_eager(Event.category),
            contains_eager(Event.event_format),
        )
        .where(Event.is_active.is_(True))
    )

    if request.search:
        search = f"%{request.search}%"
        query = query.where(
            or_(
                Event.event_title.ilike(search),
                Event.description.ilike(search),
            )
        )
    if filters.category:
        query = query.where(
            or_(
                EventCategory.name.ilike(f"%{filters.category}%"),
                func.cast(Event.event_category_id, String).ilike(
                    f"%{filters.category}%"
                ),
            )
        )
    if filters.format is not None:
        query = query.where(
            EventFormat.name == filters.format,
            EventFormat.is_active.is_(True),
        )
    if filters.location:
        query = query.where(Event.venue.ilike(f"%{filters.location}%"))
    if filters.start_date:
        query = query.where(func.date(Event.starts_at) >= filters.start_date)
    if filters.end_date:
        query = query.where(func.date(Event.ends_at) <= filters.end_date)
    if filters.eligibility:
        query = query.where(
            func.cast(Event.eligibility, String).ilike(
                f"%{filters.eligibility}%"
            )
        )
    if filters.fee:
        fee = filters.fee.strip().lower()
        if fee in {"free", "0", "no_fee"}:
            query = query.where(
                or_(
                    Event.fee_type == "FREE",
                    Event.fee_amount.is_(None),
                    Event.fee_amount == 0,
                )
            )
        elif fee in {"paid", "fee"}:
            query = query.where(
                or_(
                    Event.fee_type == "PAID",
                    Event.fee_amount > 0,
                )
            )
        else:
            query = query.where(
                func.cast(Event.fee_type, String).ilike(
                    f"%{filters.fee}%"
                )
            )
    if filters.prizes_and_benefits:
        value = filters.prizes_and_benefits.strip().lower()
        if value in {"true", "yes", "1", "prizes", "benefits", "both"}:
            query = query.where(
                or_(Event.has_prizes.is_(True), Event.has_benefits.is_(True))
            )
        elif value in {"false", "no", "0", "none"}:
            query = query.where(
                and_(
                    or_(Event.has_prizes.is_(False), Event.has_prizes.is_(None)),
                    or_(Event.has_benefits.is_(False), Event.has_benefits.is_(None)),
                )
            )
    if filters.sponsorship:
        value = filters.sponsorship.strip().lower()
        if value in {"true", "yes", "1", "sponsored"}:
            query = query.where(Event.is_sponsored.is_(True))
        elif value in {"false", "no", "0", "not_sponsored"}:
            query = query.where(
                or_(Event.is_sponsored.is_(False), Event.is_sponsored.is_(None))
            )

    if request.scope == "UPCOMING":
        query = query.where(Event.starts_at > now)
    elif request.scope == "ONGOING":
        query = query.where(Event.starts_at <= now, Event.ends_at > now)
    elif request.scope == "MY_EVENTS":
        query = query.where(
            or_(
                Event.starts_at > now,
                and_(Event.starts_at <= now, Event.ends_at > now),
            ),
            Event.id.in_(
                select(EventRegistration.event_id).where(
                    EventRegistration.user_id == user_uuid,
                    EventRegistration.is_active.is_(True),
                )
            ),
        )
    elif request.scope == "SAVED":
        if not await _saved_events_schema_supported(database):
            raise SavedEventsTableUnavailable(
                "The saved_events table or its required foreign keys are not confirmed"
            )
        query = query.where(
            Event.id.in_(
                select(SavedEvent.event_id).where(
                    SavedEvent.user_id == user_uuid,
                    SavedEvent.is_saved.is_(True),
                    SavedEvent.is_active.is_(True),
                )
            )
        )
    elif request.scope == "PAST_HISTORY":
        query = query.where(Event.ends_at <= now)
    elif request.scope == "COMPLETED_EVENTS":
        query = query.where(
            Event.ends_at <= now,
            Event.id.in_(
                select(EventRegistration.event_id).where(
                    EventRegistration.user_id == user_uuid,
                    EventRegistration.is_active.is_(True),
                )
            ),
        )

    total_result = await database.execute(
        select(func.count()).select_from(query.order_by(None).subquery())
    )
    total_items = total_result.scalar_one()
    result = await database.execute(
        query.order_by(Event.starts_at.asc().nulls_last(), Event.id.asc())
        .offset((request.pagination.page - 1) * request.pagination.page_size)
        .limit(request.pagination.page_size)
    )
    return list(result.scalars().all()), total_items


async def get_event_kpis(
    database: AsyncSession,
    user_uuid: uuid.UUID,
) -> dict[str, int]:
    """Calculate KPIs backed by confirmed event and registration data."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    live_result = await database.execute(
        select(func.count(Event.id)).where(
            Event.is_active.is_(True),
            or_(
                Event.starts_at > now,
                and_(Event.starts_at <= now, Event.ends_at > now),
            )
        )
    )
    registration_result = await database.execute(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.user_id == user_uuid,
            EventRegistration.is_active.is_(True),
        )
    )
    participation_result = await database.execute(
        select(func.count()).select_from(EventRegistration).where(
            EventRegistration.user_id == user_uuid,
            EventRegistration.is_active.is_(True),
            EventRegistration.is_participated.is_(True),
        )
    )
    kpis = {
        "live_and_upcoming_count": live_result.scalar_one(),
        "my_registrations_count": registration_result.scalar_one(),
        "participation_records_count": participation_result.scalar_one(),
    }
    if await _saved_events_schema_supported(database):
        saved_result = await database.execute(
            select(func.count(SavedEvent.id)).where(
                SavedEvent.user_id == user_uuid,
                SavedEvent.is_saved.is_(True),
                SavedEvent.is_active.is_(True),
            )
        )
        kpis["saved_events_count"] = saved_result.scalar_one()
    return kpis


async def get_event_user_states(
    database: AsyncSession,
    event_uuids: list[uuid.UUID],
    user_uuid: uuid.UUID,
) -> dict[uuid.UUID, tuple[bool | None, bool]]:
    """Return saved and registered state keyed by event UUID."""
    states = {event_uuid: (None, False) for event_uuid in event_uuids}
    if not event_uuids:
        return states

    registrations = await database.execute(
        select(EventRegistration.event_id).where(
            EventRegistration.event_id.in_(event_uuids),
            EventRegistration.user_id == user_uuid,
            EventRegistration.is_active.is_(True),
        )
    )
    registered_ids = set(registrations.scalars().all())

    saved_ids: set[uuid.UUID] = set()
    saved_available = await _saved_events_schema_supported(database)
    if saved_available:
        saved = await database.execute(
            select(SavedEvent.event_id).where(
                SavedEvent.event_id.in_(event_uuids),
                SavedEvent.user_id == user_uuid,
                SavedEvent.is_saved.is_(True),
                SavedEvent.is_active.is_(True),
            )
        )
        saved_ids = set(saved.scalars().all())

    return {
        event_uuid: (
            event_uuid in saved_ids if saved_available else None,
            event_uuid in registered_ids,
        )
        for event_uuid in event_uuids
    }


async def get_event_organizers(
    database: AsyncSession,
    event_uuids: list[uuid.UUID],
) -> dict[uuid.UUID, tuple[str | None, str | None]]:
    if not event_uuids:
        return {}
    result = await database.execute(
        select(Event.id, User.name, User.email)
        .select_from(Event)
        .outerjoin(
            EventOrganizer,
            and_(
                Event.event_organizer_id == EventOrganizer.id,
                EventOrganizer.is_active.is_(True),
            ),
        )
        .outerjoin(
            User,
            and_(
                EventOrganizer.user_id == User.id,
                User.is_active.is_(True),
            ),
        )
        .where(Event.id.in_(event_uuids), Event.is_active.is_(True))
    )
    return {
        event_uuid: (name, email)
        for event_uuid, name, email in result.all()
    }


async def get_event(database: AsyncSession, event_uuid: uuid.UUID) -> Event | None:
    result = await database.execute(
        select(Event)
        .outerjoin(EventCategory, Event.event_category_id == EventCategory.id)
        .outerjoin(EventFormat, Event.event_format_id == EventFormat.id)
        .options(
            contains_eager(Event.category),
            contains_eager(Event.event_format),
        )
        .where(Event.id == event_uuid, Event.is_active.is_(True))
    )
    return result.scalar_one_or_none()


async def get_registration(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
) -> EventRegistration | None:
    result = await database.execute(
        select(EventRegistration).where(
            EventRegistration.event_id == event_uuid,
            EventRegistration.user_id == user_uuid,
            EventRegistration.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


async def create_registration(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
    guild_uuid: uuid.UUID | None,
) -> bool:
    stored_now = datetime.now(timezone.utc).replace(tzinfo=None)
    existing_result = await database.execute(
        select(EventRegistration).where(
            EventRegistration.event_id == event_uuid,
            EventRegistration.user_id == user_uuid,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        if existing.is_active:
            return False
        existing.is_active = True
        existing.modified_at = stored_now
        existing.modified_by = user_uuid
        await database.commit()
        return True

    registration = EventRegistration(
        id=uuid.uuid4(),
        guild_id=guild_uuid,
        event_id=event_uuid,
        user_id=user_uuid,
        is_participated=False,
        is_active=True,
        created_at=stored_now,
        created_by=user_uuid,
    )
    database.add(registration)
    try:
        await database.commit()
        return True
    except IntegrityError:
        await database.rollback()
        existing_result = await database.execute(
            select(EventRegistration).where(
                EventRegistration.event_id == event_uuid,
                EventRegistration.user_id == user_uuid,
            )
        )
        existing = existing_result.scalar_one_or_none()
        if existing is None:
            raise
        if existing.is_active:
            return False
        existing.is_active = True
        existing.modified_at = stored_now
        existing.modified_by = user_uuid
        await database.commit()
        return True


async def set_saved_event(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
    is_saved: bool,
) -> datetime | None:
    if not await _saved_events_schema_supported(database):
        raise SavedEventsTableUnavailable(
            "The saved_events table or its required foreign keys are not confirmed"
        )

    saved_result = await database.execute(
        select(SavedEvent).where(
            SavedEvent.event_id == event_uuid,
            SavedEvent.user_id == user_uuid,
        )
    )
    saved_event = saved_result.scalar_one_or_none()
    now = datetime.now(timezone.utc)
    stored_now = now.replace(tzinfo=None)

    if is_saved:
        if saved_event is None:
            saved_event = SavedEvent(
                id=uuid.uuid4(),
                event_id=event_uuid,
                user_id=user_uuid,
                is_saved=True,
                is_active=True,
                created_at=stored_now,
                created_by=user_uuid,
            )
            database.add(saved_event)
            saved_at = now
        else:
            already_saved = saved_event.is_saved and saved_event.is_active
            saved_at = (
                saved_event.created_at
                if already_saved and saved_event.created_at is not None
                else now
            )
            saved_event.is_saved = True
            saved_event.is_active = True
            saved_event.modified_at = stored_now
            saved_event.modified_by = user_uuid
        try:
            await database.commit()
        except IntegrityError:
            await database.rollback()
            saved_result = await database.execute(
                select(SavedEvent).where(
                    SavedEvent.event_id == event_uuid,
                    SavedEvent.user_id == user_uuid,
                )
            )
            existing = saved_result.scalar_one_or_none()
            if existing is None:
                raise
            existing_was_saved = existing.is_saved and existing.is_active
            existing_created_at = existing.created_at
            existing.is_saved = True
            existing.is_active = True
            existing.modified_at = stored_now
            existing.modified_by = user_uuid
            await database.commit()
            if existing_was_saved and existing_created_at:
                saved_at = existing_created_at
            else:
                saved_at = now
        if saved_at.tzinfo is None:
            return saved_at.replace(tzinfo=timezone.utc)
        return saved_at.astimezone(timezone.utc)

    if saved_event is not None:
        saved_event.is_saved = False
        saved_event.modified_at = stored_now
        saved_event.modified_by = user_uuid
        await database.commit()
    return None
