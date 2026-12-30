import unittest
from types import SimpleNamespace
from unittest.mock import patch

import database


class AsyncDatabaseUrlTests(unittest.IsolatedAsyncioTestCase):
    async def test_plain_postgresql_url_uses_asyncpg(self) -> None:
        await self._assert_asyncpg_driver("postgresql://user:secret@localhost/labx")

    async def test_explicit_postgresql_driver_is_preserved(self) -> None:
        await self._assert_asyncpg_driver(
            "postgresql+asyncpg://user:secret@localhost/labx"
        )

    async def _assert_asyncpg_driver(self, database_url: str) -> None:
        database.session_factory.cache_clear()
        with patch.object(
            database,
            "get_settings",
            return_value=SimpleNamespace(database_url=database_url),
        ):
            factory = database.session_factory()
        engine = factory.kw["bind"]
        try:
            self.assertEqual(engine.dialect.driver, "asyncpg")
        finally:
            await engine.dispose()
            database.session_factory.cache_clear()


if __name__ == "__main__":
    unittest.main()
