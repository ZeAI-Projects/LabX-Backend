import math
import re
from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import mock_qa_repository


DEFAULT_RELEVANCE_THRESHOLD = 4.0
EXACT_QUESTION_WEIGHT = 10.0
KEYWORD_WEIGHT = 4.0
MAX_KEYWORD_SCORE = 8.0
QUESTION_TOKEN_WEIGHT = 3.0
CONTEXT_TOKEN_WEIGHT = 2.0
TOPIC_WEIGHT = 1.5
MAX_TOPIC_SCORE = 3.0
MAX_CONTEXT_USER_MESSAGES = 1
MAX_CONTEXT_MESSAGE_CHARACTERS = 500
_FOLLOW_UP_REFERENCE_TOKENS = {
    "it",
    "its",
    "they",
    "them",
    "their",
    "this",
    "that",
    "these",
    "those",
    "one",
    "ones",
}
_FOLLOW_UP_PHRASES = (
    "what about ",
    "how about ",
    "tell me more",
    "explain further",
    "elaborate",
)
_FOLLOW_UP_FILLER_TOKENS = {
    "a",
    "an",
    "and",
    "are",
    "about",
    "can",
    "could",
    "do",
    "does",
    "explain",
    "for",
    "how",
    "i",
    "is",
    "it",
    "its",
    "me",
    "more",
    "of",
    "one",
    "ones",
    "please",
    "tell",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "those",
    "these",
    "to",
    "us",
    "we",
    "what",
    "you",
}
_FOLLOW_UP_CONTENT_TOKENS = {
    "benefit",
    "benefits",
    "calculate",
    "calculated",
    "calculation",
    "different",
    "example",
    "examples",
    "further",
    "important",
    "mean",
    "meaning",
    "purpose",
    "purposes",
    "similar",
    "use",
    "uses",
    "work",
    "works",
}

ConversationContext = str | Sequence[str | Mapping[str, Any]] | None


class MockQARetrievalResult(TypedDict):
    matched: bool
    mock_qa_id: Any | None
    question: str | None
    answer: str | None
    relevance_score: float
    best_candidate_score: float
    relevance_threshold: float
    matched_keywords: list[str]
    matched_topics: list[str]
    score_breakdown: dict[str, float]
    match_reasons: list[str]


def normalize_text(text: str) -> str:
    """Normalize text while keeping common technical-language names distinct."""
    normalized = text.lower()
    normalized = re.sub(r"(?<!\w)c\+\+(?!\w)", "c plus plus", normalized)
    normalized = re.sub(r"(?<!\w)c#(?!\w)", "c sharp", normalized)
    normalized = re.sub(r"(?<!\w)\.net\b", "dot net", normalized)
    without_punctuation = re.sub(r"[\W_]+", " ", normalized, flags=re.UNICODE)
    return " ".join(without_punctuation.split())


def _context_text(context: ConversationContext) -> str:
    """Return bounded text from the latest user-authored context message."""
    if context is None:
        return ""
    if isinstance(context, str):
        messages = [context]
    else:
        messages: list[str] = []
        for item in context:
            if isinstance(item, str):
                messages.append(item)
            elif isinstance(item, Mapping):
                role = item.get("role")
                if not isinstance(role, str) or role.casefold() != "user":
                    continue
                content = item.get("chat_message", item.get("content"))
                if isinstance(content, str):
                    messages.append(content)

    recent_messages = messages[-MAX_CONTEXT_USER_MESSAGES:]
    return " ".join(
        message[:MAX_CONTEXT_MESSAGE_CHARACTERS] for message in recent_messages
    )


def _is_contextual_follow_up(normalized_question: str) -> bool:
    question_tokens = set(normalized_question.split())
    has_reference = bool(question_tokens & _FOLLOW_UP_REFERENCE_TOKENS)
    has_follow_up_phrase = normalized_question.startswith(_FOLLOW_UP_PHRASES)
    if not has_reference and not has_follow_up_phrase:
        return False

    content_tokens = question_tokens - _FOLLOW_UP_FILLER_TOKENS
    return (
        len(content_tokens) <= 2
        and content_tokens <= _FOLLOW_UP_CONTENT_TOKENS
    )


def _normalized_labels(labels: Any) -> list[tuple[str, str]]:
    if isinstance(labels, str):
        raw_labels = [labels]
    elif isinstance(labels, Sequence):
        raw_labels = labels
    else:
        return []

    normalized: list[tuple[str, str]] = []
    seen: set[str] = set()
    for label in raw_labels:
        if not isinstance(label, str):
            continue
        normalized_label = normalize_text(label)
        if normalized_label and normalized_label not in seen:
            normalized.append((label, normalized_label))
            seen.add(normalized_label)
    return normalized


def _matching_labels(
    labels: Any,
    normalized_query_and_context: str,
) -> list[str]:
    padded_text = f" {normalized_query_and_context} "
    return [
        original
        for original, normalized in _normalized_labels(labels)
        if f" {normalized} " in padded_text
    ]


def _score_candidate(
    entry: dict[str, Any],
    *,
    normalized_question: str,
    question_tokens: set[str],
    context_tokens: set[str],
    normalized_query_and_context: str,
) -> tuple[float, dict[str, float], list[str], list[str], list[str]]:
    normalized_entry_question = normalize_text(entry["question"])
    entry_tokens = set(normalized_entry_question.split())
    denominator = len(entry_tokens)

    exact_question_score = (
        EXACT_QUESTION_WEIGHT
        if normalized_question
        and normalized_question == normalized_entry_question
        else 0.0
    )
    question_overlap_score = (
        QUESTION_TOKEN_WEIGHT
        * len(entry_tokens & question_tokens)
        / denominator
        if denominator
        else 0.0
    )
    context_only_tokens = context_tokens - question_tokens
    context_overlap_score = (
        CONTEXT_TOKEN_WEIGHT
        * len(entry_tokens & context_only_tokens)
        / denominator
        if denominator
        else 0.0
    )

    matched_keywords = _matching_labels(
        entry.get("keywords", []),
        normalized_query_and_context,
    )
    keyword_score = min(
        KEYWORD_WEIGHT * len(matched_keywords),
        MAX_KEYWORD_SCORE,
    )
    matched_topics = _matching_labels(
        entry.get("topics", []),
        normalized_query_and_context,
    )
    topic_score = min(TOPIC_WEIGHT * len(matched_topics), MAX_TOPIC_SCORE)

    score_breakdown = {
        "exact_question": exact_question_score,
        "question_token_overlap": question_overlap_score,
        "context_token_overlap": context_overlap_score,
        "keyword_matches": keyword_score,
        "topic_matches": topic_score,
    }
    score = sum(score_breakdown.values())

    match_reasons = [
        reason
        for reason, component_score in score_breakdown.items()
        if component_score > 0
    ]
    return (
        score,
        score_breakdown,
        matched_keywords,
        matched_topics,
        match_reasons,
    )


def _no_match_result(
    *,
    relevance_threshold: float,
    best_candidate_score: float = 0.0,
) -> MockQARetrievalResult:
    return {
        "matched": False,
        "mock_qa_id": None,
        "question": None,
        "answer": None,
        "relevance_score": 0.0,
        "best_candidate_score": best_candidate_score,
        "relevance_threshold": relevance_threshold,
        "matched_keywords": [],
        "matched_topics": [],
        "score_breakdown": {},
        "match_reasons": [],
    }


async def retrieve_mock_answer(
    database: AsyncSession,
    question: str,
    *,
    conversation_context: ConversationContext = None,
    relevance_threshold: float = DEFAULT_RELEVANCE_THRESHOLD,
) -> MockQARetrievalResult:
    """Retrieve the highest-scoring active mock answer above the threshold.

    Scoring weights are exact question = 10, keyword = 4 per match (capped at
    8), question token coverage = up to 3, context-only token coverage = up to
    2, and topic = 1.5 per match (capped at 3). The default threshold of 4
    allows an exact keyword match while rejecting topic-only or weak generic
    overlap. The threshold may be overridden by the caller.
    """
    if not math.isfinite(relevance_threshold) or relevance_threshold < 0:
        raise ValueError("relevance_threshold must be a finite non-negative number")

    normalized_question = normalize_text(question)
    if not normalized_question:
        return _no_match_result(relevance_threshold=relevance_threshold)

    normalized_context = ""
    if _is_contextual_follow_up(normalized_question):
        normalized_context = normalize_text(_context_text(conversation_context))
    normalized_query_and_context = " ".join(
        part for part in (normalized_question, normalized_context) if part
    )
    question_tokens = set(normalized_question.split())
    context_tokens = set(normalized_context.split())

    entries = await mock_qa_repository.get_active_mock_qa_entries(database)
    scored_entries: list[
        tuple[
            float,
            str,
            str,
            dict[str, Any],
            dict[str, float],
            list[str],
            list[str],
            list[str],
        ]
    ] = []

    for entry in entries:
        if not entry.get("is_active", True):
            continue
        (
            score,
            score_breakdown,
            matched_keywords,
            matched_topics,
            match_reasons,
        ) = _score_candidate(
            entry,
            normalized_question=normalized_question,
            question_tokens=question_tokens,
            context_tokens=context_tokens,
            normalized_query_and_context=normalized_query_and_context,
        )
        scored_entries.append(
            (
                score,
                str(entry.get("id") or ""),
                normalize_text(entry["question"]),
                entry,
                score_breakdown,
                matched_keywords,
                matched_topics,
                match_reasons,
            )
        )

    if not scored_entries:
        return _no_match_result(relevance_threshold=relevance_threshold)

    scored_entries.sort(key=lambda candidate: (-candidate[0], candidate[1], candidate[2]))
    (
        best_score,
        _,
        _,
        best_entry,
        score_breakdown,
        matched_keywords,
        matched_topics,
        match_reasons,
    ) = scored_entries[0]

    if best_score == 0 or best_score < relevance_threshold:
        return _no_match_result(
            relevance_threshold=relevance_threshold,
            best_candidate_score=best_score,
        )

    return {
        "matched": True,
        "mock_qa_id": best_entry["id"],
        "question": best_entry["question"],
        "answer": best_entry["answer"],
        "relevance_score": best_score,
        "best_candidate_score": best_score,
        "relevance_threshold": relevance_threshold,
        "matched_keywords": matched_keywords,
        "matched_topics": matched_topics,
        "score_breakdown": score_breakdown,
        "match_reasons": match_reasons,
    }


__all__ = [
    "DEFAULT_RELEVANCE_THRESHOLD",
    "MockQARetrievalResult",
    "normalize_text",
    "retrieve_mock_answer",
]
