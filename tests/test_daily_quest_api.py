import asyncio
import json
import uuid
import unittest
from types import SimpleNamespace

from src.controllers.daily_quest_controller import (
    get_daily_quests,
    submit_daily_quest,
)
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

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None


class _Database:
    def __init__(self, rows):
        self._rows = rows
        self.added = []
        self.committed = False
        self.rolled_back = False

    async def execute(self, statement):
        return _Result(self._rows)

    def add(self, record):
        self.added.append(record)

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True


class DailyQuestApiTests(unittest.TestCase):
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

    def test_submits_daily_quest_through_existing_user_quest_model(self):
        quest_id = uuid.UUID("a1a282cf-fdae-4a4b-9915-82cc31b62bf0")
        user_id = uuid.UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa")
        quest = SimpleNamespace(id=quest_id)
        database = _Database([quest])

        response = asyncio.run(
            submit_daily_quest(
                database,
                user_id,
                SimpleNamespace(
                    quest_uuid=quest_id,
                    quest_description="A useful observation",
                ),
            )
        )
        body = json.loads(response.body)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["message"], "Quest response accepted.")
        self.assertEqual(body["data"], {})
        self.assertEqual(len(database.added), 1)
        self.assertEqual(database.added[0].quest_uuid, quest_id)
        self.assertEqual(database.added[0].user_uuid, user_id)
        self.assertTrue(database.committed)
        self.assertFalse(database.rolled_back)

    def test_daily_quest_get_route_is_registered(self):
        daily_quest_routes = [
            route for route in router.routes
            if getattr(route, "path", None) == "/api/v1/daily-quest"
        ]

        methods = {
            method
            for route in daily_quest_routes
            for method in route.methods
        }
        self.assertEqual(methods, {"GET", "POST"})
