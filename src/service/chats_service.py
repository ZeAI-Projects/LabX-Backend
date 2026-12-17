import uuid
from datetime import datetime
from typing import Any, Literal
from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.exceptions import InvalidUserSelectionError
from src.models.chat_schemas import (
    ChatConversationInputMessage,
    ExistingChatRequest,
)
from src.repository import chats_repository


# ============================================================
# API FOR FETCHING CHAT LIST
# ============================================================

async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    """Calculate the offset and build paginated Chat list data."""
    offset = (page - 1) * limit
    user_id = await validate_requested_user_id(
        database=database,
        user_id=user_id,
    )
    chats, total_count = await chats_repository.get_chats(
        database=database,
        search=search,
        offset=offset,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
        user_id=user_id,
    )

    return {
        "chats": chats,
        "pagination": {
            "page": page,
            "limit": limit,
            "total_count": total_count,
            "total_pages": (total_count + limit - 1) // limit,
        },
    }


# ============================================================
# SHARED CHAT USER VALIDATION
# ============================================================

async def validate_requested_user_id(
    database: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID:
    """Validate the Chat user as an active account."""
    active_user_id = await chats_repository.get_active_user_id(
        database=database,
        user_id=user_id,
    )
    if active_user_id is None:
        raise InvalidUserSelectionError()
    return active_user_id


# ============================================================
# API FOR FETCHING CHAT DETAILS
# ============================================================

async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Return a Chat detail record from the repository."""
    user_id = await validate_requested_user_id(
        database=database,
        user_id=user_id,
    )
    return await chats_repository.get_chat_by_id(
        database=database,
        chat_id=chat_id,
        user_id=user_id,
    )


# ============================================================
# API FOR CREATING OR UPDATING A CHAT
# ============================================================

class ChatWriteValidationError(Exception):
    """Raised when a validly parsed request conflicts with persisted Chat data."""


class ChatNotFoundError(Exception):
    """Raised when the requested active Chat is not owned by the active user."""


class RoadmapNotFoundError(Exception):
    """Raised when the requested Roadmap is unavailable to the active user."""


def _ordered_messages(
    messages: list[ChatConversationInputMessage],
) -> list[ChatConversationInputMessage]:
    """Return input messages ordered by their one-based conversation order."""
    return sorted(messages, key=lambda message: message.order)


def _storage_message(
    message: ChatConversationInputMessage,
    message_id: uuid.UUID,
) -> dict[str, Any]:
    """Convert an API message into the persisted JSON representation."""
    stored: dict[str, Any] = {
        "chat_conversation_uuid": str(message_id),
        "order": message.order,
        "role": "assistant" if message.role == "bot" else "user",
        "content": message.chat_message,
        "timestamp": message.timestamp.isoformat(),
    }
    if message.actions is not None:
        stored["actions"] = [
            action.model_dump(mode="json") for action in message.actions
        ]
    return stored


def _new_conversation(
    messages: list[ChatConversationInputMessage],
) -> list[dict[str, Any]]:
    """Build a new conversation with generated message IDs."""
    conversation: list[dict[str, Any]] = []
    used_ids: set[uuid.UUID] = set()
    for message in _ordered_messages(messages):
        message_id = uuid.uuid4()
        while message_id in used_ids:
            message_id = uuid.uuid4()
        used_ids.add(message_id)
        conversation.append(_storage_message(message, message_id))
    return conversation


def _persisted_message_ids(context: Any) -> dict[uuid.UUID, str]:
    """Validate and index message IDs from a persisted conversation."""
    if not isinstance(context, list):
        raise RuntimeError("Persisted Chat context is not a JSON array")

    message_ids: dict[uuid.UUID, str] = {}
    for message in context:
        if not isinstance(message, dict):
            raise RuntimeError("Persisted Chat context contains a malformed message")
        raw_id = message.get("chat_conversation_uuid")
        if not isinstance(raw_id, str):
            raise RuntimeError("Persisted Chat message has no valid UUID")
        try:
            parsed_id = uuid.UUID(raw_id)
        except ValueError as exc:
            raise RuntimeError("Persisted Chat message has a malformed UUID") from exc
        if parsed_id in message_ids:
            raise RuntimeError("Persisted Chat contains duplicate message UUIDs")
        message_ids[parsed_id] = raw_id
    return message_ids


def _updated_conversation(
    messages: list[ChatConversationInputMessage],
    persisted_context: Any,
) -> list[dict[str, Any]]:
    """Validate a full conversation replacement and preserve supplied message IDs."""
    persisted_ids = _persisted_message_ids(persisted_context)
    submitted_existing_ids: set[uuid.UUID] = set()
    used_ids: set[uuid.UUID] = set()
    conversation: list[dict[str, Any]] = []

    for message in _ordered_messages(messages):
        message_id = message.chat_conversation_uuid
        if message_id is not None:
            if message_id not in persisted_ids:
                raise ChatWriteValidationError(
                    "A supplied message UUID does not belong to this Chat."
                )
            submitted_existing_ids.add(message_id)
            resolved_id = uuid.UUID(persisted_ids[message_id])
        else:
            resolved_id = uuid.uuid4()
            while resolved_id in persisted_ids or resolved_id in used_ids:
                resolved_id = uuid.uuid4()

        if resolved_id in used_ids:
            raise ChatWriteValidationError(
                "Conversation message UUIDs must be unique."
            )
        used_ids.add(resolved_id)
        conversation.append(_storage_message(message, resolved_id))

    missing_ids = set(persisted_ids) - submitted_existing_ids
    if missing_ids:
        raise ChatWriteValidationError(
            "The complete conversation must include all previously saved messages."
        )
    return conversation


def _last_message_timestamp(
    conversation: list[dict[str, Any]],
) -> datetime:
    """Return the timestamp of the last ordered message."""
    return datetime.fromisoformat(conversation[-1]["timestamp"])


async def create_or_update_chat(
    database: AsyncSession,
    *,
    chat_type: Literal["suggested_chat", "new_chat", "existing"],
    chat_uuid: uuid.UUID | None,
    chat_name: str | None,
    description: str | None,
    roadmap_uuid: uuid.UUID | None,
    update_roadmap: bool,
    chat_conversation: list[ChatConversationInputMessage],
    user_id: uuid.UUID,
) -> tuple[dict[str, Any], bool]:
    """Create a new Chat or replace an existing Chat conversation."""
    async with transactional_session(database, operation="create_or_update_chat"):
        user_id = await validate_requested_user_id(
            database=database,
            user_id=user_id,
        )

        if chat_type == "existing":
            if chat_uuid is None or chat_name is None:
                raise ChatWriteValidationError(
                    "chat_uuid and chat_name are required for an existing Chat."
                )
            existing_chat = await chats_repository.get_owned_active_chat(
                database=database,
                chat_id=chat_uuid,
                user_id=user_id,
            )
            if existing_chat is None:
                raise ChatNotFoundError()

            conversation = _updated_conversation(
                chat_conversation,
                existing_chat["context"],
            )
            if update_roadmap and roadmap_uuid is not None:
                await _validate_owned_active_roadmap(
                    database=database,
                    roadmap_uuid=roadmap_uuid,
                    user_id=user_id,
                )
            chat = await chats_repository.update_chat(
                database=database,
                chat_id=chat_uuid,
                user_id=user_id,
                chat_name=chat_name,
                context=conversation,
                last_message_at=_last_message_timestamp(conversation),
                roadmap_uuid=roadmap_uuid,
                update_roadmap=update_roadmap,
            )
            return {**chat, "chat_conversation": conversation}, False

        if chat_type == "new_chat":
            if chat_name is None:
                first_user_message = next(
                    (
                        message
                        for message in _ordered_messages(chat_conversation)
                        if message.role == "user"
                    ),
                    None,
                )
                if first_user_message is None:
                    raise ChatWriteValidationError(
                        "chat_name is required when the conversation has no "
                        "user message."
                    )
                resolved_chat_name = first_user_message.chat_message
            else:
                resolved_chat_name = chat_name
        elif chat_type == "suggested_chat":
            if chat_name is None:
                raise ChatWriteValidationError(
                    "chat_name is required for a suggested Chat."
                )
            resolved_chat_name = chat_name
        else:
            raise ChatWriteValidationError("Unsupported chat_type.")

        if roadmap_uuid is not None:
            await _validate_owned_active_roadmap(
                database=database,
                roadmap_uuid=roadmap_uuid,
                user_id=user_id,
            )

        if any(
            message.chat_conversation_uuid is not None
            for message in chat_conversation
        ):
            raise ChatWriteValidationError(
                "Messages in a new Chat must not include chat_conversation_uuid."
            )
        conversation = _new_conversation(chat_conversation)
        chat = await chats_repository.insert_chat(
            database=database,
            chat_id=uuid.uuid4(),
            user_id=user_id,
            chat_name=resolved_chat_name,
            description=description,
            roadmap_uuid=roadmap_uuid,
            context=conversation,
            last_message_at=_last_message_timestamp(conversation),
        )
        return {**chat, "chat_conversation": conversation}, True


async def _validate_owned_active_roadmap(
    *,
    database: AsyncSession,
    roadmap_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    if not await chats_repository.has_owned_active_roadmap(
        database=database,
        roadmap_uuid=roadmap_uuid,
        user_id=user_id,
    ):
        raise RoadmapNotFoundError()


# ============================================================
# API FOR RENAMING A CHAT
# ============================================================

async def rename_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the supplied active user."""
    async with transactional_session(database, operation="rename_chat"):
        user_id = await validate_requested_user_id(
            database=database,
            user_id=user_id,
        )

        return await chats_repository.rename_owned_active_chat(
            database=database,
            chat_id=chat_id,
            user_id=user_id,
            chat_name=chat_name,
        )


# ============================================================
# API FOR DELETING A CHAT
# ============================================================

async def delete_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied active user."""
    async with transactional_session(database, operation="delete_chat"):
        user_id = await validate_requested_user_id(
            database=database,
            user_id=user_id,
        )

        return await chats_repository.soft_delete_owned_active_chat(
            database=database,
            chat_id=chat_id,
            user_id=user_id,
        )


# ============================================================
# API FOR FETCHING CHAT SUGGESTIONS
# ============================================================

async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Return active global Chat suggestions from the repository."""
    return await chats_repository.get_suggestions(database)
