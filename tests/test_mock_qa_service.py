import unittest
import uuid
from unittest.mock import AsyncMock, patch

from src.service import mock_qa_service


class MockQARetrievalServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.database = object()

    def _entry(
        self,
        *,
        entry_id: str,
        question: str,
        answer: str,
        keywords: list[str] | None = None,
        topics: list[str] | None = None,
        is_active: bool = True,
    ) -> dict[str, object]:
        return {
            "id": uuid.UUID(entry_id),
            "question": question,
            "answer": answer,
            "keywords": keywords or [],
            "topics": topics or [],
            "is_active": is_active,
        }

    async def _retrieve(
        self,
        question: str,
        entries: list[dict[str, object]],
        **kwargs: object,
    ) -> dict[str, object]:
        with patch.object(
            mock_qa_service.mock_qa_repository,
            "get_active_mock_qa_entries",
            new=AsyncMock(return_value=entries),
        ) as get_entries:
            result = await mock_qa_service.retrieve_mock_answer(
                self.database,
                question,
                **kwargs,
            )
        get_entries.assert_awaited_once_with(self.database)
        return result

    async def test_exact_question_match_selects_predefined_answer(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000001",
            question="What is Python?",
            answer="Predefined Python answer",
        )

        result = await self._retrieve("What is Python?", [entry])

        self.assertTrue(result["matched"])
        self.assertEqual(result["answer"], "Predefined Python answer")
        self.assertEqual(result["score_breakdown"]["exact_question"], 10.0)
        self.assertEqual(result["relevance_score"], 13.0)
        self.assertIn("exact_question", result["match_reasons"])

    async def test_case_and_punctuation_differences_still_match_exactly(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000002",
            question="What is Customer Acquisition Cost (CAC)?",
            answer="Predefined CAC answer",
        )

        result = await self._retrieve(
            "  WHAT  IS customer-acquisition cost, (cac)! ",
            [entry],
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["score_breakdown"]["exact_question"], 10.0)
        self.assertEqual(result["relevance_score"], 13.0)

    async def test_keyword_match_can_meet_default_threshold(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000003",
            question="Which tools help a startup measure growth?",
            answer="Predefined CAC answer",
            keywords=["CAC"],
        )

        result = await self._retrieve("Explain CAC", [entry])

        self.assertTrue(result["matched"])
        self.assertEqual(result["matched_keywords"], ["CAC"])
        self.assertEqual(result["score_breakdown"]["keyword_matches"], 4.0)

    async def test_topic_match_contributes_to_relevance(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000004",
            question="How do teams set product direction?",
            answer="Predefined roadmap answer",
            topics=["product roadmap"],
        )

        result = await self._retrieve(
            "product roadmap",
            [entry],
            relevance_threshold=1.0,
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["matched_topics"], ["product roadmap"])
        self.assertEqual(result["score_breakdown"]["topic_matches"], 1.5)

    async def test_partial_token_overlap_contributes_to_selection(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000005",
            question="What is Python?",
            answer="Predefined Python answer",
            keywords=["Python"],
        )

        result = await self._retrieve(
            "Explain Python programming",
            [entry],
        )

        self.assertTrue(result["matched"])
        self.assertGreater(
            result["score_breakdown"]["question_token_overlap"],
            0.0,
        )
        self.assertIn("question_token_overlap", result["match_reasons"])

    async def test_highest_scoring_record_wins(self) -> None:
        exact_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000006",
            question="What is Python?",
            answer="Exact answer",
            keywords=["Python"],
        )
        keyword_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000007",
            question="Which language helps automate tasks?",
            answer="Keyword answer",
            keywords=["Python"],
        )

        result = await self._retrieve(
            "What is Python?",
            [keyword_entry, exact_entry],
        )

        self.assertEqual(result["answer"], "Exact answer")
        self.assertGreaterEqual(
            result["relevance_score"],
            mock_qa_service.DEFAULT_RELEVANCE_THRESHOLD,
        )

    async def test_no_sufficient_match_returns_null_answer(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000008",
            question="What is market research?",
            answer="Predefined market research answer",
        )

        result = await self._retrieve("How do I make a cake?", [entry])

        self.assertFalse(result["matched"])
        self.assertIsNone(result["mock_qa_id"])
        self.assertIsNone(result["question"])
        self.assertIsNone(result["answer"])
        self.assertEqual(result["matched_keywords"], [])
        self.assertGreaterEqual(result["relevance_threshold"], result["relevance_score"])

    async def test_empty_repository_returns_clean_no_match(self) -> None:
        result = await self._retrieve("What is Python?", [])

        self.assertFalse(result["matched"])
        self.assertIsNone(result["answer"])
        self.assertEqual(result["best_candidate_score"], 0.0)

    async def test_inactive_repository_record_is_not_selected(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000009",
            question="What is Python?",
            answer="Inactive answer",
            is_active=False,
        )

        result = await self._retrieve("What is Python?", [entry])

        self.assertFalse(result["matched"])
        self.assertIsNone(result["answer"])

    async def test_conversation_context_can_resolve_a_follow_up_question(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000010",
            question="What is Customer Acquisition Cost (CAC)?",
            answer="Predefined CAC answer",
            keywords=["customer acquisition cost"],
        )

        result = await self._retrieve(
            "How do I calculate it?",
            [entry],
            conversation_context=[
                {
                    "role": "user",
                    "chat_message": "We are discussing Customer Acquisition Cost.",
                },
            ],
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["answer"], "Predefined CAC answer")
        self.assertIn("customer acquisition cost", result["matched_keywords"])
        self.assertGreater(
            result["score_breakdown"]["context_token_overlap"],
            0.0,
        )

    async def test_unrelated_weather_question_ignores_prior_python_context(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000014",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )

        conversation = [
            {"role": "user", "chat_message": "What is Python?"},
            {
                "role": "assistant",
                "chat_message": "Python is a programming language.",
            },
        ]
        for question in (
            "What is the weather tomorrow?",
            "Will it rain tomorrow?",
        ):
            with self.subTest(question=question):
                result = await self._retrieve(
                    question,
                    [python_entry],
                    conversation_context=conversation,
                )
                self.assertFalse(result["matched"])
                self.assertIsNone(result["answer"])

    async def test_sql_question_after_python_conversation_selects_sql(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000015",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )
        sql_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000016",
            question="What is SQL and what is it used for?",
            answer="SQL answer",
            keywords=["SQL", "query"],
        )

        result = await self._retrieve(
            "Explain SQL joins",
            [python_entry, sql_entry],
            conversation_context=[
                {"role": "user", "chat_message": "What is Python?"},
                {
                    "role": "assistant",
                    "chat_message": "Python is a programming language.",
                },
            ],
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["answer"], "SQL answer")

    async def test_bot_message_cannot_supply_retrieval_context(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000017",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )

        result = await self._retrieve(
            "What are its uses?",
            [python_entry],
            conversation_context=[
                {
                    "role": "assistant",
                    "chat_message": "We were discussing Python.",
                },
            ],
        )

        self.assertFalse(result["matched"])
        self.assertIsNone(result["answer"])

    async def test_only_the_most_recent_user_context_message_is_used(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000018",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )
        sql_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000019",
            question="What is SQL and what is it used for?",
            answer="SQL answer",
            keywords=["SQL"],
        )

        result = await self._retrieve(
            "What are its uses?",
            [python_entry, sql_entry],
            conversation_context=[
                {"role": "user", "chat_message": "What is SQL?"},
                {"role": "assistant", "chat_message": "SQL manages data."},
                {"role": "user", "chat_message": "What is Python?"},
            ],
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["answer"], "Python answer")

    async def test_irrelevant_older_user_context_does_not_override_recent_context(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000020",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )
        cac_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000021",
            question="What is Customer Acquisition Cost (CAC)?",
            answer="CAC answer",
            keywords=["customer acquisition cost"],
        )

        result = await self._retrieve(
            "What are its uses?",
            [python_entry, cac_entry],
            conversation_context=[
                {"role": "user", "chat_message": "What is Python?"},
                {
                    "role": "assistant",
                    "chat_message": "Python is a programming language.",
                },
                {
                    "role": "user",
                    "chat_message": "What is Customer Acquisition Cost?",
                },
            ],
        )

        self.assertTrue(result["matched"])
        self.assertEqual(result["answer"], "CAC answer")

    async def test_common_technical_symbols_remain_distinguishable(self) -> None:
        normalize = mock_qa_service.normalize_text

        self.assertNotEqual(normalize("What is C++?"), normalize("What is C#?"))
        self.assertEqual(normalize("C++"), "c plus plus")
        self.assertEqual(normalize("C#"), "c sharp")
        self.assertEqual(normalize(".NET"), "dot net")
        self.assertEqual(normalize("Node.js"), "node js")
        self.assertEqual(normalize("React.js"), "react js")

    async def test_python_and_sql_matching_still_work(self) -> None:
        python_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000022",
            question="What is Python?",
            answer="Python answer",
            keywords=["Python"],
        )
        sql_entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000023",
            question="What is SQL and what is it used for?",
            answer="SQL answer",
            keywords=["SQL", "query"],
        )

        python_result = await self._retrieve(
            "What is Python?",
            [python_entry, sql_entry],
        )
        sql_result = await self._retrieve(
            "Explain SQL joins",
            [python_entry, sql_entry],
        )

        self.assertEqual(python_result["answer"], "Python answer")
        self.assertEqual(sql_result["answer"], "SQL answer")

    async def test_custom_threshold_rejects_and_accepts_candidate(self) -> None:
        entry = self._entry(
            entry_id="00000000-0000-0000-0000-000000000011",
            question="How do teams set product direction?",
            answer="Predefined roadmap answer",
            topics=["product roadmap"],
        )

        rejected = await self._retrieve("product roadmap", [entry])
        accepted = await self._retrieve(
            "product roadmap",
            [entry],
            relevance_threshold=1.0,
        )

        self.assertFalse(rejected["matched"])
        self.assertTrue(accepted["matched"])

    async def test_tied_scores_use_stable_uuid_order_not_repository_order(self) -> None:
        lower_id = self._entry(
            entry_id="00000000-0000-0000-0000-000000000012",
            question="What is Python?",
            answer="Lower UUID answer",
        )
        higher_id = self._entry(
            entry_id="00000000-0000-0000-0000-000000000013",
            question="What is Python?",
            answer="Higher UUID answer",
        )

        first_result = await self._retrieve(
            "What is Python?",
            [higher_id, lower_id],
        )
        second_result = await self._retrieve(
            "What is Python?",
            [lower_id, higher_id],
        )

        self.assertEqual(first_result["answer"], "Lower UUID answer")
        self.assertEqual(second_result["answer"], "Lower UUID answer")


if __name__ == "__main__":
    unittest.main()
