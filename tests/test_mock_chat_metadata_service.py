import unittest

from src.service import mock_chat_metadata_service


class MockChatMetadataServiceTests(unittest.TestCase):
    def test_python_name_is_concise_and_topic_specific(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("What is Python?"),
            "Python Explanation",
        )

    def test_sql_joins_name_uses_the_specific_topic(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("Explain SQL joins"),
            "SQL Joins",
        )

    def test_sql_singular_join_name_uses_the_specific_topic(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("Explain SQL join"),
            "SQL Joins",
        )

    def test_sql_joint_venture_is_not_misclassified_as_sql_joins(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("SQL joint venture"),
            "SQL Overview",
        )

    def test_cac_name_expands_the_abbreviation(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name(
                "What is Customer Acquisition Cost?"
            ),
            "Customer Acquisition Cost",
        )

    def test_product_roadmap_name_uses_title_case(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name(
                "Explain Product Roadmap"
            ),
            "Product Roadmap",
        )

    def test_business_validation_name_is_topic_specific(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name(
                "How do I validate my business idea?"
            ),
            "Business Idea Validation",
        )

    def test_description_describes_topic_without_answering_it(self) -> None:
        description = (
            mock_chat_metadata_service.generate_mock_chat_description(
                "What is Python?"
            )
        )

        self.assertEqual(
            description,
            "A discussion about Python and its programming applications.",
        )
        self.assertNotIn("Python is", description)

    def test_empty_input_uses_sensible_fallbacks(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("  "),
            mock_chat_metadata_service.DEFAULT_CHAT_NAME,
        )
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_description(""),
            mock_chat_metadata_service.DEFAULT_CHAT_DESCRIPTION,
        )

    def test_insufficient_short_prompts_use_generic_fallbacks(self) -> None:
        for prompt in ("Why?", "How?", "?"):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    mock_chat_metadata_service.generate_mock_chat_name(prompt),
                    mock_chat_metadata_service.DEFAULT_CHAT_NAME,
                )
                self.assertEqual(
                    mock_chat_metadata_service.generate_mock_chat_description(prompt),
                    mock_chat_metadata_service.DEFAULT_CHAT_DESCRIPTION,
                )

    def test_short_python_and_cac_topics_remain_recognized(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("Python?"),
            "Python Explanation",
        )
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name("CAC?"),
            "Customer Acquisition Cost",
        )

    def test_unrecognized_input_uses_a_clean_topic_fallback(self) -> None:
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_name(
                "Tell me about quantum mechanics?"
            ),
            "Quantum Mechanics",
        )
        self.assertEqual(
            mock_chat_metadata_service.generate_mock_chat_description(
                "Tell me about quantum mechanics?"
            ),
            "A discussion about Quantum Mechanics.",
        )

    def test_output_is_deterministic_and_structured(self) -> None:
        first = mock_chat_metadata_service.generate_mock_chat_metadata(
            "Explain SQL joins"
        )
        second = mock_chat_metadata_service.generate_mock_chat_metadata(
            "Explain SQL joins"
        )

        self.assertEqual(first, second)
        self.assertEqual(set(first), {"chat_name", "chat_description"})
        self.assertEqual(first["chat_name"], "SQL Joins")

    def test_long_unrecognized_input_produces_a_bounded_name(self) -> None:
        long_message = "Explain " + " ".join(["advanced topic"] * 30)

        chat_name = mock_chat_metadata_service.generate_mock_chat_name(long_message)

        self.assertLessEqual(
            len(chat_name),
            mock_chat_metadata_service.MAX_CHAT_NAME_LENGTH,
        )
        self.assertFalse(chat_name.endswith("?"))
        self.assertTrue(chat_name.endswith("..."))


if __name__ == "__main__":
    unittest.main()
