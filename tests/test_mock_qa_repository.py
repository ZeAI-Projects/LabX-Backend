import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

from sqlalchemy import Text
from sqlalchemy.dialects import postgresql

from src.models.mock_qa_entry import MockQAEntry
from src.repository import mock_qa_repository


class MockQAEntryModelTests(unittest.TestCase):
    def test_model_has_expected_postgresql_columns(self) -> None:
        table = MockQAEntry.__table__

        self.assertEqual(table.name, "mock_qa_entries")
        self.assertEqual(table.schema, "public")
        self.assertEqual(
            set(table.columns.keys()),
            {
                "id",
                "question",
                "answer",
                "keywords",
                "topics",
                "is_active",
                "created_at",
                "updated_at",
            },
        )
        self.assertIsInstance(table.c.id.type, postgresql.UUID)
        self.assertTrue(table.c.id.primary_key)
        self.assertIsInstance(table.c.question.type, Text)
        self.assertIsInstance(table.c.answer.type, Text)
        self.assertIsInstance(table.c.keywords.type, postgresql.JSONB)
        self.assertIsInstance(table.c.topics.type, postgresql.JSONB)
        self.assertFalse(table.c.is_active.nullable)
        self.assertTrue(table.c.created_at.type.timezone)
        self.assertTrue(table.c.updated_at.type.timezone)


class MockQARepositoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.entry = MockQAEntry(
            id=uuid.UUID("f4d89332-a5bd-4a56-a9d1-1b81d8cfa870"),
            question="What is Python?",
            answer="Python is a general-purpose programming language.",
            keywords=["Python", "programming"],
            topics=["technology"],
            is_active=True,
            created_at=datetime(2026, 12, 24, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 24, tzinfo=timezone.utc),
        )
        self.database = AsyncMock()
        self.result = Mock()
        self.result.scalars.return_value.all.return_value = [self.entry]
        self.database.execute.return_value = self.result

    async def test_get_active_records_returns_structured_rows_and_filters_active(self) -> None:
        entries = await mock_qa_repository.get_active_mock_qa_entries(self.database)

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["id"], self.entry.id)
        self.assertEqual(entries[0]["question"], self.entry.question)
        self.assertEqual(entries[0]["answer"], self.entry.answer)
        self.assertEqual(entries[0]["keywords"], self.entry.keywords)
        self.assertEqual(entries[0]["topics"], self.entry.topics)
        statement = self.database.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertIn("mock_qa_entries.is_active IS true", str(compiled))

    async def test_search_filters_active_and_searches_question_keywords_and_topics(self) -> None:
        entries = await mock_qa_repository.search_active_mock_qa_entries(
            self.database,
            " Python ",
        )

        self.assertEqual(entries[0]["question"], "What is Python?")
        statement = self.database.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        sql = str(compiled)
        self.assertIn("mock_qa_entries.is_active IS true", sql)
        self.assertEqual(sql.count("ILIKE"), 3)
        self.assertIn("%Python%", compiled.params.values())

    async def test_search_escapes_like_wildcards(self) -> None:
        await mock_qa_repository.search_active_mock_qa_entries(
            self.database,
            "100%_value",
        )

        compiled = self.database.execute.await_args.args[0].compile(
            dialect=postgresql.dialect()
        )
        self.assertIn(r"%100\%\_value%", compiled.params.values())
        self.assertIn("ESCAPE", str(compiled))

    async def test_empty_search_returns_empty_without_querying(self) -> None:
        entries = await mock_qa_repository.search_active_mock_qa_entries(
            self.database,
            "  ",
        )

        self.assertEqual(entries, [])
        self.database.execute.assert_not_awaited()

    async def test_no_matching_records_returns_empty_list(self) -> None:
        self.result.scalars.return_value.all.return_value = []

        entries = await mock_qa_repository.search_active_mock_qa_entries(
            self.database,
            "unsupported topic",
        )

        self.assertEqual(entries, [])


if __name__ == "__main__":
    unittest.main()
