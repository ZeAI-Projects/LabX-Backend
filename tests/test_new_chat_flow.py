import unittest
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from database import get_db_session
from main import app
from src.models.chat_schemas import ChatConversationInputMessage
from src.service import chats_service


USER_ID = uuid.UUID("c50fa128-3943-4f5a-8d48-af2c0f9f944e")
ROADMAP_ID = uuid.UUID("54439051-5c0d-4c48-b948-dd5dce2951bf")
NOW = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)


@asynccontextmanager
async def _transaction(database: object):
    _ = database
    yield


class _Database:
    def begin(self):
        return _transaction(self)


def _message(
    order: int,
    role: str,
    text: str,
) -> ChatConversationInputMessage:
    return ChatConversationInputMessage(
        order=order,
        role=role,
        chat_message=text,
        timestamp=NOW,
    )


async def _insert_chat_summary(
    *,
    chat_id: uuid.UUID,
    chat_name: str,
    description: str | None,
    roadmap_uuid: uuid.UUID | None,
    **_: object,
) -> dict[str, object]:
    return {
        "chat_uuid": str(chat_id),
        "chat_name": chat_name,
        "description": description,
        "roadmap_uuid": str(roadmap_uuid) if roadmap_uuid else None,
        "created_at": NOW,
    }


class NewChatFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_python_chat_persists_generated_metadata_answer_and_roadmap(self) -> None:
        database = _Database()
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            return_value={
                "matched": True,
                "answer": "Python is a general-purpose programming language.",
            }
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "has_owned_active_roadmap",
                new=AsyncMock(return_value=True),
            ) as validate_roadmap,
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            chat, created = await chats_service.create_or_update_chat(
                database=database,
                chat_type="new_chat",
                chat_uuid=None,
                chat_name="Frontend supplied name",
                description="Frontend supplied description",
                roadmap_uuid=ROADMAP_ID,
                update_roadmap=False,
                chat_conversation=[_message(1, "user", "What is Python?")],
                user_id=USER_ID,
            )

        self.assertTrue(created)
        retrieve_answer.assert_awaited_once_with(
            database=database,
            question="What is Python?",
            conversation_context=[],
        )
        validate_roadmap.assert_awaited_once_with(
            database=database,
            roadmap_uuid=ROADMAP_ID,
            user_id=USER_ID,
        )
        insert_chat.assert_awaited_once()
        persisted_chat = insert_chat.await_args.kwargs
        self.assertEqual(persisted_chat["user_id"], USER_ID)
        self.assertEqual(persisted_chat["chat_name"], "Python Explanation")
        self.assertEqual(
            persisted_chat["description"],
            "A discussion about Python and its programming applications.",
        )
        self.assertEqual(persisted_chat["roadmap_uuid"], ROADMAP_ID)
        self.assertIsInstance(persisted_chat["chat_id"], uuid.UUID)
        self.assertEqual(chat["chat_uuid"], str(persisted_chat["chat_id"]))

        conversation = persisted_chat["context"]
        self.assertEqual([message["order"] for message in conversation], [1, 2])
        self.assertEqual(
            [message["role"] for message in conversation],
            ["user", "assistant"],
        )
        self.assertEqual(
            conversation[1]["content"],
            "Python is a general-purpose programming language.",
        )
        self.assertEqual(
            chat["chat_conversation"],
            conversation,
        )
        message_ids = [uuid.UUID(message["chat_conversation_uuid"]) for message in conversation]
        self.assertEqual(len(set(message_ids)), 2)
        self.assertEqual(conversation[0]["timestamp"], NOW.isoformat())
        self.assertIsNotNone(datetime.fromisoformat(conversation[1]["timestamp"]).tzinfo)

    async def test_new_chat_retrieves_another_supported_topic(self) -> None:
        database = _Database()
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=AsyncMock(
                    return_value={
                        "matched": True,
                        "answer": "SQL supports queries over relational data.",
                    }
                ),
            ),
        ):
            chat, created = await chats_service.create_or_update_chat(
                database=database,
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[_message(1, "user", "What is SQL?")],
                user_id=USER_ID,
            )

        self.assertTrue(created)
        self.assertEqual(chat["chat_name"], "SQL Overview")
        self.assertEqual(
            chat["chat_conversation"][1]["content"],
            "SQL supports queries over relational data.",
        )

    async def test_two_user_messages_receive_independent_answers_in_order(self) -> None:
        database = _Database()
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            side_effect=[
                {"matched": True, "answer": "CAC answer"},
                {"matched": True, "answer": "Python answer"},
            ]
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            chat, created = await chats_service.create_or_update_chat(
                database=database,
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is CAC?"),
                    _message(2, "user", "What is Python?"),
                ],
                user_id=USER_ID,
            )

        self.assertTrue(created)
        calls = retrieve_answer.await_args_list
        self.assertEqual(
            [call.kwargs["question"] for call in calls],
            ["What is CAC?", "What is Python?"],
        )
        self.assertEqual(calls[0].kwargs["conversation_context"], [])
        self.assertEqual(
            [
                (item["role"], item["content"])
                for item in calls[1].kwargs["conversation_context"]
            ],
            [("user", "What is CAC?"), ("assistant", "CAC answer")],
        )

        conversation = insert_chat.await_args.kwargs["context"]
        self.assertEqual(
            [(item["role"], item["content"]) for item in conversation],
            [
                ("user", "What is CAC?"),
                ("assistant", "CAC answer"),
                ("user", "What is Python?"),
                ("assistant", "Python answer"),
            ],
        )
        self.assertEqual([item["order"] for item in conversation], [1, 2, 3, 4])
        self.assertEqual(
            len({item["chat_conversation_uuid"] for item in conversation}),
            4,
        )
        self.assertEqual(chat["chat_name"], "Customer Acquisition Cost")
        self.assertEqual(
            chat["description"],
            "A discussion about Customer Acquisition Cost as a growth metric.",
        )

    async def test_three_user_messages_receive_three_answers_sequentially(self) -> None:
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            side_effect=[
                {"matched": True, "answer": "CAC answer"},
                {"matched": True, "answer": "Python answer"},
                {"matched": True, "answer": "SQL answer"},
            ]
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(3, "user", "What is SQL?"),
                    _message(1, "user", "What is CAC?"),
                    _message(2, "user", "What is Python?"),
                ],
                user_id=USER_ID,
            )

        self.assertEqual(
            [call.kwargs["question"] for call in retrieve_answer.await_args_list],
            ["What is CAC?", "What is Python?", "What is SQL?"],
        )
        conversation = insert_chat.await_args.kwargs["context"]
        self.assertEqual(
            [(item["role"], item["content"]) for item in conversation],
            [
                ("user", "What is CAC?"),
                ("assistant", "CAC answer"),
                ("user", "What is Python?"),
                ("assistant", "Python answer"),
                ("user", "What is SQL?"),
                ("assistant", "SQL answer"),
            ],
        )
        self.assertEqual([item["order"] for item in conversation], list(range(1, 7)))
        self.assertEqual(
            len({item["chat_conversation_uuid"] for item in conversation}),
            6,
        )

    async def test_no_match_does_not_prevent_later_answer(self) -> None:
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            side_effect=[
                {"matched": False, "answer": None},
                {"matched": True, "answer": "Python answer"},
            ]
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is the weather tomorrow?"),
                    _message(2, "user", "What is Python?"),
                ],
                user_id=USER_ID,
            )

        conversation = insert_chat.await_args.kwargs["context"]
        self.assertEqual(
            [item["content"] for item in conversation],
            [
                "What is the weather tomorrow?",
                chats_service.NO_MATCH_CHAT_RESPONSE,
                "What is Python?",
                "Python answer",
            ],
        )
        self.assertEqual(len(retrieve_answer.await_args_list), 2)

    async def test_each_unmatched_user_message_gets_a_safe_fallback(self) -> None:
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            return_value={"matched": False, "answer": None}
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is the weather tomorrow?"),
                    _message(2, "user", "How do I bake sourdough bread?"),
                ],
                user_id=USER_ID,
            )

        conversation = insert_chat.await_args.kwargs["context"]
        self.assertEqual(
            [item["content"] for item in conversation],
            [
                "What is the weather tomorrow?",
                chats_service.NO_MATCH_CHAT_RESPONSE,
                "How do I bake sourdough bread?",
                chats_service.NO_MATCH_CHAT_RESPONSE,
            ],
        )
        self.assertEqual(len(retrieve_answer.await_args_list), 2)

    async def test_existing_bot_message_is_preserved_without_duplicate_answer(self) -> None:
        original_conversation = [
            {
                "chat_conversation_uuid": str(uuid.uuid4()),
                "order": 1,
                "role": "user",
                "content": "What is CAC?",
                "timestamp": NOW.isoformat(),
            },
            {
                "chat_conversation_uuid": str(uuid.uuid4()),
                "order": 2,
                "role": "assistant",
                "content": "Existing CAC answer",
                "timestamp": NOW.isoformat(),
            },
            {
                "chat_conversation_uuid": str(uuid.uuid4()),
                "order": 3,
                "role": "user",
                "content": "What is Python?",
                "timestamp": NOW.isoformat(),
            },
        ]
        original_ids = [item["chat_conversation_uuid"] for item in original_conversation]
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)
        retrieve_answer = AsyncMock(
            return_value={"matched": True, "answer": "Python answer"}
        )

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service,
                "_new_conversation",
                return_value=original_conversation,
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=retrieve_answer,
            ),
        ):
            await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "What is CAC?"),
                    _message(2, "bot", "Existing CAC answer"),
                    _message(3, "user", "What is Python?"),
                ],
                user_id=USER_ID,
            )

        retrieve_answer.assert_awaited_once()
        self.assertEqual(
            retrieve_answer.await_args.kwargs["question"],
            "What is Python?",
        )
        conversation = insert_chat.await_args.kwargs["context"]
        self.assertEqual(
            [item["chat_conversation_uuid"] for item in conversation[:3]],
            original_ids,
        )
        self.assertEqual(
            [item["content"] for item in conversation],
            [
                "What is CAC?",
                "Existing CAC answer",
                "What is Python?",
                "Python answer",
            ],
        )
        self.assertEqual(
            [item["role"] for item in conversation],
            ["user", "assistant", "user", "assistant"],
        )
        self.assertEqual([item["order"] for item in conversation], [1, 2, 3, 4])
        self.assertEqual(
            len({item["chat_conversation_uuid"] for item in conversation}),
            4,
        )

    async def test_no_match_persists_clear_demo_knowledge_fallback(self) -> None:
        insert_chat = AsyncMock(side_effect=_insert_chat_summary)

        with (
            patch.object(
                chats_service,
                "validate_requested_user_id",
                new=AsyncMock(return_value=USER_ID),
            ),
            patch.object(
                chats_service.chats_repository,
                "insert_chat",
                new=insert_chat,
            ),
            patch.object(
                chats_service.mock_qa_service,
                "retrieve_mock_answer",
                new=AsyncMock(
                    return_value={
                        "matched": False,
                        "answer": None,
                    }
                ),
            ),
        ):
            chat, created = await chats_service.create_or_update_chat(
                database=_Database(),
                chat_type="new_chat",
                chat_uuid=None,
                chat_name=None,
                description=None,
                roadmap_uuid=None,
                update_roadmap=False,
                chat_conversation=[
                    _message(1, "user", "How do I bake sourdough bread?")
                ],
                user_id=USER_ID,
            )

        self.assertTrue(created)
        response_message = chat["chat_conversation"][1]
        self.assertEqual(response_message["role"], "assistant")
        self.assertEqual(
            response_message["content"],
            chats_service.NO_MATCH_CHAT_RESPONSE,
        )
        self.assertIn("demo knowledge base", response_message["content"])

    def test_post_new_chat_keeps_http_201_and_public_response_shape(self) -> None:
        database = _Database()

        async def override_get_db_session():
            yield database

        app.dependency_overrides[get_db_session] = override_get_db_session
        try:
            with (
                patch.object(
                    chats_service,
                    "validate_requested_user_id",
                    new=AsyncMock(return_value=USER_ID),
                ),
                patch.object(
                    chats_service.chats_repository,
                    "insert_chat",
                    new=AsyncMock(side_effect=_insert_chat_summary),
                ),
                patch.object(
                    chats_service.mock_qa_service,
                    "retrieve_mock_answer",
                    new=AsyncMock(
                        return_value={
                            "matched": True,
                            "answer": "Python is a programming language.",
                        }
                    ),
                ),
            ):
                response = TestClient(app).post(
                    "/api/v1/chats",
                    json={
                        "chat_type": "new_chat",
                        "chat_conversation": [
                            {
                                "order": 1,
                                "role": "user",
                                "chat_message": "What is Python?",
                                "timestamp": NOW.isoformat(),
                            }
                        ],
                    },
                )
        finally:
            app.dependency_overrides.pop(get_db_session, None)

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["status"], 201)
        self.assertEqual(payload["message"], "New Chat created successfully")
        result_chat = payload["data"]["chats"]
        self.assertEqual(result_chat["chat_name"], "Python Explanation")
        self.assertEqual(
            result_chat["description"],
            "A discussion about Python and its programming applications.",
        )
        self.assertEqual(
            [message["role"] for message in result_chat["chat_conversation"]],
            ["user", "bot"],
        )
        self.assertEqual(
            result_chat["chat_conversation"][1]["chat_message"],
            "Python is a programming language.",
        )


if __name__ == "__main__":
    unittest.main()
