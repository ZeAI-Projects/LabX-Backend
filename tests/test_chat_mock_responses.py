import unittest
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal
from unittest.mock import ANY, AsyncMock, patch

from fastapi.testclient import TestClient

from database import get_db_session
from main import app
from src.models.chat_schemas import ChatConversationInputMessage
from src.service import chats_service


USER_ID = uuid.UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded")
CHAT_ID = uuid.UUID("e0c3ba24-7351-4d85-9e75-371050fdd5ed")
NOW = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)


def _message(
    order: int,
    role: Literal["user", "bot"],
    text: str,
    message_id: uuid.UUID | None = None,
) -> ChatConversationInputMessage:
    return ChatConversationInputMessage(
        chat_conversation_uuid=message_id,
        order=order,
        role=role,
        chat_message=text,
        timestamp=NOW,
    )


@asynccontextmanager
async def _transaction(database: object):
    _ = database
    yield


class _Database:
    def begin(self):
        return _transaction(self)


class MockAssistantResponseTests(unittest.TestCase):
    def test_keyword_matching_for_supported_topics(self) -> None:
        prompts = (
            ("What is CAC?", "CAC"),
            ("Explain a PoC", "PoC"),
            ("How do I use Python?", "Python"),
            ("What is SQL?", "SQL"),
            ("How should I plan a product roadmap?", "roadmap"),
            ("Explain the freemium model", "freemium"),
            ("How can I validate a business idea?", "Validate"),
            ("Why do market research?", "Market research"),
        )
        for prompt, expected_text in prompts:
            with self.subTest(prompt=prompt):
                response = chats_service.generate_mock_assistant_response(prompt)
                self.assertIn(expected_text.casefold(), response.casefold())

    def test_keyword_matching_is_case_insensitive(self) -> None:
        self.assertEqual(
            chats_service.generate_mock_assistant_response("cAc"),
            chats_service.generate_mock_assistant_response(
                "Customer Acquisition Cost"
            ),
        )

    def test_unmatched_prompt_uses_demo_mode_fallback(self) -> None:
        response = chats_service.generate_mock_assistant_response(
            "Tell me about an unsupported topic"
        )
        self.assertIn("Zenith", response)
        self.assertIn("demo mode", response)


class ChatWriteEndpointTests(unittest.TestCase):
    def test_post_chat_returns_generated_bot_message_with_created_status(self) -> None:
        user_message = "What is Python?"
        assistant_message = "Python is a readable, general-purpose language."
        chat = self._chat_with_response(user_message, assistant_message)

        response = self._post_chat(chat, created=True, user_message=user_message)

        self.assertEqual(response.status_code, 201)
        conversation = response.json()["data"]["chats"]["chat_conversation"]
        self.assertEqual([message["role"] for message in conversation], ["user", "bot"])
        self.assertEqual(conversation[1]["chat_message"], assistant_message)

    def test_post_existing_chat_returns_ok_status(self) -> None:
        user_message = "What is SQL?"
        assistant_message = "SQL queries relational databases."
        chat = self._chat_with_response(user_message, assistant_message)

        response = self._post_chat(chat, created=False, user_message=user_message)

        self.assertEqual(response.status_code, 200)

    def test_mock_response_has_no_separate_api_route(self) -> None:
        self.assertNotIn("/api/v1/chats/mock", app.openapi()["paths"])

    def _chat_with_response(
        self, user_message: str, assistant_message: str
    ) -> dict[str, object]:
        return {
            "chat_uuid": str(CHAT_ID),
            "chat_name": "Test chat",
            "description": None,
            "roadmap_uuid": None,
            "created_at": NOW,
            "chat_conversation": [
                {
                    "chat_conversation_uuid": str(uuid.uuid4()),
                    "order": 1,
                    "role": "user",
                    "content": user_message,
                    "timestamp": NOW.isoformat(),
                },
                {
                    "chat_conversation_uuid": str(uuid.uuid4()),
                    "order": 2,
                    "role": "assistant",
                    "content": assistant_message,
                    "timestamp": NOW.isoformat(),
                },
            ],
        }

    def _post_chat(
        self,
        chat: dict[str, object],
        *,
        created: bool,
        user_message: str,
    ):
        async def override_get_db_session():
            yield object()

        if created:
            request_payload = {
                "chat_type": "new_chat",
                "chat_name": "Test chat",
                "chat_conversation": [
                    {
                        "order": 1,
                        "role": "user",
                        "chat_message": user_message,
                        "timestamp": NOW.isoformat(),
                    }
                ],
            }
        else:
            request_payload = {
                "chat_type": "existing",
                "chat_uuid": str(CHAT_ID),
                "chat_name": "Test chat",
                "chat_conversation": [
                    {
                        "chat_conversation_uuid": str(uuid.uuid4()),
                        "order": 1,
                        "role": "user",
                        "chat_message": user_message,
                        "timestamp": NOW.isoformat(),
                    },
                    {
                        "chat_conversation_uuid": str(uuid.uuid4()),
                        "order": 2,
                        "role": "bot",
                        "chat_message": "Prior response",
                        "timestamp": NOW.isoformat(),
                    },
                ],
            }

        app.dependency_overrides[get_db_session] = override_get_db_session
        try:
            with patch.object(
                chats_service,
                "create_or_update_chat",
                new=AsyncMock(return_value=(chat, created)),
            ):
                return TestClient(app).post(
                    "/api/v1/chats",
                    json=request_payload,
                )
        finally:
            app.dependency_overrides.pop(get_db_session, None)


class MockAssistantConversationTests(unittest.IsolatedAsyncioTestCase):
    async def test_new_chat_persists_python_response(self) -> None:
        await self._assert_new_chat_persists_bot(
            "new_chat", "What is Python?", "Python"
        )

    async def test_new_chat_persists_sql_response(self) -> None:
        await self._assert_new_chat_persists_bot("new_chat", "What is SQL?", "SQL")

    async def test_suggested_chat_persists_business_validation_response(self) -> None:
        await self._assert_new_chat_persists_bot(
            "suggested_chat",
            "How can I validate my business idea?",
            "Validate",
        )

    async def test_new_chat_answers_each_user_message_and_names_from_the_first(self) -> None:
        chat_summary = {
            "chat_uuid": str(CHAT_ID),
            "chat_name": "Test chat",
            "description": None,
            "roadmap_uuid": None,
            "created_at": NOW,
        }
        database = _Database()
        retrieve_answer = AsyncMock(
            side_effect=[
                {"matched": True, "answer": "Initial CAC answer"},
                {"matched": True, "answer": "Python answer"},
            ]
        )
        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                AsyncMock(return_value=chat_summary),
            ) as insert_chat,
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            await chats_service.create_or_update_chat(
                database=database,
                chat_type="new_chat",
                chat_uuid=None,
                chat_name="Test chat",
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is CAC?"),
                    _message(2, "user", "Explain Python"),
                ],
                user_id=USER_ID,
            )

        self.assertEqual(
            [
                (call.kwargs["question"], call.kwargs["conversation_context"])
                for call in retrieve_answer.await_args_list
            ],
            [
                ("What is CAC?", []),
                (
                    "Explain Python",
                    [
                        {
                            "chat_conversation_uuid": ANY,
                            "order": 1,
                            "role": "user",
                            "content": "What is CAC?",
                            "timestamp": NOW.isoformat(),
                        },
                        {
                            "chat_conversation_uuid": ANY,
                            "order": 2,
                            "role": "assistant",
                            "content": "Initial CAC answer",
                            "timestamp": ANY,
                        },
                    ],
                ),
            ],
        )
        persisted = insert_chat.await_args.kwargs["context"]
        self.assertEqual([message["order"] for message in persisted], [1, 2, 3, 4])
        self.assertEqual(
            [message["role"] for message in persisted],
            ["user", "assistant", "user", "assistant"],
        )
        self.assertEqual(persisted[1]["content"], "Initial CAC answer")
        self.assertEqual(persisted[3]["content"], "Python answer")
        self.assertEqual(len(retrieve_answer.await_args_list), 2)
        self.assertEqual(insert_chat.await_args.kwargs["chat_name"], "Customer Acquisition Cost")
        self.assertEqual(
            insert_chat.await_args.kwargs["description"],
            "A discussion about Customer Acquisition Cost as a growth metric.",
        )

    async def test_existing_chat_preserves_history_and_appends_next_turn(self) -> None:
        previous_user_id = uuid.uuid4()
        previous_bot_id = uuid.uuid4()
        previous_context = [
            {
                "chat_conversation_uuid": str(previous_user_id),
                "order": 1,
                "role": "user",
                "content": "What is CAC?",
                "timestamp": NOW.isoformat(),
            },
            {
                "chat_conversation_uuid": str(previous_bot_id),
                "order": 2,
                "role": "assistant",
                "content": "Previous answer",
                "timestamp": NOW.isoformat(),
            },
        ]
        messages = [
            _message(1, "user", "What is CAC?", previous_user_id),
            _message(2, "bot", "Previous answer", previous_bot_id),
            _message(3, "user", "Explain Python"),
        ]
        chat_summary = {
            "chat_uuid": str(CHAT_ID),
            "chat_name": "Test chat",
            "description": None,
            "roadmap_uuid": None,
            "created_at": NOW,
        }

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "get_owned_active_chat",
                AsyncMock(return_value={"context": previous_context}),
            ),
            patch.object(
                chats_service.chats_repository,
                "update_chat",
                AsyncMock(return_value=chat_summary),
            ) as update_chat,
        ):
            result, created = await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="existing",
                chat_uuid=CHAT_ID,
                chat_name="Test chat",
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=messages,
                user_id=USER_ID,
            )

        self.assertFalse(created)
        persisted = update_chat.await_args.kwargs["context"]
        self.assertEqual(
            [message["chat_conversation_uuid"] for message in persisted[:2]],
            [str(previous_user_id), str(previous_bot_id)],
        )
        self.assertEqual([message["order"] for message in persisted], [1, 2, 3, 4])
        self.assertEqual(
            [message["role"] for message in persisted],
            ["user", "assistant", "user", "assistant"],
        )
        self.assertEqual(
            len({message["chat_conversation_uuid"] for message in persisted}),
            4,
        )
        self.assertIn("Python", persisted[-1]["content"])
        self.assertEqual(result["chat_conversation"], persisted)

    async def test_existing_chat_does_not_duplicate_an_existing_bot_response(self) -> None:
        user_message_id = uuid.uuid4()
        bot_message_id = uuid.uuid4()
        context = [
            {
                "chat_conversation_uuid": str(user_message_id),
                "order": 1,
                "role": "user",
                "content": "What is CAC?",
                "timestamp": NOW.isoformat(),
            },
            {
                "chat_conversation_uuid": str(bot_message_id),
                "order": 2,
                "role": "assistant",
                "content": "Existing mock answer",
                "timestamp": NOW.isoformat(),
            },
        ]
        chat_summary = {
            "chat_uuid": str(CHAT_ID),
            "chat_name": "Test chat",
            "description": None,
            "roadmap_uuid": None,
            "created_at": NOW,
        }

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "get_owned_active_chat",
                AsyncMock(return_value={"context": context}),
            ),
            patch.object(
                chats_service.chats_repository,
                "update_chat",
                AsyncMock(return_value=chat_summary),
            ) as update_chat,
        ):
            await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="existing",
                chat_uuid=CHAT_ID,
                chat_name="Test chat",
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is CAC?", user_message_id),
                    _message(2, "bot", "Existing mock answer", bot_message_id),
                ],
                user_id=USER_ID,
            )

        persisted = update_chat.await_args.kwargs["context"]
        self.assertEqual(len(persisted), 2)
        self.assertEqual(persisted[1]["chat_conversation_uuid"], str(bot_message_id))
        self.assertEqual(persisted[1]["content"], "Existing mock answer")

    async def _assert_new_chat_persists_bot(
        self,
        chat_type: str,
        prompt: str,
        expected_response: str,
    ) -> None:
        chat_summary = {
            "chat_uuid": str(CHAT_ID),
            "chat_name": "Test chat",
            "description": None,
            "roadmap_uuid": None,
            "created_at": NOW,
        }
        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                AsyncMock(return_value=chat_summary),
            ) as insert_chat,
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=AsyncMock(
                    return_value={"matched": True, "answer": expected_response}
                ),
            ) as retrieve_answer,
        ):
            result, created = await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type=chat_type,
                chat_uuid=None,
                chat_name="Test chat",
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[_message(1, "user", prompt)],
                user_id=USER_ID,
            )

        if chat_type == "suggested_chat":
            retrieve_answer.assert_not_awaited()
        else:
            retrieve_answer.assert_awaited_once()
        self.assertTrue(created)
        persisted = insert_chat.await_args.kwargs["context"]
        self.assertEqual([message["order"] for message in persisted], [1, 2])
        self.assertEqual(
            [message["role"] for message in persisted], ["user", "assistant"]
        )
        self.assertEqual(
            len({message["chat_conversation_uuid"] for message in persisted}),
            2,
        )
        self.assertIn(expected_response.casefold(), persisted[1]["content"].casefold())
        self.assertEqual(result["chat_conversation"], persisted)


if __name__ == "__main__":
    unittest.main()
