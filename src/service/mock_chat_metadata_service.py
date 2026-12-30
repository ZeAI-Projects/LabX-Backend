import re
from typing import TypedDict


MAX_CHAT_NAME_LENGTH = 48
MAX_DESCRIPTION_TOPIC_LENGTH = 80
DEFAULT_CHAT_NAME = "Chat Discussion"
DEFAULT_CHAT_DESCRIPTION = "A general discussion topic."
_SQL_JOIN_TERMS = {"join", "joins", "joining"}
_INSUFFICIENT_PROMPTS = {"", "why", "how", "what", "who", "when", "where", "which"}


class MockChatMetadata(TypedDict):
    chat_name: str
    chat_description: str


_PROMPT_PREFIXES = (
    r"what is\s+",
    r"what are\s+",
    r"who is\s+",
    r"explain\s+",
    r"describe\s+",
    r"tell me about\s+",
    r"how do i\s+",
    r"how can i\s+",
    r"how does\s+",
    r"why is\s+",
    r"why does\s+",
    r"can you explain\s+",
    r"please explain\s+",
)


def _normalize_for_matching(user_message: str) -> str:
    normalized = re.sub(r"[\W_]+", " ", user_message.lower())
    return " ".join(normalized.split())


def _topic_name(normalized_message: str) -> str | None:
    words = set(normalized_message.split())

    if "business" in words and "idea" in words and any(
        word.startswith("validat") for word in words
    ):
        return "Business Idea Validation"
    if "customer acquisition cost" in normalized_message or "cac" in words:
        return "Customer Acquisition Cost"
    if "product roadmap" in normalized_message or "roadmap" in words:
        return "Product Roadmap"
    if "sql" in words and words & _SQL_JOIN_TERMS:
        return "SQL Joins"
    if "sql" in words:
        return "SQL Overview"
    if "python" in words:
        return "Python Explanation"
    return None


def _fallback_topic(user_message: str) -> str:
    if _normalize_for_matching(user_message) in _INSUFFICIENT_PROMPTS:
        return ""

    topic = user_message.strip()
    for prefix in _PROMPT_PREFIXES:
        topic, count = re.subn(
            rf"^\s*{prefix}",
            "",
            topic,
            count=1,
            flags=re.IGNORECASE,
        )
        if count:
            break

    topic = re.sub(r"[?!.,;:]+$", "", topic).strip()
    topic = re.sub(r"^(?:a|an|the)\s+", "", topic, flags=re.IGNORECASE)
    if not topic:
        return ""

    if len(topic) > MAX_DESCRIPTION_TOPIC_LENGTH:
        shortened = topic[:MAX_DESCRIPTION_TOPIC_LENGTH].rsplit(" ", 1)[0]
        topic = shortened or topic[:MAX_DESCRIPTION_TOPIC_LENGTH]
    return topic.title()


def _limit_chat_name(chat_name: str) -> str:
    if len(chat_name) <= MAX_CHAT_NAME_LENGTH:
        return chat_name

    shortened = chat_name[: MAX_CHAT_NAME_LENGTH - 3].rsplit(" ", 1)[0]
    if not shortened:
        shortened = chat_name[: MAX_CHAT_NAME_LENGTH - 3]
    return f"{shortened}..."


def generate_mock_chat_name(user_message: str) -> str:
    """Generate a concise, deterministic demo Chat name from a user message."""
    normalized_message = _normalize_for_matching(user_message)
    topic_name = _topic_name(normalized_message)
    if topic_name is not None:
        return topic_name

    fallback_topic = _fallback_topic(user_message)
    return _limit_chat_name(fallback_topic or DEFAULT_CHAT_NAME)


def generate_mock_chat_description(user_message: str) -> str:
    """Generate a brief deterministic description of the discussion topic."""
    normalized_message = _normalize_for_matching(user_message)
    topic_name = _topic_name(normalized_message)
    if topic_name is None:
        topic_name = _fallback_topic(user_message)
    if not topic_name:
        return DEFAULT_CHAT_DESCRIPTION

    description_topics = {
        "Business Idea Validation": (
            "A discussion about testing a business idea with potential customers."
        ),
        "Customer Acquisition Cost": (
            "A discussion about Customer Acquisition Cost as a growth metric."
        ),
        "Product Roadmap": (
            "A discussion about product direction, priorities, and planning."
        ),
        "Python Explanation": (
            "A discussion about Python and its programming applications."
        ),
        "SQL Joins": (
            "A discussion about SQL joins and working with related data."
        ),
        "SQL Overview": (
            "A discussion about SQL and querying relational data."
        ),
    }
    return description_topics.get(
        topic_name,
        f"A discussion about {topic_name}.",
    )


def generate_mock_chat_metadata(user_message: str) -> MockChatMetadata:
    """Return generated Chat name and description as a structured result."""
    return {
        "chat_name": generate_mock_chat_name(user_message),
        "chat_description": generate_mock_chat_description(user_message),
    }


__all__ = [
    "DEFAULT_CHAT_DESCRIPTION",
    "DEFAULT_CHAT_NAME",
    "MAX_CHAT_NAME_LENGTH",
    "MockChatMetadata",
    "generate_mock_chat_description",
    "generate_mock_chat_metadata",
    "generate_mock_chat_name",
]
