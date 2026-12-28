
"""Leaderboard controller."""

import logging
import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_schemas import LeaderboardQuery
from src.service import leaderboard_service
from src.utils.api_errors import envelope

logger = logging.getLogger(__name__)

# Temporary identity for local API testing.
# Restore authenticated identity from the route before deployment.
MOCK_USER_ID = uuid.UUID(
    "31b3e1f7-b781-49d9-9139-8bc18d336eaa"
)
async def get_leaderboard(
    request: Request,
    database: AsyncSession,
    query: LeaderboardQuery,
):
    """Retrieve the leaderboard for the current founder."""

    try:
        result = await leaderboard_service.get_leaderboard(
            database=database,
            user_id=MOCK_USER_ID,
            query=query,
        )

        logger.info(
            "Leaderboard retrieved successfully for user_id=%s",
            MOCK_USER_ID,
        )

        return envelope(
            request=request,
            status=200,
            message="Leaderboard retrieved successfully.",
            data=result.model_dump(mode="json"),
        )

    except Exception:
        logger.exception(
            "Failed to retrieve leaderboard for user_id=%s",
            MOCK_USER_ID,
        )
        raise
