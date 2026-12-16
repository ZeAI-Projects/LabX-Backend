import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from src.controllers.achievements_controller import get_achievements


class AchievementsApiTests(unittest.TestCase):
    def test_success_response_preserves_the_existing_envelope(self):
        rows = [{"id": "achievement-id", "achievement_name": "First step"}]

        with patch(
            "src.controllers.achievements_controller.achievements_service."
            "get_achievements",
            new=AsyncMock(return_value=rows),
        ):
            response = asyncio.run(get_achievements(database=None))

        body = json.loads(response.body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status_code"], 200)
        self.assertEqual(body["status_message"], "Achievements fetched successfully")
        self.assertEqual(body["data"], rows)


if __name__ == "__main__":
    unittest.main()
