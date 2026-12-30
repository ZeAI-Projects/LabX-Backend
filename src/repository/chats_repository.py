import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Text, func, insert, select, update
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DatabaseConnectionError, InvalidChatConversationError
from src.models.chat_schemas import ChatSession, ChatSuggestion, Roadmap, User


# ============================================================
# API FOR FETCHING CHAT LIST
# ============================================================

async def get_chats(
    database: AsyncSession,
    search: str | None,
    offset: int,
    limit: int,
    sort_by: str,
    sort_order: str,
    user_id: uuid.UUID,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch active user Chat summaries and their matching total count."""
    filters = [
        User.is_active.is_(True),
        ChatSession.is_active.is_(True),
        ChatSession.user_id == user_id,
    ]
    if search and search.strip():
        search_pattern = f"%{search.strip()}%"
        filters.append(
            ChatSession.chat_name.ilike(search_pattern)
            | ChatSession.chat_description.ilike(search_pattern)
            | ChatSession.context.cast(Text).ilike(search_pattern)
        )

    join_condition = User.id == ChatSession.user_id
    total_count = await database.scalar(
        select(func.count())
        .select_from(ChatSession)
        .join(User, join_condition)
        .where(*filters)
    )

    sort_columns = {
        "chat_name": ChatSession.chat_name,
        "description": ChatSession.chat_description,
        "created_at": ChatSession.created_at,
    }
    sort_column = sort_columns[sort_by]
    sort_direction = sort_order.upper()
    order_expression = {
        "ASC": sort_column.asc(),
        "DESC": sort_column.desc(),
    }[sort_direction]

    result = await database.execute(
        select(
            ChatSession.id.label("chat_uuid"),
            ChatSession.chat_name,
            ChatSession.chat_description.label("description"),
            ChatSession.roadmap_id.label("roadmap_uuid"),
            ChatSession.created_at,
        )
        .join(User, join_condition)
        .where(*filters)
        .order_by(order_expression, ChatSession.id.asc())
        .limit(limit)
        .offset(offset)
    )

    chats = []
    for row in result.mappings().all():
        chat = dict(row)
        if chat["roadmap_uuid"] is not None:
            chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
        chats.append(chat)

    return chats, int(total_count or 0)


# ============================================================
# API FOR FETCHING CHAT DETAILS
# ============================================================

def _parse_conversation(context: Any) -> list[dict[str, Any]]:
    """Validate persisted conversation JSON and map it to the API message shape."""
    if not isinstance(context, list):
        raise InvalidChatConversationError("chat_sessions.context must be a JSON array")

    conversation: list[dict[str, Any]] = []
    for index, raw_message in enumerate(context):
        if not isinstance(raw_message, dict):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} must be a JSON object"
            )

        required_fields = (
            "chat_conversation_uuid",
            "order",
            "role",
            "content",
            "timestamp",
        )
        missing_fields = [
            field for field in required_fields if field not in raw_message
        ]
        if missing_fields:
            raise InvalidChatConversationError(
                f"Conversation message at index {index} is missing "
                "required fields"
            )

        message_uuid = raw_message["chat_conversation_uuid"]
        if not isinstance(message_uuid, str):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed "
                "chat_conversation_uuid"
            )
        try:
            uuid.UUID(message_uuid)
        except (ValueError, AttributeError):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed "
                "chat_conversation_uuid"
            )

        order = raw_message["order"]
        if isinstance(order, bool) or not isinstance(order, int) or order < 1:
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed order"
            )

        role = raw_message["role"]
        if role not in ("user", "assistant"):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed role"
            )

        chat_message = raw_message["content"]
        if not isinstance(chat_message, str):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed content"
            )

        timestamp = raw_message["timestamp"]
        if not isinstance(timestamp, str):
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed timestamp"
            )
        try:
            parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError:
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed timestamp"
            )
        if parsed_timestamp.tzinfo is None:
            raise InvalidChatConversationError(
                f"Conversation message at index {index} has malformed timestamp"
            )

        parsed: dict[str, Any] = {
            "chat_conversation_uuid": message_uuid,
            "order": order,
            "role": "bot" if role == "assistant" else "user",
            "chat_message": chat_message,
            "timestamp": timestamp,
        }
        if "actions" in raw_message:
            actions = raw_message["actions"]
            if not isinstance(actions, list):
                raise InvalidChatConversationError(
                    f"Conversation message at index {index} has malformed actions"
                )
            parsed["actions"] = actions
        conversation.append(parsed)

    return sorted(conversation, key=lambda message: message["order"])


async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Fetch an active user Chat and parse its stored conversation."""
    query = (
        select(ChatSession)
        .join(User, User.id == ChatSession.user_id)
        .where(
            ChatSession.id == chat_id,
            ChatSession.is_active.is_(True),
            User.is_active.is_(True),
            ChatSession.user_id == user_id,
        )
    )
    try:
        result = await database.execute(query)
    except Exception as exc:
        cause = exc.__cause__
        if isinstance(exc, (OperationalError, TimeoutError, InterfaceError)):
            raise DatabaseConnectionError() from exc
        if isinstance(cause, (OperationalError, TimeoutError, InterfaceError)):
            raise DatabaseConnectionError() from exc
        raise

    chat_session = result.scalar_one_or_none()
    if chat_session is None:
        return None

    chat = {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
        "context": chat_session.context,
    }
    chat["chat_conversation"] = _parse_conversation(chat.pop("context"))
    return chat


# ============================================================
# SHARED CHAT USER VALIDATION
# ============================================================

async def get_active_user_id(
    database: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Return the requested active Chat user ID, if it exists."""
    result = await database.execute(
        select(User.id)
        .where(
            User.id == user_id,
            User.is_active.is_(True),
        )
        .with_for_update(read=True)
    )
    return result.scalar_one_or_none()


# ============================================================
# API FOR CREATING OR UPDATING A CHAT
# ============================================================

def _chat_summary(chat_session: ChatSession) -> dict[str, Any]:
    return {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
    }


async def get_owned_active_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Return an active Chat owned by the supplied user for update."""
    result = await database.execute(
        select(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .with_for_update()
    )
    chat_session = result.scalar_one_or_none()
    if chat_session is None:
        return None

    return {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
        "context": chat_session.context,
    }


async def insert_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
    description: str | None,
    roadmap_uuid: uuid.UUID | None,
    context: list[dict[str, Any]],
    last_message_at: datetime,
) -> dict[str, Any]:
    """Insert a Chat and return its public summary."""
    result = await database.execute(
        insert(ChatSession)
        .values(
            id=chat_id,
            user_id=user_id,
            chat_name=chat_name,
            chat_description=description,
            context=context,
            roadmap_id=roadmap_uuid,
            last_message_at=last_message_at,
            is_active=True,
            created_at=func.now(),
            created_by=user_id,
            modified_at=func.now(),
            modified_by=user_id,
        )
        .returning(ChatSession)
    )
    return _chat_summary(result.scalar_one())


async def update_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
    context: list[dict[str, Any]],
    last_message_at: datetime,
    roadmap_uuid: uuid.UUID | None = None,
    update_roadmap: bool = False,
) -> dict[str, Any]:
    """Replace a Chat's name and conversation, returning its public summary."""
    values: dict[str, Any] = {
        "chat_name": chat_name,
        "context": context,
        "last_message_at": last_message_at,
        "modified_at": func.now(),
        "modified_by": user_id,
    }
    if update_roadmap:
        values["roadmap_id"] = roadmap_uuid

    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(**values)
        .returning(ChatSession)
    )
    return _chat_summary(result.scalar_one())


# ============================================================
# SHARED ROADMAP OWNERSHIP VALIDATION
# ============================================================

async def has_owned_active_roadmap(
    database: AsyncSession,
    *,
    roadmap_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> bool:
    """Return whether an active Roadmap belongs to the supplied user."""
    result = await database.execute(
        select(Roadmap.id)
        .where(
            Roadmap.id == roadmap_uuid,
            Roadmap.user_id == user_id,
            Roadmap.is_active.is_(True),
        )
        .with_for_update(read=True)
    )
    return result.scalar_one_or_none() is not None


# ============================================================
# API FOR RENAMING A CHAT
# ============================================================

async def rename_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the supplied user."""
    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(chat_name=chat_name)
        .returning(ChatSession)
    )
    chat_session = result.scalar_one_or_none()
    if chat_session is None:
        return None

    return {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
    }


# ============================================================
# API FOR DELETING A CHAT
# ============================================================

async def soft_delete_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied user."""
    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(
            is_active=False,
            modified_at=func.now(),
            modified_by=user_id,
        )
        .returning(ChatSession.id)
    )
    return result.scalar_one_or_none()


# ============================================================
# API FOR FETCHING CHAT SUGGESTIONS
# ============================================================

async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Return up to four randomly selected active global suggestions."""
    query = (
        select(
            ChatSuggestion.id.label("suggestion_uuid"),
            ChatSuggestion.chat_name,
        )
        .where(ChatSuggestion.is_active.is_(True))
        .order_by(func.random())
        .limit(4)
    )
    result = await database.execute(query)
    return [dict(row) for row in result.mappings().all()]
