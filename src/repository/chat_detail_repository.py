import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DatabaseConnectionError, InvalidChatConversationError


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
    founder_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Fetch an active Founder Chat and parse its stored conversation."""
    query = text(
        """
        SELECT
            cs.id AS chat_uuid,
            cs.chat_name,
            cs.chat_description AS description,
            cs.roadmap_id AS roadmap_uuid,
            cs.created_at,
            cs.context
        FROM public.chat_sessions AS cs
        JOIN public.users AS u ON u.id = cs.user_id
        WHERE cs.id = :chat_id
          AND cs.is_active IS TRUE
          AND u.role = 'FOUNDER'
          AND u.is_active IS TRUE
          AND cs.user_id = :founder_id
        """
    )
    try:
        result = await database.execute(
            query,
            {"chat_id": chat_id, "founder_id": founder_id},
        )
    except Exception as exc:
        from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

        cause = exc.__cause__
        if isinstance(exc, (OperationalError, TimeoutError, InterfaceError)):
            raise DatabaseConnectionError() from exc
        if isinstance(cause, (OperationalError, TimeoutError, InterfaceError)):
            raise DatabaseConnectionError() from exc
        raise

    row = result.mappings().first()
    if row is None:
        return None

    chat = dict(row)
    chat["chat_uuid"] = str(chat["chat_uuid"])
    if chat["roadmap_uuid"] is not None:
        chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
    chat["chat_conversation"] = _parse_conversation(chat.pop("context"))
    return chat
