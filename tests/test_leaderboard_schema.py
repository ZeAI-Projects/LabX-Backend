"""Verify upgrading an existing installation catches missing Pulse dependencies."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text


async def test_existing_revision_detects_missing_quest_table(sessions):
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    def migrate(connection):
        config.attributes["connection"] = connection
        command.upgrade(config, "0002_er_113_compatibility")
        connection.execute(text("DROP TABLE user_quests"))
        with pytest.raises(RuntimeError, match="missing table user_quests"):
            command.upgrade(config, "head")

    async with sessions.kw["bind"].begin() as connection:
        await connection.run_sync(migrate)
