import asyncio
import json
import uuid
import unittest
from types import SimpleNamespace

from src.controller.daily_quest_controller import get_daily_quests
from src.routes.routes import router


class _Scalars:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return _Scalars(self._rows)


class _Database:
    def __init__(self, rows):
        self._rows = rows

    async def execute(self, statement):
        return _Result(self._rows)


class DailyQuestGetApiTests(unittest.TestCase):
    def _response(self, rows):
        response = asyncio.run(
            get_daily_quests(
                _Database(rows),
                uuid.UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa"),
            )
        )
        return response.status_code, json.loads(response.body)

    def test_lists_database_quest_definitions_in_contract_shape(self):
        quest_id = uuid.UUID("a1a282cf-fdae-4a4b-9915-82cc31b62bf0")
        quest = SimpleNamespace(
            id=quest_id,
            name="Database quest",
            duration="2 min",
            reward=5,
        )

        status_code, body = self._response([quest])
        self.assertEqual(status_code, 200)
        self.assertEqual(body["status"], 200)
        self.assertEqual(body["message"], "Daily quests retrieved")
        self.assertEqual(
            body["data"]["quests"],
            [
                {
                    "quest_uuid": str(quest_id),
                    "quest_name": "Database quest",
                    "duration": "2 min",
                    "reward": 5,
                }
            ],
        )
        self.assertTrue(uuid.UUID(body["request_id"]))
        self.assertTrue(body["timestamp"].endswith("Z"))

    def test_returns_empty_array_when_no_active_quests_exist(self):
        status_code, body = self._response([])

        self.assertEqual(status_code, 200)
        self.assertEqual(body["data"]["quests"], [])

    def test_daily_quest_get_route_is_registered(self):
        daily_quest_routes = [
            route for route in router.routes
            if getattr(route, "path", None) == "/api/v1/daily-quest"
        ]

        self.assertEqual(len(daily_quest_routes), 1)
        self.assertIn("GET", daily_quest_routes[0].methods)
