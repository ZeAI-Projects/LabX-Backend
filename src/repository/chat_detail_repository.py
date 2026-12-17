import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DatabaseConnectionError, InvalidChatConversationError
from src.models.orm_models import ChatSession, User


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
        from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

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
