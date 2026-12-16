import math
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.event_model import Event
from src.models.events_schemas import EventsEventListRequest
from src.repository import events_repository


class UnsupportedEventFilters(ValueError):
    def __init__(self, filter_names: list[str]):
        self.filter_names = filter_names
        super().__init__("One or more requested filters are not supported by the schema")


def _is_aware(value: datetime | None) -> bool:
    return value is not None and value.tzinfo is not None and value.utcoffset() is not None


def _utc_iso(value: datetime | None) -> str | None:
    if not _is_aware(value):
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _event_status(event: Event, now: datetime) -> str | None:
    if not _is_aware(event.starts_at) or not _is_aware(event.ends_at):
        return None
    if event.starts_at > now:
        return "upcoming"
    if event.ends_at > now:
        return "ongoing"
    return "past"


def _event_mode(event: Event) -> str | None:
    event_format = getattr(getattr(event, "event_format", None), "name", "")
    normalized_format = (
        event_format.strip().lower().replace("-", "_").replace(" ", "_")
    )
    if normalized_format in {"online", "virtual", "webinar", "remote"}:
        return "online"
    if normalized_format in {"offline", "in_person", "inperson", "physical"}:
        return "offline"
    if getattr(event, "event_link_url", None):
        return "online"
    if getattr(event, "venue", None):
        return "offline"
    return None


def _event_fee(event: Event) -> str:
    fee_type = (getattr(event, "fee_type", None) or "").strip().lower()
    fee_amount = getattr(event, "fee_amount", None)
    is_paid = fee_type == "paid" or (
        fee_amount is not None and Decimal(str(fee_amount)) > 0
    )
    if not is_paid:
        return "Free"
    if fee_amount is None:
        return "Paid"
    amount = Decimal(str(fee_amount))
    formatted_amount = f"{amount:,.2f}"
    return (
        formatted_amount[:-3]
        if formatted_amount.endswith(".00")
        else formatted_amount
    )


def _event_location(event: Event, mode: str | None) -> str | None:
    if mode is None:
        return None
    venue = getattr(event, "venue", None)
    online = mode == "online"
    if online:
        return f"Online · {venue}" if venue else "Online"
    return venue or "In person"


def _event_card(
    event: Event,
    is_saved: bool | None,
    is_registered: bool,
    compact: bool,
    organizer_name: str | None,
) -> tuple[dict[str, Any], list[str]]:
    now = datetime.now(timezone.utc)
    category = getattr(getattr(event, "category", None), "name", None)
    if category is None:
        category = getattr(event, "event_category", None)
        if not isinstance(category, str):
            category = getattr(category, "name", None)
    event_format = getattr(getattr(event, "event_format", None), "name", None)
    mode_of_event = _event_mode(event)
    location = _event_location(event, mode_of_event)
    card: dict[str, Any] = {
        "event_uuid": str(event.id),
        "event_name": event.event_title,
        "category": category,
        "category_id": str(event.event_category_id) if getattr(event, "event_category_id", None) else None,
        "format": event_format,
        "format_id": str(event.event_format_id) if getattr(event, "event_format_id", None) else None,
        "eligibility": getattr(event, "eligibility", None),
        "fee_type": getattr(event, "fee_type", None),
        "fee_amount": (
            str(event.fee_amount) if getattr(event, "fee_amount", None) is not None else None
        ),
        "has_prizes": getattr(event, "has_prizes", None),
        "has_benefits": getattr(event, "has_benefits", None),
        "is_sponsored": bool(getattr(event, "is_sponsored", False)),
        "timezone": getattr(event, "timezone", None),
        "starts_at": _utc_iso(getattr(event, "starts_at", None)),
        "ends_at": _utc_iso(getattr(event, "ends_at", None)),
        "capacity": getattr(event, "capacity", None),
    }
    unsupported = []
    if mode_of_event is None:
        unsupported.append("mode_of_event")
    else:
        card["mode_of_event"] = mode_of_event
    if is_saved is None:
        unsupported.append("is_saved (saved-event schema unverified)")
    else:
        card["is_saved"] = is_saved

    event_at = _utc_iso(event.starts_at)
    if event_at is None:
        unsupported.append("event_at")
    else:
        card["event_at"] = event_at

    status = _event_status(event, now)
    if status is None:
        unsupported.append("event_status")
    else:
        card["event_status"] = status

    if compact:
        return card, unsupported

    card["fee"] = _event_fee(event)
    if location is None:
        unsupported.append("location")
    else:
        card["location"] = location

    if organizer_name is None:
        unsupported.append("organizer")
    else:
        card["organizer"] = organizer_name

    card["is_registered"] = is_registered
    if event.description is not None:
        card["description"] = event.description
    else:
        unsupported.append("description")

    if event.registration_deadline is None:
        card["registration_expires_at"] = None
    else:
        registration_expires_at = _utc_iso(event.registration_deadline)
        if registration_expires_at is None:
            unsupported.append("registration_expires_at")
        else:
            card["registration_expires_at"] = registration_expires_at

    card["venue"] = getattr(event, "venue", None)
    card["event_link_url"] = getattr(event, "event_link_url", None)

    if is_registered:
        card["registration_status"] = "registered"
    elif _is_aware(event.registration_deadline):
        card["registration_status"] = (
            "closed" if event.registration_deadline <= now else "open"
        )
    else:
        unsupported.append("registration_status")

    return card, unsupported


async def list_events(
    database: AsyncSession,
    request: EventsEventListRequest,
    user_uuid: uuid.UUID,
) -> tuple[dict[str, Any], list[str]]:
    events, total_items = await events_repository.list_events(
        database,
        request,
        user_uuid,
    )
    kpi = await events_repository.get_event_kpis(database, user_uuid)
    states = await events_repository.get_event_user_states(
        database,
        [event.id for event in events],
        user_uuid,
    )
    organizers = await events_repository.get_event_organizers(
        database,
        [event.id for event in events],
    )
    compact = request.scope in {"SAVED", "PAST_HISTORY", "COMPLETED_EVENTS"}

    cards: list[dict[str, Any]] = []
    kpi["participation_records_count"] = None
    unsupported_fields = []
    unsupported_fields.append(
        "kpi.participation_records_count (no verified participation source)"
    )
    if "saved_events_count" not in kpi:
        unsupported_fields.append(
            "kpi.saved_events_count (saved-event schema unverified)"
        )

    for event in events:
        is_saved, is_registered = states[event.id]
        organizer_name, _ = organizers.get(event.id, (None, None))
        card, unsupported = _event_card(
            event,
            is_saved,
            is_registered,
            compact,
            organizer_name,
        )
        cards.append(card)
        unsupported_fields.extend(f"events[].{name}" for name in unsupported)

    page = request.pagination.page
    page_size = request.pagination.page_size
    data = {
        "kpi": kpi,
        "events": cards,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": math.ceil(total_items / page_size),
        },
    }
    return data, list(dict.fromkeys(unsupported_fields))


async def get_event_details(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
) -> tuple[dict[str, Any] | None, list[str]]:
    event = await events_repository.get_event(database, event_uuid)
    if event is None:
        return None, []

    states = await events_repository.get_event_user_states(
        database,
        [event_uuid],
        user_uuid,
    )
    organizers = await events_repository.get_event_organizers(
        database,
        [event_uuid],
    )
    is_saved, is_registered = states[event_uuid]
    organizer_name, organizer_email = organizers.get(event_uuid, (None, None))
    details, unsupported = _event_card(
        event,
        is_saved,
        is_registered,
        compact=False,
        organizer_name=organizer_name,
    )
    details["contact"] = {
        "available": bool(organizer_email),
        "display_text": (
            f"Contact {organizer_name or 'the organizer'} at {organizer_email}."
            if organizer_email
            else "Organizer contact is not available."
        ),
        "contact_name": organizer_name,
        "email": organizer_email,
        "phone": None,
    }
    schedule_parts = []
    starts_at = _utc_iso(getattr(event, "starts_at", None))
    ends_at = _utc_iso(getattr(event, "ends_at", None))
    if starts_at:
        schedule_parts.append(f"Starts at {starts_at}")
    if ends_at:
        schedule_parts.append(f"Ends at {ends_at}")
    details["schedule"] = (
        {"display_text": "; ".join(schedule_parts)}
        if schedule_parts
        else None
    )
    details["registration_channel"] = "On LabX"
    details["registration_note"] = None
    details["saved_confirmation_message"] = (
        "Event saved successfully." if is_saved else None
    )
    details["registered_confirmation_message"] = (
        "You are registered for this event." if is_registered else None
    )
    return details, list(dict.fromkeys(unsupported))


async def register_event(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
) -> tuple[str, uuid.UUID]:
    event = await events_repository.get_event(database, event_uuid)
    if event is None:
        raise LookupError("Event not found")
    if event.guild_id is None:
        raise ValueError("Event guild_id is not defined")

    existing = await events_repository.get_registration(
        database,
        event_uuid,
        user_uuid,
    )
    if existing is not None:
        return "existing", event_uuid

    created = await events_repository.create_registration(
        database,
        event_uuid,
        user_uuid,
        event.guild_id,
    )
    return ("created" if created else "existing"), event_uuid


async def update_saved_event(
    database: AsyncSession,
    event_uuid: uuid.UUID,
    user_uuid: uuid.UUID,
    is_saved: bool,
) -> tuple[bool, datetime | None]:
    event = await events_repository.get_event(database, event_uuid)
    if event is None:
        raise LookupError("Event not found")

    saved_at = await events_repository.set_saved_event(
        database,
        event_uuid,
        user_uuid,
        is_saved,
    )
    return is_saved, saved_at
